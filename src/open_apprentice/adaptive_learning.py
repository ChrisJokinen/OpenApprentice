"""Deterministic, local-first learning path and retention recommendations."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import cast

from open_apprentice.assessment.models import (
    Assessment,
    AssessmentAttempt,
    AssessmentInstance,
    AssessmentOutcome,
    EvidenceReliability,
)
from open_apprentice.assignments.models import (
    Assignment,
    AssignmentDifficulty,
    AssignmentInstance,
    EventType,
)
from open_apprentice.competency.analysis import (
    CompetencyInsight,
    InsightConfidence,
    InsightKind,
    analyze_profile,
)
from open_apprentice.competency.models import (
    AssistanceLevel,
    Competency,
    CompetencyDimension,
    CompetencyEvaluation,
    CompetencyScope,
    EvaluationStatus,
    EvidenceOutcome,
    IndependenceStatus,
    StudentCompetencyProfile,
)
from open_apprentice.curriculum.models import (
    Curriculum,
    LearningObjective,
    ObjectiveDimension,
    ObjectiveImportance,
)
from open_apprentice.curriculum.models import (
    LearningPath as CurriculumLearningPath,
)
from open_apprentice.curriculum.models import (
    ProficiencyLevel as CurriculumProficiencyLevel,
)
from open_apprentice.environment import (
    MODES,
    LocalEnvironment,
    atomic_write,
    safe_child,
    utc_now,
    validate_document,
)
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import JsonValue
from open_apprentice.local import mutation_lock
from open_apprentice.refresher.models import (
    FamiliarityEvidence,
    FamiliaritySource,
    FamiliarityState,
    LearningEvidenceType,
    MigrationPlan,
    TaskStatus,
)


class RecommendationKind(StrEnum):
    NEXT_OBJECTIVE = "next_objective"
    PREREQUISITE_REVIEW = "prerequisite_review"
    TARGETED_PRACTICE = "targeted_practice"
    INDEPENDENT_PRACTICE = "independent_practice"
    DIAGNOSTIC_ASSESSMENT = "diagnostic_assessment"
    RETENTION_EXERCISE = "retention_exercise"
    VERSION_MIGRATION = "version_migration"
    OPTIONAL_TOPIC = "optional_topic"


class RecommendationPriority(StrEnum):
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class RecommendationStatus(StrEnum):
    PROPOSED = "proposed"
    AVAILABLE = "available"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    DEFERRED = "deferred"
    COMPLETED = "completed"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


class ActivityState(StrEnum):
    READY = "ready"
    BLOCKED = "blocked"
    DEMONSTRATED = "demonstrated"
    OPTIONAL = "optional"


class RetentionStatus(StrEnum):
    NOT_SCHEDULED = "not_scheduled"
    SCHEDULED = "scheduled"
    DUE = "due"
    OVERDUE = "overdue"
    COMPLETED = "completed"
    REASSESSMENT_REQUIRED = "reassessment_required"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    DEFERRED = "deferred"


class RetentionOutcome(StrEnum):
    RECALLED = "successfully_recalled"
    APPLIED = "successfully_applied"
    REFERENCE_ASSISTED = "recalled_with_reference_assistance"
    HINT_ASSISTED = "recalled_with_hints"
    GUIDED = "required_guided_assistance"
    UNABLE = "unable_to_demonstrate"
    INSUFFICIENT = "insufficient_evidence"


@dataclass(frozen=True)
class AdaptiveLearningPolicy:
    """Explicit, adjustable thresholds; defaults are operational, not validated."""

    policy_id: str = "deterministic-v1"
    review_intervals_days: tuple[int, ...] = (1, 3, 7, 14, 30, 60)
    minimum_confidence: str = "moderate"
    minimum_evaluation_statuses: tuple[EvaluationStatus, ...] = (
        EvaluationStatus.VERIFIED,
        EvaluationStatus.HUMAN_REVIEWED,
    )
    maximum_assistance_for_independence: AssistanceLevel = AssistanceLevel.A1
    recommendation_ttl_days: int = 30
    # ADR 0025, Q-053: experimentation defaults, not validated thresholds.
    difficulty_passes_to_step_up: int = 2
    difficulty_failures_to_step_down: int = 2
    substantial_assistance: AssistanceLevel = AssistanceLevel.A2

    def __post_init__(self) -> None:
        if not self.policy_id.strip():
            raise InvalidInputError("policy_id must not be empty.")
        if not self.review_intervals_days or any(
            interval < 1 for interval in self.review_intervals_days
        ):
            raise InvalidInputError("Retention intervals must be positive.")
        if tuple(sorted(set(self.review_intervals_days))) != self.review_intervals_days:
            raise InvalidInputError("Retention intervals must be unique and ascending.")
        if self.minimum_confidence not in {"low", "moderate", "high"}:
            raise InvalidInputError("Unsupported minimum confidence.")
        if self.recommendation_ttl_days < 1:
            raise InvalidInputError("Recommendation expiry must be positive.")
        if (
            self.difficulty_passes_to_step_up < 1
            or self.difficulty_failures_to_step_down < 1
        ):
            raise InvalidInputError("Difficulty thresholds must be positive.")


@dataclass(frozen=True)
class PathActivity:
    objective_id: str
    state: ActivityState
    required: bool
    prerequisite_ids: tuple[str, ...]
    competency_ids: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    explanation: str


@dataclass(frozen=True)
class LearningPath:
    path_id: str
    learner_reference: str
    curriculum_id: str
    curriculum_version: str
    source_path_id: str
    language_id: str
    language_version: str
    activities: tuple[PathActivity, ...]
    current_position: int | None
    completed: bool
    reasons: tuple[str, ...]
    created_at: str
    updated_at: str
    schema_version: int = 1
    # Added by FEATURE-026; a path stored before it reads as None.
    learning_mode: str | None = None


@dataclass(frozen=True)
class LearningRecommendation:
    recommendation_id: str
    learner_reference: str
    kind: RecommendationKind
    objective_id: str
    activity_reference: str
    competency_ids: tuple[str, ...]
    objective_ids: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    explanation: str
    priority: RecommendationPriority
    confidence: InsightConfidence
    prerequisite_ids: tuple[str, ...]
    estimated_effort_minutes: int | None
    required: bool
    expires_at: str
    review_condition: str
    status: RecommendationStatus
    created_at: str
    schema_version: int = 1
    # ADR 0025: optional additions; older records read without them.
    recommended_difficulty: str | None = None
    difficulty_reason: str | None = None
    difficulty_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class AdaptationDecision:
    decision_id: str
    learner_reference: str
    previous_path_id: str | None
    new_path_id: str
    trigger_evidence_refs: tuple[str, ...]
    policy_id: str
    explanation: str
    confidence: InsightConfidence
    automatic: bool
    learner_approved: bool
    human_review_required: bool
    decided_at: str
    schema_version: int = 1


@dataclass(frozen=True)
class RetentionReview:
    review_id: str
    outcome: RetentionOutcome
    occurred_at: str
    evidence_refs: tuple[str, ...]
    assistance: AssistanceLevel | None
    confidence: InsightConfidence


@dataclass(frozen=True)
class RetentionRecord:
    retention_id: str
    learner_reference: str
    competency_id: str
    concept_reference: str
    original_evidence_refs: tuple[str, ...]
    language_id: str | None
    language_version: str | None
    last_demonstrated_at: str
    reviews: tuple[RetentionReview, ...]
    next_review_at: str | None
    confidence: InsightConfidence
    status: RetentionStatus
    explanation: str
    schema_version: int = 1


class InterventionStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


class InterventionRequirement(StrEnum):
    PASSING_RESULT = "passing_result"
    INDEPENDENT_PASS = "independent_pass"
    OBJECTIVE_DEMONSTRATED = "objective_demonstrated"


@dataclass(frozen=True)
class LearningIntervention:
    intervention_id: str
    target_gap: str
    intended_outcome: str
    selected_activity_reference: str
    evidence_requirements: tuple[str, ...]
    result_refs: tuple[str, ...] = ()
    schema_version: int = 1
    # ADR 0025: who accepted what, and how it closes.
    learner_reference: str = ""
    recommendation_id: str = ""
    objective_id: str = ""
    competency_ids: tuple[str, ...] = ()
    requirement: InterventionRequirement = InterventionRequirement.PASSING_RESULT
    status: InterventionStatus = InterventionStatus.OPEN
    created_at: str = ""
    closed_at: str | None = None


@dataclass(frozen=True)
class LearningState:
    learner_reference: str
    curriculum_id: str
    curriculum_version: str
    language_id: str
    language_version: str
    current_objective_ids: tuple[str, ...]
    current_path: LearningPath
    demonstrated_competency_ids: tuple[str, ...]
    competency_gaps: tuple[CompetencyInsight, ...]
    prerequisite_gaps: tuple[str, ...]
    recommendations: tuple[LearningRecommendation, ...]
    adaptation_decisions: tuple[AdaptationDecision, ...]
    retention_records: tuple[RetentionRecord, ...]
    assessment_refs: tuple[str, ...]
    assignment_refs: tuple[str, ...]
    updated_at: str
    schema_version: int = 1
    interventions: tuple[LearningIntervention, ...] = ()


def intervention_from_dict(raw: dict[str, object]) -> LearningIntervention:
    return LearningIntervention(
        intervention_id=_string(raw, "intervention_id"),
        target_gap=_string(raw, "target_gap"),
        intended_outcome=_string(raw, "intended_outcome"),
        selected_activity_reference=_string(raw, "selected_activity_reference"),
        evidence_requirements=_string_tuple(raw, "evidence_requirements"),
        result_refs=_string_tuple(raw, "result_refs"),
        schema_version=cast(int, raw["schema_version"]),
        learner_reference=_string(raw, "learner_reference"),
        recommendation_id=_string(raw, "recommendation_id"),
        objective_id=_string(raw, "objective_id"),
        competency_ids=_string_tuple(raw, "competency_ids"),
        requirement=InterventionRequirement(_string(raw, "requirement")),
        status=InterventionStatus(_string(raw, "status")),
        created_at=_string(raw, "created_at"),
        closed_at=cast(str | None, raw.get("closed_at")),
    )


def learning_path_from_dict(raw: dict[str, object]) -> LearningPath:
    return LearningPath(
        path_id=_string(raw, "path_id"),
        learner_reference=_string(raw, "learner_reference"),
        curriculum_id=_string(raw, "curriculum_id"),
        curriculum_version=_string(raw, "curriculum_version"),
        source_path_id=_string(raw, "source_path_id"),
        language_id=_string(raw, "language_id"),
        language_version=_string(raw, "language_version"),
        activities=tuple(
            PathActivity(
                objective_id=_string(item, "objective_id"),
                state=ActivityState(_string(item, "state")),
                required=cast(bool, item["required"]),
                prerequisite_ids=_string_tuple(item, "prerequisite_ids"),
                competency_ids=_string_tuple(item, "competency_ids"),
                evidence_refs=_string_tuple(item, "evidence_refs"),
                explanation=_string(item, "explanation"),
            )
            for item in _object_tuple(raw, "activities")
        ),
        current_position=cast(int | None, raw["current_position"]),
        completed=cast(bool, raw["completed"]),
        reasons=_string_tuple(raw, "reasons"),
        created_at=_string(raw, "created_at"),
        updated_at=_string(raw, "updated_at"),
        schema_version=cast(int, raw["schema_version"]),
        learning_mode=cast(str | None, raw.get("learning_mode")),
    )


def retention_record_from_dict(raw: dict[str, object]) -> RetentionRecord:
    reviews: list[RetentionReview] = []
    for item in _object_tuple(raw, "reviews"):
        assistance = item["assistance"]
        reviews.append(
            RetentionReview(
                review_id=_string(item, "review_id"),
                outcome=RetentionOutcome(_string(item, "outcome")),
                occurred_at=_string(item, "occurred_at"),
                evidence_refs=_string_tuple(item, "evidence_refs"),
                assistance=(
                    AssistanceLevel(cast(str, assistance))
                    if assistance is not None
                    else None
                ),
                confidence=InsightConfidence(_string(item, "confidence")),
            )
        )
    return RetentionRecord(
        retention_id=_string(raw, "retention_id"),
        learner_reference=_string(raw, "learner_reference"),
        competency_id=_string(raw, "competency_id"),
        concept_reference=_string(raw, "concept_reference"),
        original_evidence_refs=_string_tuple(raw, "original_evidence_refs"),
        language_id=cast(str | None, raw["language_id"]),
        language_version=cast(str | None, raw["language_version"]),
        last_demonstrated_at=_string(raw, "last_demonstrated_at"),
        reviews=tuple(reviews),
        next_review_at=cast(str | None, raw["next_review_at"]),
        confidence=InsightConfidence(_string(raw, "confidence")),
        status=RetentionStatus(_string(raw, "status")),
        explanation=_string(raw, "explanation"),
        schema_version=cast(int, raw["schema_version"]),
    )


def build_learning_state(
    profile: StudentCompetencyProfile,
    curriculum: Curriculum,
    *,
    curriculum_path_id: str | None = None,
    assignments: tuple[tuple[Assignment, AssignmentInstance], ...] = (),
    assessments: tuple[tuple[Assessment, AssessmentInstance], ...] = (),
    previous_path: LearningPath | None = None,
    previous_retention: tuple[RetentionRecord, ...] = (),
    policy: AdaptiveLearningPolicy = AdaptiveLearningPolicy(),
    now: str | None = None,
    learning_mode: str | None = None,
    migration_plan: MigrationPlan | None = None,
    interventions: tuple[LearningIntervention, ...] = (),
) -> LearningState:
    """Derive a learner path and recommendations without changing proficiency.

    `learning_mode` (FEATURE-026, Q-047) shapes the path; for
    version_upgrade, `migration_plan` puts objectives with open tasks first.
    """
    timestamp = now or utc_now()
    _require_timestamp(timestamp)
    if learning_mode is not None and learning_mode not in MODES:
        raise InvalidInputError(f"Unknown learning mode {learning_mode!r}.")
    if curriculum.status.value not in {"approved", "published"}:
        raise InvalidInputError(
            "Adaptive learning requires an approved or published curriculum."
        )
    if curriculum.language_id == "":
        raise InvalidInputError("Curriculum language_id must not be empty.")
    if curriculum_path_id is None:
        if not curriculum.learning_paths:
            raise InvalidInputError("Curriculum contains no learning paths.")
        selected_path: CurriculumLearningPath | None = curriculum.learning_paths[0]
    else:
        selected_path = next(
            (
                item
                for item in curriculum.learning_paths
                if item.path_id == curriculum_path_id
            ),
            None,
        )
        if selected_path is None:
            raise InvalidInputError(
                f"Curriculum path {curriculum_path_id!r} was not found."
            )
    if selected_path is None:
        raise InvalidInputError("Curriculum path could not be resolved.")

    objectives = {item.objective_id: item for item in curriculum.objectives}
    objective_ids = selected_path.objective_ids
    if any(item not in objectives for item in objective_ids):
        raise InvalidInputError("Curriculum path contains an unknown objective.")
    competencies = {item.competency_id: item for item in profile.competencies}
    evaluations = _latest_evaluations(profile)
    mapped = _objective_competencies(profile.competencies, objective_ids)
    insights = analyze_profile(profile)
    insight_by_competency: dict[str, list[CompetencyInsight]] = {}
    for insight in insights:
        insight_by_competency.setdefault(insight.competency_id, []).append(insight)

    completed: dict[str, bool] = {}
    objective_evidence: dict[str, tuple[str, ...]] = {}
    for objective_id in objective_ids:
        objective = objectives[objective_id]
        objective_competencies = mapped[objective_id]
        evidence_refs: list[str] = []
        is_demonstrated = bool(objective_competencies)
        for competency in objective_competencies:
            dimension = _objective_dimension(objective.dimension, competency)
            evaluation = evaluations.get((competency.competency_id, dimension))
            if evaluation is None or not _evaluation_qualifies(
                profile, competency, evaluation, curriculum, policy
            ):
                is_demonstrated = False
                continue
            evidence_refs.extend(evaluation.evidence_ids)
        completed[objective_id] = is_demonstrated
        objective_evidence[objective_id] = tuple(dict.fromkeys(evidence_refs))

    activities: list[PathActivity] = []
    prerequisite_gaps: list[str] = []
    for objective_id in objective_ids:
        objective = objectives[objective_id]
        missing_prerequisites = tuple(
            prereq
            for prereq in objective.prerequisites
            if prereq not in completed or not completed[prereq]
        )
        required = (
            objective_id in selected_path.required_objective_ids
            and objective.importance
            not in {ObjectiveImportance.OPTIONAL, ObjectiveImportance.ELECTIVE}
        )
        if completed[objective_id]:
            activity_state = ActivityState.DEMONSTRATED
            explanation = (
                "Existing competency evaluations meet the configured evidence "
                "policy for this objective."
            )
        elif missing_prerequisites and required:
            activity_state = ActivityState.BLOCKED
            prerequisite_gaps.extend(missing_prerequisites)
            explanation = (
                "A required curriculum prerequisite lacks sufficient demonstrated "
                "evidence; review it before advancing."
            )
        elif not required:
            activity_state = ActivityState.OPTIONAL
            explanation = "This objective is optional in the selected curriculum path."
        else:
            activity_state = ActivityState.READY
            explanation = "This is the next required objective with prerequisites met."
        activities.append(
            PathActivity(
                objective_id=objective_id,
                state=activity_state,
                required=required,
                prerequisite_ids=objective.prerequisites,
                competency_ids=tuple(
                    item.competency_id for item in mapped[objective_id]
                ),
                evidence_refs=objective_evidence[objective_id],
                explanation=explanation,
            )
        )

    activities, mode_reasons = _shape_for_mode(
        activities,
        learning_mode,
        objectives=objectives,
        insights=insights,
        migration_plan=migration_plan,
        curriculum=curriculum,
    )
    next_position = next(
        (
            index
            for index, activity in enumerate(activities)
            if activity.required and activity.state != ActivityState.DEMONSTRATED
        ),
        None,
    )
    current_objectives = (
        (activities[next_position].objective_id,) if next_position is not None else ()
    )
    path_contents = tuple(activities)
    # From scratch shapes nothing, so it is the same path as no mode.
    identity_mode = _identity_mode(learning_mode)
    path_changed = previous_path is None or (
        previous_path.source_path_id != selected_path.path_id
        or previous_path.curriculum_id != curriculum.curriculum_id
        or previous_path.curriculum_version != curriculum.curriculum_version
        or previous_path.language_version != curriculum.language_version
        or previous_path.activities != path_contents
        or previous_path.current_position != next_position
        or _identity_mode(previous_path.learning_mode) != identity_mode
    )
    learning_path = LearningPath(
        # An unchanged path keeps its id. A changed one is a new version that
        # names the path it replaces, so returning to an earlier path (say,
        # mode A, then B, then A) is stored again as the latest proposal.
        path_id=(
            previous_path.path_id
            if previous_path is not None and not path_changed
            else _stable_id(
                "learning-path",
                profile.student_id,
                curriculum.curriculum_id,
                curriculum.curriculum_version,
                selected_path.path_id,
                repr(path_contents),
                *((identity_mode,) if identity_mode else ()),
                *((previous_path.path_id,) if previous_path is not None else ()),
            )
        ),
        learner_reference=profile.student_id,
        curriculum_id=curriculum.curriculum_id,
        curriculum_version=curriculum.curriculum_version,
        source_path_id=selected_path.path_id,
        language_id=curriculum.language_id,
        language_version=curriculum.language_version,
        activities=path_contents,
        current_position=next_position,
        completed=next_position is None,
        reasons=(
            "Order follows the selected curriculum path and its declared "
            "prerequisites; only existing qualifying competency evaluations "
            "mark objectives demonstrated.",
            *mode_reasons,
        ),
        created_at=previous_path.created_at if previous_path else timestamp,
        updated_at=timestamp,
        learning_mode=learning_mode,
    )

    assessments_by_objective: dict[
        str, list[tuple[Assessment, AssessmentInstance]]
    ] = {}
    for assessment, assessment_instance in assessments:
        if assessment_instance.learner_reference != profile.student_id:
            continue
        for objective_id in assessment.plan.curriculum_objective_ids:
            assessments_by_objective.setdefault(objective_id, []).append(
                (assessment, assessment_instance)
            )

    assignments_by_objective: dict[
        str, list[tuple[Assignment, AssignmentInstance]]
    ] = {}
    for assignment, assignment_instance in assignments:
        if assignment_instance.student_id != profile.student_id:
            continue
        for objective_id in assignment.objective_ids:
            assignments_by_objective.setdefault(objective_id, []).append(
                (assignment, assignment_instance)
            )

    recommendations: list[LearningRecommendation] = []
    retention_records = _retention_records(
        profile, previous_retention, policy, timestamp
    )
    assessed_first: set[str] = set()
    if learning_mode == "proficiency_assessment":
        # Q-047: assess every objective with no evidence before instruction.
        for activity in activities:
            if activity.state == ActivityState.DEMONSTRATED:
                continue
            objective = objectives[activity.objective_id]
            if any(
                (
                    competency.competency_id,
                    _objective_dimension(objective.dimension, competency),
                )
                in evaluations
                for competency in mapped[activity.objective_id]
            ):
                continue
            assessed_first.add(activity.objective_id)
            recommendations.append(
                _recommendation(
                    profile,
                    objective,
                    RecommendationKind.DIAGNOSTIC_ASSESSMENT,
                    (),
                    "Proficiency assessment mode: no competency evaluation exists "
                    "for this objective yet. Assess it before any instruction; "
                    "this does not assume ability or inability.",
                    InsightConfidence.INSUFFICIENT_EVIDENCE,
                    activity_reference=None,
                    competency_ids=activity.competency_ids,
                    required=activity.required,
                    policy=policy,
                    timestamp=timestamp,
                )
            )
    for activity in activities:
        if activity.state == ActivityState.DEMONSTRATED:
            continue
        if activity.objective_id in assessed_first:
            continue
        objective = objectives[activity.objective_id]
        recommendation_competencies = mapped[activity.objective_id]
        blocking_prerequisite = next(
            (
                prerequisite
                for prerequisite in activity.prerequisite_ids
                if prerequisite not in completed or not completed[prerequisite]
            ),
            None,
        )
        if (
            activity.state == ActivityState.BLOCKED
            and blocking_prerequisite in objectives
        ):
            objective = objectives[blocking_prerequisite]
            recommendation_competencies = _objective_competencies(
                profile.competencies, (objective.objective_id,)
            )[objective.objective_id]
        kind, refs, explanation, confidence, activity_reference = (
            _recommendation_context(
                objective,
                activity,
                recommendation_competencies,
                evaluations,
                profile,
                insight_by_competency,
                assignments_by_objective,
                assessments_by_objective,
                curriculum,
                policy,
                blocking_prerequisite,
            )
        )
        if kind is None:
            continue
        recommendations.append(
            _recommendation(
                profile,
                objective,
                kind,
                refs,
                explanation,
                confidence,
                activity_reference=activity_reference,
                competency_ids=tuple(
                    item.competency_id for item in recommendation_competencies
                ),
                required=activity.required,
                policy=policy,
                timestamp=timestamp,
                difficulty=(
                    None
                    if kind == RecommendationKind.DIAGNOSTIC_ASSESSMENT
                    else recommend_difficulty(
                        assessments_by_objective.get(objective.objective_id, ()),
                        policy,
                    )
                ),
            )
        )
        if activity.required and not activity.prerequisite_ids:
            break
        if activity.required and activity.state in {
            ActivityState.READY,
            ActivityState.BLOCKED,
        }:
            break

    for record in retention_records:
        if record.status in {RetentionStatus.DUE, RetentionStatus.OVERDUE}:
            retention_competency = competencies.get(record.competency_id)
            recommendation = LearningRecommendation(
                recommendation_id=_stable_id(
                    "recommendation",
                    profile.student_id,
                    record.retention_id,
                    "retention",
                ),
                learner_reference=profile.student_id,
                kind=RecommendationKind.RETENTION_EXERCISE,
                objective_id=(
                    retention_competency.curriculum_objective_ids[0]
                    if retention_competency
                    and retention_competency.curriculum_objective_ids
                    else record.competency_id
                ),
                activity_reference=f"retention:{record.retention_id}",
                competency_ids=(record.competency_id,),
                objective_ids=(
                    retention_competency.curriculum_objective_ids[:1]
                    if retention_competency
                    and retention_competency.curriculum_objective_ids
                    else ()
                ),
                evidence_refs=record.original_evidence_refs,
                explanation=record.explanation,
                priority=RecommendationPriority.NORMAL,
                confidence=record.confidence,
                prerequisite_ids=(),
                estimated_effort_minutes=None,
                required=False,
                expires_at=_date_after(timestamp, policy.recommendation_ttl_days),
                review_condition=(
                    "Complete a varied-context recall or application check."
                ),
                status=RecommendationStatus.PROPOSED,
                created_at=timestamp,
            )
            recommendations.append(recommendation)

    trigger_refs = tuple(
        dict.fromkeys(
            reference
            for recommendation in recommendations
            for reference in recommendation.evidence_refs
        )
    )
    changed = path_changed
    decisions: tuple[AdaptationDecision, ...] = ()
    if changed:
        decisions = (
            AdaptationDecision(
                decision_id=_stable_id(
                    "adaptation-decision",
                    profile.student_id,
                    previous_path.path_id if previous_path else "initial",
                    learning_path.path_id,
                ),
                learner_reference=profile.student_id,
                previous_path_id=previous_path.path_id if previous_path else None,
                new_path_id=learning_path.path_id,
                trigger_evidence_refs=trigger_refs,
                policy_id=policy.policy_id,
                explanation=(
                    "The path is derived from the learner-selected curriculum route "
                    "and the current authoritative competency evidence. This "
                    "decision does not change competency records."
                ),
                confidence=(
                    InsightConfidence.POSSIBLE
                    if not trigger_refs
                    else InsightConfidence.STRONGLY_INDICATED
                ),
                automatic=False,
                learner_approved=False,
                human_review_required=any(
                    item.confidence == InsightConfidence.CONFLICTING_EVIDENCE
                    for item in insights
                ),
                decided_at=timestamp,
            ),
        )

    updated_interventions = _update_interventions(
        interventions,
        profile=profile,
        curriculum=curriculum,
        completed=completed,
        assessments_by_objective=assessments_by_objective,
        evaluations=evaluations,
        policy=policy,
        timestamp=timestamp,
    )

    return LearningState(
        learner_reference=profile.student_id,
        curriculum_id=curriculum.curriculum_id,
        curriculum_version=curriculum.curriculum_version,
        language_id=curriculum.language_id,
        language_version=curriculum.language_version,
        current_objective_ids=current_objectives,
        current_path=learning_path,
        demonstrated_competency_ids=tuple(
            sorted(
                competency_id
                for competency_id, dimension in evaluations
                if _evaluation_sufficient(
                    profile,
                    competencies[competency_id],
                    evaluations[(competency_id, dimension)],
                    policy,
                )
            )
        ),
        competency_gaps=insights,
        prerequisite_gaps=tuple(dict.fromkeys(prerequisite_gaps)),
        recommendations=tuple(recommendations),
        adaptation_decisions=decisions,
        retention_records=retention_records,
        assessment_refs=tuple(
            f"assessment:{instance.instance_id}:attempt:{instance.current_attempt.number}"
            for _, instance in assessments
            if instance.learner_reference == profile.student_id
        ),
        assignment_refs=tuple(
            f"assignment:{instance.instance_id}:attempt:{instance.current_attempt.number}"
            for _, instance in assignments
            if instance.student_id == profile.student_id
        ),
        updated_at=timestamp,
        interventions=updated_interventions,
    )


def apply_retention_review(
    record: RetentionRecord,
    review: RetentionReview,
    policy: AdaptiveLearningPolicy = AdaptiveLearningPolicy(),
) -> RetentionRecord:
    """Append a retention observation; never edits a competency evaluation."""
    if not review.evidence_refs:
        raise InvalidInputError("Retention reviews require evidence references.")
    reviews = (*record.reviews, review)
    if review.outcome in {
        RetentionOutcome.RECALLED,
        RetentionOutcome.APPLIED,
    }:
        successful = sum(
            item.outcome in {RetentionOutcome.RECALLED, RetentionOutcome.APPLIED}
            for item in reviews
        )
        index = min(successful + 1, len(policy.review_intervals_days)) - 1
        if review.assistance is not None and int(review.assistance.value[1]) > int(
            policy.maximum_assistance_for_independence.value[1]
        ):
            index = max(0, index - 1)
        due = _date_after(review.occurred_at, policy.review_intervals_days[index])
        status = RetentionStatus.SCHEDULED
        explanation = (
            f"Successful retention demonstration recorded; next review scheduled "
            f"{policy.review_intervals_days[index]} day(s) later."
        )
    elif review.outcome in {
        RetentionOutcome.REFERENCE_ASSISTED,
        RetentionOutcome.HINT_ASSISTED,
    }:
        due = _date_after(review.occurred_at, policy.review_intervals_days[0])
        status = RetentionStatus.SCHEDULED
        explanation = (
            "The learner recalled the concept with assistance. Preserve this as a "
            "distinct outcome and schedule an earlier independent follow-up."
        )
    elif review.outcome == RetentionOutcome.INSUFFICIENT:
        due = None
        status = RetentionStatus.INSUFFICIENT_EVIDENCE
        explanation = "The check did not provide enough evidence to assess retention."
    else:
        due = None
        status = RetentionStatus.REASSESSMENT_REQUIRED
        explanation = (
            "The learner did not demonstrate this capability in the check. "
            "The prior competency record remains unchanged; investigate and reassess."
        )
    return RetentionRecord(
        retention_id=record.retention_id,
        learner_reference=record.learner_reference,
        competency_id=record.competency_id,
        concept_reference=record.concept_reference,
        original_evidence_refs=record.original_evidence_refs,
        language_id=record.language_id,
        language_version=record.language_version,
        last_demonstrated_at=(
            review.occurred_at
            if review.outcome in {RetentionOutcome.RECALLED, RetentionOutcome.APPLIED}
            else record.last_demonstrated_at
        ),
        reviews=reviews,
        next_review_at=due,
        confidence=review.confidence,
        status=status,
        explanation=explanation,
    )


def _recommendation_context(
    objective: LearningObjective,
    activity: PathActivity,
    competencies: tuple[Competency, ...],
    evaluations: dict[tuple[str, CompetencyDimension], CompetencyEvaluation],
    profile: StudentCompetencyProfile,
    insight_by_competency: dict[str, list[CompetencyInsight]],
    assignments: dict[str, list[tuple[Assignment, AssignmentInstance]]],
    assessments: dict[str, list[tuple[Assessment, AssessmentInstance]]],
    curriculum: Curriculum,
    policy: AdaptiveLearningPolicy,
    blocking_prerequisite: str | None,
) -> tuple[
    RecommendationKind | None,
    tuple[str, ...],
    str,
    InsightConfidence,
    str | None,
]:
    if activity.state == ActivityState.BLOCKED:
        prerequisite = blocking_prerequisite or activity.prerequisite_ids[0]
        return (
            RecommendationKind.PREREQUISITE_REVIEW,
            (),
            f"Objective {activity.objective_id} is blocked by prerequisite "
            f"{prerequisite}, which lacks qualifying demonstrated evidence.",
            InsightConfidence.INSUFFICIENT_EVIDENCE,
            None,
        )
    if not competencies:
        return (
            RecommendationKind.DIAGNOSTIC_ASSESSMENT,
            (),
            "No reviewed competency mapping exists for this objective. A diagnostic "
            "assessment is needed; proficiency cannot be inferred from exposure.",
            InsightConfidence.INSUFFICIENT_EVIDENCE,
            None,
        )
    failed_refs: list[str] = []
    conflicting = False
    assisted = False
    weak = False
    insufficient = False
    for competency in competencies:
        dimension = _objective_dimension(objective.dimension, competency)
        evaluation = evaluations.get((competency.competency_id, dimension))
        if evaluation is None:
            insufficient = True
            continue
        evidence_by_id = {item.evidence_id: item for item in profile.evidence}
        referenced = [
            evidence_by_id[item]
            for item in evaluation.evidence_ids
            if item in evidence_by_id
        ]
        if any(item.outcome == EvidenceOutcome.CONFLICTING for item in referenced):
            conflicting = True
        if any(
            item.outcome in {EvidenceOutcome.FAILURE, EvidenceOutcome.PARTIAL}
            for item in referenced
        ):
            weak = True
            failed_refs.extend(evaluation.evidence_ids)
        if evaluation.independence in {
            IndependenceStatus.ASSISTED,
            IndependenceStatus.NOT_DEMONSTRATED,
        }:
            assisted = True
            failed_refs.extend(evaluation.evidence_ids)
        elif evaluation.independence == IndependenceStatus.UNKNOWN:
            insufficient = True
    for _assessment, assessment_instance in assessments.get(objective.objective_id, ()):
        result = assessment_instance.current_attempt.result
        if result is None:
            continue
        if result.outcome.value in {
            "failed",
            "partially_passed",
            "reassessment_required",
            "insufficient_evidence",
        }:
            weak = True
            failed_refs.append(
                f"assessment:{assessment_instance.instance_id}:attempt:"
                f"{assessment_instance.current_attempt.number}:result:{result.result_id}"
            )
    for _assignment, assignment_instance in assignments.get(objective.objective_id, ()):
        attempt = assignment_instance.current_attempt
        used_hints = any(
            event.event_type == EventType.HINT_PROVIDED for event in attempt.events
        )
        substantial_assistance = any(
            event.assistance_level
            in {AssistanceLevel.A2, AssistanceLevel.A3, AssistanceLevel.A4}
            for event in attempt.events
            if event.event_type == EventType.ASSISTANCE_RECORDED
        )
        if used_hints or substantial_assistance:
            assisted = True
            failed_refs.append(
                f"assignment:{assignment_instance.instance_id}:attempt:{attempt.number}"
            )

    if curriculum.learning_mode.value == "version_upgrade" and (
        curriculum.source_language_version
        and curriculum.source_language_version != curriculum.language_version
    ):
        return (
            RecommendationKind.VERSION_MIGRATION,
            tuple(dict.fromkeys(failed_refs)),
            f"Compare this objective between {curriculum.source_language_version} "
            f"and {curriculum.language_version}; compiler/toolchain changes and "
            "language changes are not assumed equivalent.",
            InsightConfidence.POSSIBLE,
            None,
        )
    language_mismatch = any(
        evidence.language_id != curriculum.language_id
        or evidence.language_version != curriculum.language_version
        for competency in competencies
        for evaluation in (
            evaluations.get(
                (
                    competency.competency_id,
                    _objective_dimension(objective.dimension, competency),
                )
            ),
        )
        if evaluation is not None
        for evidence in profile.evidence
        if evidence.evidence_id in evaluation.evidence_ids
        and evidence.language_id is not None
    )
    if language_mismatch:
        return (
            RecommendationKind.DIAGNOSTIC_ASSESSMENT,
            tuple(dict.fromkeys(failed_refs)),
            "Prior evidence is from another language or version. Shared concepts "
            "may inform a transfer hypothesis, but target-language semantics and "
            "version behavior require demonstration.",
            InsightConfidence.POSSIBLE,
            None,
        )
    transfer_refs: list[str] = []
    competency_by_id = {item.competency_id: item for item in profile.competencies}
    for mapping in profile.cross_language_mappings:
        if mapping.target_competency_id not in {
            item.competency_id for item in competencies
        }:
            continue
        source_competency = competency_by_id.get(mapping.source_competency_id)
        if source_competency is None:
            continue
        source_dimension = _objective_dimension(objective.dimension, source_competency)
        source_evaluation = evaluations.get(
            (source_competency.competency_id, source_dimension)
        )
        if source_evaluation is not None and _evaluation_sufficient(
            profile, source_competency, source_evaluation, policy
        ):
            transfer_refs.extend(source_evaluation.evidence_ids)
    if transfer_refs and insufficient:
        return (
            RecommendationKind.DIAGNOSTIC_ASSESSMENT,
            tuple(dict.fromkeys(transfer_refs)),
            "A related capability was demonstrated in another language. Treat it "
            "only as a transfer hypothesis and verify target-language syntax, "
            "semantics, and implementation independently.",
            InsightConfidence.POSSIBLE,
            None,
        )
    if conflicting:
        return (
            RecommendationKind.DIAGNOSTIC_ASSESSMENT,
            tuple(dict.fromkeys(failed_refs)),
            "Evidence conflicts for this objective. Preserve both observations and "
            "collect a targeted assessment before changing the path.",
            InsightConfidence.CONFLICTING_EVIDENCE,
            None,
        )
    if assisted:
        return (
            RecommendationKind.INDEPENDENT_PRACTICE,
            tuple(dict.fromkeys(failed_refs)),
            "Prior work involved hints, substantial assistance, or a non-independent "
            "evaluation. Recommend a new independent demonstration; assistance "
            "does not establish or remove proficiency.",
            InsightConfidence.STRONGLY_INDICATED,
            None,
        )
    if weak:
        return (
            RecommendationKind.TARGETED_PRACTICE,
            tuple(dict.fromkeys(failed_refs)),
            "Existing assessment or competency evidence indicates a possible gap. "
            "Use focused practice and reassessment; do not lower established "
            "competency records.",
            InsightConfidence.POSSIBLE,
            None,
        )
    if insufficient and not weak and not assisted:
        return (
            RecommendationKind.DIAGNOSTIC_ASSESSMENT,
            tuple(dict.fromkeys(failed_refs)),
            "Evidence is insufficient to determine readiness. A targeted diagnostic "
            "is recommended without assuming proficiency or incompetence.",
            InsightConfidence.INSUFFICIENT_EVIDENCE,
            None,
        )
    if not any(
        (
            competency.competency_id,
            _objective_dimension(objective.dimension, competency),
        )
        in evaluations
        for competency in competencies
    ):
        return (
            RecommendationKind.DIAGNOSTIC_ASSESSMENT,
            (),
            "There is not enough competency evidence to establish readiness. "
            "Use a targeted diagnostic before assuming ability or inability.",
            InsightConfidence.INSUFFICIENT_EVIDENCE,
            None,
        )
    matching = [
        item
        for item, _ in assignments.get(objective.objective_id, ())
        if item.status.value == "approved"
    ]
    if matching:
        selected = sorted(
            matching, key=lambda item: (item.assignment_type.value, item.assignment_id)
        )[0]
        return (
            RecommendationKind.NEXT_OBJECTIVE,
            (),
            "Prerequisites are satisfied and the selected curriculum objective is "
            "next. An approved assignment already exists for it.",
            InsightConfidence.POSSIBLE,
            f"assignment:{selected.assignment_id}@{selected.version}",
        )
    if activity.state == ActivityState.OPTIONAL:
        return (
            RecommendationKind.OPTIONAL_TOPIC,
            (),
            "This is an optional curriculum topic and does not block required "
            "progression.",
            InsightConfidence.POSSIBLE,
            None,
        )
    return (
        RecommendationKind.NEXT_OBJECTIVE,
        (),
        "Prerequisites are satisfied; continue with the next required curriculum "
        "objective. No existing approved assignment is mapped in this record set.",
        InsightConfidence.POSSIBLE,
        None,
    )


def _recommendation(
    profile: StudentCompetencyProfile,
    objective: LearningObjective,
    kind: RecommendationKind,
    refs: tuple[str, ...],
    explanation: str,
    confidence: InsightConfidence,
    *,
    activity_reference: str | None,
    competency_ids: tuple[str, ...],
    required: bool,
    policy: AdaptiveLearningPolicy,
    timestamp: str,
    difficulty: DifficultyRecommendation | None = None,
) -> LearningRecommendation:
    # A difficulty based on results is part of the recommendation's identity,
    # so a changed difficulty is stored as a new recommendation.
    difficulty_identity: tuple[str, ...] = (
        ("difficulty", difficulty.difficulty.value, *difficulty.result_refs)
        if difficulty is not None and difficulty.result_refs
        else ()
    )
    return LearningRecommendation(
        recommendation_id=_stable_id(
            "recommendation",
            profile.student_id,
            objective.objective_id,
            kind.value,
            activity_reference or "",
            explanation,
            *refs,
            *difficulty_identity,
        ),
        learner_reference=profile.student_id,
        kind=kind,
        objective_id=objective.objective_id,
        activity_reference=activity_reference or f"objective:{objective.objective_id}",
        competency_ids=competency_ids,
        objective_ids=(objective.objective_id,),
        evidence_refs=refs,
        explanation=explanation,
        priority=(
            RecommendationPriority.HIGH
            if required and objective.importance == ObjectiveImportance.REQUIRED
            else RecommendationPriority.NORMAL
            if required
            else RecommendationPriority.LOW
        ),
        confidence=confidence,
        prerequisite_ids=objective.prerequisites,
        estimated_effort_minutes=objective.estimated_minutes,
        required=required,
        expires_at=_date_after(timestamp, policy.recommendation_ttl_days),
        review_condition="Recompute after new competency or assessment evidence.",
        status=RecommendationStatus.PROPOSED,
        created_at=timestamp,
        recommended_difficulty=difficulty.difficulty.value if difficulty else None,
        difficulty_reason=difficulty.reason if difficulty else None,
        difficulty_refs=difficulty.result_refs if difficulty else (),
    )


def _retention_records(
    profile: StudentCompetencyProfile,
    existing: tuple[RetentionRecord, ...],
    policy: AdaptiveLearningPolicy,
    now: str,
) -> tuple[RetentionRecord, ...]:
    existing_by_competency = {item.competency_id: item for item in existing}
    evidence = {item.evidence_id: item for item in profile.evidence}
    latest = _latest_evaluations(profile)
    result: list[RetentionRecord] = []
    for competency_id in sorted({key[0] for key in latest}):
        evaluations = [item for key, item in latest.items() if key[0] == competency_id]
        successful_refs = tuple(
            dict.fromkeys(
                reference
                for evaluation in evaluations
                for reference in evaluation.evidence_ids
                if reference in evidence
                and evidence[reference].outcome == EvidenceOutcome.SUCCESS
            )
        )
        if not successful_refs:
            continue
        competency = next(
            item for item in profile.competencies if item.competency_id == competency_id
        )
        evaluations = [
            item
            for item in evaluations
            if _evaluation_sufficient(profile, competency, item, policy)
        ]
        if not evaluations:
            continue
        prior = existing_by_competency.get(competency_id)
        last_observed = max(
            evidence[reference].observed_at for reference in successful_refs
        )
        if prior is not None and prior.reviews:
            if prior.status in {
                RetentionStatus.REASSESSMENT_REQUIRED,
                RetentionStatus.INSUFFICIENT_EVIDENCE,
                RetentionStatus.DEFERRED,
                RetentionStatus.COMPLETED,
            }:
                result.append(prior)
                continue
            result.append(
                replace(
                    prior,
                    status=_retention_due_status(prior.next_review_at, now),
                )
            )
            continue
        due = _date_after(last_observed, policy.review_intervals_days[0])
        status = _retention_due_status(due, now)
        result.append(
            RetentionRecord(
                retention_id=(
                    prior.retention_id
                    if prior
                    else _stable_id("retention", profile.student_id, competency_id)
                ),
                learner_reference=profile.student_id,
                competency_id=competency_id,
                concept_reference=competency.name,
                original_evidence_refs=successful_refs,
                language_id=competency.language_id,
                language_version=next(
                    (
                        evidence[item].language_version
                        for item in successful_refs
                        if evidence[item].language_version is not None
                    ),
                    None,
                ),
                last_demonstrated_at=last_observed,
                reviews=(),
                next_review_at=due,
                confidence=_confidence_for_evaluations(evaluations),
                status=status,
                explanation=(
                    "A later demonstration may be useful to check continued recall "
                    "or application. Elapsed time alone is not evidence of forgetting."
                ),
            )
        )
    for prior in existing:
        if prior.competency_id not in {item.competency_id for item in result}:
            result.append(prior)
    return tuple(result)


def _retention_due_status(due: str | None, now: str) -> RetentionStatus:
    if due is None:
        return RetentionStatus.NOT_SCHEDULED
    try:
        due_date = date.fromisoformat(due)
    except ValueError as exc:
        raise InvalidInputError(f"Invalid retention date {due!r}.") from exc
    today = _parse_timestamp(now).date()
    if due_date < today:
        return RetentionStatus.OVERDUE
    if due_date == today:
        return RetentionStatus.DUE
    return RetentionStatus.SCHEDULED


# Every kind of gap analyze_profile reports, including ones added later.
_GAP_KINDS = frozenset(kind for kind in InsightKind if kind.name.endswith("_GAP"))
_ADVANCED_LEVELS = frozenset(
    {CurriculumProficiencyLevel.ADVANCED, CurriculumProficiencyLevel.PROFESSIONAL}
)
# A task in these states still needs work; deferred ones were set aside.
_OPEN_TASKS = frozenset(
    {TaskStatus.NOT_STARTED, TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED}
)


def _identity_mode(learning_mode: str | None) -> str | None:
    return None if learning_mode == "learn_from_scratch" else learning_mode


def _shape_for_mode(
    activities: list[PathActivity],
    learning_mode: str | None,
    *,
    objectives: dict[str, LearningObjective],
    insights: tuple[CompetencyInsight, ...],
    migration_plan: MigrationPlan | None,
    curriculum: Curriculum,
) -> tuple[list[PathActivity], tuple[str, ...]]:
    """Apply the learner's selected mode to the full path (Q-047, Q-048)."""
    if learning_mode in {None, "learn_from_scratch"}:
        return activities, ()
    label = f"Learning mode {learning_mode}"
    if learning_mode == "language_refresher":
        kept = [item for item in activities if item.state != ActivityState.DEMONSTRATED]
        left_out = len(activities) - len(kept)
        return kept, (
            f"{label}: {left_out} objective(s) already demonstrated by qualifying "
            "competency evidence are left out.",
        )
    if learning_mode == "version_upgrade":
        if migration_plan is None:
            return activities, (
                f"{label}: no active migration plan targets "
                f"{curriculum.language_id} {curriculum.language_version}; the "
                "curriculum order is kept.",
            )
        open_objectives = {
            objective_id
            for task in migration_plan.tasks
            if task.status in _OPEN_TASKS
            for objective_id in task.objective_ids
        }
        first = [item for item in activities if item.objective_id in open_objectives]
        rest = [item for item in activities if item.objective_id not in open_objectives]
        return first + rest, (
            f"{label}: {len(first)} objective(s) tied to open tasks of migration "
            f"plan {migration_plan.plan_id} (revision {migration_plan.revision}, "
            f"{migration_plan.source_version} to {migration_plan.target_version}) "
            "come first. Task status is not competency evidence.",
        )
    if learning_mode == "targeted_competency_improvement":
        gaps = {item.competency_id for item in insights if item.kind in _GAP_KINDS}
        kept = [item for item in activities if set(item.competency_ids) & gaps]
        return kept, (
            f"{label}: only the {len(kept)} objective(s) whose competencies show "
            "an evidence-backed gap are kept.",
        )
    if learning_mode == "advanced_study":
        kept = [
            item
            for item in activities
            if objectives[item.objective_id].proficiency_level in _ADVANCED_LEVELS
        ]
        return kept, (
            f"{label}: only the {len(kept)} advanced and professional "
            "objective(s) are kept.",
        )
    # proficiency_assessment keeps the path; its recommendations differ.
    return activities, (
        f"{label}: objectives with no competency evaluation are recommended for "
        "assessment before any instruction.",
    )


