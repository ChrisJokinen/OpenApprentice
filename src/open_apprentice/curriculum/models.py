"""Typed curriculum package contracts and structural validation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
from typing import cast

import jsonschema

from open_apprentice.errors import ConfigurationError
from open_apprentice.knowledge.models import JsonValue


class CurriculumStatus(StrEnum):
    DRAFT = "draft"
    GENERATED = "generated"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"


class ProficiencyLevel(StrEnum):
    FOUNDATION = "foundation"
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    PROFESSIONAL = "professional"


class LearningMode(StrEnum):
    LEARN_FROM_SCRATCH = "learn_from_scratch"
    REFRESHER = "language_refresher"
    VERSION_UPGRADE = "version_upgrade"
    ASSESSMENT_PREPARATION = "proficiency_assessment"
    TARGETED_IMPROVEMENT = "targeted_competency_improvement"
    ADVANCED_STUDY = "advanced_study"


class ObjectiveDimension(StrEnum):
    CONCEPTUAL = "conceptual_understanding"
    MECHANICS = "syntax_and_language_mechanics"
    IMPLEMENTATION = "practical_implementation"
    APPLICATION = "application_and_problem_solving"
    DEBUGGING = "troubleshooting_and_debugging"
    DESIGN = "design_and_engineering_judgment"
    TOOLCHAIN = "toolchain_and_development_workflow"


class ScopeClassification(StrEnum):
    LANGUAGE_SPECIFIC = "language_specific"
    SHARED_PROGRAMMING = "shared_programming_concept"
    ECOSYSTEM = "language_ecosystem"
    TOOLING = "tooling"


class ObjectiveImportance(StrEnum):
    REQUIRED = "required"
    RECOMMENDED = "recommended"
    OPTIONAL = "optional"
    ELECTIVE = "elective"


class CurriculumRelationshipType(StrEnum):
    REQUIRES = "requires"
    RECOMMENDED_BEFORE = "recommended_before"
    ALTERNATIVE_TO = "alternative_to"
    EXTENDS = "extends"
    SPECIALIZES = "specializes"
    SUPPORTS = "supports"
    OPTIONAL_AFTER = "optional_after"
    PART_OF = "part_of"


@dataclass(frozen=True)
class KnowledgeReference:
    entity_id: str
    entity_kind: str
    version_state: str
    assertion_status: str
    evidence_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "entity_id": self.entity_id,
            "entity_kind": self.entity_kind,
            "version_state": self.version_state,
            "assertion_status": self.assertion_status,
            "evidence_ids": list(self.evidence_ids),
        }


@dataclass(frozen=True)
class LearningObjective:
    objective_id: str
    title: str
    outcome: str
    proficiency_level: ProficiencyLevel
    dimension: ObjectiveDimension
    scope: ScopeClassification
    importance: ObjectiveImportance
    knowledge_refs: tuple[KnowledgeReference, ...]
    prerequisites: tuple[str, ...] = ()
    estimated_minutes: int | None = None

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "objective_id": self.objective_id,
            "title": self.title,
            "outcome": self.outcome,
            "proficiency_level": self.proficiency_level.value,
            "dimension": self.dimension.value,
            "scope": self.scope.value,
            "importance": self.importance.value,
            "knowledge_refs": [item.to_dict() for item in self.knowledge_refs],
            "prerequisites": list(self.prerequisites),
            "estimated_minutes": self.estimated_minutes,
        }


@dataclass(frozen=True)
class Topic:
    topic_id: str
    title: str
    description: str
    objective_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "topic_id": self.topic_id,
            "title": self.title,
            "description": self.description,
            "objective_ids": list(self.objective_ids),
        }


@dataclass(frozen=True)
class Module:
    module_id: str
    title: str
    description: str
    topic_ids: tuple[str, ...]
    objective_ids: tuple[str, ...]
    required_objective_ids: tuple[str, ...]
    optional_objective_ids: tuple[str, ...]
    order_hint: int
    estimated_minutes: int | None = None
    supporting_materials: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "module_id": self.module_id,
            "title": self.title,
            "description": self.description,
            "topic_ids": list(self.topic_ids),
            "objective_ids": list(self.objective_ids),
            "required_objective_ids": list(self.required_objective_ids),
            "optional_objective_ids": list(self.optional_objective_ids),
            "order_hint": self.order_hint,
            "estimated_minutes": self.estimated_minutes,
            "supporting_materials": list(self.supporting_materials),
        }


@dataclass(frozen=True)
class LearningPath:
    path_id: str
    title: str
    description: str
    learning_mode: LearningMode
    proficiency_target: ProficiencyLevel
    module_ids: tuple[str, ...]
    objective_ids: tuple[str, ...]
    required_objective_ids: tuple[str, ...]
    optional_objective_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "path_id": self.path_id,
            "title": self.title,
            "description": self.description,
            "learning_mode": self.learning_mode.value,
            "proficiency_target": self.proficiency_target.value,
            "module_ids": list(self.module_ids),
            "objective_ids": list(self.objective_ids),
            "required_objective_ids": list(self.required_objective_ids),
            "optional_objective_ids": list(self.optional_objective_ids),
        }


@dataclass(frozen=True)
class CurriculumRelationship:
    relationship_id: str
    source_objective_id: str
    target_objective_id: str
    relationship_type: CurriculumRelationshipType
    basis: str
    justification: str
    knowledge_relationship_ref: str | None = None
    evidence_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "relationship_id": self.relationship_id,
            "source_objective_id": self.source_objective_id,
            "target_objective_id": self.target_objective_id,
            "relationship_type": self.relationship_type.value,
            "basis": self.basis,
            "justification": self.justification,
            "knowledge_relationship_ref": self.knowledge_relationship_ref,
            "evidence_ids": list(self.evidence_ids),
        }


@dataclass(frozen=True)
class Curriculum:
    curriculum_id: str
    name: str
    description: str
    curriculum_version: str
    status: CurriculumStatus
    language_id: str
    language_version: str
    source_language_version: str | None
    audience: str
    proficiency_target: ProficiencyLevel
    learning_mode: LearningMode
    scope_declaration: str
    included_categories: tuple[str, ...]
    excluded_categories: tuple[str, ...]
    study_time_minutes: int | None
    knowledge_model_schema_version: int
    knowledge_model_metadata_version: str
    knowledge_model_fingerprint: str
    knowledge_snapshot_ref: str
    generator_version: str
    created_at: str
    updated_at: str
    previous_version: str | None
    ai_assisted: bool
    objectives: tuple[LearningObjective, ...]
    topics: tuple[Topic, ...]
    modules: tuple[Module, ...]
    learning_paths: tuple[LearningPath, ...]
    relationships: tuple[CurriculumRelationship, ...]
    covered_entity_ids: tuple[str, ...]
    excluded_unknown_entity_ids: tuple[str, ...]
    unresolved_knowledge_relationships: tuple[str, ...]
    coverage_denominator: int
    coverage_gaps: tuple[str, ...]
    license: str | None = None
    attribution: tuple[str, ...] = ()
    extensions: dict[str, JsonValue] | None = None

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "schema_version": 1,
            "curriculum_id": self.curriculum_id,
            "name": self.name,
            "description": self.description,
            "curriculum_version": self.curriculum_version,
            "status": self.status.value,
            "language": {
                "language_id": self.language_id,
                "version": self.language_version,
                "source_version": self.source_language_version,
            },
            "audience": self.audience,
            "proficiency_target": self.proficiency_target.value,
            "learning_mode": self.learning_mode.value,
            "scope_declaration": self.scope_declaration,
            "generation_scope": {
                "included_categories": list(self.included_categories),
                "excluded_categories": list(self.excluded_categories),
                "study_time_minutes": self.study_time_minutes,
            },
            "knowledge_model": {
                "schema_version": self.knowledge_model_schema_version,
                "metadata_version": self.knowledge_model_metadata_version,
                "fingerprint": self.knowledge_model_fingerprint,
                "snapshot_ref": self.knowledge_snapshot_ref,
            },
            "provenance": {
                "generator_version": self.generator_version,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "previous_version": self.previous_version,
                "ai_assisted": self.ai_assisted,
            },
            "license": self.license,
            "attribution": list(self.attribution),
            "objectives": [item.to_dict() for item in self.objectives],
            "topics": [item.to_dict() for item in self.topics],
            "modules": [item.to_dict() for item in self.modules],
            "learning_paths": [item.to_dict() for item in self.learning_paths],
            "relationships": [item.to_dict() for item in self.relationships],
            "coverage": {
                "covered_entity_ids": list(self.covered_entity_ids),
                "excluded_unknown_entity_ids": list(self.excluded_unknown_entity_ids),
                "unresolved_knowledge_relationships": list(
                    self.unresolved_knowledge_relationships
                ),
                "denominator": self.coverage_denominator,
                "gaps": list(self.coverage_gaps),
            },
            "extensions": self.extensions or {},
        }

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> Curriculum:
        validate_curriculum_document(raw)
        language = cast(dict[str, object], raw["language"])
        knowledge_model = cast(dict[str, object], raw["knowledge_model"])
        provenance = cast(dict[str, object], raw["provenance"])
        generation_scope = cast(dict[str, object], raw["generation_scope"])
        coverage = cast(dict[str, object], raw["coverage"])
        objectives: list[LearningObjective] = []
        for value in cast(list[object], raw["objectives"]):
            item = cast(dict[str, object], value)
            objectives.append(
                LearningObjective(
                    objective_id=cast(str, item["objective_id"]),
                    title=cast(str, item["title"]),
                    outcome=cast(str, item["outcome"]),
                    proficiency_level=ProficiencyLevel(
                        cast(str, item["proficiency_level"])
                    ),
                    dimension=ObjectiveDimension(cast(str, item["dimension"])),
                    scope=ScopeClassification(cast(str, item["scope"])),
                    importance=ObjectiveImportance(cast(str, item["importance"])),
                    knowledge_refs=tuple(
                        KnowledgeReference(
                            entity_id=cast(str, ref["entity_id"]),
                            entity_kind=cast(str, ref["entity_kind"]),
                            version_state=cast(str, ref["version_state"]),
                            assertion_status=cast(str, ref["assertion_status"]),
                            evidence_ids=tuple(cast(list[str], ref["evidence_ids"])),
                        )
                        for ref_value in cast(list[object], item["knowledge_refs"])
                        for ref in [cast(dict[str, object], ref_value)]
                    ),
                    prerequisites=tuple(cast(list[str], item["prerequisites"])),
                    estimated_minutes=cast(int | None, item["estimated_minutes"]),
                )
            )
        topics = tuple(
            Topic(
                topic_id=cast(str, item["topic_id"]),
                title=cast(str, item["title"]),
                description=cast(str, item["description"]),
                objective_ids=tuple(cast(list[str], item["objective_ids"])),
            )
            for value in cast(list[object], raw["topics"])
            for item in [cast(dict[str, object], value)]
        )
        modules = tuple(
            Module(
                module_id=cast(str, item["module_id"]),
                title=cast(str, item["title"]),
                description=cast(str, item["description"]),
                topic_ids=tuple(cast(list[str], item["topic_ids"])),
                objective_ids=tuple(cast(list[str], item["objective_ids"])),
                required_objective_ids=tuple(
                    cast(list[str], item["required_objective_ids"])
                ),
                optional_objective_ids=tuple(
                    cast(list[str], item["optional_objective_ids"])
                ),
                order_hint=cast(int, item["order_hint"]),
                estimated_minutes=cast(int | None, item["estimated_minutes"]),
                supporting_materials=tuple(
                    cast(list[str], item["supporting_materials"])
                ),
            )
            for value in cast(list[object], raw["modules"])
            for item in [cast(dict[str, object], value)]
        )
        paths = tuple(
            LearningPath(
                path_id=cast(str, item["path_id"]),
                title=cast(str, item["title"]),
                description=cast(str, item["description"]),
                learning_mode=LearningMode(cast(str, item["learning_mode"])),
                proficiency_target=ProficiencyLevel(
                    cast(str, item["proficiency_target"])
                ),
                module_ids=tuple(cast(list[str], item["module_ids"])),
                objective_ids=tuple(cast(list[str], item["objective_ids"])),
                required_objective_ids=tuple(
                    cast(list[str], item["required_objective_ids"])
                ),
                optional_objective_ids=tuple(
                    cast(list[str], item["optional_objective_ids"])
                ),
            )
            for value in cast(list[object], raw["learning_paths"])
            for item in [cast(dict[str, object], value)]
        )
        relationships = tuple(
            CurriculumRelationship(
                relationship_id=cast(str, item["relationship_id"]),
                source_objective_id=cast(str, item["source_objective_id"]),
                target_objective_id=cast(str, item["target_objective_id"]),
                relationship_type=CurriculumRelationshipType(
                    cast(str, item["relationship_type"])
                ),
                basis=cast(str, item["basis"]),
                justification=cast(str, item["justification"]),
                knowledge_relationship_ref=cast(
                    str | None, item["knowledge_relationship_ref"]
                ),
                evidence_ids=tuple(cast(list[str], item["evidence_ids"])),
            )
            for value in cast(list[object], raw["relationships"])
            for item in [cast(dict[str, object], value)]
        )
        return cls(
            curriculum_id=cast(str, raw["curriculum_id"]),
            name=cast(str, raw["name"]),
            description=cast(str, raw["description"]),
            curriculum_version=cast(str, raw["curriculum_version"]),
            status=CurriculumStatus(cast(str, raw["status"])),
            language_id=cast(str, language["language_id"]),
            language_version=cast(str, language["version"]),
            source_language_version=cast(str | None, language["source_version"]),
            audience=cast(str, raw["audience"]),
            proficiency_target=ProficiencyLevel(cast(str, raw["proficiency_target"])),
            learning_mode=LearningMode(cast(str, raw["learning_mode"])),
            scope_declaration=cast(str, raw["scope_declaration"]),
            included_categories=tuple(
                cast(list[str], generation_scope["included_categories"])
            ),
            excluded_categories=tuple(
                cast(list[str], generation_scope["excluded_categories"])
            ),
            study_time_minutes=cast(int | None, generation_scope["study_time_minutes"]),
            knowledge_model_schema_version=cast(int, knowledge_model["schema_version"]),
            knowledge_model_metadata_version=cast(
                str, knowledge_model["metadata_version"]
            ),
            knowledge_model_fingerprint=cast(str, knowledge_model["fingerprint"]),
            knowledge_snapshot_ref=cast(str, knowledge_model["snapshot_ref"]),
            generator_version=cast(str, provenance["generator_version"]),
            created_at=cast(str, provenance["created_at"]),
            updated_at=cast(str, provenance["updated_at"]),
            previous_version=cast(str | None, provenance["previous_version"]),
            ai_assisted=cast(bool, provenance["ai_assisted"]),
            objectives=tuple(objectives),
            topics=topics,
            modules=modules,
            learning_paths=paths,
            relationships=relationships,
            covered_entity_ids=tuple(cast(list[str], coverage["covered_entity_ids"])),
            excluded_unknown_entity_ids=tuple(
                cast(list[str], coverage["excluded_unknown_entity_ids"])
            ),
            unresolved_knowledge_relationships=tuple(
                cast(list[str], coverage["unresolved_knowledge_relationships"])
            ),
            coverage_denominator=cast(int, coverage["denominator"]),
            coverage_gaps=tuple(cast(list[str], coverage["gaps"])),
            license=cast(str | None, raw["license"]),
            attribution=tuple(cast(list[str], raw["attribution"])),
            extensions=cast(dict[str, JsonValue], raw.get("extensions", {})) or None,
        )


def validate_curriculum_document(raw: dict[str, object]) -> None:
    """Validate schema and graph integrity without repairing imported data."""
    schema_path = files("open_apprentice").joinpath("schemas", "curriculum.schema.json")
    with schema_path.open("r", encoding="utf-8") as schema_file:
        schema = json.load(schema_file)
    try:
        jsonschema.Draft202012Validator(
            schema, format_checker=jsonschema.FormatChecker()
        ).validate(raw)
    except jsonschema.ValidationError as exc:
        location = ".".join(str(item) for item in exc.absolute_path)
        suffix = f" at {location}" if location else ""
        raise ConfigurationError(
            f"Invalid curriculum document{suffix}: {exc.message}."
        ) from exc

    provenance = cast(dict[str, object], raw["provenance"])
    for field in ("created_at", "updated_at"):
        _validate_utc_timestamp(cast(str, provenance[field]), f"provenance.{field}")
    for event in cast(list[dict[str, object]], raw.get("review_history", [])):
        _validate_utc_timestamp(
            cast(str, event["created_at"]), "review_history.created_at"
        )

    objectives = cast(list[dict[str, object]], raw["objectives"])
    topics = cast(list[dict[str, object]], raw["topics"])
    modules = cast(list[dict[str, object]], raw["modules"])
    paths = cast(list[dict[str, object]], raw["learning_paths"])
    relationships = cast(list[dict[str, object]], raw["relationships"])
    objective_ids = _unique_ids(objectives, "objective_id", "objective")
    topic_ids = _unique_ids(topics, "topic_id", "topic")
    module_ids = _unique_ids(modules, "module_id", "module")
    _unique_ids(paths, "path_id", "learning path")
    _unique_ids(relationships, "relationship_id", "relationship")
    topic_membership = [
        objective_id
        for item in topics
        for objective_id in cast(list[str], item["objective_ids"])
    ]
    if len(topic_membership) != len(set(topic_membership)):
        raise ConfigurationError("An objective cannot be duplicated across topics.")
    if set(topic_membership) != objective_ids:
        raise ConfigurationError(
            "Every learning objective must belong to exactly one curriculum topic."
        )
    module_objectives_by_id: dict[str, set[str]] = {}
    for item in topics:
        _require_references(
            cast(list[str], item["objective_ids"]),
            objective_ids,
            f"topic {item['topic_id']!r}",
        )
    for item in modules:
        _require_references(
            cast(list[str], item["topic_ids"]),
            topic_ids,
            f"module {item['module_id']!r}",
        )
        module_objectives = cast(list[str], item["objective_ids"])
        _require_references(
            module_objectives, objective_ids, f"module {item['module_id']!r}"
        )
        available_topic_objectives = set().union(
            *(
                set(cast(list[str], topic["objective_ids"]))
                for topic in topics
                if cast(str, topic["topic_id"]) in cast(list[str], item["topic_ids"])
            )
        )
        if not set(module_objectives) <= available_topic_objectives:
            raise ConfigurationError(
                f"Module {item['module_id']!r} contains objectives outside its topics."
            )
        module_objectives_by_id[cast(str, item["module_id"])] = set(module_objectives)
        required = set(cast(list[str], item["required_objective_ids"]))
        optional = set(cast(list[str], item["optional_objective_ids"]))
        if required & optional or required | optional != set(module_objectives):
            raise ConfigurationError(
                f"Invalid required/optional objectives in module {item['module_id']!r}."
            )
    for item in objectives:
        prereqs = cast(list[str], item["prerequisites"])
        refs = cast(list[dict[str, object]], item["knowledge_refs"])
        entity_refs = [cast(str, ref["entity_id"]) for ref in refs]
        if len(entity_refs) != len(set(entity_refs)):
            raise ConfigurationError(
                f"Objective {item['objective_id']!r} duplicates a knowledge reference."
            )
        _require_references(
            prereqs, objective_ids, f"objective {item['objective_id']!r}"
        )
    objective_prerequisites = {
        cast(str, item["objective_id"]): set(cast(list[str], item["prerequisites"]))
        for item in objectives
    }
    relationship_prerequisites: dict[str, set[str]] = {
        objective_id: set() for objective_id in objective_ids
    }
    for item in paths:
        _require_references(
            cast(list[str], item["module_ids"]), module_ids, f"path {item['path_id']!r}"
        )
        path_objectives = set(cast(list[str], item["objective_ids"]))
        _require_references(
            list(path_objectives), objective_ids, f"path {item['path_id']!r}"
        )
        path_module_objectives = (
            set().union(
                *(
                    module_objectives_by_id[module_id]
                    for module_id in cast(list[str], item["module_ids"])
                )
            )
            if item["module_ids"]
            else set()
        )
        if not path_objectives <= path_module_objectives:
            raise ConfigurationError(
                f"Learning path {item['path_id']!r} includes an objective "
                "outside its modules."
            )
        required = set(cast(list[str], item["required_objective_ids"]))
        optional = set(cast(list[str], item["optional_objective_ids"]))
        if required & optional or required | optional != path_objectives:
            raise ConfigurationError(
                f"Invalid required/optional objectives in path {item['path_id']!r}."
            )
    for item in relationships:
        source_id = cast(str, item["source_objective_id"])
        target_id = cast(str, item["target_objective_id"])
        _require_references(
            [source_id, target_id],
            objective_ids,
            f"relationship {item['relationship_id']!r}",
        )
        if item["relationship_type"] == CurriculumRelationshipType.REQUIRES.value:
            relationship_prerequisites[source_id].add(target_id)
    if relationship_prerequisites != objective_prerequisites:
        raise ConfigurationError(
            "Objective prerequisite lists must match explicit requires relationships."
        )
    _validate_prerequisite_cycles(objectives)


def _unique_ids(items: list[dict[str, object]], key: str, label: str) -> set[str]:
    values = [cast(str, item[key]) for item in items]
    if len(values) != len(set(values)):
        raise ConfigurationError(f"Duplicate {label} identifier.")
    return set(values)


def _validate_utc_timestamp(value: str, location: str) -> None:
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ConfigurationError(f"Invalid UTC timestamp at {location}.") from exc
    if "T" not in value or timestamp.utcoffset() != timedelta(0):
        raise ConfigurationError(f"Invalid UTC timestamp at {location}.")


def _require_references(references: list[str], known: set[str], context: str) -> None:
    missing = sorted(set(references) - known)
    if missing:
        raise ConfigurationError(
            f"{context} references unknown identifier(s): {', '.join(missing)}."
        )


def _validate_prerequisite_cycles(objectives: list[dict[str, object]]) -> None:
    graph = {
        cast(str, item["objective_id"]): cast(list[str], item["prerequisites"])
        for item in objectives
    }
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ConfigurationError("Curriculum contains a prerequisite cycle.") from exc


def valid_curriculum_id(value: str) -> bool:
    return bool(re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", value))
