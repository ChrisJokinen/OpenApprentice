"""Local curriculum revision storage, review lifecycle, and interchange."""

from __future__ import annotations

import builtins
import hashlib
import json
import re
from contextlib import AbstractContextManager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Protocol, cast
from uuid import uuid4

from open_apprentice.content import (
    ContentFile,
    ContentPackage,
    InstalledContent,
    installed_packages,
)
from open_apprentice.curriculum.generation import (
    CurriculumValidationReport,
    knowledge_fingerprint,
    validate_curriculum,
)
from open_apprentice.curriculum.models import (
    Curriculum,
    CurriculumStatus,
    valid_curriculum_id,
    validate_curriculum_document,
)
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
    safe_child,
    validate_document,
)
from open_apprentice.errors import (
    ConfigurationError,
    InvalidInputError,
    UnsupportedEnvironmentError,
)
from open_apprentice.knowledge.models import JsonValue, LanguageKnowledge
from open_apprentice.knowledge.store import JsonKnowledgeStore
from open_apprentice.local import mutation_lock

_MAX_IMPORT_BYTES = 5 * 1024 * 1024


@dataclass(frozen=True)
class ProjectApproval:
    """A packaged approval of one revision: the project's (ADR 0024) or a
    content package's (ADR 0026)."""

    curriculum_id: str
    curriculum_version: str
    content_digest: str
    reviewer: str
    reviewed_on: str
    method: str
    record: str
    # None for the project's own approval; the package label for an approval
    # shipped in an installed content package (ADR 0026, Q-076).
    source: str | None = None

    def to_dict(self) -> dict[str, object]:
        document: dict[str, object] = {
            "curriculum_id": self.curriculum_id,
            "curriculum_version": self.curriculum_version,
            "content_digest": self.content_digest,
            "status": "approved",
            "reviewer": self.reviewer,
            "reviewed_on": self.reviewed_on,
            "method": self.method,
            "record": self.record,
        }
        if self.source is not None:
            document["source"] = self.source
        return document


class CurriculumStore(Protocol):
    """Consumer boundary for read-only access to versioned curricula."""

    def list(self) -> tuple[Curriculum, ...]: ...

    def get(self, curriculum_id: str, version: str | None = None) -> Curriculum: ...


REVIEW_EVENT_SCHEMA_VERSION = 1
_REVIEW_EVENT_FIELDS = frozenset(
    {
        "schema_version",
        "event_id",
        "content_digest",
        "curriculum_id",
        "curriculum_version",
        "event_type",
        "from_status",
        "to_status",
        "reviewer_id",
        "comment",
        "created_at",
        "validation",
        "untrusted_review_history_present",
    }
)


def validate_review_event(value: object) -> None:
    """Refuse a curriculum review event whose shape or version is wrong."""
    if not isinstance(value, dict):
        raise ConfigurationError("Curriculum review event must be an object.")
    if (
        set(value) != _REVIEW_EVENT_FIELDS
        or value["schema_version"] != REVIEW_EVENT_SCHEMA_VERSION
    ):
        raise ConfigurationError("Curriculum review event has an invalid shape.")
    statuses = {status.value for status in CurriculumStatus}
    if value["from_status"] not in statuses or value["to_status"] not in statuses:
        raise ConfigurationError("Curriculum review event has an unknown status.")