def competency_familiarity(
    profile: StudentCompetencyProfile,
    curriculum: Curriculum,
    entity_ids: frozenset[str] | set[str],
    *,
    policy: AdaptiveLearningPolicy = AdaptiveLearningPolicy(),
) -> tuple[FamiliarityEvidence, ...]:
    """Refresher familiarity from qualifying competency evaluations (Q-046).

    An independent evaluation backed by assessment evidence verifies its
    competency's knowledge entities; any other qualifying evaluation only
    suggests familiarity. Entities outside `entity_ids` are ignored.
    """
    evidence_by_id = {item.evidence_id: item for item in profile.evidence}
    results: list[FamiliarityEvidence] = []
    evaluations = _latest_evaluations(profile)
    for competency in profile.competencies:
        entities = [
            item for item in competency.knowledge_entity_ids if item in entity_ids
        ]
        if not entities:
            continue
        for (competency_id, _dimension), evaluation in sorted(
            evaluations.items(), key=lambda item: (item[0][0], item[0][1].value)
        ):
            if competency_id != competency.competency_id:
                continue
            # Assisted work never counts here, even where the competency's
            # own policy would accept it (AC-2).
            if evaluation.independence in {
                IndependenceStatus.ASSISTED,
                IndependenceStatus.NOT_DEMONSTRATED,
            }:
                continue
            if not _evaluation_qualifies(
                profile, competency, evaluation, curriculum, policy
            ):
                continue
            assessment_refs = [
                reference
                for evidence_id in evaluation.evidence_ids
                if (reference := evidence_by_id[evidence_id].assessment_reference)
            ]
            verified = bool(assessment_refs) and (
                evaluation.independence == IndependenceStatus.INDEPENDENT
            )
            for entity_id in entities:
                results.append(
                    FamiliarityEvidence(
                        entity_id,
                        FamiliarityState.INDEPENDENTLY_VERIFIED
                        if verified
                        else FamiliarityState.EVIDENCE_SUGGESTS_FAMILIARITY,
                        FamiliaritySource.ASSESSMENT
                        if verified
                        else FamiliaritySource.CURRICULUM_PROGRESS,
                        _EVIDENCE_TYPES.get(evaluation.dimension),
                        recorded_at=evaluation.evaluated_at,
                        reference=assessment_refs[0]
                        if verified
                        else evaluation.evaluation_id,
                        detail=(
                            f"Competency {competency.competency_id} evaluation "
                            f"{evaluation.evaluation_id} "
                            f"({evaluation.dimension.value}, level "
                            f"{evaluation.level.value})."
                        ),
                    )
                )
    return tuple(results)


