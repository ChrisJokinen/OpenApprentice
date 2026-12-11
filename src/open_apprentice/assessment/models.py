"""Versioned assessment plans, learner attempts, evidence, and outcomes."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from typing import cast

from open_apprentice.competency.models import (
    AssistanceLevel,
    CompetencyDimension,
    ProficiencyLevel,
)
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import JsonValue

ASSESSMENT_SCHEMA_VERSION = 1
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9._:-]*$")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


class AssessmentType(StrEnum):
    DIAGNOSTIC = "diagnostic"
    FORMATIVE = "formative"
    SUMMATIVE = "summative"
    PRACTICAL_IMPLEMENTATION = "practical_implementation"
    DEBUGGING = "debugging"
    CODE_REVIEW = "code_review"
    CONCEPTUAL = "conceptual"
    INTERACTIVE_ORAL = "interactive_oral"
    INDEPENDENT_CHALLENGE = "independent_challenge"
    VERSION_COMPATIBILITY = "version_compatibility"


class AssessmentLifecycle(StrEnum):
    DRAFT = "draft"
    REVIEW_REQUIRED = "review_required"
    AVAILABLE = "available"
    DEPRECATED = "deprecated"


class InstanceStatus(StrEnum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    VERIFICATION_PENDING = "verification_pending"
    VERIFICATION_COMPLETE = "verification_complete"
    AWAITING_REVIEW = "awaiting_review"
    ADDITIONAL_EVIDENCE_REQUIRED = "additional_evidence_required"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    ABANDONED = "abandoned"


class AttemptStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class CriterionOutcome(StrEnum):
    NOT_EVALUATED = "not_evaluated"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NOT_DEMONSTRATED = "not_demonstrated"
    PARTIALLY_DEMONSTRATED = "partially_demonstrated"
    DEMONSTRATED = "demonstrated"
    EXCEEDED_EXPECTATIONS = "exceeded_expectations"
    REQUIRES_HUMAN_REVIEW = "requires_human_review"


class AssessmentOutcome(StrEnum):
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    REQUIRES_HUMAN_REVIEW = "requires_human_review"
    ADDITIONAL_EVIDENCE_REQUIRED = "additional_evidence_required"
    PASSED = "passed"
    PARTIALLY_PASSED = "partially_passed"
    FAILED = "failed"
    REASSESSMENT_REQUIRED = "reassessment_required"


class Confidence(StrEnum):
    INSUFFICIENT = "insufficient"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class EvidenceKind(StrEnum):
    ASSIGNMENT_REFERENCE = "assignment_reference"
    SOURCE_REFERENCE = "source_reference"
    COMPILER_RESULT = "compiler_result"
    TEST_RESULT = "test_result"
    STATIC_ANALYSIS_RESULT = "static_analysis_result"
    RUNTIME_RESULT = "runtime_result"
    LEARNER_EXPLANATION = "learner_explanation"
    INTERACTIVE_RESPONSE = "interactive_response"
    DEBUGGING_OBSERVATION = "debugging_observation"
    CODE_REVIEW_FINDING = "code_review_finding"
    HUMAN_OBSERVATION = "human_observation"
    PRIOR_ASSESSMENT = "prior_assessment"
    OTHER = "other"


class EvidenceReliability(StrEnum):
    DETERMINISTIC_MACHINE = "deterministic_machine"
    DIRECT_DEMONSTRATION = "direct_demonstration"
    LEARNER_EXPLANATION = "learner_explanation"
    AI_INTERPRETATION = "ai_interpretation"
    HUMAN_OBSERVATION = "human_observation"
    HISTORICAL = "historical"
    UNVERIFIED = "unverified"


class EvidenceRelationship(StrEnum):
    ORIGINAL = "original"
    DERIVED = "derived"
    INTERPRETED = "interpreted"


VERIFICATION_ISOLATION = frozenset({None, "container", "none"})


class VerificationStatus(StrEnum):
    NOT_RUN = "not_run"
    PASSED = "passed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    RESOURCE_LIMITED = "resource_limited"
    EXECUTION_FAILURE = "execution_failure"
    INFRASTRUCTURE_FAILURE = "infrastructure_failure"
    UNSUPPORTED = "unsupported"


class ReviewDecisionKind(StrEnum):
    ACCEPT_FINDING = "accept_finding"
    REJECT_FINDING = "reject_finding"
    REQUEST_EVIDENCE = "request_evidence"
    REQUIRE_REASSESSMENT = "require_reassessment"
    FINALIZE = "finalize"


@dataclass(frozen=True)
class CompetencyTarget:
    competency_id: str
    dimensions: tuple[CompetencyDimension, ...]
    required_level: ProficiencyLevel | None = None

    def __post_init__(self) -> None:
        _require_id(self.competency_id, "competency_id")
        if not self.dimensions or len(set(self.dimensions)) != len(self.dimensions):
            raise InvalidInputError("Competency targets require unique dimensions.")
        if self.required_level == ProficiencyLevel.NOT_ASSESSED:
            raise InvalidInputError("Required proficiency level must be above level 0.")


@dataclass(frozen=True)
class AssessmentTask:
    task_id: str
    description: str
    evidence_requirement_ids: tuple[str, ...]
    permitted_assistance: tuple[AssistanceLevel, ...]

    def __post_init__(self) -> None:
        _require_id(self.task_id, "task_id")
        _require_text(self.description, "task description")
        _require_unique_ids(self.evidence_requirement_ids, "task evidence reference")
        if not self.permitted_assistance:
            raise InvalidInputError("Assessment tasks must state permitted assistance.")


@dataclass(frozen=True)
class EvidenceRequirement:
    requirement_id: str
    description: str
    accepted_kinds: tuple[EvidenceKind, ...]
    required: bool = True

    def __post_init__(self) -> None:
        _require_id(self.requirement_id, "evidence requirement ID")
        _require_text(self.description, "evidence requirement")
        if not self.accepted_kinds:
            raise InvalidInputError(
                "Evidence requirements need an accepted evidence kind."
            )


@dataclass(frozen=True)
class VerificationRequirement:
    requirement_id: str
    method: str
    description: str
    required: bool = True

    def __post_init__(self) -> None:
        _require_id(self.requirement_id, "verification requirement ID")
        _require_text(self.method, "verification method")
        _require_text(self.description, "verification description")


@dataclass(frozen=True)
class RubricCriterion:
    criterion_id: str
    title: str
    description: str
    measures: str
    rationale: str
    competency_id: str
    dimension: CompetencyDimension
    observable_indicators: tuple[str, ...]
    evidence_requirement_ids: tuple[str, ...]
    required: bool = True

    def __post_init__(self) -> None:
        _require_id(self.criterion_id, "criterion_id")
        _require_id(self.competency_id, "criterion competency_id")
        for field_name in ("title", "description", "measures", "rationale"):
            _require_text(getattr(self, field_name), field_name)
        if not self.observable_indicators or any(
            not value.strip() for value in self.observable_indicators
        ):
            raise InvalidInputError(
                f"Criterion {self.criterion_id!r} requires observable indicators."
            )
        _require_unique_ids(
            self.evidence_requirement_ids, "criterion evidence reference"
        )


@dataclass(frozen=True)
class PassCriteria:
    required_criterion_ids: tuple[str, ...]
    require_required_verifications_pass: bool = False
    require_human_review: bool = False
    require_independent_assistance: bool = False

    def __post_init__(self) -> None:
        if not self.required_criterion_ids:
            raise InvalidInputError("Pass criteria must name required rubric criteria.")
        _require_unique_ids(self.required_criterion_ids, "pass criterion reference")


@dataclass(frozen=True)
class AssessmentPlan:
    target_competencies: tuple[CompetencyTarget, ...]
    curriculum_objective_ids: tuple[str, ...]
    tasks: tuple[AssessmentTask, ...]
    evidence_requirements: tuple[EvidenceRequirement, ...]
    verification_requirements: tuple[VerificationRequirement, ...]
    rubric: tuple[RubricCriterion, ...]
    pass_criteria: PassCriteria
    limitations: tuple[str, ...]
    human_review_reason: str | None = None

    def __post_init__(self) -> None:
        if not self.target_competencies:
            raise InvalidInputError("Assessment plans must target a competency.")
        if not self.tasks:
            raise InvalidInputError("Assessment plans must define at least one task.")
        if not self.rubric:
            raise InvalidInputError("Assessment plans must include rubric criteria.")
        if not self.evidence_requirements:
            raise InvalidInputError(
                "Assessment plans must define evidence requirements."
            )
        if not self.curriculum_objective_ids:
            raise InvalidInputError("Assessment plans must name learning objectives.")
        _require_unique_ids(self.curriculum_objective_ids, "curriculum objective")
        _require_unique_ids(
            tuple(item.criterion_id for item in self.rubric), "rubric criterion"
        )
        _require_unique_ids(
            tuple(item.requirement_id for item in self.evidence_requirements),
            "evidence requirement",
        )
        _require_unique_ids(
            tuple(item.requirement_id for item in self.verification_requirements),
            "verification requirement",
        )
        _require_unique_ids(tuple(item.task_id for item in self.tasks), "task")
        _require_unique_ids(
            tuple(item.competency_id for item in self.target_competencies),
            "target competency",
        )
        criterion_ids = {item.criterion_id for item in self.rubric}
        evidence_ids = {item.requirement_id for item in self.evidence_requirements}
        competency_dimensions = {
            (target.competency_id, dimension)
            for target in self.target_competencies
            for dimension in target.dimensions
        }
        for criterion in self.rubric:
            if (
                criterion.competency_id,
                criterion.dimension,
            ) not in competency_dimensions:
                raise InvalidInputError(
                    f"Criterion {criterion.criterion_id!r} targets an undeclared "
                    "competency dimension."
                )
            if not set(criterion.evidence_requirement_ids) <= evidence_ids:
                raise InvalidInputError(
                    f"Criterion {criterion.criterion_id!r} references an unknown "
                    "evidence requirement."
                )
        for task in self.tasks:
            if not set(task.evidence_requirement_ids) <= evidence_ids:
                raise InvalidInputError(
                    f"Task {task.task_id!r} references an unknown evidence requirement."
                )
        if not set(self.pass_criteria.required_criterion_ids) <= criterion_ids:
            raise InvalidInputError(
                "Pass criteria reference an unknown rubric criterion."
            )
        if any(not item.strip() for item in self.limitations):
            raise InvalidInputError("Assessment limitations must not be empty.")
        if self.pass_criteria.require_human_review and not self.human_review_reason:
            raise InvalidInputError(
                "A required human review must state why it is required."
            )


@dataclass(frozen=True)
class Assessment:
    assessment_id: str
    version: str
    name: str
    description: str
    assessment_types: tuple[AssessmentType, ...]
    language_id: str | None
    language_versions: tuple[str, ...]
    difficulty: str
    instructions: tuple[str, ...]
    constraints: tuple[str, ...]
    deliverables: tuple[str, ...]
    plan: AssessmentPlan
    lifecycle: AssessmentLifecycle
    created_at: str
    author: str
    provenance: str
    expected_duration_minutes: int | None = None
    schema_version: int = ASSESSMENT_SCHEMA_VERSION
    license: str | None = None
    attribution: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_id(self.assessment_id, "assessment_id")
        if not _SEMVER.fullmatch(self.version):
            raise InvalidInputError("Assessment version must use semantic versioning.")
        for field_name in ("name", "description", "difficulty", "author", "provenance"):
            _require_text(getattr(self, field_name), field_name)
        _require_timestamp(self.created_at, "assessment created_at")
        if not self.assessment_types:
            raise InvalidInputError("Assessments must declare at least one type.")
        if len(set(self.assessment_types)) != len(self.assessment_types):
            raise InvalidInputError("Assessment types must be unique.")
        if self.language_id is None and self.language_versions:
            raise InvalidInputError("Language versions require a language_id.")
        if self.language_id is not None:
            _require_id(self.language_id, "language_id")
        if (
            not self.instructions
            or any(not item.strip() for item in self.instructions)
            or not self.deliverables
            or any(not item.strip() for item in self.deliverables)
            or any(not item.strip() for item in self.constraints)
        ):
            raise InvalidInputError(
                "Assessments require instructions and deliverables."
            )
        if self.expected_duration_minutes is not None and (
            self.expected_duration_minutes < 1
        ):
            raise InvalidInputError("Expected duration must be positive.")
        if self.schema_version != ASSESSMENT_SCHEMA_VERSION:
            raise InvalidInputError(
                f"Unsupported assessment schema version {self.schema_version}."
            )
        if self.license is not None:
            _require_text(self.license, "license")
        if any(not item.strip() for item in self.attribution):
            raise InvalidInputError("Attribution entries must not be empty.")

    def to_dict(self) -> dict[str, JsonValue]:
        document = _json_object(self)
        # Optional (Q-025): leave them out so earlier documents round-trip.
        if self.license is None:
            del document["license"]
        if not self.attribution:
            del document["attribution"]
        return document


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    kind: EvidenceKind
    reference: str
    origin: str
    observed_at: str
    assessment_id: str
    instance_id: str
    attempt_id: str
    competency_id: str
    dimension: CompetencyDimension
    language_id: str | None
    language_version: str | None
    verifier_or_reviewer: str | None
    verification_method: str
    assistance_level: AssistanceLevel | None
    reliability: EvidenceReliability
    relationship: EvidenceRelationship
    limitations: tuple[str, ...]
    observation: str

    def __post_init__(self) -> None:
        for name in (
            "evidence_id",
            "assessment_id",
            "instance_id",
            "attempt_id",
            "competency_id",
        ):
            _require_id(getattr(self, name), name)
        for name in ("reference", "origin", "verification_method", "observation"):
            _require_text(getattr(self, name), name)
        _require_timestamp(self.observed_at, "evidence observed_at")
        if self.language_version is not None and self.language_id is None:
            raise InvalidInputError("Evidence language_version requires language_id.")
        if any(not item.strip() for item in self.limitations):
            raise InvalidInputError("Evidence limitations must not be empty.")


@dataclass(frozen=True)
class EvidenceConflict:
    conflict_id: str
    evidence_ids: tuple[str, ...]
    description: str
    requires_review: bool = True

    def __post_init__(self) -> None:
        _require_id(self.conflict_id, "conflict_id")
        _require_text(self.description, "evidence conflict description")
        if len(set(self.evidence_ids)) < 2:
            raise InvalidInputError("Evidence conflicts require at least two records.")
        _require_unique_ids(self.evidence_ids, "conflicting evidence reference")


@dataclass(frozen=True)
class VerificationResult:
    verification_id: str
    requirement_id: str
    method: str
    verifier_id: str
    toolchain: str
    toolchain_version: str
    input_references: tuple[str, ...]
    environment: str
    status: VerificationStatus
    diagnostics: str
    occurred_at: str
    exit_status: int | None
    timed_out: bool
    resource_limited: bool
    reproducible: bool | None
    evidence_ids: tuple[str, ...]
    limitations: tuple[str, ...]
    # How OpenApprentice isolated the run it performed (ADR 0005): "container"
    # or "none" for a learner's opt-in host run. None when OpenApprentice did
    # not run it, such as a learner-supplied go test -json file.
    isolation: str | None = None

    def __post_init__(self) -> None:
        _require_id(self.verification_id, "verification_id")
        if self.isolation not in VERIFICATION_ISOLATION:
            raise InvalidInputError(
                "Verification isolation must be container, none, or absent."
            )
        _require_id(self.requirement_id, "verification requirement_id")
        for name in (
            "method",
            "verifier_id",
            "toolchain",
            "toolchain_version",
            "environment",
        ):
            _require_text(getattr(self, name), name)
        _require_timestamp(self.occurred_at, "verification occurred_at")
        if self.status == VerificationStatus.PASSED and (
            self.exit_status != 0 or self.timed_out or self.resource_limited
        ):
            raise InvalidInputError(
                "A passed verification requires exit status 0 and no timeout or "
                "resource limit."
            )
        if self.timed_out and self.status != VerificationStatus.TIMED_OUT:
            raise InvalidInputError("Timed-out verification must use timed_out status.")
        if self.resource_limited and self.status != VerificationStatus.RESOURCE_LIMITED:
            raise InvalidInputError(
                "Resource-limited verification must use resource_limited status."
            )
        _require_unique_ids(self.evidence_ids, "verification evidence reference")


@dataclass(frozen=True)
class AssistanceEvent:
    event_id: str
    occurred_at: str
    task_id: str | None
    criterion_id: str | None
    level: AssistanceLevel | None
    source: str
    description: str
    code_generated_or_modified: bool
    accepted_suggestion: bool | None
    later_independent_demonstration: bool | None

    def __post_init__(self) -> None:
        _require_id(self.event_id, "assistance event_id")
        _require_timestamp(self.occurred_at, "assistance occurred_at")
        for name in ("task_id", "criterion_id"):
            value = getattr(self, name)
            if value is not None:
                _require_id(value, name)
        _require_text(self.source, "assistance source")
        _require_text(self.description, "assistance description")
        if self.code_generated_or_modified and (
            self.level != AssistanceLevel.A4 or self.source != "ai_provider"
        ):
            raise InvalidInputError(
                "AI-generated or modified code must be classified as A4 from "
                "ai_provider."
            )


@dataclass(frozen=True)
class CriterionFinding:
    criterion_id: str
    outcome: CriterionOutcome
    evidence_ids: tuple[str, ...]
    explanation: str
    confidence: Confidence
    limitations: tuple[str, ...] = ()
    interpreted_by: str = "deterministic_assessor"

    def __post_init__(self) -> None:
        _require_id(self.criterion_id, "criterion_id")
        _require_text(self.explanation, "criterion explanation")
        _require_text(self.interpreted_by, "criterion interpreter")
        _require_unique_ids(self.evidence_ids, "criterion evidence reference")
        if (
            self.outcome
            in {
                CriterionOutcome.DEMONSTRATED,
                CriterionOutcome.EXCEEDED_EXPECTATIONS,
            }
            and not self.evidence_ids
        ):
            raise InvalidInputError(
                "Demonstrated criterion findings require supporting evidence."
            )


@dataclass(frozen=True)
class ReviewDecision:
    decision_id: str
    reviewer_id: str
    decided_at: str
    decision: ReviewDecisionKind
    explanation: str
    evidence_ids: tuple[str, ...]
    criterion_id: str | None = None
    override_rationale: str | None = None
    final_outcome: AssessmentOutcome | None = None

    def __post_init__(self) -> None:
        _require_id(self.decision_id, "review decision_id")
        _require_text(self.reviewer_id, "reviewer_id")
        _require_timestamp(self.decided_at, "review decided_at")
        _require_text(self.explanation, "review explanation")
        _require_unique_ids(self.evidence_ids, "review evidence reference")
        if self.criterion_id is not None:
            _require_id(self.criterion_id, "review criterion_id")
        if self.override_rationale is not None:
            _require_text(self.override_rationale, "review override rationale")
        if self.decision == ReviewDecisionKind.FINALIZE and self.final_outcome is None:
            raise InvalidInputError("Finalization must record a human outcome.")
        if (
            self.decision != ReviewDecisionKind.FINALIZE
            and self.final_outcome is not None
        ):
            raise InvalidInputError(
                "Only a finalization decision may record a final outcome."
            )


@dataclass(frozen=True)
class AssessmentResult:
    result_id: str
    assessment_id: str
    assessment_version: str
    instance_id: str
    attempt_id: str
    outcome: AssessmentOutcome
    criterion_findings: tuple[CriterionFinding, ...]
    verification_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    assistance_classification: str
    confidence: Confidence
    limitations: tuple[str, ...]
    unresolved_issues: tuple[str, ...]
    explanation: str
    recommendations: tuple[str, ...]
    decided_by: str
    decided_at: str
    human_review_required: bool
    review_decisions: tuple[ReviewDecision, ...] = ()
    schema_version: int = ASSESSMENT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        for name in (
            "result_id",
            "assessment_id",
            "instance_id",
            "attempt_id",
        ):
            _require_id(getattr(self, name), name)
        if not _SEMVER.fullmatch(self.assessment_version):
            raise InvalidInputError("Result assessment version is invalid.")
        for name in (
            "assistance_classification",
            "explanation",
            "decided_by",
        ):
            _require_text(getattr(self, name), name)
        _require_timestamp(self.decided_at, "result decided_at")
        if self.schema_version != ASSESSMENT_SCHEMA_VERSION:
            raise InvalidInputError("Unsupported assessment result schema version.")
        _require_unique_ids(self.verification_ids, "result verification reference")
        _require_unique_ids(self.evidence_ids, "result evidence reference")
        _require_unique_ids(
            tuple(item.criterion_id for item in self.criterion_findings),
            "result criterion finding",
        )
        if (
            any(
                item.outcome == CriterionOutcome.REQUIRES_HUMAN_REVIEW
                for item in self.criterion_findings
            )
            and not self.human_review_required
        ):
            raise InvalidInputError("A review finding must require human review.")
        if self.outcome == AssessmentOutcome.PASSED and self.human_review_required:
            raise InvalidInputError("An assessment awaiting review cannot be passed.")


@dataclass(frozen=True)
class AssessmentAttempt:
    attempt_id: str
    number: int
    started_at: str
    status: AttemptStatus
    submitted_at: str | None = None
    deliverables: tuple[tuple[str, str], ...] = ()
    evidence: tuple[EvidenceRecord, ...] = ()
    conflicts: tuple[EvidenceConflict, ...] = ()
    verifications: tuple[VerificationResult, ...] = ()
    assistance_history: tuple[AssistanceEvent, ...] = ()
    learner_explanations: tuple[tuple[str, str], ...] = ()
    result: AssessmentResult | None = None

    def __post_init__(self) -> None:
        _require_id(self.attempt_id, "attempt_id")
        _require_timestamp(self.started_at, "attempt started_at")
        if self.number < 1:
            raise InvalidInputError("Assessment attempt number must be positive.")
        if self.submitted_at is not None:
            _require_timestamp(self.submitted_at, "attempt submitted_at")
        if self.status == AttemptStatus.SUBMITTED and self.submitted_at is None:
            raise InvalidInputError("Submitted attempts require submitted_at.")
        evidence_ids = tuple(item.evidence_id for item in self.evidence)
        _require_unique_ids(evidence_ids, "attempt evidence")
        evidence_id_set = set(evidence_ids)
        for conflict in self.conflicts:
            if not set(conflict.evidence_ids) <= evidence_id_set:
                raise InvalidInputError(
                    "Evidence conflict references missing evidence."
                )
        if self.result is not None:
            if self.result.attempt_id != self.attempt_id:
                raise InvalidInputError("Assessment result belongs to another attempt.")
            if not set(self.result.evidence_ids) <= evidence_id_set:
                raise InvalidInputError(
                    "Assessment result references missing evidence."
                )
            verification_ids = {item.verification_id for item in self.verifications}
            if not set(self.result.verification_ids) <= verification_ids:
                raise InvalidInputError(
                    "Assessment result references missing verification."
                )


@dataclass(frozen=True)
class AssessmentInstance:
    instance_id: str
    assessment_id: str
    assessment_version: str
    learner_reference: str
    language_id: str | None
    language_version: str | None
    environment: str
    status: InstanceStatus
    started_at: str
    completed_at: str | None
    attempts: tuple[AssessmentAttempt, ...]
    schema_version: int = ASSESSMENT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        for name in ("instance_id", "assessment_id"):
            _require_id(getattr(self, name), name)
        _require_text(self.learner_reference, "learner_reference")
        _require_text(self.environment, "environment")
        if not _SEMVER.fullmatch(self.assessment_version):
            raise InvalidInputError("Assessment instance version is invalid.")
        if self.language_version is not None and self.language_id is None:
            raise InvalidInputError("Instance language_version requires a language_id.")
        _require_timestamp(self.started_at, "instance started_at")
        if self.completed_at is not None:
            _require_timestamp(self.completed_at, "instance completed_at")
        if self.schema_version != ASSESSMENT_SCHEMA_VERSION:
            raise InvalidInputError("Unsupported assessment instance schema version.")
        if not self.attempts:
            raise InvalidInputError("Assessment instances require an attempt.")
        numbers = tuple(item.number for item in self.attempts)
        if numbers != tuple(range(1, len(numbers) + 1)):
            raise InvalidInputError("Assessment attempts must be sequential.")
        if len({item.attempt_id for item in self.attempts}) != len(self.attempts):
            raise InvalidInputError("Assessment attempt IDs must be unique.")
        for attempt in self.attempts:
            if attempt.result is not None and (
                attempt.result.assessment_id != self.assessment_id
                or attempt.result.assessment_version != self.assessment_version
                or attempt.result.instance_id != self.instance_id
            ):
                raise InvalidInputError(
                    "Assessment result references another instance."
                )

    @property
    def current_attempt(self) -> AssessmentAttempt:
        return self.attempts[-1]

    def to_dict(self) -> dict[str, JsonValue]:
        return _json_object(self)


def assessment_from_dict(raw: dict[str, object]) -> Assessment:
    """Parse an assessment definition after JSON Schema validation."""
    plan_raw = _mapping(raw, "plan")
    criteria = tuple(
        RubricCriterion(
            criterion_id=_str(item, "criterion_id"),
            title=_str(item, "title"),
            description=_str(item, "description"),
            measures=_str(item, "measures"),
            rationale=_str(item, "rationale"),
            competency_id=_str(item, "competency_id"),
            dimension=CompetencyDimension(_str(item, "dimension")),
            observable_indicators=_strings(item, "observable_indicators"),
            evidence_requirement_ids=_strings(item, "evidence_requirement_ids"),
            required=_bool(item, "required"),
        )
        for item in _objects(plan_raw, "rubric")
    )
    targets = tuple(
        CompetencyTarget(
            competency_id=_str(item, "competency_id"),
            dimensions=tuple(
                CompetencyDimension(value) for value in _strings(item, "dimensions")
            ),
            required_level=(
                ProficiencyLevel(_int(item, "required_level"))
                if item["required_level"] is not None
                else None
            ),
        )
        for item in _objects(plan_raw, "target_competencies")
    )
    tasks = tuple(
        AssessmentTask(
            task_id=_str(item, "task_id"),
            description=_str(item, "description"),
            evidence_requirement_ids=_strings(item, "evidence_requirement_ids"),
            permitted_assistance=tuple(
                AssistanceLevel(value)
                for value in _strings(item, "permitted_assistance")
            ),
        )
        for item in _objects(plan_raw, "tasks")
    )
    evidence_requirements = tuple(
        EvidenceRequirement(
            requirement_id=_str(item, "requirement_id"),
            description=_str(item, "description"),
            accepted_kinds=tuple(
                EvidenceKind(value) for value in _strings(item, "accepted_kinds")
            ),
            required=_bool(item, "required"),
        )
        for item in _objects(plan_raw, "evidence_requirements")
    )
    verification_requirements = tuple(
        VerificationRequirement(
            requirement_id=_str(item, "requirement_id"),
            method=_str(item, "method"),
            description=_str(item, "description"),
            required=_bool(item, "required"),
        )
        for item in _objects(plan_raw, "verification_requirements")
    )
    pass_raw = _mapping(plan_raw, "pass_criteria")
    plan = AssessmentPlan(
        target_competencies=targets,
        curriculum_objective_ids=_strings(plan_raw, "curriculum_objective_ids"),
        tasks=tasks,
        evidence_requirements=evidence_requirements,
        verification_requirements=verification_requirements,
        rubric=criteria,
        pass_criteria=PassCriteria(
            required_criterion_ids=_strings(pass_raw, "required_criterion_ids"),
            require_required_verifications_pass=_bool(
                pass_raw, "require_required_verifications_pass"
            ),
            require_human_review=_bool(pass_raw, "require_human_review"),
            require_independent_assistance=_bool(
                pass_raw, "require_independent_assistance"
            ),
        ),
        limitations=_strings(plan_raw, "limitations"),
        human_review_reason=cast(str | None, plan_raw["human_review_reason"]),
    )
    return Assessment(
        assessment_id=_str(raw, "assessment_id"),
        version=_str(raw, "version"),
        name=_str(raw, "name"),
        description=_str(raw, "description"),
        assessment_types=tuple(
            AssessmentType(value) for value in _strings(raw, "assessment_types")
        ),
        language_id=cast(str | None, raw["language_id"]),
        language_versions=_strings(raw, "language_versions"),
        difficulty=_str(raw, "difficulty"),
        instructions=_strings(raw, "instructions"),
        constraints=_strings(raw, "constraints"),
        deliverables=_strings(raw, "deliverables"),
        plan=plan,
        lifecycle=AssessmentLifecycle(_str(raw, "lifecycle")),
        created_at=_str(raw, "created_at"),
        author=_str(raw, "author"),
        provenance=_str(raw, "provenance"),
        expected_duration_minutes=cast(int | None, raw["expected_duration_minutes"]),
        schema_version=_int(raw, "schema_version"),
        license=cast(str | None, raw.get("license")),
        attribution=(_strings(raw, "attribution") if "attribution" in raw else ()),
    )


def instance_from_dict(raw: dict[str, object]) -> AssessmentInstance:
    """Parse an assessment instance after JSON Schema validation."""
    attempts: list[AssessmentAttempt] = []
    for item in _objects(raw, "attempts"):
        evidence = tuple(
            _evidence_from_dict(value) for value in _objects(item, "evidence")
        )
        verifications = tuple(
            _verification_from_dict(value) for value in _objects(item, "verifications")
        )
        result_raw = item["result"]
        result = (
            _result_from_dict(cast(dict[str, object], result_raw))
            if isinstance(result_raw, dict)
            else None
        )
        conflicts = tuple(
            EvidenceConflict(
                conflict_id=_str(value, "conflict_id"),
                evidence_ids=_strings(value, "evidence_ids"),
                description=_str(value, "description"),
                requires_review=_bool(value, "requires_review"),
            )
            for value in _objects(item, "conflicts")
        )
        assistance = tuple(
            AssistanceEvent(
                event_id=_str(value, "event_id"),
                occurred_at=_str(value, "occurred_at"),
                task_id=cast(str | None, value["task_id"]),
                criterion_id=cast(str | None, value["criterion_id"]),
                level=(
                    AssistanceLevel(cast(str, value["level"]))
                    if value["level"] is not None
                    else None
                ),
                source=_str(value, "source"),
                description=_str(value, "description"),
                code_generated_or_modified=_bool(value, "code_generated_or_modified"),
                accepted_suggestion=cast(bool | None, value["accepted_suggestion"]),
                later_independent_demonstration=cast(
                    bool | None, value["later_independent_demonstration"]
                ),
            )
            for value in _objects(item, "assistance_history")
        )
        attempts.append(
            AssessmentAttempt(
                attempt_id=_str(item, "attempt_id"),
                number=_int(item, "number"),
                started_at=_str(item, "started_at"),
                status=AttemptStatus(_str(item, "status")),
                submitted_at=cast(str | None, item["submitted_at"]),
                deliverables=_pairs(item, "deliverables"),
                evidence=evidence,
                conflicts=conflicts,
                verifications=verifications,
                assistance_history=assistance,
                learner_explanations=_pairs(item, "learner_explanations"),
                result=result,
            )
        )
    return AssessmentInstance(
        instance_id=_str(raw, "instance_id"),
        assessment_id=_str(raw, "assessment_id"),
        assessment_version=_str(raw, "assessment_version"),
        learner_reference=_str(raw, "learner_reference"),
        language_id=cast(str | None, raw["language_id"]),
        language_version=cast(str | None, raw["language_version"]),
        environment=_str(raw, "environment"),
        status=InstanceStatus(_str(raw, "status")),
        started_at=_str(raw, "started_at"),
        completed_at=cast(str | None, raw["completed_at"]),
        attempts=tuple(attempts),
        schema_version=_int(raw, "schema_version"),
    )


def _evidence_from_dict(raw: dict[str, object]) -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id=_str(raw, "evidence_id"),
        kind=EvidenceKind(_str(raw, "kind")),
        reference=_str(raw, "reference"),
        origin=_str(raw, "origin"),
        observed_at=_str(raw, "observed_at"),
        assessment_id=_str(raw, "assessment_id"),
        instance_id=_str(raw, "instance_id"),
        attempt_id=_str(raw, "attempt_id"),
        competency_id=_str(raw, "competency_id"),
        dimension=CompetencyDimension(_str(raw, "dimension")),
        language_id=cast(str | None, raw["language_id"]),
        language_version=cast(str | None, raw["language_version"]),
        verifier_or_reviewer=cast(str | None, raw["verifier_or_reviewer"]),
        verification_method=_str(raw, "verification_method"),
        assistance_level=(
            AssistanceLevel(cast(str, raw["assistance_level"]))
            if raw["assistance_level"] is not None
            else None
        ),
        reliability=EvidenceReliability(_str(raw, "reliability")),
        relationship=EvidenceRelationship(_str(raw, "relationship")),
        limitations=_strings(raw, "limitations"),
        observation=_str(raw, "observation"),
    )


def _verification_from_dict(raw: dict[str, object]) -> VerificationResult:
    return VerificationResult(
        verification_id=_str(raw, "verification_id"),
        requirement_id=_str(raw, "requirement_id"),
        method=_str(raw, "method"),
        verifier_id=_str(raw, "verifier_id"),
        toolchain=_str(raw, "toolchain"),
        toolchain_version=_str(raw, "toolchain_version"),
        input_references=_strings(raw, "input_references"),
        environment=_str(raw, "environment"),
        status=VerificationStatus(_str(raw, "status")),
        diagnostics=_str(raw, "diagnostics"),
        occurred_at=_str(raw, "occurred_at"),
        exit_status=cast(int | None, raw["exit_status"]),
        timed_out=_bool(raw, "timed_out"),
        resource_limited=_bool(raw, "resource_limited"),
        reproducible=cast(bool | None, raw["reproducible"]),
        evidence_ids=_strings(raw, "evidence_ids"),
        limitations=_strings(raw, "limitations"),
        isolation=cast(str | None, raw.get("isolation")),
    )


def _result_from_dict(raw: dict[str, object]) -> AssessmentResult:
    findings = tuple(
        CriterionFinding(
            criterion_id=_str(value, "criterion_id"),
            outcome=CriterionOutcome(_str(value, "outcome")),
            evidence_ids=_strings(value, "evidence_ids"),
            explanation=_str(value, "explanation"),
            confidence=Confidence(_str(value, "confidence")),
            limitations=_strings(value, "limitations"),
            interpreted_by=_str(value, "interpreted_by"),
        )
        for value in _objects(raw, "criterion_findings")
    )
    decisions = tuple(
        ReviewDecision(
            decision_id=_str(value, "decision_id"),
            reviewer_id=_str(value, "reviewer_id"),
            decided_at=_str(value, "decided_at"),
            decision=ReviewDecisionKind(_str(value, "decision")),
            explanation=_str(value, "explanation"),
            evidence_ids=_strings(value, "evidence_ids"),
            criterion_id=cast(str | None, value["criterion_id"]),
            override_rationale=cast(str | None, value["override_rationale"]),
            final_outcome=(
                AssessmentOutcome(cast(str, value["final_outcome"]))
                if value["final_outcome"] is not None
                else None
            ),
        )
        for value in _objects(raw, "review_decisions")
    )
    return AssessmentResult(
        result_id=_str(raw, "result_id"),
        assessment_id=_str(raw, "assessment_id"),
        assessment_version=_str(raw, "assessment_version"),
        instance_id=_str(raw, "instance_id"),
        attempt_id=_str(raw, "attempt_id"),
        outcome=AssessmentOutcome(_str(raw, "outcome")),
        criterion_findings=findings,
        verification_ids=_strings(raw, "verification_ids"),
        evidence_ids=_strings(raw, "evidence_ids"),
        assistance_classification=_str(raw, "assistance_classification"),
        confidence=Confidence(_str(raw, "confidence")),
        limitations=_strings(raw, "limitations"),
        unresolved_issues=_strings(raw, "unresolved_issues"),
        explanation=_str(raw, "explanation"),
        recommendations=_strings(raw, "recommendations"),
        decided_by=_str(raw, "decided_by"),
        decided_at=_str(raw, "decided_at"),
        human_review_required=_bool(raw, "human_review_required"),
        review_decisions=decisions,
        schema_version=_int(raw, "schema_version"),
    )


def _json_object(value: Assessment | AssessmentInstance) -> dict[str, JsonValue]:
    return cast(dict[str, JsonValue], json.loads(json.dumps(asdict(value))))


def _require_id(value: str, name: str) -> None:
    if not _IDENTIFIER.fullmatch(value):
        raise InvalidInputError(f"Invalid {name} {value!r}.")


def _require_unique_ids(values: tuple[str, ...], label: str) -> None:
    if len(set(values)) != len(values):
        raise InvalidInputError(f"Duplicate {label} reference.")
    for value in values:
        _require_id(value, label)


def _require_text(value: str, name: str) -> None:
    if not value.strip():
        raise InvalidInputError(f"{name} must not be empty.")


def _require_timestamp(value: str, name: str) -> None:
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidInputError(f"Invalid {name} timestamp {value!r}.") from exc


def _mapping(raw: dict[str, object], name: str) -> dict[str, object]:
    value = raw[name]
    if not isinstance(value, dict):
        raise InvalidInputError(f"{name} must be an object.")
    return cast(dict[str, object], value)


def _objects(raw: dict[str, object], name: str) -> tuple[dict[str, object], ...]:
    value = raw[name]
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise InvalidInputError(f"{name} must be an array of objects.")
    return tuple(cast(dict[str, object], item) for item in value)


def _str(raw: dict[str, object], name: str) -> str:
    value = raw[name]
    if not isinstance(value, str):
        raise InvalidInputError(f"{name} must be a string.")
    return value


def _strings(raw: dict[str, object], name: str) -> tuple[str, ...]:
    value = raw[name]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise InvalidInputError(f"{name} must be an array of strings.")
    return tuple(cast(list[str], value))


def _bool(raw: dict[str, object], name: str) -> bool:
    value = raw[name]
    if not isinstance(value, bool):
        raise InvalidInputError(f"{name} must be a boolean.")
    return value


def _int(raw: dict[str, object], name: str) -> int:
    value = raw[name]
    if not isinstance(value, int) or isinstance(value, bool):
        raise InvalidInputError(f"{name} must be an integer.")
    return value


def _pairs(raw: dict[str, object], name: str) -> tuple[tuple[str, str], ...]:
    value = raw[name]
    if not isinstance(value, list):
        raise InvalidInputError(f"{name} must be an array of string pairs.")
    pairs: list[tuple[str, str]] = []
    for item in value:
        if (
            not isinstance(item, list)
            or len(item) != 2
            or not isinstance(item[0], str)
            or not isinstance(item[1], str)
        ):
            raise InvalidInputError(f"{name} must be an array of string pairs.")
        pairs.append((item[0], item[1]))
    return tuple(pairs)
