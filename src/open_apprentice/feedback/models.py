"""Typed contracts and deterministic privacy checks for repository feedback."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit

from open_apprentice import __version__
from open_apprentice.environment import utc_now, validate_document
from open_apprentice.errors import ConfigurationError, InvalidInputError

MINIMUM_COHORT_SIZE = 10
NOTICE_VERSION = 1
MAX_FEEDBACK_TEXT_LENGTH = 4_000
MAX_REPRODUCTION_STEPS = 20


class FeedbackCategory(StrEnum):
    FRAMEWORK_DEFECT = "framework_defect"
    CLI_USABILITY = "cli_usability"
    DOCUMENTATION_PROBLEM = "documentation_problem"
    LANGUAGE_KNOWLEDGE_CORRECTION = "language_knowledge_correction"
    CURRICULUM_ISSUE = "curriculum_issue"
    LESSON_FEEDBACK = "lesson_feedback"
    ASSIGNMENT_ISSUE = "assignment_issue"
    ASSESSMENT_ISSUE = "assessment_issue"
    INSTRUCTIONAL_QUALITY = "instructional_quality"
    FEATURE_REQUEST = "feature_request"
    PRIVACY_SECURITY_CONCERN = "privacy_security_concern"


class FeedbackPurpose(StrEnum):
    FRAMEWORK_DIAGNOSTICS = "framework_diagnostics"
    CURRICULUM_FEEDBACK = "curriculum_feedback"
    LANGUAGE_KNOWLEDGE = "language_knowledge"


class FeedbackStatus(StrEnum):
    DRAFT = "draft"
    LOCALLY_RECORDED = "locally_recorded"
    PRIVACY_VALIDATION_PENDING = "privacy_validation_pending"
    READY_FOR_USER_REVIEW = "ready_for_user_review"
    APPROVED_FOR_SUBMISSION = "approved_for_submission"
    EXPORTED = "exported"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NEEDS_ADDITIONAL_INFORMATION = "needs_additional_information"
    RESOLVED = "resolved"
    WITHDRAWN = "withdrawn"


class ConsentPurpose(StrEnum):
    FRAMEWORK_DIAGNOSTICS = "framework_diagnostics"
    CURRICULUM_FEEDBACK = "curriculum_feedback"
    LEARNING_STATISTICS = "learning_statistics"
    LANGUAGE_KNOWLEDGE = "language_knowledge"
    FEATURE_USAGE = "feature_usage"


class DataClassification(StrEnum):
    PUBLIC_FRAMEWORK = "A"
    LOCAL_OPERATIONAL = "B"
    PRIVATE_STUDENT = "C"
    SENSITIVE_DERIVED = "D"
    APPROVED_AGGREGATE = "E"


class ClassifiedDataKind(StrEnum):
    FRAMEWORK_SOURCE = "framework_source"
    LOCAL_CONFIGURATION = "local_configuration"
    STUDENT_RECORD = "student_record"
    LEARNING_PATTERN = "learning_pattern"
    AGGREGATE_CANDIDATE = "aggregate_candidate"
    APPROVED_AGGREGATE = "approved_aggregate"


_DATA_CLASSIFICATIONS = {
    ClassifiedDataKind.FRAMEWORK_SOURCE: DataClassification.PUBLIC_FRAMEWORK,
    ClassifiedDataKind.LOCAL_CONFIGURATION: DataClassification.LOCAL_OPERATIONAL,
    ClassifiedDataKind.STUDENT_RECORD: DataClassification.PRIVATE_STUDENT,
    ClassifiedDataKind.LEARNING_PATTERN: DataClassification.SENSITIVE_DERIVED,
    ClassifiedDataKind.AGGREGATE_CANDIDATE: DataClassification.SENSITIVE_DERIVED,
    ClassifiedDataKind.APPROVED_AGGREGATE: DataClassification.APPROVED_AGGREGATE,
}


def classify_data(kind: ClassifiedDataKind) -> DataClassification:
    return _DATA_CLASSIFICATIONS[kind]


class AggregateType(StrEnum):
    ASSIGNMENT_OUTCOMES = "assignment_outcomes"
    ASSIGNMENT_DIFFICULTY = "assignment_difficulty"
    COMPETENCY_GAPS = "competency_gaps"
    LANGUAGE_FEATURE_DIFFICULTY = "language_feature_difficulty"
    ASSESSMENT_OUTCOMES = "assessment_outcomes"
    INSTRUCTION_QUALITY = "instruction_quality"


AGGREGATE_CATEGORIES: dict[AggregateType, tuple[str, ...]] = {
    AggregateType.ASSIGNMENT_OUTCOMES: (
        "completed",
        "not_completed",
        "infrastructure_failure",
        "assistance_required",
    ),
    AggregateType.ASSIGNMENT_DIFFICULTY: (
        "too_easy",
        "appropriate",
        "too_difficult",
        "unclear",
    ),
    AggregateType.COMPETENCY_GAPS: (
        "knowledge",
        "implementation",
        "reasoning",
        "testing",
        "engineering",
        "retention",
        "independence",
    ),
    AggregateType.LANGUAGE_FEATURE_DIFFICULTY: (
        "syntax",
        "semantics",
        "types",
        "standard_library",
        "concurrency",
        "tooling",
        "version_migration",
    ),
    AggregateType.ASSESSMENT_OUTCOMES: (
        "demonstrated",
        "not_demonstrated",
        "inconclusive",
        "infrastructure_failure",
        "ambiguous_question",
    ),
    AggregateType.INSTRUCTION_QUALITY: (
        "clear",
        "unclear",
        "needs_examples",
        "missing_prerequisite",
        "hint_too_vague",
        "hint_too_revealing",
    ),
}


class ProposalType(StrEnum):
    KNOWLEDGE_CORRECTION = "knowledge_correction"
    CURRICULUM_IMPROVEMENT = "curriculum_improvement"
    ASSIGNMENT_REVIEW = "assignment_review"
    ASSESSMENT_REVIEW = "assessment_review"


_FEEDBACK_PURPOSES: dict[FeedbackCategory, FeedbackPurpose] = {
    FeedbackCategory.FRAMEWORK_DEFECT: FeedbackPurpose.FRAMEWORK_DIAGNOSTICS,
    FeedbackCategory.CLI_USABILITY: FeedbackPurpose.FRAMEWORK_DIAGNOSTICS,
    FeedbackCategory.DOCUMENTATION_PROBLEM: FeedbackPurpose.FRAMEWORK_DIAGNOSTICS,
    FeedbackCategory.LANGUAGE_KNOWLEDGE_CORRECTION: FeedbackPurpose.LANGUAGE_KNOWLEDGE,
    FeedbackCategory.CURRICULUM_ISSUE: FeedbackPurpose.CURRICULUM_FEEDBACK,
    FeedbackCategory.LESSON_FEEDBACK: FeedbackPurpose.CURRICULUM_FEEDBACK,
    FeedbackCategory.ASSIGNMENT_ISSUE: FeedbackPurpose.CURRICULUM_FEEDBACK,
    FeedbackCategory.ASSESSMENT_ISSUE: FeedbackPurpose.CURRICULUM_FEEDBACK,
    FeedbackCategory.INSTRUCTIONAL_QUALITY: FeedbackPurpose.CURRICULUM_FEEDBACK,
    FeedbackCategory.FEATURE_REQUEST: FeedbackPurpose.FRAMEWORK_DIAGNOSTICS,
    FeedbackCategory.PRIVACY_SECURITY_CONCERN: FeedbackPurpose.FRAMEWORK_DIAGNOSTICS,
}

_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_SECRET = re.compile(
    r"\b(?:api[_-]?key|access[_-]?token|password|passwd|secret|authorization)"
    r"\b\s*[:=]\s*\S+",
    re.IGNORECASE,
)
_BEARER = re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]+=*", re.IGNORECASE)
_PRIVATE_PATH = re.compile(
    r"(?:[A-Za-z]:\\(?:Users|Documents and Settings)\\|/(?:home|Users|root)/)",
    re.IGNORECASE,
)
_IDENTIFIER_FIELD = re.compile(
    r"\b(?:student|learner)[_-]?(?:id|name|email|profile)\b", re.IGNORECASE
)
_PUBLIC_ID = re.compile(r"^[a-z][a-z0-9._:/-]{0,127}$")
_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_-]{0,63}$")
_WEEK = re.compile(r"^(\d{4})-W(\d{2})$")
_PYTHON_VERSION = re.compile(r"^\d+\.\d+(?:\.\d+)?$")


def feedback_purpose(category: FeedbackCategory) -> FeedbackPurpose:
    return _FEEDBACK_PURPOSES[category]


@dataclass(frozen=True)
class FeedbackReport:
    feedback_id: str
    category: FeedbackCategory
    component: str
    public_reference: str | None
    framework_version: str
    language_id: str | None
    language_version: str | None
    description: str
    expected_behavior: str | None
    actual_behavior: str | None
    reproduction_steps: tuple[str, ...]
    diagnostics: dict[str, str]
    status: FeedbackStatus
    created_at: str
    updated_at: str
    history: tuple[dict[str, str], ...]
    destination: str | None = None
    external_reference: str | None = None

    @property
    def purpose(self) -> FeedbackPurpose:
        return feedback_purpose(self.category)

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "feedback_id": self.feedback_id,
            "category": self.category.value,
            "purpose": self.purpose.value,
            "component": self.component,
            "public_reference": self.public_reference,
            "framework_version": self.framework_version,
            "language_id": self.language_id,
            "language_version": self.language_version,
            "description": self.description,
            "expected_behavior": self.expected_behavior,
            "actual_behavior": self.actual_behavior,
            "reproduction_steps": list(self.reproduction_steps),
            "diagnostics": dict(self.diagnostics),
            "privacy_classification": "potentially_sensitive_derived",
            "status": self.status.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "history": [dict(item) for item in self.history],
            "destination": self.destination,
            "external_reference": self.external_reference,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> FeedbackReport:
        validate_document(raw, "feedback_report")
        try:
            category = FeedbackCategory(raw["category"])
            if raw["purpose"] != feedback_purpose(category).value:
                raise ConfigurationError(
                    "Feedback purpose does not match its category."
                )
            return cls(
                feedback_id=raw["feedback_id"],
                category=category,
                component=raw["component"],
                public_reference=raw["public_reference"],
                framework_version=raw["framework_version"],
                language_id=raw["language_id"],
                language_version=raw["language_version"],
                description=raw["description"],
                expected_behavior=raw["expected_behavior"],
                actual_behavior=raw["actual_behavior"],
                reproduction_steps=tuple(raw["reproduction_steps"]),
                diagnostics=dict(raw["diagnostics"]),
                status=FeedbackStatus(raw["status"]),
                created_at=raw["created_at"],
                updated_at=raw["updated_at"],
                history=tuple(dict(item) for item in raw["history"]),
                destination=raw["destination"],
                external_reference=raw["external_reference"],
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError("Invalid repository feedback record.") from exc


@dataclass(frozen=True)
class PrivacyFinding:
    field: str
    reason: str


def validate_feedback_privacy(report: FeedbackReport) -> tuple[PrivacyFinding, ...]:
    findings: list[PrivacyFinding] = []
    texts: list[tuple[str, str]] = [("description", report.description)]
    if report.expected_behavior:
        texts.append(("expected_behavior", report.expected_behavior))
    if report.actual_behavior:
        texts.append(("actual_behavior", report.actual_behavior))
    texts.extend(
        (f"reproduction_steps[{index}]", step)
        for index, step in enumerate(report.reproduction_steps)
    )
    for field, text in texts:
        if _EMAIL.search(text):
            findings.append(PrivacyFinding(field, "possible personal email address"))
        if _SECRET.search(text) or _BEARER.search(text):
            findings.append(PrivacyFinding(field, "possible credential or secret"))
        if _PRIVATE_PATH.search(text):
            findings.append(PrivacyFinding(field, "possible machine-specific path"))
        if _IDENTIFIER_FIELD.search(text):
            findings.append(PrivacyFinding(field, "possible learner identifier"))
    return tuple(findings)


@dataclass(frozen=True)
class ContentProposal:
    proposal_id: str
    proposal_type: ProposalType
    affected_id: str
    language_id: str | None
    language_version: str | None
    current_knowledge_version: str | None
    curriculum_id: str | None
    curriculum_version: str | None
    objective_id: str | None
    problem: str
    proposed_change: str
    supporting_evidence: tuple[dict[str, str], ...]
    authoritative_sources: tuple[str, ...]
    expected_benefit: str
    potential_consequences: str
    validation_requirements: str
    status: FeedbackStatus
    created_at: str
    updated_at: str
    history: tuple[dict[str, str], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "proposal_id": self.proposal_id,
            "proposal_type": self.proposal_type.value,
            "affected_id": self.affected_id,
            "language_id": self.language_id,
            "language_version": self.language_version,
            "current_knowledge_version": self.current_knowledge_version,
            "curriculum_id": self.curriculum_id,
            "curriculum_version": self.curriculum_version,
            "objective_id": self.objective_id,
            "problem": self.problem,
            "proposed_change": self.proposed_change,
            "supporting_evidence": [dict(item) for item in self.supporting_evidence],
            "authoritative_sources": list(self.authoritative_sources),
            "expected_benefit": self.expected_benefit,
            "potential_consequences": self.potential_consequences,
            "validation_requirements": self.validation_requirements,
            "privacy_classification": "potentially_sensitive_derived",
            "status": self.status.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "history": [dict(item) for item in self.history],
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ContentProposal:
        validate_document(raw, "content_proposal")
        try:
            proposal = cls(
                proposal_id=raw["proposal_id"],
                proposal_type=ProposalType(raw["proposal_type"]),
                affected_id=raw["affected_id"],
                language_id=raw["language_id"],
                language_version=raw["language_version"],
                current_knowledge_version=raw["current_knowledge_version"],
                curriculum_id=raw["curriculum_id"],
                curriculum_version=raw["curriculum_version"],
                objective_id=raw["objective_id"],
                problem=raw["problem"],
                proposed_change=raw["proposed_change"],
                supporting_evidence=tuple(
                    dict(item) for item in raw["supporting_evidence"]
                ),
                authoritative_sources=tuple(raw["authoritative_sources"]),
                expected_benefit=raw["expected_benefit"],
                potential_consequences=raw["potential_consequences"],
                validation_requirements=raw["validation_requirements"],
                status=FeedbackStatus(raw["status"]),
                created_at=raw["created_at"],
                updated_at=raw["updated_at"],
                history=tuple(dict(item) for item in raw["history"]),
            )
            validate_content_proposal(proposal)
            return proposal
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError(
                "Invalid curriculum or knowledge proposal."
            ) from exc


def validate_content_proposal(proposal: ContentProposal) -> tuple[PrivacyFinding, ...]:
    validate_document(proposal.to_dict(), "content_proposal")
    _validate_public_identifier(proposal.affected_id, "affected_id", optional=False)
    if proposal.proposal_type == ProposalType.KNOWLEDGE_CORRECTION:
        if not all(
            (
                proposal.language_id,
                proposal.language_version,
                proposal.current_knowledge_version,
                proposal.authoritative_sources,
            )
        ):
            raise InvalidInputError(
                "Knowledge corrections require language/version, current knowledge "
                "version, and at least one authoritative source."
            )
    else:
        if not all(
            (
                proposal.curriculum_id,
                proposal.curriculum_version,
                proposal.objective_id,
            )
        ):
            raise InvalidInputError(
                "Curriculum, assignment, and assessment proposals require the affected "
                "curriculum/version and objective identifier."
            )
    if not proposal.supporting_evidence:
        raise InvalidInputError("A proposal must include supporting evidence.")
    for evidence in proposal.supporting_evidence:
        reference = evidence["reference"]
        if reference.startswith("https://"):
            _validate_public_source_url(reference)
        else:
            _validate_public_identifier(reference, "evidence reference", optional=False)
    for source in proposal.authoritative_sources:
        _validate_public_source_url(source)
    findings: list[PrivacyFinding] = []
    prose = (
        ("problem", proposal.problem),
        ("proposed_change", proposal.proposed_change),
        ("expected_benefit", proposal.expected_benefit),
        ("potential_consequences", proposal.potential_consequences),
        ("validation_requirements", proposal.validation_requirements),
    )
    for field, text in prose:
        if _EMAIL.search(text):
            findings.append(PrivacyFinding(field, "possible personal email address"))
        if _SECRET.search(text) or _BEARER.search(text):
            findings.append(PrivacyFinding(field, "possible credential or secret"))
        if _PRIVATE_PATH.search(text):
            findings.append(PrivacyFinding(field, "possible machine-specific path"))
        if _IDENTIFIER_FIELD.search(text):
            findings.append(PrivacyFinding(field, "possible learner identifier"))
    return tuple(findings)


def _validate_public_source_url(value: str) -> None:
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        _ = parsed.port
    except ValueError as exc:
        raise InvalidInputError(
            "Authoritative source references must be valid public HTTPS URLs."
        ) from exc
    if (
        parsed.scheme != "https"
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
    ):
        raise InvalidInputError(
            "Authoritative source references must be public HTTPS URLs without "
            "credentials or query strings."
        )


def new_content_proposal(
    *,
    proposal_id: str,
    proposal_type: ProposalType,
    affected_id: str,
    problem: str,
    proposed_change: str,
    supporting_evidence: tuple[dict[str, str], ...],
    expected_benefit: str,
    potential_consequences: str,
    validation_requirements: str,
    authoritative_sources: tuple[str, ...] = (),
    language_id: str | None = None,
    language_version: str | None = None,
    current_knowledge_version: str | None = None,
    curriculum_id: str | None = None,
    curriculum_version: str | None = None,
    objective_id: str | None = None,
) -> ContentProposal:
    now = utc_now()
    return ContentProposal(
        proposal_id=proposal_id,
        proposal_type=proposal_type,
        affected_id=affected_id,
        language_id=language_id,
        language_version=language_version,
        current_knowledge_version=current_knowledge_version,
        curriculum_id=curriculum_id,
        curriculum_version=curriculum_version,
        objective_id=objective_id,
        problem=problem,
        proposed_change=proposed_change,
        supporting_evidence=supporting_evidence,
        authoritative_sources=authoritative_sources,
        expected_benefit=expected_benefit,
        potential_consequences=potential_consequences,
        validation_requirements=validation_requirements,
        status=FeedbackStatus.DRAFT,
        created_at=now,
        updated_at=now,
        history=({"status": FeedbackStatus.DRAFT.value, "occurred_at": now},),
    )


@dataclass(frozen=True)
class AggregateEvent:
    aggregate_id: str
    event_type: AggregateType
    framework_version: str
    language_id: str | None
    language_version: str | None
    curriculum_id: str | None
    content_id: str | None
    time_window: str
    cohort_size: int
    counts: dict[str, int]
    consent_reference: str | None
    created_at: str

    @property
    def purpose(self) -> ConsentPurpose:
        return ConsentPurpose.LEARNING_STATISTICS

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "aggregate_id": self.aggregate_id,
            "event_type": self.event_type.value,
            "purpose": self.purpose.value,
            "framework_version": self.framework_version,
            "language_id": self.language_id,
            "language_version": self.language_version,
            "curriculum_id": self.curriculum_id,
            "content_id": self.content_id,
            "aggregate_category": dict(self.counts),
            "aggregate_count": self.cohort_size,
            "time_window": self.time_window,
            "privacy_classification": "potentially_sensitive_derived",
            "validation_status": "validated_locally",
            "consent_reference": self.consent_reference,
            "provenance": "human_entered_aggregate_counts",
            "contributor_count_basis": "human_attested",
            "created_at": self.created_at,
        }

    def to_payload(self, *, consent_granted: bool) -> dict[str, object]:
        payload = self.to_dict()
        payload.pop("aggregate_id")
        payload.pop("created_at")
        payload["consent_reference"] = (
            "learning_statistics-consent-v1" if consent_granted else None
        )
        return payload

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> AggregateEvent:
        validate_document(raw, "aggregate_feedback")
        try:
            event = cls(
                aggregate_id=raw["aggregate_id"],
                event_type=AggregateType(raw["event_type"]),
                framework_version=raw["framework_version"],
                language_id=raw["language_id"],
                language_version=raw["language_version"],
                curriculum_id=raw["curriculum_id"],
                content_id=raw["content_id"],
                time_window=raw["time_window"],
                cohort_size=raw["aggregate_count"],
                counts=dict(raw["aggregate_category"]),
                consent_reference=raw["consent_reference"],
                created_at=raw["created_at"],
            )
            validate_aggregate_event(event, minimum_cohort_size=MINIMUM_COHORT_SIZE)
            return event
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError("Invalid aggregate feedback event.") from exc


def validate_aggregate_event(
    event: AggregateEvent, *, minimum_cohort_size: int
) -> None:
    if (
        not isinstance(minimum_cohort_size, int)
        or isinstance(minimum_cohort_size, bool)
        or minimum_cohort_size < MINIMUM_COHORT_SIZE
    ):
        raise InvalidInputError(
            f"Minimum cohort size cannot be less than {MINIMUM_COHORT_SIZE}."
        )
    if not isinstance(event.event_type, AggregateType):
        raise InvalidInputError("Aggregate event type is not approved.")
    if (
        not isinstance(event.cohort_size, int)
        or isinstance(event.cohort_size, bool)
        or event.cohort_size < 1
    ):
        raise InvalidInputError("Aggregate cohort size must be a positive integer.")
    if not isinstance(event.time_window, str):
        raise InvalidInputError(
            "Time window must use the broad YYYY-Www ISO-week format."
        )
    if event.cohort_size < minimum_cohort_size:
        raise InvalidInputError(
            f"Aggregate suppressed: cohort size {event.cohort_size} is below the "
            f"configured threshold {minimum_cohort_size}; the statistic was not stored."
        )
    expected_categories = set(AGGREGATE_CATEGORIES[event.event_type])
    if set(event.counts) != expected_categories:
        raise InvalidInputError(
            f"{event.event_type.value} requires exactly these aggregate categories: "
            f"{', '.join(sorted(expected_categories))}."
        )
    if any(
        not isinstance(count, int)
        or isinstance(count, bool)
        or count < 0
        or count > event.cohort_size
        for count in event.counts.values()
    ):
        raise InvalidInputError(
            "Aggregate counts must be between zero and cohort size."
        )
    if sum(event.counts.values()) != event.cohort_size:
        raise InvalidInputError(
            "Aggregate category counts must partition the full cohort exactly."
        )
    if aggregate_suppressed(event, minimum_cohort_size=minimum_cohort_size):
        raise InvalidInputError(
            "Aggregate suppressed: a category or its complement is below the "
            f"configured threshold {minimum_cohort_size}; the statistic was not stored."
        )
    match = _WEEK.fullmatch(event.time_window)
    if match is None:
        raise InvalidInputError(
            "Time window must use the broad YYYY-Www ISO-week format."
        )
    try:
        date.fromisocalendar(int(match.group(1)), int(match.group(2)), 1)
    except ValueError as exc:
        raise InvalidInputError("Time window is not a valid ISO week.") from exc
    _validate_public_identifier(event.language_id, "language_id", optional=True)
    _validate_public_identifier(event.curriculum_id, "curriculum_id", optional=True)
    _validate_public_identifier(event.content_id, "content_id", optional=True)
    if event.language_version is not None and not _VERSION.fullmatch(
        event.language_version
    ):
        raise InvalidInputError("Language version contains unsupported characters.")

    required_dimensions: dict[AggregateType, set[str]] = {
        AggregateType.ASSIGNMENT_OUTCOMES: {"curriculum_id", "content_id"},
        AggregateType.ASSIGNMENT_DIFFICULTY: {"curriculum_id", "content_id"},
        AggregateType.COMPETENCY_GAPS: {"curriculum_id", "content_id"},
        AggregateType.LANGUAGE_FEATURE_DIFFICULTY: {
            "language_id",
            "language_version",
            "content_id",
        },
        AggregateType.ASSESSMENT_OUTCOMES: {"curriculum_id", "content_id"},
        AggregateType.INSTRUCTION_QUALITY: {"curriculum_id", "content_id"},
    }
    values = {
        "language_id": event.language_id,
        "language_version": event.language_version,
        "curriculum_id": event.curriculum_id,
        "content_id": event.content_id,
    }
    present_dimensions = {field for field, value in values.items() if value is not None}
    if present_dimensions != required_dimensions[event.event_type]:
        raise InvalidInputError(
            f"{event.event_type.value} requires exactly these aggregate dimensions: "
            f"{', '.join(sorted(required_dimensions[event.event_type]))}."
        )


def validate_settings_document(raw: dict[str, Any]) -> dict[str, Any]:
    validate_document(raw, "privacy_settings")
    if raw["minimum_cohort_size"] < MINIMUM_COHORT_SIZE:
        raise ConfigurationError(
            f"Minimum cohort size cannot be less than {MINIMUM_COHORT_SIZE}."
        )
    return raw


def aggregate_suppressed(event: AggregateEvent, *, minimum_cohort_size: int) -> bool:
    if event.cohort_size < minimum_cohort_size:
        return True
    return any(
        0 < count < minimum_cohort_size
        or 0 < event.cohort_size - count < minimum_cohort_size
        for count in event.counts.values()
    )


@dataclass(frozen=True)
class PrivacySettings:
    telemetry_enabled: bool = False
    minimum_cohort_size: int = MINIMUM_COHORT_SIZE
    purposes: dict[str, dict[str, Any]] | None = None
    consent_history: tuple[dict[str, Any], ...] = ()

    def to_dict(self) -> dict[str, object]:
        purpose_values = self.purposes or {
            purpose.value: {
                "enabled": False,
                "consent_reference": None,
                "updated_at": None,
            }
            for purpose in ConsentPurpose
        }
        return {
            "schema_version": 1,
            "telemetry_enabled": self.telemetry_enabled,
            "minimum_cohort_size": self.minimum_cohort_size,
            "purposes": {
                purpose.value: dict(purpose_values[purpose.value])
                for purpose in ConsentPurpose
            },
            "consent_history": [dict(item) for item in self.consent_history],
            "updated_at": utc_now(),
            "notice_version": NOTICE_VERSION,
        }


def new_feedback_report(
    *,
    feedback_id: str,
    category: FeedbackCategory,
    component: str,
    description: str,
    public_reference: str | None = None,
    language_id: str | None = None,
    language_version: str | None = None,
    expected_behavior: str | None = None,
    actual_behavior: str | None = None,
    reproduction_steps: tuple[str, ...] = (),
    diagnostics: dict[str, str] | None = None,
) -> FeedbackReport:
    now = utc_now()
    return FeedbackReport(
        feedback_id=feedback_id,
        category=category,
        component=component,
        public_reference=public_reference,
        framework_version=__version__,
        language_id=language_id,
        language_version=language_version,
        description=description,
        expected_behavior=expected_behavior,
        actual_behavior=actual_behavior,
        reproduction_steps=reproduction_steps,
        diagnostics=diagnostics or {},
        status=FeedbackStatus.DRAFT,
        created_at=now,
        updated_at=now,
        history=({"status": FeedbackStatus.DRAFT.value, "occurred_at": now},),
    )


def _validate_public_identifier(
    value: str | None, field: str, *, optional: bool
) -> None:
    if value is None and optional:
        return
    if value is None or not _PUBLIC_ID.fullmatch(value):
        raise InvalidInputError(
            f"{field} must be a public, lowercase identifier without personal data."
        )


def validate_feedback_fields(report: FeedbackReport) -> None:
    if not _PUBLIC_ID.fullmatch(report.component):
        raise InvalidInputError(
            "Component must be a short public identifier "
            "(for example, cli or curriculum)."
        )
    _validate_public_identifier(
        report.public_reference, "public_reference", optional=True
    )
    _validate_public_identifier(report.language_id, "language_id", optional=True)
    if report.language_version is not None and not _VERSION.fullmatch(
        report.language_version
    ):
        raise InvalidInputError("Language version contains unsupported characters.")
    if (
        not report.description.strip()
        or len(report.description) > MAX_FEEDBACK_TEXT_LENGTH
    ):
        raise InvalidInputError(
            f"Description must contain 1 to {MAX_FEEDBACK_TEXT_LENGTH} characters."
        )
    for text in (
        report.expected_behavior,
        report.actual_behavior,
        *report.reproduction_steps,
    ):
        if text is not None and len(text) > MAX_FEEDBACK_TEXT_LENGTH:
            raise InvalidInputError(
                f"Feedback text cannot exceed {MAX_FEEDBACK_TEXT_LENGTH} characters."
            )
    if len(report.reproduction_steps) > MAX_REPRODUCTION_STEPS:
        raise InvalidInputError(
            f"At most {MAX_REPRODUCTION_STEPS} reproduction steps are supported."
        )
    for key, value in report.diagnostics.items():
        if key == "os_family" and value not in {"linux", "macos", "windows", "other"}:
            raise InvalidInputError("Diagnostic os_family must be a broad OS category.")
        if key == "python_version" and not _PYTHON_VERSION.fullmatch(value):
            raise InvalidInputError(
                "Diagnostic python_version must be a version number."
            )
        if key in {"toolchain_id", "provider_id"} and not _PUBLIC_ID.fullmatch(value):
            raise InvalidInputError(f"Diagnostic {key} must be a public identifier.")
        if key in {"toolchain_version", "provider_version"} and not _VERSION.fullmatch(
            value
        ):
            raise InvalidInputError(f"Diagnostic {key} must be a version number.")