_EVIDENCE_TYPES = {
    CompetencyDimension.RECOGNITION: LearningEvidenceType.RECOGNITION,
    CompetencyDimension.RECALL: LearningEvidenceType.RECALL,
    CompetencyDimension.UNDERSTANDING: LearningEvidenceType.EXPLANATION,
    CompetencyDimension.REASONING: LearningEvidenceType.EXPLANATION,
    CompetencyDimension.APPLICATION: LearningEvidenceType.PRACTICAL_APPLICATION,
    CompetencyDimension.IMPLEMENTATION: LearningEvidenceType.INDEPENDENT_IMPLEMENTATION,
    CompetencyDimension.TROUBLESHOOTING: LearningEvidenceType.TROUBLESHOOTING,
}


def _evaluation_qualifies(
    profile: StudentCompetencyProfile,
    competency: Competency,
    evaluation: CompetencyEvaluation,
    curriculum: Curriculum,
    policy: AdaptiveLearningPolicy,
) -> bool:
    """Sufficient evidence, at the target level, for this language version."""
    if not _evaluation_sufficient(profile, competency, evaluation, policy):
        return False
    target_level = dict(profile.target_proficiency).get(competency.competency_id)
    if target_level is not None and evaluation.level.value < target_level:
        return False
    return _evaluation_matches_language_context(
        profile, competency, evaluation, curriculum
    )


