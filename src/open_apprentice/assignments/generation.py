"""Deterministic draft generation using the canonical curriculum and LKM."""

from __future__ import annotations

from dataclasses import dataclass

from open_apprentice.competency.models import (
    AssistanceLevel,
    StudentCompetencyProfile,
    Taxonomy,
    validate_taxonomy_against_curriculum,
    validate_taxonomy_against_knowledge,
)
from open_apprentice.curriculum.generation import knowledge_fingerprint
from open_apprentice.curriculum.models import Curriculum
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import LanguageKnowledge, VersionState

from open_apprentice.assignments.models import (
    Assignment,
    AssignmentDifficulty,
    AssignmentType,
    AssignmentStatus,
    Hint,
)
from open_apprentice.environment import utc_now


@dataclass(frozen=True)
class AssignmentRequest:
    objective_id: str
    competency_ids: tuple[str, ...] = ()
    assignment_type: AssignmentType = AssignmentType.GUIDED_EXERCISE
    difficulty: AssignmentDifficulty = AssignmentDifficulty.INTRODUCTORY
    expected_assistance: AssistanceLevel = AssistanceLevel.A2
    estimated_effort_minutes: int | None = None


def generate_assignment(
    curriculum: Curriculum,
    knowledge: LanguageKnowledge,
    profile: StudentCompetencyProfile,
    request: AssignmentRequest,
) -> Assignment:
    """Create an unapproved proposal; it never publishes content or executes code."""
    if curriculum.language_id != knowledge.language.language_id:
        raise InvalidInputError("Curriculum and knowledge language do not match.")
    if curriculum.language_version not in {
        version.version_id for version in knowledge.versions
    }:
        raise InvalidInputError(
            "The curriculum language version is not present in the supplied "
            "Language Knowledge Model."
        )
    if curriculum.knowledge_model_fingerprint != knowledge_fingerprint(knowledge):
        raise InvalidInputError(
            "The supplied Language Knowledge Model does not match the curriculum "
            "snapshot. Load the exact curriculum snapshot before generating."
        )
    validate_taxonomy_against_knowledge(
        _profile_taxonomy(profile), knowledge
    )
    validate_taxonomy_against_curriculum(
        _profile_taxonomy(profile), curriculum
    )
    objective = next(
        (
            item
            for item in curriculum.objectives
            if item.objective_id == request.objective_id
        ),
        None,
    )
    if objective is None:
        raise InvalidInputError(
            f"Objective {request.objective_id!r} is not in this curriculum."
        )
    selected_ids = request.competency_ids or tuple(
        item.competency_id
        for item in profile.competencies
        if objective.objective_id in item.curriculum_objective_ids
    )
    if not selected_ids:
        raise InvalidInputError(
            "No competency is mapped to this objective in the local profile. "
            "Add a reviewed taxonomy mapping before generating an assignment."
        )
    competencies = {item.competency_id: item for item in profile.competencies}
    unknown = set(selected_ids) - competencies.keys()
    if unknown:
        raise InvalidInputError(
            "Unknown competency references: " + ", ".join(sorted(unknown))
        )
    unmatched = [
        item
        for item in selected_ids
        if objective.objective_id not in competencies[item].curriculum_objective_ids
    ]
    if unmatched:
        raise InvalidInputError(
            "Competencies are not mapped to objective "
            f"{objective.objective_id!r}: {', '.join(unmatched)}."
        )
    entity_ids = tuple(
        dict.fromkeys(ref.entity_id for ref in objective.knowledge_refs)
    )
    known_entities = {item.entity_id: item for item in knowledge.entities}
    unknown_entities = set(entity_ids) - known_entities.keys()
    if unknown_entities:
        raise InvalidInputError(
            "Objective references unsupported knowledge entities: "
            + ", ".join(sorted(unknown_entities))
        )
    version_states = {
        item.entity_id: state
        for item, state in knowledge.entities_at(curriculum.language_version)
    }
    unsupported = [
        entity_id
        for entity_id in entity_ids
        if version_states[entity_id] in {VersionState.UNKNOWN, VersionState.REMOVED}
    ]
    if unsupported:
        raise InvalidInputError(
            "Objective uses knowledge entities unavailable for the selected "
            f"version: {', '.join(unsupported)}."
        )
    title = f"{objective.title}: practical exercise"
    assignment_id = (
        f"{curriculum.curriculum_id}-{objective.objective_id.removeprefix('objective-')}"
        f"-{request.assignment_type.value}"
    )
    instructions = _instructions(objective.title, objective.outcome, request)
    deliverables = _deliverables(request.assignment_type)
    criteria = (
        f"Demonstrate the objective: {objective.outcome}",
        "Provide a concise explanation of the approach and one limitation or "
        "trade-off.",
    )
    verification = (
        "Learner reports how the deliverable was checked; no execution is "
        "performed by this subsystem.",
    )
    effort = request.estimated_effort_minutes or objective.estimated_minutes
    return Assignment(
        assignment_id=assignment_id,
        title=title,
        description=objective.outcome,
        assignment_type=request.assignment_type,
        difficulty=request.difficulty,
        language_id=curriculum.language_id,
        language_version=curriculum.language_version,
        curriculum_id=curriculum.curriculum_id,
        curriculum_version=curriculum.curriculum_version,
        objective_ids=(objective.objective_id,),
        competency_ids=tuple(selected_ids),
        knowledge_entity_ids=entity_ids,
        prerequisites=objective.prerequisites,
        expected_proficiency=objective.proficiency_level.value,
        expected_assistance=request.expected_assistance,
        instructions=instructions,
        constraints=(
            "Do not include credentials or private learner data in submitted work.",
            "Work in the assignment workspace; existing project files are not changed.",
        ),
        deliverables=deliverables,
        acceptance_criteria=criteria,
        verification_requirements=verification,
        estimated_effort_minutes=effort,
        version="1.0.0",
        created_at=utc_now(),
        source=(
            f"curriculum:{curriculum.curriculum_id}@{curriculum.curriculum_version}"
        ),
        knowledge_fingerprint=curriculum.knowledge_model_fingerprint,
        competency_taxonomy_version=profile.taxonomy_version,
        hints=_hints(objective.title),
        status=AssignmentStatus.DRAFT,
        license=curriculum.license,
        attribution=curriculum.attribution,
    )


