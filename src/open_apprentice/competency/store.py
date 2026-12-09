"""Private local persistence and interchange for competency profiles."""

from __future__ import annotations

import json
from contextlib import AbstractContextManager
from dataclasses import replace
from pathlib import Path
from typing import cast

from open_apprentice.competency.models import (
    CompetencyEvaluation,
    CompetencyEvidence,
    StudentCompetencyProfile,
    profile_from_dict,
)
from open_apprentice.competency.taxonomy import TaxonomyDocument, apply_taxonomy
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
    load_json,
    safe_child,
    validate_document,
)
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import JsonValue
from open_apprentice.local import mutation_lock

_MAX_IMPORT_BYTES = 5 * 1024 * 1024


class LocalCompetencyStore:
    """Keep student competency history in one private, schema-validated file."""

    def __init__(self, environment: LocalEnvironment) -> None:
        self.environment = environment
        self.path = safe_child(environment.control, "competency", "profile.json")

    def load(self) -> StudentCompetencyProfile | None:
        if not self.path.exists():
            return None
        raw = load_json(self.path, "competency_profile")
        return profile_from_dict(cast(dict[str, object], raw))

    def create(self, profile: StudentCompetencyProfile) -> None:
        with self._lock():
            if self.path.exists():
                raise InvalidInputError(
                    "A competency profile already exists; records are preserved."
                )
            self._write(profile, overwrite=False)

    def apply_taxonomy(self, document: TaxonomyDocument) -> StudentCompetencyProfile:
        """Add an approved taxonomy to an existing profile that holds nothing yet."""
        with self._lock():
            current = self.load()
            if current is None:
                raise InvalidInputError("Create a student competency profile first.")
            updated = apply_taxonomy(current, document)
            self._write(updated)
            return updated

    def append_evidence(self, evidence: CompetencyEvidence) -> StudentCompetencyProfile:
        with self._lock():
            current = self.load()
            if current is None:
                raise InvalidInputError("Create a student competency profile first.")
            if any(
                item.evidence_id == evidence.evidence_id for item in current.evidence
            ):
                raise InvalidInputError(
                    f"Evidence {evidence.evidence_id!r} already exists."
                )
            updated = replace(current, evidence=(*current.evidence, evidence))
            self._write(updated)
            return updated

    def append_evaluation(
        self, evaluation: CompetencyEvaluation
    ) -> StudentCompetencyProfile:
        with self._lock():
            current = self.load()
            if current is None:
                raise InvalidInputError("Create a student competency profile first.")
            if any(
                item.evaluation_id == evaluation.evaluation_id
                for item in current.evaluations
            ):
                raise InvalidInputError(
                    f"Evaluation {evaluation.evaluation_id!r} already exists."
                )
            updated = replace(current, evaluations=(*current.evaluations, evaluation))
            self._write(updated)
            return updated

    def export_file(self, destination: Path, *, include_evidence: bool) -> None:
        current = self.load()
        if current is None:
            raise InvalidInputError("No competency profile is available to export.")
        profile = current.to_dict()
        payload: dict[str, object] = {
            "export_schema_version": 1,
            "evidence_included": include_evidence,
            "omitted_evidence_count": 0 if include_evidence else len(current.evidence),
            "omitted_evaluation_count": (
                0 if include_evidence else len(current.evaluations)
            ),
            "profile": (
                profile if include_evidence else _profile_without_evidence(profile)
            ),
        }
        _validate_export(payload)
        atomic_write(
            destination,
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )

    def import_file(self, source: Path) -> StudentCompetencyProfile:
        if source.is_symlink() or not source.is_file():
            raise InvalidInputError(
                "Import source must be a regular, non-symlink file."
            )
        try:
            if source.stat().st_size > _MAX_IMPORT_BYTES:
                raise InvalidInputError("Import file exceeds the 5 MiB size limit.")
            raw: object = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConfigurationError(f"Could not read profile export: {exc}") from exc
        if not isinstance(raw, dict):
            raise ConfigurationError("Profile export must contain a JSON object.")
        _validate_export(cast(dict[str, object], raw))
        if raw["evidence_included"] is not True:
            raise InvalidInputError(
                "This export omitted evidence and evaluations and cannot be imported. "
                "Create a complete export with --include-evidence."
            )
        profile_raw = cast(dict[str, object], raw["profile"])
        validate_document(profile_raw, "competency_profile")
        profile = profile_from_dict(profile_raw)
        self.create(profile)
        return profile

    def delete(self) -> None:
        with self._lock():
            if not self.path.exists():
                raise InvalidInputError("No competency profile exists to delete.")
            if self.path.is_symlink():
                raise InvalidInputError("Refusing to delete a symbolic-link profile.")
            self.path.unlink()

    def _write(
        self, profile: StudentCompetencyProfile, *, overwrite: bool = True
    ) -> None:
        document = profile.to_dict()
        validate_document(cast(dict[str, object], document), "competency_profile")
        atomic_write(
            self.path,
            json.dumps(document, indent=2, ensure_ascii=False) + "\n",
            overwrite=overwrite,
        )

    def _lock(self) -> AbstractContextManager[None]:
        return mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        )


def _profile_without_evidence(profile: dict[str, JsonValue]) -> dict[str, JsonValue]:
    reduced = dict(profile)
    reduced["evidence"] = []
    reduced["evaluations"] = []
    return reduced


def _validate_export(document: dict[str, object]) -> None:
    required = {
        "export_schema_version",
        "evidence_included",
        "omitted_evidence_count",
        "omitted_evaluation_count",
        "profile",
    }
    if set(document) != required or document["export_schema_version"] != 1:
        raise ConfigurationError("Unsupported or invalid competency export envelope.")
    if not isinstance(document["evidence_included"], bool):
        raise ConfigurationError("Export evidence_included must be a boolean.")
    for field in ("omitted_evidence_count", "omitted_evaluation_count"):
        value = document[field]
        if not isinstance(value, int) or value < 0:
            raise ConfigurationError(f"Export {field} must be a non-negative integer.")
    profile = document["profile"]
    if not isinstance(profile, dict):
        raise ConfigurationError("Export profile must contain an object.")
    if document["evidence_included"] and (
        document["omitted_evidence_count"] != 0
        or document["omitted_evaluation_count"] != 0
    ):
        raise ConfigurationError("Complete export cannot declare omitted evidence.")
    if not document["evidence_included"] and (
        document["omitted_evidence_count"] == 0
        and document["omitted_evaluation_count"] == 0
    ):
        raise ConfigurationError("Evidence-omitting export must declare its omissions.")