# Difficulty and interventions (ADR 0025) --------------------------------

_DIFFICULTIES = tuple(AssignmentDifficulty)
_COUNTING_OUTCOMES = frozenset(
    {
        AssessmentOutcome.PASSED,
        AssessmentOutcome.PARTIALLY_PASSED,
        AssessmentOutcome.FAILED,
    }
)


class AssistanceClass(StrEnum):
    INDEPENDENT = "independent"  # recorded, every level A0 or A1
    SUBSTANTIAL = "substantial"  # some level at or above the policy's threshold
    UNKNOWN = "unknown"  # nothing recorded, or a level not given


@dataclass(frozen=True)
class CountingResult:
    """An executed, evaluated assessment result that may move difficulty."""

    reference: str
    decided_at: datetime
    outcome: AssessmentOutcome
    assistance: AssistanceClass


@dataclass(frozen=True)
class DifficultyRecommendation:
    difficulty: AssignmentDifficulty
    reason: str
    result_refs: tuple[str, ...]


def counting_results(
    assessments: tuple[tuple[Assessment, AssessmentInstance], ...]
    | list[tuple[Assessment, AssessmentInstance]],
    policy: AdaptiveLearningPolicy = AdaptiveLearningPolicy(),
) -> tuple[CountingResult, ...]:
    """Results that count as success or struggle (Q-051), oldest first.

    Callers pass only the learner's assessments mapped to one objective.
    Every attempt with a result counts, not only the latest one.
    """
    results: list[CountingResult] = []
    for _assessment, instance in assessments:
        for attempt in instance.attempts:
            result = attempt.result
            if result is None or result.outcome not in _COUNTING_OUTCOMES:
                continue
            if _ai_interpreted(attempt):
                continue
            results.append(
                CountingResult(
                    reference=(
                        f"assessment:{instance.instance_id}:attempt:"
                        f"{attempt.number}:result:{result.result_id}"
                    ),
                    decided_at=_parse_timestamp(result.decided_at),
                    outcome=result.outcome,
                    assistance=_assistance_class(attempt, policy),
                )
            )
    return tuple(sorted(results, key=lambda item: (item.decided_at, item.reference)))