def _profile_taxonomy(profile: StudentCompetencyProfile) -> Taxonomy:
    return Taxonomy(
        taxonomy_version=profile.taxonomy_version,
        competencies=profile.competencies,
        relationships=profile.relationships,
    )


def _instructions(
    title: str, outcome: str, request: AssignmentRequest
) -> tuple[str, ...]:
    shared = (
        f"Your learning objective is {title}.",
        f"Work toward this outcome: {outcome}",
        "Before coding, write down what the inputs, expected result, and important "
        "edge case are.",
        "Implement and check your own approach. Explain one decision in your "
        "submission; no complete solution is supplied.",
    )
    if request.assignment_type == AssignmentType.DEBUGGING_CHALLENGE:
        return shared + (
            "Describe the observed behavior, the likely cause, and how you would "
            "distinguish a syntax, runtime, logic, or test failure.",
        )
    if request.assignment_type == AssignmentType.CODE_REVIEW:
        return shared + (
            "Identify and explain findings; do not replace the implementation "
            "with a rewritten solution.",
        )
    if request.assignment_type in {
        AssignmentType.DESIGN_CHALLENGE,
        AssignmentType.CAPSTONE,
    }:
        return shared + (
            "Compare at least two reasonable approaches and state the trade-offs "
            "before choosing one.",
        )
    return shared


def _deliverables(assignment_type: AssignmentType) -> tuple[str, ...]:
    if assignment_type == AssignmentType.CODE_REVIEW:
        return (
            "A prioritized review note with each finding, its impact, and a "
            "specific rationale.",
            "A short explanation of what additional evidence would confirm the "
            "findings.",
        )
    if assignment_type in {
        AssignmentType.DESIGN_CHALLENGE,
        AssignmentType.CAPSTONE,
    }:
        return (
            "A short design note describing the chosen approach and alternatives.",
            "A learner-authored implementation or explicit implementation plan.",
            "A concise explanation of tests and known limitations.",
        )
    if assignment_type == AssignmentType.DEBUGGING_CHALLENGE:
        return (
            "A diagnosis explaining the failure and its cause.",
            "A corrected learner-authored change and evidence of how it was checked.",
        )
    return (
        "A learner-authored implementation or modification.",
        "A concise explanation of the approach and how it was checked.",
    )


def _hints(title: str) -> tuple[Hint, ...]:
    return (
        Hint(
            AssistanceLevel.A1,
            f"Review the authoritative language reference for the concepts in "
            f"{title}; identify the input and output types.",
        ),
        Hint(
            AssistanceLevel.A2,
            "Break the task into the smallest steps. What should happen for the "
            "simplest valid input?",
        ),
        Hint(
            AssistanceLevel.A3,
            "Trace one concrete example by hand. Compare each intermediate value "
            "with the expected result and locate the first divergence.",
        ),
    )