class LocalCurriculumStore:
    """Store immutable curriculum packages and append-only review events locally."""

    def __init__(
        self,
        environment: LocalEnvironment,
        *,
        knowledge_store: JsonKnowledgeStore | None = None,
    ) -> None:
        self.environment = environment
        self.knowledge_store = knowledge_store or JsonKnowledgeStore(environment)
        self._installed: InstalledContent | None = None
        self.root = environment.curricula_path
        self.snapshots = safe_child(self.root, "knowledge-snapshots")
        self._approvals: dict[tuple[str, str], ProjectApproval] | None = None

    def list(self) -> tuple[Curriculum, ...]:
        packages = list(self._bundled_curricula())
        if self.root.exists():
            for curriculum_directory in sorted(self.root.iterdir()):
                if curriculum_directory.name == "knowledge-snapshots":
                    continue
                if (
                    curriculum_directory.is_symlink()
                    or not curriculum_directory.is_dir()
                ):
                    raise InvalidInputError(
                        f"Unsafe curriculum store entry: {curriculum_directory}"
                    )
                for package_path in sorted(curriculum_directory.glob("*.json")):
                    if package_path.parent.name == "events":
                        continue
                    if package_path.is_symlink():
                        raise InvalidInputError(
                            f"Unsafe curriculum package: {package_path}"
                        )
                    packages.append(self._load_package(package_path))
        # A local revision replaces a bundled or installed one with the same
        # key; review history applies only to the revision that is kept.
        latest: dict[tuple[str, str], Curriculum] = {}
        for curriculum in packages:
            latest[(curriculum.curriculum_id, curriculum.curriculum_version)] = (
                curriculum
            )
        return tuple(self._with_effective_status(latest[key]) for key in sorted(latest))

    def get(self, curriculum_id: str, version: str | None = None) -> Curriculum:
        if not valid_curriculum_id(curriculum_id):
            raise InvalidInputError(f"Invalid curriculum identifier {curriculum_id!r}.")
        if version is not None and not _valid_version(version):
            raise InvalidInputError(f"Invalid curriculum version {version!r}.")
        candidates: builtins.list[Curriculum] = []
        if version is None:
            candidates = [
                item for item in self.list() if item.curriculum_id == curriculum_id
            ]
        else:
            for item in self._bundled_curricula():
                if (
                    item.curriculum_id == curriculum_id
                    and item.curriculum_version == version
                ):
                    candidates.append(item)
            local_path = self._package_path(curriculum_id, version)
            if local_path.is_file():
                candidates.append(self._load_package(local_path))
        if not candidates:
            reference = f"{curriculum_id}@{version}" if version else curriculum_id
            raise InvalidInputError(f"Curriculum {reference!r} was not found.")
        if version is not None:
            return self._with_effective_status(candidates[-1])
        return max(candidates, key=lambda item: _version_tuple(item.curriculum_version))

    def revisions(self, curriculum_id: str) -> tuple[Curriculum, ...]:
        return tuple(
            item for item in self.list() if item.curriculum_id == curriculum_id
        )

    def latest_for_language(
        self, language_id: str, language_version: str
    ) -> Curriculum | None:
        """Return the highest revision for a language version, if any."""
        matches = [
            item
            for item in self.list()
            if item.language_id == language_id
            and item.language_version == language_version
        ]
        if not matches:
            return None
        return max(matches, key=lambda item: _version_tuple(item.curriculum_version))

    def next_version(self, curriculum_id: str) -> tuple[str, str | None]:
        revisions = self.revisions(curriculum_id)
        if not revisions:
            return "0.1.0", None
        latest = max(
            revisions, key=lambda item: _version_tuple(item.curriculum_version)
        )
        major, minor, patch = _version_tuple(latest.curriculum_version)
        return f"{major}.{minor}.{patch + 1}", latest.curriculum_version

    def save_proposal(
        self, curriculum: Curriculum, knowledge: LanguageKnowledge
    ) -> Path:
        with self._lock():
            return self._save_proposal(curriculum, knowledge)

    def _lock(self) -> AbstractContextManager[None]:
        # The lock every record store shares, so a migration never races a write.
        return mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        )

    def _save_proposal(
        self, curriculum: Curriculum, knowledge: LanguageKnowledge
    ) -> Path:
        if curriculum.status not in {
            CurriculumStatus.DRAFT,
            CurriculumStatus.GENERATED,
        }:
            raise InvalidInputError("New curriculum revisions must start as a draft.")
        fingerprint = knowledge_fingerprint(knowledge)
        if curriculum.knowledge_model_fingerprint != fingerprint:
            raise InvalidInputError(
                "Curriculum fingerprint does not match the supplied knowledge snapshot."
            )
        if curriculum.language_id != knowledge.language.language_id:
            raise InvalidInputError(
                "Curriculum language does not match the supplied knowledge snapshot."
            )
        report = validate_curriculum(curriculum, knowledge)
        if report.errors:
            raise InvalidInputError(
                "Cannot save invalid curriculum proposal: " + "; ".join(report.errors)
            )
        if any(
            item.curriculum_version == curriculum.curriculum_version
            for item in self.revisions(curriculum.curriculum_id)
        ):
            raise InvalidInputError("Curriculum revision already exists.")
        snapshot_path = self._snapshot_path(fingerprint)
        snapshot_text = (
            json.dumps(knowledge.to_dict(), indent=2, ensure_ascii=False) + "\n"
        )
        if snapshot_path.exists():
            existing = self._load_knowledge_snapshot(snapshot_path)
            if knowledge_fingerprint(existing) != fingerprint:
                raise ConfigurationError(
                    "Archived knowledge snapshot failed its digest."
                )
        else:
            atomic_write(snapshot_path, snapshot_text, overwrite=False)
        path = self._package_path(
            curriculum.curriculum_id, curriculum.curriculum_version
        )
        atomic_write(
            path,
            json.dumps(curriculum.to_dict(), indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )
        return path

    def knowledge_snapshot(self, curriculum: Curriculum) -> LanguageKnowledge:
        path = self._snapshot_path(curriculum.knowledge_snapshot_ref)
        if not path.is_file():
            resource = files("open_apprentice").joinpath(
                "curricula",
                "snapshots",
                curriculum.knowledge_snapshot_ref.removeprefix("sha256:") + ".json",
            )
            if resource.is_file():
                with resource.open("r", encoding="utf-8") as snapshot:
                    raw = json.load(snapshot)
            else:
                raw = self._installed_snapshot(curriculum.knowledge_snapshot_ref)
            model = LanguageKnowledge.from_dict(cast(dict[str, object], raw))
        else:
            model = self._load_knowledge_snapshot(path)
        if knowledge_fingerprint(model) != curriculum.knowledge_model_fingerprint:
            raise ConfigurationError(
                "The archived knowledge snapshot does not match the "
                "curriculum fingerprint."
            )
        return model

    def validate(
        self, curriculum: Curriculum, *, current_model: bool = False
    ) -> CurriculumValidationReport:
        knowledge = (
            self.knowledge_store.get(curriculum.language_id)
            if current_model
            else self.knowledge_snapshot(curriculum)
        )
        return validate_curriculum(curriculum, knowledge)

    def review(
        self,
        curriculum_id: str,
        *,
        version: str | None,
        reviewer_id: str,
        comment: str,
    ) -> Curriculum:
        curriculum = self.get(curriculum_id, version)
        status = curriculum.status
        if status not in {
            CurriculumStatus.DRAFT,
            CurriculumStatus.GENERATED,
            CurriculumStatus.UNDER_REVIEW,
        }:
            raise InvalidInputError(
                f"Cannot review a curriculum in {status.value!r} status."
            )
        target = CurriculumStatus.UNDER_REVIEW
        self._append_event(
            curriculum,
            event_type="review_comment",
            to_status=target,
            reviewer_id=reviewer_id,
            comment=comment,
        )
        return replace(curriculum, status=target)

    def approve(
        self,
        curriculum_id: str,
        *,
        version: str | None,
        reviewer_id: str,
        comment: str,
    ) -> Curriculum:
        curriculum = self.get(curriculum_id, version)
        if curriculum.status != CurriculumStatus.UNDER_REVIEW:
            raise InvalidInputError(
                "A curriculum must be under review before it can be approved."
            )
        report = self.validate(curriculum)
        if report.errors:
            raise InvalidInputError(
                "Curriculum validation failed; approval is blocked: "
                + "; ".join(report.errors)
            )
        self._append_event(
            curriculum,
            event_type="approved",
            to_status=CurriculumStatus.APPROVED,
            reviewer_id=reviewer_id,
            comment=comment,
            validation=report.to_dict(),
        )
        return replace(curriculum, status=CurriculumStatus.APPROVED)

    def reject(
        self,
        curriculum_id: str,
        *,
        version: str | None,
        reviewer_id: str,
        comment: str,
    ) -> Curriculum:
        curriculum = self.get(curriculum_id, version)
        if curriculum.status != CurriculumStatus.UNDER_REVIEW:
            raise InvalidInputError(
                "A curriculum must be under review before it can be rejected."
            )
        self._append_event(
            curriculum,
            event_type="rejected",
            to_status=CurriculumStatus.GENERATED,
            reviewer_id=reviewer_id,
            comment=comment,
        )
        return replace(curriculum, status=CurriculumStatus.GENERATED)

    def publish(
        self,
        curriculum_id: str,
        *,
        version: str | None,
        reviewer_id: str,
        comment: str,
    ) -> Curriculum:
        curriculum = self.get(curriculum_id, version)
        if curriculum.status != CurriculumStatus.APPROVED:
            raise InvalidInputError(
                "A curriculum must be approved before it can be published."
            )
        if not curriculum.license or not curriculum.license.strip():
            raise InvalidInputError(
                "Set an explicit curriculum license before publication."
            )
        self._append_event(
            curriculum,
            event_type="published",
            to_status=CurriculumStatus.PUBLISHED,
            reviewer_id=reviewer_id,
            comment=comment,
        )
        return replace(curriculum, status=CurriculumStatus.PUBLISHED)

    def deprecate(
        self,
        curriculum_id: str,
        *,
        version: str | None,
        reviewer_id: str,
        comment: str,
    ) -> Curriculum:
        curriculum = self.get(curriculum_id, version)
        if curriculum.status != CurriculumStatus.PUBLISHED:
            raise InvalidInputError("Only a published curriculum can be deprecated.")
        self._append_event(
            curriculum,
            event_type="deprecated",
            to_status=CurriculumStatus.DEPRECATED,
            reviewer_id=reviewer_id,
            comment=comment,
        )
        return replace(curriculum, status=CurriculumStatus.DEPRECATED)

    def archive(
        self,
        curriculum_id: str,
        *,
        version: str | None,
        reviewer_id: str,
        comment: str,
    ) -> Curriculum:
        curriculum = self.get(curriculum_id, version)
        if curriculum.status not in {
            CurriculumStatus.PUBLISHED,
            CurriculumStatus.DEPRECATED,
        }:
            raise InvalidInputError(
                "Only a published or deprecated curriculum can be archived."
            )
        self._append_event(
            curriculum,
            event_type="archived",
            to_status=CurriculumStatus.ARCHIVED,
            reviewer_id=reviewer_id,
            comment=comment,
        )
        return replace(curriculum, status=CurriculumStatus.ARCHIVED)

    def export_file(
        self, curriculum_id: str, destination: Path, version: str | None = None
    ) -> None:
        curriculum = self.get(curriculum_id, version)
        if curriculum.status == CurriculumStatus.PUBLISHED and not curriculum.license:
            raise InvalidInputError(
                "Published curriculum package has no explicit license."
            )
        document = curriculum.to_dict()
        document["knowledge_snapshot"] = cast(
            JsonValue, self.knowledge_snapshot(curriculum).to_dict()
        )
        document["review_history"] = cast(
            JsonValue,
            self.review_history(
                curriculum.curriculum_id, curriculum.curriculum_version
            ),
        )
        atomic_write(
            destination,
            json.dumps(document, indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )

    def import_file(self, source: Path) -> Curriculum:
        if source.is_symlink() or not source.is_file():
            raise InvalidInputError(
                "Curriculum import requires an existing, non-symbolic-link file."
            )
        if source.stat().st_size > _MAX_IMPORT_BYTES:
            raise InvalidInputError(
                "Curriculum package exceeds the 5 MiB import limit."
            )
        try:
            raw_value = json.loads(source.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigurationError(
                f"Invalid JSON in curriculum package: {exc.msg}."
            ) from exc
        if not isinstance(raw_value, dict):
            raise ConfigurationError("Curriculum package must contain a JSON object.")
        raw = cast(dict[str, object], raw_value)
        validate_curriculum_document(raw)
        review_history = raw.pop("review_history", None)
        snapshot = raw.pop("knowledge_snapshot", None)
        declared_status = raw.get("status")
        curriculum = Curriculum.from_dict(raw)
        if snapshot is not None:
            knowledge = LanguageKnowledge.from_dict(cast(dict[str, object], snapshot))
        else:
            knowledge = self.knowledge_store.get(curriculum.language_id)
        if knowledge_fingerprint(knowledge) != curriculum.knowledge_model_fingerprint:
            raise InvalidInputError(
                "Imported curriculum requires a knowledge-model snapshot that is "
                "not available in this installation."
            )
        report = validate_curriculum(curriculum, knowledge)
        if report.errors:
            raise ConfigurationError(
                "Imported curriculum failed knowledge-reference validation: "
                + "; ".join(report.errors)
            )
        next_version, previous_version = self.next_version(curriculum.curriculum_id)
        extensions = dict(curriculum.extensions or {})
        if review_history:
            extensions["untrusted_review_history"] = cast(JsonValue, review_history)
        imported = replace(
            curriculum,
            status=CurriculumStatus.DRAFT,
            curriculum_version=next_version,
            previous_version=previous_version,
            extensions=extensions or None,
        )
        path = self.save_proposal(imported, knowledge)
        self._append_event(
            imported,
            event_type="imported",
            to_status=CurriculumStatus.DRAFT,
            reviewer_id=None,
            comment=(
                "Imported as an unreviewed local draft; package-declared review "
                f"history and status {declared_status!r} are untrusted."
            ),
            untrusted_review_history_present=bool(review_history),
        )
        return self._load_package(path)

    def review_history(
        self, curriculum_id: str, version: str
    ) -> builtins.list[dict[str, object]]:
        return self._events(curriculum_id, version)

    def project_approval(self, curriculum: Curriculum) -> ProjectApproval | None:
        """The packaged approval of this exact bundled revision, if one ships."""
        approval = self._project_approvals().get(
            (curriculum.curriculum_id, curriculum.curriculum_version)
        )
        if approval is None or approval.content_digest != _content_digest(curriculum):
            return None
        return approval

    def _project_approvals(self) -> dict[tuple[str, str], ProjectApproval]:
        if self._approvals is not None:
            return self._approvals
        bundled = {
            (item.curriculum_id, item.curriculum_version): _content_digest(item)
            for item in self._bundled_curricula()
        }
        approvals: dict[tuple[str, str], ProjectApproval] = {}
        for name, raw in _bundled_approval_documents():
            try:
                validate_document(raw, "curriculum_approval")
            except ConfigurationError as exc:
                raise ConfigurationError(
                    f"Curriculum approval record {name}: {exc}"
                ) from exc
            except UnsupportedEnvironmentError as exc:
                # A packaged record is never migrated; a wrong version is a
                # packaging error like any other schema failure.
                raise ConfigurationError(
                    f"Curriculum approval record {name}: curriculum_approval "
                    "schema version "
                    f"{cast(dict[str, object], raw).get('schema_version')!r} is "
                    "unsupported."
                ) from exc
            document = cast(dict[str, object], raw)
            review = cast(dict[str, str], document["review"])
            key = (
                cast(str, document["curriculum_id"]),
                cast(str, document["curriculum_version"]),
            )
            reference = f"{key[0]}@{key[1]}"
            if key not in bundled:
                raise ConfigurationError(
                    f"Curriculum approval record {name} names no bundled "
                    f"curriculum revision {reference}."
                )
            if document["content_digest"] != bundled[key]:
                raise ConfigurationError(
                    f"Curriculum approval record {name} does not match the "
                    f"content of bundled {reference}; a shipped revision must "
                    "not change after approval."
                )
            if key in approvals:
                raise ConfigurationError(
                    f"Curriculum approval record {name}: {reference} has more "
                    "than one approval record."
                )
            approvals[key] = ProjectApproval(
                curriculum_id=key[0],
                curriculum_version=key[1],
                content_digest=bundled[key],
                reviewer=review["reviewer"],
                reviewed_on=review["reviewed_on"],
                method=review["method"],
                record=name,
            )
        for package, item in self._installed_items("approval"):
            # The package passed its checks, so the record matches a
            # curriculum in the same package (ADR 0026).
            key = (
                cast(str, item.document["curriculum_id"]),
                cast(str, item.document["curriculum_version"]),
            )
            review = cast(dict[str, str], item.document["review"])
            approvals[key] = ProjectApproval(
                curriculum_id=key[0],
                curriculum_version=key[1],
                content_digest=cast(str, item.document["content_digest"]),
                reviewer=review["reviewer"],
                reviewed_on=review["reviewed_on"],
                method=review["method"],
                record=item.path,
                source=package.label,
            )
        self._approvals = approvals
        return approvals

    def diff(
        self, curriculum_id: str, version_a: str, version_b: str
    ) -> dict[str, object]:
        before = self.get(curriculum_id, version_a)
        after = self.get(curriculum_id, version_b)
        before_objectives = {item.objective_id: item for item in before.objectives}
        after_objectives = {item.objective_id: item for item in after.objectives}
        added = sorted(after_objectives.keys() - before_objectives.keys())
        removed = sorted(before_objectives.keys() - after_objectives.keys())
        changed = sorted(
            objective_id
            for objective_id in before_objectives.keys() & after_objectives.keys()
            if before_objectives[objective_id] != after_objectives[objective_id]
        )
        before_modules = {item.module_id: item for item in before.modules}
        after_modules = {item.module_id: item for item in after.modules}
        before_paths = {item.path_id: item for item in before.learning_paths}
        after_paths = {item.path_id: item for item in after.learning_paths}
        before_relations = {item.relationship_id: item for item in before.relationships}
        after_relations = {item.relationship_id: item for item in after.relationships}
        return {
            "curriculum_id": curriculum_id,
            "from_version": version_a,
            "to_version": version_b,
            "added_objectives": added,
            "removed_objectives": removed,
            "changed_objectives": changed,
            "added_modules": sorted(
                {item.module_id for item in after.modules}
                - {item.module_id for item in before.modules}
            ),
            "removed_modules": sorted(
                {item.module_id for item in before.modules}
                - {item.module_id for item in after.modules}
            ),
            "changed_modules": sorted(
                key
                for key in before_modules.keys() & after_modules.keys()
                if before_modules[key] != after_modules[key]
            ),
            "added_paths": sorted(
                {item.path_id for item in after.learning_paths}
                - {item.path_id for item in before.learning_paths}
            ),
            "removed_paths": sorted(
                {item.path_id for item in before.learning_paths}
                - {item.path_id for item in after.learning_paths}
            ),
            "changed_paths": sorted(
                key
                for key in before_paths.keys() & after_paths.keys()
                if before_paths[key] != after_paths[key]
            ),
            "added_relationships": sorted(
                after_relations.keys() - before_relations.keys()
            ),
            "removed_relationships": sorted(
                before_relations.keys() - after_relations.keys()
            ),
            "changed_relationships": sorted(
                key
                for key in before_relations.keys() & after_relations.keys()
                if before_relations[key] != after_relations[key]
            ),
            "knowledge_model_changed": (
                before.knowledge_model_fingerprint != after.knowledge_model_fingerprint
            ),
            "language_version_changed": before.language_version
            != after.language_version,
        }

    def change_impact(
        self, curriculum: Curriculum, current_knowledge: LanguageKnowledge
    ) -> dict[str, object]:
        baseline = self.knowledge_snapshot(curriculum)
        if current_knowledge.language.language_id != curriculum.language_id:
            raise InvalidInputError(
                "Current knowledge model does not match the curriculum language."
            )
        try:
            baseline.version(curriculum.language_version)
            current_knowledge.version(curriculum.language_version)
            complete = True
        except InvalidInputError:
            complete = False
        old_entities = {item.entity_id: item for item in baseline.entities}
        new_entities = {item.entity_id: item for item in current_knowledge.entities}
        old_evidence = {item.evidence_id: item for item in baseline.evidence}
        new_evidence = {item.evidence_id: item for item in current_knowledge.evidence}
        changed_entity_ids: set[str] = set()
        missing_entity_ids: set[str] = set()
        changed_evidence_ids: set[str] = set()
        affected_objectives: set[str] = set()
        for objective in curriculum.objectives:
            for reference in objective.knowledge_refs:
                old = old_entities.get(reference.entity_id)
                new = new_entities.get(reference.entity_id)
                if old is None or new is None:
                    missing_entity_ids.add(reference.entity_id)
                    affected_objectives.add(objective.objective_id)
                elif old != new:
                    changed_entity_ids.add(reference.entity_id)
                    affected_objectives.add(objective.objective_id)
                for evidence_id in reference.evidence_ids:
                    if old_evidence.get(evidence_id) != new_evidence.get(evidence_id):
                        changed_evidence_ids.add(evidence_id)
                        affected_objectives.add(objective.objective_id)
        changed_relations = set(baseline.relationships) ^ set(
            current_knowledge.relationships
        )
        relationship_entities = {
            entity_id
            for relation in changed_relations
            for entity_id in (relation.source_id, relation.target_id)
        }
        for objective in curriculum.objectives:
            if any(
                ref.entity_id in relationship_entities
                for ref in objective.knowledge_refs
            ):
                affected_objectives.add(objective.objective_id)
        changed_knowledge_changes = set(baseline.changes) ^ set(
            current_knowledge.changes
        )
        changed_conflicts = set(baseline.conflicts) ^ set(current_knowledge.conflicts)
        changed_record_entities = {
            item.affected_entity for item in changed_knowledge_changes
        } | {item.entity_id for item in changed_conflicts}
        for objective in curriculum.objectives:
            if any(
                ref.entity_id in changed_record_entities
                for ref in objective.knowledge_refs
            ):
                affected_objectives.add(objective.objective_id)
        added_entities = new_entities.keys() - old_entities.keys()
        objective_modules = {
            module.module_id
            for module in curriculum.modules
            if set(module.objective_ids) & affected_objectives
        }
        objective_paths = {
            path.path_id
            for path in curriculum.learning_paths
            if set(path.objective_ids) & affected_objectives
        }
        return {
            "curriculum_id": curriculum.curriculum_id,
            "curriculum_version": curriculum.curriculum_version,
            "baseline_fingerprint": curriculum.knowledge_model_fingerprint,
            "current_fingerprint": knowledge_fingerprint(current_knowledge),
            "comparison_complete": complete,
            "changed_knowledge_entities": sorted(changed_entity_ids),
            "missing_knowledge_entities": sorted(missing_entity_ids),
            "added_knowledge_entities": sorted(added_entities),
            "changed_evidence_ids": sorted(changed_evidence_ids),
            "relationship_changes": len(changed_relations),
            "version_change_records_changed": len(changed_knowledge_changes),
            "conflict_records_changed": len(changed_conflicts),
            "affected_objectives": sorted(affected_objectives),
            "affected_modules": sorted(objective_modules),
            "affected_learning_paths": sorted(objective_paths),
            "requires_human_review": (
                knowledge_fingerprint(current_knowledge)
                != curriculum.knowledge_model_fingerprint
                or not complete
            ),
        }

    def _latest_version(self, curriculum_id: str) -> str | None:
        versions = [item.curriculum_version for item in self.revisions(curriculum_id)]
        return max(versions, key=_version_tuple) if versions else None

    def _package_path(self, curriculum_id: str, version: str) -> Path:
        if not valid_curriculum_id(curriculum_id) or not _valid_version(version):
            raise InvalidInputError("Invalid curriculum identifier or version.")
        return safe_child(self.root, curriculum_id, f"{version}.json")

    def _snapshot_path(self, fingerprint: str) -> Path:
        match = re.fullmatch(r"sha256:([0-9a-f]{64})", fingerprint)
        if not match:
            raise InvalidInputError("Invalid knowledge-model fingerprint.")
        return safe_child(self.snapshots, f"{match.group(1)}.json")

    def _load_package(self, path: Path) -> Curriculum:
        if path.is_symlink() or not path.is_file():
            raise InvalidInputError(f"Unsafe curriculum package: {path}")
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigurationError(
                f"Invalid JSON in curriculum package {path.name}: {exc.msg}."
            ) from exc
        if not isinstance(value, dict):
            raise ConfigurationError("Curriculum package must contain a JSON object.")
        curriculum = Curriculum.from_dict(cast(dict[str, object], value))
        if (
            path.parent.name != curriculum.curriculum_id
            or path.name != f"{curriculum.curriculum_version}.json"
        ):
            raise ConfigurationError(
                "Curriculum path and revision identity do not match."
            )
        return curriculum

    def _load_knowledge_snapshot(self, path: Path) -> LanguageKnowledge:
        return self.knowledge_store.import_file(path)

    def _bundled_curricula(self) -> tuple[Curriculum, ...]:
        directory = files("open_apprentice").joinpath("curricula")
        try:
            resources = tuple(
                item for item in directory.iterdir() if item.name.endswith(".json")
            )
        except FileNotFoundError:
            return ()
        results: builtins.list[Curriculum] = []
        for resource in resources:
            with resource.open("r", encoding="utf-8") as package_file:
                raw = json.load(package_file)
            if not isinstance(raw, dict):
                raise ConfigurationError(
                    f"Bundled curriculum {resource.name} must be a JSON object."
                )
            results.append(Curriculum.from_dict(cast(dict[str, object], raw)))
        results.extend(
            Curriculum.from_dict(item.document)
            for _, item in self._installed_items("curriculum")
        )
        return tuple(results)

    def _installed_content(self) -> InstalledContent:
        if self._installed is None:
            self._installed = installed_packages(self.environment)
        return self._installed

    def _installed_items(
        self, kind: str
    ) -> tuple[tuple[ContentPackage, ContentFile], ...]:
        return tuple(
            (package, item)
            for package in self._installed_content().packages
            for item in package.documents(kind)
        )

    def _installed_snapshot(self, reference: str) -> object:
        stem = reference.removeprefix("sha256:")
        for _, item in self._installed_items("snapshot"):
            if item.stem == stem:
                return item.document
        raise InvalidInputError(
            "The curriculum's archived knowledge snapshot is unavailable."
        )

    def source(self, curriculum: Curriculum) -> str:
        """Where a revision comes from: bundled, a package label, or local."""
        key = (curriculum.curriculum_id, curriculum.curriculum_version)
        # Same precedence as get() and list(): a local revision wins.
        if self._package_path(*key).is_file():
            return "local"
        for package, item in self._installed_items("curriculum"):
            if (
                item.document["curriculum_id"],
                item.document["curriculum_version"],
            ) == key:
                return package.label
        return "bundled"

    def _events(
        self, curriculum_id: str, version: str
    ) -> builtins.list[dict[str, object]]:
        directory = safe_child(self.root, curriculum_id, f"{version}.events")
        if not directory.exists():
            return []
        if directory.is_symlink() or not directory.is_dir():
            raise InvalidInputError(f"Unsafe curriculum event directory: {directory}")
        events: builtins.list[dict[str, object]] = []
        for path in sorted(directory.glob("*.json")):
            if path.is_symlink() or not path.is_file():
                raise InvalidInputError(f"Unsafe curriculum event: {path}")
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise ConfigurationError(
                    f"Invalid curriculum review event {path.name}: {exc.msg}."
                ) from exc
            validate_review_event(value)
            event = cast(dict[str, object], value)
            if (
                event["curriculum_id"] != curriculum_id
                or event["curriculum_version"] != version
            ):
                raise ConfigurationError(
                    "Curriculum review event references a different revision."
                )
            events.append(event)
        events.sort(key=lambda item: cast(str, item["created_at"]))
        current: CurriculumStatus | None = None
        initial_statuses = {CurriculumStatus.DRAFT, CurriculumStatus.GENERATED}
        if (curriculum_id, version) in self._project_approvals():
            # Local events recorded after a project approval continue from it.
            initial_statuses.add(CurriculumStatus.APPROVED)
        allowed = {
            CurriculumStatus.DRAFT: {CurriculumStatus.UNDER_REVIEW},
            CurriculumStatus.GENERATED: {CurriculumStatus.UNDER_REVIEW},
            CurriculumStatus.UNDER_REVIEW: {
                CurriculumStatus.UNDER_REVIEW,
                CurriculumStatus.APPROVED,
                CurriculumStatus.GENERATED,
            },
            CurriculumStatus.APPROVED: {CurriculumStatus.PUBLISHED},
            CurriculumStatus.PUBLISHED: {
                CurriculumStatus.DEPRECATED,
                CurriculumStatus.ARCHIVED,
            },
            CurriculumStatus.DEPRECATED: {CurriculumStatus.ARCHIVED},
            CurriculumStatus.ARCHIVED: set(),
        }
        for event in events:
            try:
                from_status = CurriculumStatus(cast(str, event["from_status"]))
                to_status = CurriculumStatus(cast(str, event["to_status"]))
            except ValueError as exc:
                raise ConfigurationError(
                    "Curriculum review event contains an unknown status."
                ) from exc
            if current is None:
                if from_status not in initial_statuses:
                    raise ConfigurationError(
                        "Curriculum review history has an invalid initial status."
                    )
                valid_transition = to_status in allowed[from_status]
                valid_transition = valid_transition or (
                    event["event_type"] == "imported"
                    and from_status == to_status == CurriculumStatus.DRAFT
                )
            else:
                valid_transition = (
                    from_status == current and to_status in allowed[current]
                )
            if not valid_transition:
                raise ConfigurationError(
                    "Curriculum review events contain an invalid lifecycle transition."
                )
            current = to_status
        return events

    def _with_effective_status(self, curriculum: Curriculum) -> Curriculum:
        events = self._events(curriculum.curriculum_id, curriculum.curriculum_version)
        if curriculum.status not in {
            CurriculumStatus.DRAFT,
            CurriculumStatus.GENERATED,
        }:
            raise ConfigurationError(
                "Stored curriculum must be an unreviewed revision."
            )
        approved = self.project_approval(curriculum) is not None
        # A local review history governs; without one, a project approval does.
        baseline = curriculum.status
        if approved and (
            not events or events[0]["from_status"] == CurriculumStatus.APPROVED.value
        ):
            baseline = CurriculumStatus.APPROVED
        if events:
            if events[0]["from_status"] != baseline.value:
                raise ConfigurationError(
                    "Review history does not match initial status."
                )
            if any(
                event["content_digest"] != _content_digest(curriculum)
                for event in events
            ):
                raise ConfigurationError("Curriculum content changed after review.")
        return replace(
            curriculum,
            status=(
                CurriculumStatus(cast(str, events[-1]["to_status"]))
                if events
                else baseline
            ),
        )

    def _append_event(
        self,
        curriculum: Curriculum,
        *,
        event_type: str,
        to_status: CurriculumStatus,
        reviewer_id: str | None,
        comment: str,
        validation: dict[str, object] | None = None,
        untrusted_review_history_present: bool = False,
    ) -> Path:
        if reviewer_id is not None and not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}", reviewer_id
        ):
            raise InvalidInputError("Reviewer ID contains unsupported characters.")
        if not comment.strip():
            raise InvalidInputError("A non-empty review comment is required.")
        directory = safe_child(
            self.root,
            curriculum.curriculum_id,
            f"{curriculum.curriculum_version}.events",
        )
        event = {
            "schema_version": 1,
            "event_id": str(uuid4()),
            "content_digest": _content_digest(curriculum),
            "curriculum_id": curriculum.curriculum_id,
            "curriculum_version": curriculum.curriculum_version,
            "event_type": event_type,
            "from_status": curriculum.status.value,
            "to_status": to_status.value,
            "reviewer_id": reviewer_id,
            "comment": comment.strip(),
            "created_at": datetime.now(UTC).isoformat(),
            "validation": validation,
            "untrusted_review_history_present": untrusted_review_history_present,
        }
        created_at = cast(str, event["created_at"])
        event_id = cast(str, event["event_id"])
        path = safe_child(directory, f"{created_at.replace(':', '-')}-{event_id}.json")
        with self._lock():
            atomic_write(
                path,
                json.dumps(event, indent=2, ensure_ascii=False) + "\n",
                overwrite=False,
            )
        return path


def _bundled_approval_documents() -> tuple[tuple[str, object], ...]:
    """Packaged project approval records as (file name, parsed JSON)."""
    directory = files("open_apprentice").joinpath("curricula").joinpath("approvals")
    try:
        resources = sorted(
            (item for item in directory.iterdir() if item.name.endswith(".json")),
            key=lambda item: item.name,
        )
    except FileNotFoundError:
        return ()
    documents: builtins.list[tuple[str, object]] = []
    for resource in resources:
        try:
            with resource.open("r", encoding="utf-8") as record:
                documents.append((resource.name, json.load(record)))
        except json.JSONDecodeError as exc:
            raise ConfigurationError(
                f"Curriculum approval record {resource.name} is not valid JSON: "
                f"{exc.msg}."
            ) from exc
    return tuple(documents)


def _valid_version(value: str) -> bool:
    return bool(
        re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value)
    )


def _version_tuple(value: str) -> tuple[int, int, int]:
    if not _valid_version(value):
        raise ConfigurationError(f"Invalid curriculum version {value!r}.")
    major, minor, patch = (int(item) for item in value.split("."))
    return major, minor, patch


def _content_digest(curriculum: Curriculum) -> str:
    document = curriculum.to_dict()
    document.pop("status")
    data = json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return "sha256:" + hashlib.sha256(data.encode("utf-8")).hexdigest()