def recommend_difficulty(
    assessments: tuple[tuple[Assessment, AssessmentInstance], ...]
    | list[tuple[Assessment, AssessmentInstance]],
    policy: AdaptiveLearningPolicy = AdaptiveLearningPolicy(),
) -> DifficultyRecommendation:
    """Walk the counting results from introductory (Q-053)."""
    results = counting_results(assessments, policy)
    if not results:
        return DifficultyRecommendation(
            AssignmentDifficulty.INTRODUCTORY,
            "No executed assessment result on this objective yet; start at "
            "introductory.",
            (),
        )
    level = 0
    passes: list[str] = []
    failures: list[str] = []
    changes: list[str] = []
    for item in results:
        if (
            item.outcome == AssessmentOutcome.PASSED
            and item.assistance == AssistanceClass.INDEPENDENT
        ):
            passes.append(item.reference)
            failures = []
            if len(passes) >= policy.difficulty_passes_to_step_up:
                if level < len(_DIFFICULTIES) - 1:
                    level += 1
                    changes.append(
                        f"up to {_DIFFICULTIES[level].value} after "
                        f"{len(passes)} independent passes"
                    )
                passes = []
        elif item.outcome == AssessmentOutcome.FAILED:
            passes = []
            if item.assistance == AssistanceClass.SUBSTANTIAL:
                if level > 0:
                    level -= 1
                    changes.append(
                        f"down to {_DIFFICULTIES[level].value} after a failure "
                        "with substantial assistance"
                    )
                failures = []
                continue
            failures.append(item.reference)
            if len(failures) >= policy.difficulty_failures_to_step_down:
                if level > 0:
                    level -= 1
                    changes.append(
                        f"down to {_DIFFICULTIES[level].value} after "
                        f"{len(failures)} failures"
                    )
                failures = []
        else:
            # A partial pass, or a pass that was assisted or unrecorded, holds.
            passes = []
            failures = []
    summary = "; ".join(changes) if changes else "no change from introductory"
    return DifficultyRecommendation(
        _DIFFICULTIES[level],
        f"From {len(results)} executed assessment result(s): {summary}. "
        "Thresholds are unvalidated defaults; choose with "
        "`assignment generate --difficulty`.",
        tuple(item.reference for item in results),
    )


