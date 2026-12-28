"""Deterministic curriculum generation and knowledge-backed validation."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from graphlib import CycleError, TopologicalSorter
from typing import cast

from open_apprentice import __version__
from open_apprentice.curriculum.models import (
    Curriculum,
    CurriculumRelationship,
    CurriculumRelationshipType,
    CurriculumStatus,
    KnowledgeReference,
    LearningMode,
    LearningObjective,
    LearningPath,
    Module,
    ObjectiveDimension,
    ObjectiveImportance,
    ProficiencyLevel,
    ScopeClassification,
    Topic,
    validate_curriculum_document,
)
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import (
    AssertionStatus,
    EntityKind,
    KnowledgeRelationship,
    LanguageKnowledge,
    RelationBasis,
    RelationType,
    VersionState,
)

_SUPPORTED_ASSERTIONS = {
    AssertionStatus.DOCUMENTED,
    AssertionStatus.OBSERVED,
    AssertionStatus.BEHAVIORALLY_VERIFIED,
}
_SUPPORTED_EVIDENCE = {
    "official_specification",
    "official_documentation",
    "toolchain_observation",
    "behavioral_verification",
    "secondary_source",
}
_KIND_GROUPS: dict[EntityKind, tuple[str, str, str]] = {
    EntityKind.CONCEPT: ("shared-concepts", "Shared programming concepts", "concept"),
    EntityKind.SYNTAX: (
        "language-mechanics",
        "Language mechanics and semantics",
        "mechanics",
    ),
    EntityKind.SEMANTIC: (
        "language-mechanics",
        "Language mechanics and semantics",
        "mechanics",
    ),
    EntityKind.FEATURE: ("language-features", "Language features", "features"),
    EntityKind.TYPE: ("types", "Types", "types"),
    EntityKind.LIBRARY_PACKAGE: (
        "standard-library",
        "Standard library",
        "library",
    ),
    EntityKind.TOOLCHAIN: ("toolchain", "Toolchain", "toolchain"),
    EntityKind.API: ("standard-library", "Standard library", "library"),
}
_MODULE_ORDER = (
    "shared-concepts",
    "language-mechanics",
    "types",
    "language-features",
    "standard-library",
    "toolchain",
)


@dataclass(frozen=True)
class GenerationRequest:
    language_id: str
    language_version: str
    proficiency_target: ProficiencyLevel = ProficiencyLevel.BEGINNER
    learning_mode: LearningMode = LearningMode.LEARN_FROM_SCRATCH
    audience: str = "Learners studying the declared language scope"
    included_categories: tuple[str, ...] = ()
    excluded_categories: tuple[str, ...] = ()
    source_language_version: str | None = None
    study_time_minutes: int | None = None
    license: str | None = None
    attribution: tuple[str, ...] = ()


@dataclass(frozen=True)
class CurriculumValidationReport:
    status: str
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    covered_entity_ids: tuple[str, ...]
    missing_entity_ids: tuple[str, ...]
    denominator: int
    excluded_unknown_entity_ids: tuple[str, ...]
    knowledge_fingerprint_matches: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "coverage": {
                "covered_entity_ids": list(self.covered_entity_ids),
                "missing_entity_ids": list(self.missing_entity_ids),
                "denominator": self.denominator,
                "excluded_unknown_entity_ids": list(self.excluded_unknown_entity_ids),
            },
            "knowledge_fingerprint_matches": self.knowledge_fingerprint_matches,
        }


# States in which an entity cannot be taught at that version.
_UNAVAILABLE = frozenset(
    {VersionState.UNKNOWN, VersionState.REMOVED, VersionState.ABSENT}
)


def knowledge_fingerprint(knowledge: LanguageKnowledge) -> str:
    """Return a content-addressed identity for the exact canonical model."""
    content = json.dumps(
        knowledge.to_dict(),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def generate_curriculum(
    knowledge: LanguageKnowledge,
    request: GenerationRequest,
    *,
    curriculum_version: str = "0.1.0",
    previous_version: str | None = None,
    created_at: datetime | None = None,
) -> Curriculum:
    """Build a reviewable proposal from explicitly supported knowledge."""
    if request.language_id != knowledge.language.language_id:
        raise InvalidInputError(
            "Generation language does not match the knowledge model."
        )
    knowledge.version(request.language_version)
    if request.learning_mode == LearningMode.VERSION_UPGRADE:
        if request.source_language_version is None:
            raise InvalidInputError(
                "Version-upgrade generation requires --from-version."
            )
        knowledge.version(request.source_language_version)
        if request.source_language_version == request.language_version:
            raise InvalidInputError(
                "Source and target language versions must be different."
            )
    elif request.source_language_version is not None:
        raise InvalidInputError(
            "--from-version is only valid for version-upgrade generation."
        )
    if request.study_time_minutes is not None and request.study_time_minutes < 1:
        raise InvalidInputError("Study time must be a positive number of minutes.")
    if set(request.included_categories) & set(request.excluded_categories):
        raise InvalidInputError(
            "A curriculum category cannot be both included and excluded."
        )
    if request.learning_mode == LearningMode.VERSION_UPGRADE:
        changed_ids = {
            change.affected_entity
            for change in knowledge.changes_between(
                request.source_language_version or "", request.language_version
            )
        }
    else:
        changed_ids = None

    states = knowledge.entities_at(request.language_version)
    unknown_ids = tuple(
        sorted(
            entity.entity_id
            for entity, state in states
            if state == VersionState.UNKNOWN
        )
    )
    all_known = [
        (entity, state)
        for entity, state in states
        if state not in _UNAVAILABLE
        and _usable(knowledge, entity.assertion_status, entity.evidence_refs)
        and (changed_ids is None or entity.entity_id in changed_ids)
        and _matches_categories(
            entity.category,
            entity.kind.value,
            request.included_categories,
            request.excluded_categories,
        )
        and _has_citable_evidence(knowledge, entity.evidence_refs)
    ]
    if not all_known:
        raise InvalidInputError(
            "No evidence-backed knowledge entities match the requested "
            "curriculum scope."
        )

    timestamp = (created_at or datetime.now(UTC)).astimezone(UTC).isoformat()
    fingerprint = knowledge_fingerprint(knowledge)
    objective_by_entity: dict[str, LearningObjective] = {}
    entity_by_id = {entity.entity_id: entity for entity, _ in states}
    for entity, state in all_known:
        evidence_ids = _evidence_ids_for_entity(knowledge, entity.entity_id)
        if not evidence_ids:
            continue
        objective_id = f"objective-{entity.entity_id}"
        dimension, scope = _objective_classification(entity.kind, entity.category)
        objective_by_entity[entity.entity_id] = LearningObjective(
            objective_id=objective_id,
            title=entity.name,
            outcome=_objective_outcome(
                entity.kind, entity.name, knowledge.language.name
            ),
            proficiency_level=request.proficiency_target,
            dimension=dimension,
            scope=scope,
            importance=(
                ObjectiveImportance.OPTIONAL
                if entity.kind in {EntityKind.LIBRARY_PACKAGE, EntityKind.API}
                else ObjectiveImportance.REQUIRED
            ),
            knowledge_refs=(
                KnowledgeReference(
                    entity_id=entity.entity_id,
                    entity_kind=entity.kind.value,
                    version_state=state.value,
                    assertion_status=entity.assertion_status.value,
                    evidence_ids=evidence_ids,
                ),
            ),
        )
    if not objective_by_entity:
        raise InvalidInputError("No matching knowledge entities have usable evidence.")

    unresolved_relationships: list[str] = []
    curriculum_relationships: list[CurriculumRelationship] = []
    prerequisites: dict[str, list[str]] = {
        item.objective_id: [] for item in objective_by_entity.values()
    }
    for relation in knowledge.relationships:
        if relation.versions and request.language_version not in relation.versions:
            continue
        if relation.source_id not in objective_by_entity:
            continue
        relationship_id = _knowledge_relationship_id(relation)
        if relation.target_id not in objective_by_entity:
            if relation.basis in {
                RelationBasis.LEARNING_SEQUENCE,
                RelationBasis.TECHNICAL_DEPENDENCY,
            }:
                unresolved_relationships.append(relationship_id)
            continue
        if relation.basis == RelationBasis.LEARNING_SEQUENCE:
            if (
                relation.relationship_type
                not in {RelationType.REQUIRES, RelationType.DEPENDS_ON}
                or not _usable(
                    knowledge, relation.verification_status, relation.evidence_refs
                )
                or not _has_citable_evidence(knowledge, relation.evidence_refs)
            ):
                unresolved_relationships.append(relationship_id)
                continue
            relationship_type = CurriculumRelationshipType.REQUIRES
            source_objective = objective_by_entity[relation.source_id].objective_id
            target_objective = objective_by_entity[relation.target_id].objective_id
            curriculum_relationships.append(
                CurriculumRelationship(
                    relationship_id=f"sequence-{relationship_id}",
                    source_objective_id=source_objective,
                    target_objective_id=target_objective,
                    relationship_type=relationship_type,
                    basis="explicit_knowledge_learning_sequence",
                    justification=(
                        relation.explanation
                        or "Based on an explicit knowledge-model "
                        "learning-sequence relationship."
                    ),
                    knowledge_relationship_ref=relationship_id,
                    evidence_ids=relation.evidence_refs,
                )
            )
            prerequisites[source_objective].append(target_objective)
        elif relation.basis == RelationBasis.TECHNICAL_DEPENDENCY:
            unresolved_relationships.append(relationship_id)
    objectives = tuple(
        replace(item, prerequisites=tuple(sorted(prerequisites[item.objective_id])))
        for item in objective_by_entity.values()
    )

    group_entities: dict[str, list[str]] = {}
    group_title: dict[str, str] = {}
    for entity_id in objective_by_entity:
        entity = entity_by_id[entity_id]
        group_id, title, _ = _KIND_GROUPS[entity.kind]
        group_entities.setdefault(group_id, []).append(entity_id)
        group_title[group_id] = title

    topics: list[Topic] = []
    modules: list[Module] = []
    group_order = {item: index for index, item in enumerate(_MODULE_ORDER)}
    for group_id in sorted(group_entities, key=lambda item: group_order[item]):
        entity_ids = sorted(group_entities[group_id])
        objective_ids = tuple(
            objective_by_entity[item].objective_id for item in entity_ids
        )
        required_ids = tuple(
            objective_id
            for objective_id in objective_ids
            if next(
                item for item in objectives if item.objective_id == objective_id
            ).importance
            == ObjectiveImportance.REQUIRED
        )
        optional_ids = tuple(
            objective_id
            for objective_id in objective_ids
            if objective_id not in required_ids
        )
        topics.append(
            Topic(
                topic_id=f"topic-{group_id}",
                title=group_title[group_id],
                description=(
                    "Knowledge-model entities classified in the "
                    f"{group_title[group_id]} area."
                ),
                objective_ids=objective_ids,
            )
        )
        modules.append(
            Module(
                module_id=f"module-{group_id}",
                title=group_title[group_id],
                description=(
                    f"Objectives traceable to the {group_title[group_id]} portion of "
                    "the canonical knowledge model."
                ),
                topic_ids=(f"topic-{group_id}",),
                objective_ids=objective_ids,
                required_objective_ids=required_ids,
                optional_objective_ids=optional_ids,
                order_hint=group_order[group_id],
                supporting_materials=_module_sources(
                    knowledge,
                    (
                        reference
                        for obj_id in objective_ids
                        for objective in objectives
                        if objective.objective_id == obj_id
                        for reference in objective.knowledge_refs
                    ),
                ),
            )
        )

    ordered_modules = tuple(item.module_id for item in modules)
    graph = {item.objective_id: item.prerequisites for item in objectives}
    try:
        all_objective_ids = tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise InvalidInputError(
            "Knowledge learning prerequisites contain a cycle."
        ) from exc
    required_ids = tuple(
        item.objective_id
        for item in objectives
        if item.importance == ObjectiveImportance.REQUIRED
    )
    optional_ids = tuple(
        item.objective_id
        for item in objectives
        if item.importance != ObjectiveImportance.REQUIRED
    )
    mode_label = _mode_description(request.learning_mode)
    paths = [
        LearningPath(
            path_id=f"path-{request.language_id}-{_slug(request.language_version)}-all",
            title=(
                f"{knowledge.language.name} {request.language_version} "
                "complete modeled scope"
            ),
            description=(
                f"{mode_label} across the evidence-backed knowledge entities "
                "selected for this curriculum. Module order is a recommendation, "
                "not a set of mandatory prerequisites."
            ),
            learning_mode=request.learning_mode,
            proficiency_target=request.proficiency_target,
            module_ids=ordered_modules,
            objective_ids=all_objective_ids,
            required_objective_ids=required_ids,
            optional_objective_ids=optional_ids,
        )
    ]
    core_selected = {
        item.objective_id
        for item in objectives
        if item.knowledge_refs[0].entity_kind not in {"library_package", "api"}
    }
    core_selected = _prerequisite_closure(core_selected, graph)
    core_objectives = tuple(item for item in all_objective_ids if item in core_selected)
    core_modules = tuple(
        module.module_id
        for module in modules
        if set(module.objective_ids) & core_selected
    )
    if core_objectives:
        paths.append(
            LearningPath(
                path_id=f"path-{request.language_id}-{_slug(request.language_version)}-core",
                title=f"{knowledge.language.name} language core",
                description=(
                    "A path through language entities without requiring "
                    "standard-library "
                    "package overviews or copying any shared module content."
                ),
                learning_mode=request.learning_mode,
                proficiency_target=request.proficiency_target,
                module_ids=core_modules,
                objective_ids=core_objectives,
                required_objective_ids=tuple(
                    item for item in core_objectives if item in required_ids
                ),
                optional_objective_ids=tuple(
                    item for item in core_objectives if item in optional_ids
                ),
            )
        )
    for concept_id, concept in sorted(
        (
            (entity_id, entity_by_id[entity_id])
            for entity_id in objective_by_entity
            if entity_by_id[entity_id].kind == EntityKind.CONCEPT
        ),
        key=lambda item: item[0],
    ):
        related_entities = {
            relation.source_id
            for relation in knowledge.relationships
            if relation.target_id == concept_id
        } | {
            relation.target_id
            for relation in knowledge.relationships
            if relation.source_id == concept_id
        }
        selected = sorted({concept_id, *related_entities} & set(objective_by_entity))
        if len(selected) < 2:
            continue
        selected_ids = {objective_by_entity[item].objective_id for item in selected}
        selected_ids = _prerequisite_closure(selected_ids, graph)
        selected_objectives = tuple(
            item for item in all_objective_ids if item in selected_ids
        )
        selected_modules = tuple(
            item.module_id
            for item in modules
            if any(
                objective_id in item.objective_ids
                for objective_id in selected_objectives
            )
        )
        paths.append(
            LearningPath(
                path_id=f"path-{request.language_id}-{_slug(request.language_version)}-{_slug(concept_id.removeprefix('concept-'))}",
                title=f"{concept.name} specialization",
                description=(
                    "A focused alternative that reuses objectives linked to this "
                    "shared concept; it does not duplicate curriculum content."
                ),
                learning_mode=request.learning_mode,
                proficiency_target=request.proficiency_target,
                module_ids=selected_modules,
                objective_ids=selected_objectives,
                required_objective_ids=tuple(
                    item for item in selected_objectives if item in required_ids
                ),
                optional_objective_ids=tuple(
                    item for item in selected_objectives if item in optional_ids
                ),
            )
        )

    gaps = list(knowledge.scope.limitations)
    gaps.append(
        "Objective wording and proficiency classifications are provisional and "
        "require educational review; modes do not personalize the content."
    )
    if unknown_ids:
        gaps.append(
            f"{len(unknown_ids)} knowledge entities have unknown state in "
            f"{request.language_version} and are excluded."
        )
    if not knowledge.examples:
        gaps.append("The knowledge model contains no validated examples.")
    if any(item.source_type.value == "unknown" for item in knowledge.evidence):
        gaps.append("Some knowledge evidence has unknown source classification.")
    if request.learning_mode == LearningMode.VERSION_UPGRADE and not changed_ids:
        gaps.append(
            "The knowledge model records no changes for this version interval; "
            "upgrade coverage cannot be established."
        )
    if changed_ids:
        excluded_changes = sorted(changed_ids - set(objective_by_entity))
        if excluded_changes:
            gaps.append(
                "Changed entities not represented in this proposal: "
                + ", ".join(excluded_changes)
            )
    return Curriculum(
        curriculum_id=f"{request.language_id}-{_slug(request.language_version)}-curriculum",
        name=f"{knowledge.language.name} {request.language_version} curriculum",
        description=(
            f"A {request.proficiency_target.value}-targeted, {mode_label.lower()} "
            f"curriculum limited to evidence-backed {knowledge.language.name} "
            f"knowledge for {request.language_version}."
        ),
        curriculum_version=curriculum_version,
        status=CurriculumStatus.GENERATED,
        language_id=request.language_id,
        language_version=request.language_version,
        source_language_version=request.source_language_version,
        audience=request.audience,
        proficiency_target=request.proficiency_target,
        learning_mode=request.learning_mode,
        scope_declaration=(
            "Knowledge-model entities with an exact non-unknown, non-removed "
            "version state, a supported assertion status, and traceable evidence."
        ),
        included_categories=request.included_categories,
        excluded_categories=request.excluded_categories,
        study_time_minutes=request.study_time_minutes,
        knowledge_model_schema_version=knowledge.schema_version,
        knowledge_model_metadata_version=knowledge.language.metadata_version,
        knowledge_model_fingerprint=fingerprint,
        knowledge_snapshot_ref=fingerprint,
        generator_version=__version__,
        created_at=timestamp,
        updated_at=timestamp,
        previous_version=previous_version,
        ai_assisted=False,
        objectives=objectives,
        topics=tuple(topics),
        modules=tuple(modules),
        learning_paths=tuple(paths),
        relationships=tuple(curriculum_relationships),
        covered_entity_ids=tuple(sorted(objective_by_entity)),
        excluded_unknown_entity_ids=unknown_ids,
        unresolved_knowledge_relationships=tuple(sorted(unresolved_relationships)),
        coverage_denominator=len(objective_by_entity),
        coverage_gaps=tuple(gaps),
        license=request.license,
        attribution=request.attribution,
    )


def validate_curriculum(
    curriculum: Curriculum, knowledge: LanguageKnowledge
) -> CurriculumValidationReport:
    errors: list[str] = []
    warnings: list[str] = list(curriculum.coverage_gaps)
    try:
        validate_curriculum_document(cast(dict[str, object], curriculum.to_dict()))
    except ConfigurationError as exc:
        errors.append(str(exc))
    if curriculum.language_id != knowledge.language.language_id:
        errors.append("Curriculum and knowledge model language identifiers differ.")
    try:
        knowledge.version(curriculum.language_version)
        version_known = True
    except InvalidInputError:
        version_known = False
        errors.append(
            f"Knowledge model does not declare {curriculum.language_version!r}."
        )
    knowledge_matches = curriculum.knowledge_model_fingerprint == knowledge_fingerprint(
        knowledge
    )
    if not knowledge_matches:
        warnings.append(
            "Knowledge-model fingerprint differs from the archived generation baseline."
        )
    known_entities = {item.entity_id: item for item in knowledge.entities}
    known_evidence = {item.evidence_id: item for item in knowledge.evidence}
    covered: set[str] = set()
    if curriculum.knowledge_snapshot_ref != curriculum.knowledge_model_fingerprint:
        errors.append("Knowledge snapshot reference does not match the fingerprint.")
    if not curriculum.objectives:
        errors.append("Curriculum has no learning objectives.")
    seen_outcomes: set[str] = set()
    for objective in curriculum.objectives:
        if objective.outcome.casefold() in seen_outcomes:
            warnings.append(
                f"Objective {objective.objective_id!r} duplicates an outcome."
            )
        seen_outcomes.add(objective.outcome.casefold())
        if not objective.outcome or re.search(
            r"\b(understand|know|learn)\b", objective.outcome, re.IGNORECASE
        ):
            warnings.append(
                f"Objective {objective.objective_id!r} may not describe "
                "an observable outcome."
            )
        for reference in objective.knowledge_refs:
            entity = known_entities.get(reference.entity_id)
            if entity is None:
                errors.append(
                    f"Objective {objective.objective_id!r} references missing "
                    f"knowledge entity {reference.entity_id!r}."
                )
                continue
            if reference.entity_kind != entity.kind.value:
                errors.append(f"Knowledge kind mismatch for {entity.entity_id!r}.")
            if reference.assertion_status != entity.assertion_status.value:
                errors.append(
                    f"Knowledge assertion status mismatch for {entity.entity_id!r}."
                )
            valid_refs = {
                item.evidence_id
                for item in knowledge.evidence_for_entity(entity.entity_id)
            }
            if not set(reference.evidence_ids) <= valid_refs:
                errors.append(
                    f"Objective {objective.objective_id!r} cites evidence not "
                    f"linked to {entity.entity_id!r}."
                )
            if not _usable(knowledge, entity.assertion_status, entity.evidence_refs):
                errors.append(f"Knowledge entity {entity.entity_id!r} is not verified.")
            try:
                version_state = next(
                    item
                    for item in entity.versions
                    if item.version_id == curriculum.language_version
                )
                current_state = version_state.state.value
            except StopIteration:
                current_state = VersionState.UNKNOWN.value
            if current_state == VersionState.ABSENT.value:
                errors.append(
                    f"Knowledge entity {entity.entity_id!r} is absent in "
                    f"{curriculum.language_version}."
                )
            elif current_state in {
                VersionState.UNKNOWN.value,
                VersionState.REMOVED.value,
            }:
                errors.append(
                    f"Knowledge entity {entity.entity_id!r} is not version-verified "
                    f"for {curriculum.language_version}."
                )
            elif current_state != reference.version_state:
                errors.append(
                    f"Knowledge state changed for {entity.entity_id!r}: "
                    f"{reference.version_state} -> {current_state}."
                )
            elif current_state in {
                VersionState.DEPRECATED.value,
                VersionState.EXPERIMENTAL.value,
                VersionState.IMPLEMENTATION_SPECIFIC.value,
            }:
                warnings.append(
                    f"Knowledge entity {entity.entity_id!r} is {current_state}."
                )
            missing_evidence = set(reference.evidence_ids) - known_evidence.keys()
            if missing_evidence:
                errors.append(
                    f"Objective {objective.objective_id!r} references "
                    "missing evidence: "
                    f"{', '.join(sorted(missing_evidence))}."
                )
            unsupported_evidence = [
                evidence_id
                for evidence_id in reference.evidence_ids
                if evidence_id in known_evidence
                and known_evidence[evidence_id].source_type.value
                not in _SUPPORTED_EVIDENCE
            ]
            if unsupported_evidence:
                errors.append(
                    f"Objective {objective.objective_id!r} has non-authoritative or "
                    f"unverified evidence: {', '.join(sorted(unsupported_evidence))}."
                )
            covered.add(reference.entity_id)
    expected = {
        entity.entity_id
        for entity, state in (
            knowledge.entities_at(curriculum.language_version) if version_known else ()
        )
        if state not in _UNAVAILABLE
        and _usable(knowledge, entity.assertion_status, entity.evidence_refs)
        and _matches_categories(
            entity.category,
            entity.kind.value,
            curriculum.included_categories,
            curriculum.excluded_categories,
        )
        and _has_citable_evidence(knowledge, entity.evidence_refs)
    }
    if curriculum.learning_mode == LearningMode.VERSION_UPGRADE:
        if curriculum.source_language_version is None:
            errors.append("Version-upgrade curriculum has no source version.")
            expected = set()
        else:
            try:
                changes = knowledge.changes_between(
                    curriculum.source_language_version, curriculum.language_version
                )
                expected &= {item.affected_entity for item in changes}
            except InvalidInputError as exc:
                errors.append(str(exc))
                expected = set()
    missing = tuple(sorted(expected - covered))
    if missing:
        warnings.append(
            f"{len(missing)} evidence-backed entities in the declared scope "
            "are not represented."
        )
    if curriculum.knowledge_model_schema_version != knowledge.schema_version:
        warnings.append("Knowledge-model schema version differs from the baseline.")
    reachable = {
        objective_id
        for path in curriculum.learning_paths
        for objective_id in path.objective_ids
    }
    unreachable = {
        objective.objective_id for objective in curriculum.objectives
    } - reachable
    if unreachable:
        errors.append(
            "Objectives absent from all learning paths: "
            f"{', '.join(sorted(unreachable))}."
        )
    for path in curriculum.learning_paths:
        path_ids = set(path.objective_ids)
        for objective in curriculum.objectives:
            if (
                objective.objective_id in path_ids
                and not set(objective.prerequisites) <= path_ids
            ):
                errors.append(
                    f"Path {path.path_id!r} omits mandatory prerequisites for "
                    f"{objective.objective_id!r}."
                )
    for relation in curriculum.relationships:
        if (
            relation.relationship_type == CurriculumRelationshipType.REQUIRES
            and not relation.justification.strip()
        ):
            errors.append(
                f"Prerequisite {relation.relationship_id!r} lacks justification."
            )
        if set(relation.evidence_ids) - known_evidence.keys():
            errors.append(
                f"Relationship {relation.relationship_id!r} cites missing evidence."
            )
        if (
            relation.knowledge_relationship_ref
            and relation.knowledge_relationship_ref
            not in {
                _knowledge_relationship_id(item) for item in knowledge.relationships
            }
        ):
            errors.append(
                f"Relationship {relation.relationship_id!r} references "
                "missing knowledge relationship."
            )
    if (
        curriculum.status
        in {
            CurriculumStatus.DRAFT,
            CurriculumStatus.GENERATED,
            CurriculumStatus.UNDER_REVIEW,
        }
        or curriculum.ai_assisted
    ):
        warnings.append("Curriculum requires human review before approval.")
    if not curriculum.license:
        warnings.append("No curriculum license is declared.")
    if errors:
        status = "invalid"
    elif missing:
        status = "incomplete"
    elif warnings:
        status = "valid_with_warnings"
    else:
        status = "valid"
    return CurriculumValidationReport(
        status=status,
        errors=tuple(dict.fromkeys(errors)),
        warnings=tuple(dict.fromkeys(warnings)),
        covered_entity_ids=tuple(sorted(covered)),
        missing_entity_ids=missing,
        denominator=len(expected),
        excluded_unknown_entity_ids=curriculum.excluded_unknown_entity_ids,
        knowledge_fingerprint_matches=knowledge_matches,
    )


def _matches_categories(
    category: str | None,
    kind: str,
    included: tuple[str, ...],
    excluded: tuple[str, ...],
) -> bool:
    labels = {kind}
    if category:
        labels.add(category)
    return (not included or bool(labels & set(included))) and not (
        labels & set(excluded)
    )


def _prerequisite_closure(
    selected: set[str], graph: dict[str, tuple[str, ...]]
) -> set[str]:
    result = set(selected)
    pending = list(selected)
    while pending:
        for prerequisite in graph[pending.pop()]:
            if prerequisite not in result:
                result.add(prerequisite)
                pending.append(prerequisite)
    return result


def _usable(
    knowledge: LanguageKnowledge,
    status: AssertionStatus,
    evidence_ids: tuple[str, ...],
) -> bool:
    """Whether a claim may be taught (C-014).

    Documented, observed, and behaviorally verified claims may be taught, and
    so may an inferred claim that cites a secondary source. An inferred claim
    with only official evidence is the author's own inference, and AI
    interpretations are never a source.
    """
    if status in _SUPPORTED_ASSERTIONS:
        return True
    if status != AssertionStatus.INFERRED:
        return False
    evidence = {item.evidence_id: item for item in knowledge.evidence}
    return any(
        evidence_id in evidence
        and evidence[evidence_id].source_type.value == "secondary_source"
        for evidence_id in evidence_ids
    )


def _has_citable_evidence(
    knowledge: LanguageKnowledge, evidence_ids: tuple[str, ...]
) -> bool:
    evidence = {item.evidence_id: item for item in knowledge.evidence}
    return any(
        evidence_id in evidence
        and evidence[evidence_id].source_type.value in _SUPPORTED_EVIDENCE
        for evidence_id in evidence_ids
    )


def _evidence_ids_for_entity(
    knowledge: LanguageKnowledge, entity_id: str
) -> tuple[str, ...]:
    return tuple(
        sorted(
            item.evidence_id
            for item in knowledge.evidence_for_entity(entity_id)
            if item.source_type.value in _SUPPORTED_EVIDENCE
        )
    )


def _module_sources(
    knowledge: LanguageKnowledge, references: Iterable[KnowledgeReference]
) -> tuple[str, ...]:
    evidence_by_id = {item.evidence_id: item for item in knowledge.evidence}
    urls = {
        evidence_by_id[item].source_url
        for reference in references
        for item in reference.evidence_ids
        if item in evidence_by_id and evidence_by_id[item].source_url
    }
    return tuple(sorted(cast(set[str], urls)))


def _objective_classification(
    kind: EntityKind, category: str | None
) -> tuple[ObjectiveDimension, ScopeClassification]:
    if kind == EntityKind.CONCEPT:
        return (
            ObjectiveDimension.CONCEPTUAL,
            ScopeClassification.SHARED_PROGRAMMING,
        )
    if kind in {EntityKind.LIBRARY_PACKAGE, EntityKind.API}:
        return (
            ObjectiveDimension.APPLICATION,
            ScopeClassification.ECOSYSTEM,
        )
    if kind == EntityKind.TOOLCHAIN:
        return (
            ObjectiveDimension.TOOLCHAIN,
            ScopeClassification.TOOLING,
        )
    if kind == EntityKind.SYNTAX:
        return (
            ObjectiveDimension.MECHANICS,
            ScopeClassification.LANGUAGE_SPECIFIC,
        )
    if kind in {EntityKind.SEMANTIC, EntityKind.TYPE}:
        return (
            ObjectiveDimension.CONCEPTUAL,
            ScopeClassification.LANGUAGE_SPECIFIC,
        )
    if category == "concurrency":
        return (
            ObjectiveDimension.IMPLEMENTATION,
            ScopeClassification.LANGUAGE_SPECIFIC,
        )
    if category == "error_handling":
        return (
            ObjectiveDimension.APPLICATION,
            ScopeClassification.LANGUAGE_SPECIFIC,
        )
    return (
        ObjectiveDimension.MECHANICS,
        ScopeClassification.LANGUAGE_SPECIFIC,
    )


def _objective_outcome(kind: EntityKind, name: str, language: str) -> str:
    # Templates are a conservative draft for human review (FEATURE-031). They
    # avoid internal jargon and pronouns whose number depends on the name.
    prose = _prose_name(name)
    if kind == EntityKind.CONCEPT:
        return (
            f"Explain {prose} as a general programming idea and show how "
            f"{language} code expresses it."
        )
    if kind in {EntityKind.LIBRARY_PACKAGE, EntityKind.API}:
        return (
            f"Describe the documented role of {name} and identify a situation "
            "where that role is relevant."
        )
    if kind == EntityKind.TOOLCHAIN:
        return (
            f"Use {name} on a {language} module and explain what the tool does, "
            "as documented."
        )
    if kind == EntityKind.SYNTAX:
        return f"Write {prose} in {language} source and explain the role of each part."
    if kind == EntityKind.SEMANTIC:
        return f"Explain the documented {language} rule for {prose} using an example."
    if kind == EntityKind.TYPE:
        return (
            f"Declare and use {_plural(prose)} in {language} code and explain "
            "their documented behavior."
        )
    return (
        f"Write {language} code that uses {prose} and explain the documented "
        "behavior it relies on."
    )


def _prose_name(name: str) -> str:
    """Lower-case a capitalized name so it reads as a common noun mid-sentence.

    Names that start in lower case are code identifiers (fmt, go vet) and keep
    their spelling, as do names that start with an acronym.
    """
    if name[:1].isupper() and not name[1:2].isupper():
        return name[0].lower() + name[1:]
    return name


def _plural(phrase: str) -> str:
    if phrase.endswith("s"):
        return phrase
    if re.search(r"(x|ch|sh)$", phrase):
        return f"{phrase}es"
    return f"{phrase}s"


def _knowledge_relationship_id(item: KnowledgeRelationship) -> str:
    raw = "|".join(
        (
            item.source_id,
            item.relationship_type.value,
            item.target_id,
            item.basis.value,
            ",".join(item.versions),
        )
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _mode_description(mode: LearningMode) -> str:
    return {
        LearningMode.LEARN_FROM_SCRATCH: "Learn from scratch",
        LearningMode.REFRESHER: "Refresher",
        LearningMode.VERSION_UPGRADE: "Language version upgrade",
        LearningMode.ASSESSMENT_PREPARATION: "Proficiency preparation",
        LearningMode.TARGETED_IMPROVEMENT: "Targeted study",
        LearningMode.ADVANCED_STUDY: "Advanced study",
    }[mode]


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
