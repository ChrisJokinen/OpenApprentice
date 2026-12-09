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
    StudentCompetencyProfile,
    Taxonomy,
    competency_from_dict,
    relationship_from_dict,
    validate_taxonomy,
    validate_taxonomy_against_curriculum,
    validate_taxonomy_against_knowledge,
)
from open_apprentice.curriculum.models import Curriculum
from open_apprentice.environment import validate_document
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


class BundledTaxonomyStore:
    """Read the taxonomies packaged with OpenApprentice."""

    def list_ids(self) -> tuple[str, ...]:
        directory = bundled_directory()
        return tuple(
            sorted(
                item.name.removesuffix(".json")
                for item in directory.iterdir()
                if item.name.endswith(".json")
            )
        )

    def list(self) -> tuple[TaxonomyDocument, ...]:
        return tuple(self.get(taxonomy_id) for taxonomy_id in self.list_ids())

    def get(self, taxonomy_id: str) -> TaxonomyDocument:
        if taxonomy_id not in self.list_ids():
            available = ", ".join(self.list_ids()) or "none"
            raise InvalidInputError(
                f"No bundled competency taxonomy {taxonomy_id!r}. "
                f"Available: {available}."
            )
        resource = bundled_directory().joinpath(f"{taxonomy_id}.json")
        try:
            raw: object = json.loads(resource.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigurationError(
                f"Invalid JSON in taxonomy {taxonomy_id!r}: {exc.msg}."
            ) from exc
        if not isinstance(raw, dict):
            raise ConfigurationError(
                f"Taxonomy {taxonomy_id!r} must contain a JSON object."
            )
        document = taxonomy_document_from_dict(cast(dict[str, object], raw))
        if document.taxonomy_id != taxonomy_id:
            raise ConfigurationError(
                f"Taxonomy file {taxonomy_id!r} declares id {document.taxonomy_id!r}."
            )
        return document