def _ai_interpreted(attempt: AssessmentAttempt) -> bool:
    result = attempt.result
    if result is None:
        return False
    ai_evidence = {
        item.evidence_id
        for item in attempt.evidence
        if item.reliability == EvidenceReliability.AI_INTERPRETATION
    }
    return any(
        finding.interpreted_by.lower().startswith("ai")
        or bool(set(finding.evidence_ids) & ai_evidence)
        for finding in result.criterion_findings
    )


def _assistance_class(
    attempt: AssessmentAttempt, policy: AdaptiveLearningPolicy
) -> AssistanceClass:
    levels = [item.level for item in attempt.assistance_history]
    known = [int(level.value[1]) for level in levels if level is not None]
    # Disclosed A2+ help counts even when another event has no level; an
    # unknown level only prevents a claim of independence.
    if any(level >= int(policy.substantial_assistance.value[1]) for level in known):
        return AssistanceClass.SUBSTANTIAL
    if not levels or len(known) != len(levels):
        return AssistanceClass.UNKNOWN
    if all(level <= 1 for level in known):
        return AssistanceClass.INDEPENDENT
    return AssistanceClass.UNKNOWN


_INTERVENTION_KINDS = {
    RecommendationKind.TARGETED_PRACTICE: InterventionRequirement.PASSING_RESULT,
    RecommendationKind.INDEPENDENT_PRACTICE: InterventionRequirement.INDEPENDENT_PASS,
    RecommendationKind.PREREQUISITE_REVIEW: (
        InterventionRequirement.OBJECTIVE_DEMONSTRATED
    ),
}


