"""Reviewed competency taxonomies shipped as content, and loading them into a profile.

A taxonomy is project content (ADR 0006, ADR 0010), not code. It names the
curriculum revision it maps, carries its license and review metadata, and
lists competencies in the competency-profile format. Only an approved
taxonomy may be applied, and only to a profile that holds nothing yet.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from enum import StrEnum
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import cast

from open_apprentice.competency.models import (
    Competency,
    CompetencyRelationship,
    EngineeringArea,
    StudentCompetencyProfile,
    Taxonomy,
    competency_from_dict,
    relationship_from_dict,
    validate_taxonomy,
    validate_taxonomy_against_curriculum,
    validate_taxonomy_against_knowledge,
)
from open_apprentice.content import installed_documents
from open_apprentice.curriculum.models import Curriculum
from open_apprentice.environment import LocalEnvironment, validate_document
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import LanguageKnowledge


class TaxonomyReviewStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"


@dataclass(frozen=True)
class TaxonomyReview:
    status: TaxonomyReviewStatus
    reviewer: str | None
    reviewed_on: str | None
    method: str


@dataclass(frozen=True)
class TaxonomyDocument:
    taxonomy_id: str
    taxonomy_version: str
    name: str
    description: str
    language_id: str
    language_version: str
    curriculum_id: str
    curriculum_version: str
    license: str
    attribution: tuple[str, ...]
    provenance: str
    review: TaxonomyReview
    competencies: tuple[Competency, ...]
    relationships: tuple[CompetencyRelationship, ...]

    @property
    def version_label(self) -> str:
        return f"{self.taxonomy_id}@{self.taxonomy_version}"

    def taxonomy(self) -> Taxonomy:
        return Taxonomy(self.version_label, self.competencies, self.relationships)


def taxonomy_document_from_dict(raw: dict[str, object]) -> TaxonomyDocument:
    """Validate the schema and the taxonomy graph; reject inconsistent labels."""
    validate_document(raw, "competency_taxonomy")
    review = cast(dict[str, object], raw["review"])
    curriculum = cast(dict[str, str], raw["curriculum"])
    document = TaxonomyDocument(
        taxonomy_id=str(raw["taxonomy_id"]),
        taxonomy_version=str(raw["taxonomy_version"]),
        name=str(raw["name"]),
        description=str(raw["description"]),
        language_id=str(raw["language_id"]),
        language_version=str(raw["language_version"]),
        curriculum_id=curriculum["curriculum_id"],
        curriculum_version=curriculum["curriculum_version"],
        license=str(raw["license"]),
        attribution=tuple(cast(list[str], raw["attribution"])),
        provenance=str(raw["provenance"]),
        review=TaxonomyReview(
            status=TaxonomyReviewStatus(str(review["status"])),
            reviewer=cast(str | None, review["reviewer"]),
            reviewed_on=cast(str | None, review["reviewed_on"]),
            method=str(review["method"]),
        ),
        competencies=tuple(
            competency_from_dict(cast(dict[str, object], item))
            for item in cast(list[object], raw["competencies"])
        ),
        relationships=tuple(
            relationship_from_dict(cast(dict[str, object], item))
            for item in cast(list[object], raw["relationships"])
        ),
    )
    approved = document.review.status == TaxonomyReviewStatus.APPROVED
    recorded = document.review.reviewer is not None
    if approved != recorded or recorded != (document.review.reviewed_on is not None):
        raise ConfigurationError(
            f"Taxonomy {document.version_label} review metadata is inconsistent: "
            "an approved taxonomy names its reviewer and date; a draft names neither."
        )
    for competency in document.competencies:
        if competency.taxonomy_version != document.version_label:
            raise ConfigurationError(
                f"Competency {competency.competency_id!r} has taxonomy_version "
                f"{competency.taxonomy_version!r}; expected {document.version_label!r}."
            )
        if competency.language_id not in {None, document.language_id}:
            raise ConfigurationError(
                f"Competency {competency.competency_id!r} belongs to another language."
            )
    validate_taxonomy(document.taxonomy())
    return document


def validate_taxonomy_document(
    document: TaxonomyDocument,
    curriculum: Curriculum,
    knowledge: LanguageKnowledge,
) -> None:
    """Check every reference against the curriculum revision the taxonomy names."""
    if (curriculum.curriculum_id, curriculum.curriculum_version) != (
        document.curriculum_id,
        document.curriculum_version,
    ):
        raise InvalidInputError(
            f"Taxonomy {document.version_label} maps "
            f"{document.curriculum_id}@{document.curriculum_version}, not "
            f"{curriculum.curriculum_id}@{curriculum.curriculum_version}."
        )
    if (curriculum.language_id, curriculum.language_version) != (
        document.language_id,
        document.language_version,
    ):
        raise InvalidInputError(
            f"Taxonomy {document.version_label} targets {document.language_id} "
            f"{document.language_version}, but its curriculum targets "
            f"{curriculum.language_id} {curriculum.language_version}."
        )
    validate_taxonomy_against_knowledge(document.taxonomy(), knowledge)
    validate_taxonomy_against_curriculum(document.taxonomy(), curriculum)


def uncovered_engineering_areas(
    document: TaxonomyDocument,
) -> tuple[EngineeringArea, ...]:
    """Return the engineering areas no competency names, in area order."""
    covered = {item.engineering_area for item in document.competencies}
    return tuple(area for area in EngineeringArea if area not in covered)


def uncovered_objectives(
    document: TaxonomyDocument, curriculum: Curriculum
) -> tuple[str, ...]:
    """Return curriculum objectives no competency maps, in curriculum order."""
    mapped = {
        objective_id
        for competency in document.competencies
        for objective_id in competency.curriculum_objective_ids
    }
    return tuple(
        item.objective_id
        for item in curriculum.objectives
        if item.objective_id not in mapped
    )


def apply_taxonomy(
    profile: StudentCompetencyProfile, document: TaxonomyDocument
) -> StudentCompetencyProfile:
    """Return the profile with the taxonomy added; never alters recorded history."""
    if document.review.status != TaxonomyReviewStatus.APPROVED:
        raise InvalidInputError(
            f"Taxonomy {document.version_label} is not approved. Project content "
            "is used only after a maintainer has reviewed it."
        )
    if (
        profile.competencies
        or profile.relationships
        or profile.evidence
        or profile.evaluations
        or profile.cross_language_mappings
    ):
        raise InvalidInputError(
            "The competency profile already has competencies or recorded history; "
            "a taxonomy can be applied only to an empty profile. Changing a "
            "populated profile needs a schema migration, which is not available yet."
        )
    return replace(
        profile,
        competencies=document.competencies,
        relationships=document.relationships,
        taxonomy_version=document.version_label,
    )


def bundled_directory() -> Traversable | Path:
    """Where packaged taxonomies live; a function so tests can redirect it."""
    return files("open_apprentice").joinpath("taxonomies")


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


class BundledTaxonomyStore:
    """Read the taxonomies packaged with OpenApprentice.

    Each version of a taxonomy is its own file, so an approved version is
    never edited in place (Q-071): ``ID.json`` or ``ID-VERSION.json``. A
    reference is ``ID`` for the latest version or ``ID@VERSION`` for one.
    """

    def __init__(self, environment: LocalEnvironment | None = None) -> None:
        # With an environment, taxonomies from installed content packages are
        # added to the bundled ones (ADR 0026).
        self.environment = environment

    def _documents(self) -> tuple[TaxonomyDocument, ...]:
        documents: dict[tuple[str, str], TaxonomyDocument] = {}
        directory = bundled_directory()
        for resource in sorted(directory.iterdir(), key=lambda item: item.name):
            if not resource.name.endswith(".json"):
                continue
            stem = resource.name.removesuffix(".json")
            try:
                raw: object = json.loads(resource.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise ConfigurationError(
                    f"Invalid JSON in taxonomy file {stem!r}: {exc.msg}."
                ) from exc
            if not isinstance(raw, dict):
                raise ConfigurationError(
                    f"Taxonomy file {stem!r} must contain a JSON object."
                )
            document = taxonomy_document_from_dict(cast(dict[str, object], raw))
            expected = {
                document.taxonomy_id,
                f"{document.taxonomy_id}-{document.taxonomy_version}",
            }
            if stem not in expected:
                raise ConfigurationError(
                    f"Taxonomy file {stem!r} declares {document.version_label}; "
                    f"name it {document.taxonomy_id}-{document.taxonomy_version}.json."
                )
            key = (document.taxonomy_id, document.taxonomy_version)
            if key in documents:
                raise ConfigurationError(
                    f"Taxonomy {document.version_label} is bundled more than once."
                )
            documents[key] = document
        for _, item in installed_documents(self.environment, "taxonomy"):
            # The package passed its checks, so nothing here repeats bundled
            # content (Q-077).
            document = taxonomy_document_from_dict(item.document)
            documents[(document.taxonomy_id, document.taxonomy_version)] = document
        return tuple(
            documents[key]
            for key in sorted(documents, key=lambda key: (key[0], _version_key(key[1])))
        )

    def list_ids(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(item.taxonomy_id for item in self._documents()))

    def list(self) -> tuple[TaxonomyDocument, ...]:
        """Every bundled version, oldest first within each taxonomy."""
        return self._documents()

    def get(self, reference: str) -> TaxonomyDocument:
        """Return ``ID@VERSION``, or the latest version of ``ID``."""
        taxonomy_id, _, version = reference.partition("@")
        documents = [
            item for item in self._documents() if item.taxonomy_id == taxonomy_id
        ]
        if not documents:
            available = ", ".join(self.list_ids()) or "none"
            raise InvalidInputError(
                f"No bundled competency taxonomy {taxonomy_id!r}. "
                f"Available: {available}."
            )
        if not version:
            return documents[-1]
        for item in documents:
            if item.taxonomy_version == version:
                return item
        versions = ", ".join(item.taxonomy_version for item in documents)
        raise InvalidInputError(
            f"No bundled version {version!r} of taxonomy {taxonomy_id!r}. "
            f"Available: {versions}."
        )