def intervention_for(
    recommendation: dict[str, object], accepted_at: str
) -> LearningIntervention | None:
    """The intervention a learner takes on by accepting this (Q-052)."""
    kind = RecommendationKind(_string(recommendation, "kind"))
    requirement = _INTERVENTION_KINDS.get(kind)
    if requirement is None:
        return None
    objective_id = _string(recommendation, "objective_id")
    competency_ids = _string_tuple(recommendation, "competency_ids")
    recommendation_id = _string(recommendation, "recommendation_id")
    outcome, evidence = {
        InterventionRequirement.PASSING_RESULT: (
            f"Show the gap on {objective_id} is closed.",
            (
                f"A passing assessment result on {objective_id}",
                "or a qualifying competency evaluation for "
                + (", ".join(competency_ids) or "its competencies"),
            ),
        ),
        InterventionRequirement.INDEPENDENT_PASS: (
            f"Demonstrate {objective_id} without substantial assistance.",
            (
                f"An assessment result on {objective_id} passed with recorded "
                "assistance no higher than A1",
                "or a qualifying independent competency evaluation",
            ),
        ),
        InterventionRequirement.OBJECTIVE_DEMONSTRATED: (
            f"Review prerequisite {objective_id} until it is demonstrated.",
            (f"Qualifying competency evidence that demonstrates {objective_id}",),
        ),
    }[requirement]
    return LearningIntervention(
        intervention_id=_stable_id("intervention", recommendation_id),
        target_gap=_string(recommendation, "explanation"),
        intended_outcome=outcome,
        selected_activity_reference=_string(recommendation, "activity_reference"),
        evidence_requirements=evidence,
        learner_reference=_string(recommendation, "learner_reference"),
        recommendation_id=recommendation_id,
        objective_id=objective_id,
        competency_ids=competency_ids,
        requirement=requirement,
        created_at=accepted_at,
    )


def _objective_demonstrated(
    objective_id: str,
    profile: StudentCompetencyProfile,
    curriculum: Curriculum,
    evaluations: dict[tuple[str, CompetencyDimension], CompetencyEvaluation],
    policy: AdaptiveLearningPolicy,
) -> bool:
    """The path's demonstration rule for any curriculum objective."""
    objective = next(
        (item for item in curriculum.objectives if item.objective_id == objective_id),
        None,
    )
    if objective is None:
        return False
    competencies = _objective_competencies(profile.competencies, (objective_id,))[
        objective_id
    ]
    if not competencies:
        return False
    for competency in competencies:
        evaluation = evaluations.get(
            (
                competency.competency_id,
                _objective_dimension(objective.dimension, competency),
            )
        )
        if evaluation is None or not _evaluation_qualifies(
            profile, competency, evaluation, curriculum, policy
        ):
            return False
    return True


def _update_interventions(
    interventions: tuple[LearningIntervention, ...],
    *,
    profile: StudentCompetencyProfile,
    curriculum: Curriculum,
    completed: dict[str, bool],
    assessments_by_objective: dict[str, list[tuple[Assessment, AssessmentInstance]]],
    evaluations: dict[tuple[str, CompetencyDimension], CompetencyEvaluation],
    policy: AdaptiveLearningPolicy,
    timestamp: str,
) -> tuple[LearningIntervention, ...]:
    """Link later evidence to open interventions and close the met ones."""
    competencies = {item.competency_id: item for item in profile.competencies}
    updated: list[LearningIntervention] = []
    for intervention in interventions:
        if (
            intervention.learner_reference != profile.student_id
            or intervention.status != InterventionStatus.OPEN
        ):
            continue
        since = _parse_timestamp(intervention.created_at)
        results = [
            item
            for item in counting_results(
                assessments_by_objective.get(intervention.objective_id, ()), policy
            )
            if item.decided_at > since
        ]
        # Every evaluation since acceptance, not only the latest per
        # dimension: a qualifying one followed by a weaker one still counts.
        later_evaluations = sorted(
            (
                evaluation
                for evaluation in profile.evaluations
                if evaluation.competency_id in intervention.competency_ids
                and _parse_timestamp(evaluation.evaluated_at) > since
            ),
            key=lambda item: (item.evaluated_at, item.evaluation_id),
        )
        qualifying = [
            evaluation
            for evaluation in later_evaluations
            if evaluation.competency_id in competencies
            and _evaluation_qualifies(
                profile,
                competencies[evaluation.competency_id],
                evaluation,
                curriculum,
                policy,
            )
        ]
        requirement = intervention.requirement
        if requirement == InterventionRequirement.PASSING_RESULT:
            met = bool(qualifying) or any(
                item.outcome == AssessmentOutcome.PASSED for item in results
            )
        elif requirement == InterventionRequirement.INDEPENDENT_PASS:
            met = any(
                item.independence == IndependenceStatus.INDEPENDENT
                for item in qualifying
            ) or any(
                item.outcome == AssessmentOutcome.PASSED
                and item.assistance == AssistanceClass.INDEPENDENT
                for item in results
            )
        else:
            met = completed.get(intervention.objective_id, False) or (
                _objective_demonstrated(
                    intervention.objective_id, profile, curriculum, evaluations, policy
                )
            )
        refs = tuple(
            dict.fromkeys(
                (
                    *intervention.result_refs,
                    *(item.reference for item in results),
                    *(f"evaluation:{item.evaluation_id}" for item in later_evaluations),
                )
            )
        )
        if not met and refs == intervention.result_refs:
            continue
        updated.append(
            replace(
                intervention,
                result_refs=refs,
                status=InterventionStatus.CLOSED if met else InterventionStatus.OPEN,
                closed_at=timestamp if met else None,
            )
        )
    return tuple(updated)


def _latest_evaluations(
    profile: StudentCompetencyProfile,
) -> dict[tuple[str, CompetencyDimension], CompetencyEvaluation]:
    latest: dict[tuple[str, CompetencyDimension], CompetencyEvaluation] = {}
    for evaluation in profile.evaluations:
        key = (evaluation.competency_id, evaluation.dimension)
        current = latest.get(key)
        if current is None or evaluation.evaluated_at > current.evaluated_at:
            latest[key] = evaluation
    return latest


def _objective_competencies(
    definitions: tuple[Competency, ...], objective_ids: tuple[str, ...]
) -> dict[str, tuple[Competency, ...]]:
    return {
        objective_id: tuple(
            competency
            for competency in definitions
            if objective_id in competency.curriculum_objective_ids
        )
        for objective_id in objective_ids
    }


def _objective_dimension(
    dimension: ObjectiveDimension, competency: Competency
) -> CompetencyDimension:
    candidates = {
        ObjectiveDimension.CONCEPTUAL: (
            CompetencyDimension.UNDERSTANDING,
            CompetencyDimension.RECOGNITION,
        ),
        ObjectiveDimension.MECHANICS: (
            CompetencyDimension.RECOGNITION,
            CompetencyDimension.UNDERSTANDING,
        ),
        ObjectiveDimension.IMPLEMENTATION: (
            CompetencyDimension.IMPLEMENTATION,
            CompetencyDimension.APPLICATION,
        ),
        ObjectiveDimension.APPLICATION: (
            CompetencyDimension.APPLICATION,
            CompetencyDimension.IMPLEMENTATION,
        ),
        ObjectiveDimension.DEBUGGING: (
            CompetencyDimension.TROUBLESHOOTING,
            CompetencyDimension.REASONING,
        ),
        ObjectiveDimension.DESIGN: (
            CompetencyDimension.REASONING,
            CompetencyDimension.APPLICATION,
        ),
        ObjectiveDimension.TOOLCHAIN: (
            CompetencyDimension.APPLICATION,
            CompetencyDimension.UNDERSTANDING,
        ),
    }[dimension]
    return next(
        (item for item in candidates if item in competency.dimensions),
        candidates[0],
    )


def _evaluation_sufficient(
    profile: StudentCompetencyProfile,
    competency: Competency,
    evaluation: CompetencyEvaluation,
    policy: AdaptiveLearningPolicy,
) -> bool:
    confidence_rank = {"insufficient": 0, "low": 1, "moderate": 2, "high": 3}
    if evaluation.status not in policy.minimum_evaluation_statuses:
        return False
    if (
        confidence_rank[evaluation.confidence.value]
        < confidence_rank[policy.minimum_confidence]
    ):
        return False
    evidence_by_id = {item.evidence_id: item for item in profile.evidence}
    supporting = [evidence_by_id.get(item) for item in evaluation.evidence_ids]
    if not supporting or any(item is None for item in supporting):
        return False
    maximum_assistance = min(
        int(policy.maximum_assistance_for_independence.value[1]),
        int(competency.minimum_independence.value[1]),
    )
    if any(
        item.assistance is None
        or int(item.assistance.level.value[1]) > maximum_assistance
        for item in supporting
        if item is not None
    ):
        return False
    if any(
        item.outcome
        in {
            EvidenceOutcome.FAILURE,
            EvidenceOutcome.PARTIAL,
            EvidenceOutcome.CONFLICTING,
            EvidenceOutcome.SELF_REPORTED,
            EvidenceOutcome.NOT_OBSERVED,
        }
        for item in supporting
        if item is not None
    ):
        return False
    if (
        competency.minimum_independence
        in {
            AssistanceLevel.A0,
            AssistanceLevel.A1,
        }
        and evaluation.independence.value != "independent"
    ):
        return False
    return True


def _evaluation_matches_language_context(
    profile: StudentCompetencyProfile,
    competency: Competency,
    evaluation: CompetencyEvaluation,
    curriculum: Curriculum,
) -> bool:
    if competency.scope == CompetencyScope.ENGINEERING:
        return True
    if (
        competency.language_id is not None
        and competency.language_id != curriculum.language_id
    ):
        return False
    evidence_by_id = {item.evidence_id: item for item in profile.evidence}
    supporting = [evidence_by_id[item] for item in evaluation.evidence_ids]
    return all(
        item.language_id == curriculum.language_id
        and item.language_version == curriculum.language_version
        for item in supporting
    )


def _confidence_for_evaluations(
    evaluations: list[CompetencyEvaluation],
) -> InsightConfidence:
    if any(item.status == EvaluationStatus.VERIFIED for item in evaluations):
        return InsightConfidence.STRONGLY_INDICATED
    if any(item.status == EvaluationStatus.HUMAN_REVIEWED for item in evaluations):
        return InsightConfidence.POSSIBLE
    return InsightConfidence.INSUFFICIENT_EVIDENCE


def _date_after(timestamp: str, days: int) -> str:
    return (_parse_timestamp(timestamp).date() + timedelta(days=days)).isoformat()


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("\0".join(parts).encode("utf-8")).hexdigest()[:20]
    return f"{prefix}-{digest}"


def _parse_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidInputError(f"Invalid timestamp {value!r}.") from exc
    if parsed.tzinfo is None:
        raise InvalidInputError("Timestamps must include a timezone.")
    return parsed.astimezone(UTC)


def _require_timestamp(value: str) -> None:
    _parse_timestamp(value)


def _require_text(value: str, label: str) -> None:
    if not value.strip():
        raise InvalidInputError(f"{label} must not be empty.")


def _string(raw: dict[str, object], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str):
        raise InvalidInputError(f"Adaptive learning field {key!r} must be a string.")
    return value


def _string_tuple(raw: dict[str, object], key: str) -> tuple[str, ...]:
    value = raw.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise InvalidInputError(
            f"Adaptive learning field {key!r} must be a string list."
        )
    return tuple(value)


def _object_tuple(raw: dict[str, object], key: str) -> tuple[dict[str, object], ...]:
    value = raw.get(key)
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise InvalidInputError(
            f"Adaptive learning field {key!r} must be an object list."
        )
    return tuple(cast(dict[str, object], item) for item in value)


class LocalAdaptiveLearningStore:
    """Persist adaptive records locally with atomic, append-preserving updates."""

    def __init__(self, environment: LocalEnvironment) -> None:
        self.environment = environment
        self.path = safe_child(environment.control, "adaptive_learning", "records.json")
        self.lock_path = safe_child(environment.control, "tmp", "mutations.lock")

    def load(self) -> dict[str, object]:
        if not self.path.exists():
            return _empty_learning_document()
        try:
            raw: object = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise InvalidInputError(
                f"Could not read adaptive learning records: {exc}"
            ) from exc
        if not isinstance(raw, dict):
            raise InvalidInputError("Adaptive learning record must be a JSON object.")
        document = cast(dict[str, object], raw)
        validate_document(document, "adaptive_learning")
        return document

    def save_state(self, state: LearningState) -> None:
        with mutation_lock(self.lock_path):
            document = self.load()
            paths = cast(list[dict[str, JsonValue]], document["learning_paths"])
            recommendations = cast(
                list[dict[str, JsonValue]], document["recommendations"]
            )
            decisions = cast(
                list[dict[str, JsonValue]], document["adaptation_decisions"]
            )
            retention = cast(list[dict[str, JsonValue]], document["retention_records"])
            _append_unique(paths, _path_dict(state.current_path), "path_id")
            for recommendation in state.recommendations:
                _save_recommendation(
                    recommendations, _recommendation_dict(recommendation)
                )
            for retention_record in state.retention_records:
                _upsert_retention(retention, _retention_dict(retention_record))
            for decision in state.adaptation_decisions:
                _append_unique(decisions, _decision_dict(decision), "decision_id")
            interventions = cast(list[dict[str, JsonValue]], document["interventions"])
            for intervention in state.interventions:
                _upsert(
                    interventions,
                    _intervention_dict(intervention),
                    "intervention_id",
                )
            self._write(document)

    def interventions(self, learner_reference: str) -> tuple[LearningIntervention, ...]:
        return tuple(
            intervention_from_dict(item)
            for item in cast(list[dict[str, object]], self.load()["interventions"])
            if item.get("learner_reference") == learner_reference
        )

    def set_recommendation_status(
        self,
        recommendation_id: str,
        status: RecommendationStatus,
        *,
        learner_reference: str,
        explanation: str,
        occurred_at: str | None = None,
    ) -> None:
        if status not in {
            RecommendationStatus.ACCEPTED,
            RecommendationStatus.REJECTED,
            RecommendationStatus.DEFERRED,
        }:
            raise InvalidInputError("This learner action is not permitted.")
        _require_text(explanation, "explanation")
        timestamp = occurred_at or utc_now()
        _require_timestamp(timestamp)
        with mutation_lock(self.lock_path):
            document = self.load()
            recommendations = cast(list[dict[str, object]], document["recommendations"])
            recommendation = next(
                (
                    item
                    for item in recommendations
                    if item.get("recommendation_id") == recommendation_id
                    and item.get("learner_reference") == learner_reference
                ),
                None,
            )
            if recommendation is None:
                raise InvalidInputError(
                    f"Recommendation {recommendation_id!r} was not found."
                )
            if status == RecommendationStatus.ACCEPTED:
                intervention = intervention_for(recommendation, timestamp)
                if intervention is not None:
                    _append_unique(
                        cast(list[dict[str, JsonValue]], document["interventions"]),
                        _intervention_dict(intervention),
                        "intervention_id",
                    )
            actions = cast(list[dict[str, JsonValue]], document["learner_actions"])
            actions.append(
                {
                    "recommendation_id": recommendation_id,
                    "status": status.value,
                    "explanation": explanation,
                    "occurred_at": timestamp,
                }
            )
            self._write(document)

    def record_retention(self, record: RetentionRecord) -> None:
        with mutation_lock(self.lock_path):
            document = self.load()
            records = cast(list[dict[str, JsonValue]], document["retention_records"])
            _upsert_retention(records, _retention_dict(record))
            self._write(document)

    def export_file(self, destination: Path) -> None:
        document = self.load()
        atomic_write(
            destination,
            json.dumps(document, indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )

    def import_file(self, source: Path) -> None:
        if source.is_symlink() or not source.is_file():
            raise InvalidInputError(
                "Adaptive learning import must be a regular, non-symlink file."
            )
        try:
            if source.stat().st_size > 5 * 1024 * 1024:
                raise InvalidInputError(
                    "Adaptive learning import exceeds the 5 MiB limit."
                )
            raw: object = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise InvalidInputError(
                f"Could not read adaptive learning import: {exc}"
            ) from exc
        if not isinstance(raw, dict):
            raise InvalidInputError(
                "Adaptive learning import must contain a JSON object."
            )
        document = cast(dict[str, object], raw)
        validate_document(document, "adaptive_learning")
        with mutation_lock(self.lock_path):
            current = self.load()
            if any(
                current[key]
                for key in (
                    "learning_paths",
                    "recommendations",
                    "adaptation_decisions",
                    "retention_records",
                )
            ):
                raise InvalidInputError(
                    "Adaptive records already exist; merge or export them explicitly "
                    "before importing."
                )
            self._write(document)

    def _write(self, document: dict[str, object]) -> None:
        validate_document(document, "adaptive_learning")
        atomic_write(
            self.path,
            json.dumps(document, indent=2, ensure_ascii=False) + "\n",
        )


def _empty_learning_document() -> dict[str, object]:
    return {
        "schema_version": 1,
        "learning_paths": [],
        "recommendations": [],
        "adaptation_decisions": [],
        "learner_actions": [],
        "retention_records": [],
        "interventions": [],
    }


def _append_unique(
    target: list[dict[str, JsonValue]],
    record: dict[str, JsonValue],
    key: str,
) -> None:
    if any(item.get(key) == record.get(key) for item in target):
        return
    target.append(record)


_DIFFICULTY_FIELDS = ("recommended_difficulty", "difficulty_reason", "difficulty_refs")


def _save_recommendation(
    target: list[dict[str, JsonValue]], record: dict[str, JsonValue]
) -> None:
    """Store a recommendation; a replacement supersedes the older one.

    A record already stored keeps its timestamps and learner actions and only
    gains difficulty fields it lacked (ADR 0025). A new record for the same
    learner, objective, and kind marks the earlier ones superseded; they stay
    for `learning explain` and history.
    """
    existing = next(
        (
            item
            for item in target
            if item.get("recommendation_id") == record["recommendation_id"]
        ),
        None,
    )
    if existing is not None:
        for key in _DIFFICULTY_FIELDS:
            if key not in existing:
                existing[key] = record[key]
        return
    if record["kind"] != RecommendationKind.RETENTION_EXERCISE.value:
        for item in target:
            if (
                item.get("learner_reference") == record["learner_reference"]
                and item.get("objective_id") == record["objective_id"]
                and item.get("kind") == record["kind"]
                and item.get("status") != RecommendationStatus.SUPERSEDED.value
            ):
                item["status"] = RecommendationStatus.SUPERSEDED.value
                item["superseded_by"] = record["recommendation_id"]
    target.append(record)


def _upsert(
    target: list[dict[str, JsonValue]], record: dict[str, JsonValue], key: str
) -> None:
    for index, item in enumerate(target):
        if item.get(key) == record.get(key):
            target[index] = record
            return
    target.append(record)


def _intervention_dict(intervention: LearningIntervention) -> dict[str, JsonValue]:
    return cast(dict[str, JsonValue], _json_compatible(asdict(intervention)))


def _upsert_retention(
    target: list[dict[str, JsonValue]], record: dict[str, JsonValue]
) -> None:
    retention_id = record["retention_id"]
    for index, item in enumerate(target):
        if item.get("retention_id") == retention_id:
            target[index] = record
            return
    target.append(record)


def _path_dict(path: LearningPath) -> dict[str, JsonValue]:
    return cast(dict[str, JsonValue], _json_compatible(asdict(path)))


def _recommendation_dict(
    recommendation: LearningRecommendation,
) -> dict[str, JsonValue]:
    return cast(dict[str, JsonValue], _json_compatible(asdict(recommendation)))


def _decision_dict(decision: AdaptationDecision) -> dict[str, JsonValue]:
    return cast(dict[str, JsonValue], _json_compatible(asdict(decision)))


def _retention_dict(record: RetentionRecord) -> dict[str, JsonValue]:
    return cast(dict[str, JsonValue], _json_compatible(asdict(record)))


def _json_compatible(value: object) -> object:
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, dict):
        return {str(key): _json_compatible(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_compatible(item) for item in value]
    return value
