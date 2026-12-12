"""Versioned assignment definitions and append-preserving learner records."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import cast
from uuid import uuid4

from open_apprentice.competency.models import AssistanceLevel
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import JsonValue

AI_PROVIDER_SOURCE = "ai_provider"

ASSIGNMENT_SCHEMA_VERSION = 1
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9._-]*$")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_ASSISTANCE_SOURCES = {
    "none",
    "documentation",
    "ai_provider",
    "instructor",
    "peer",
    "tool",
    "other",
}


class AssignmentType(StrEnum):
    GUIDED_EXERCISE = "guided_exercise"
    INDEPENDENT_EXERCISE = "independent_exercise"
    DEBUGGING_CHALLENGE = "debugging_challenge"
    CODE_REVIEW = "code_review"
    MODIFICATION = "modification"
    DESIGN_CHALLENGE = "design_challenge"
    PROJECT = "project"
    CAPSTONE = "capstone"


class AssignmentDifficulty(StrEnum):
    INTRODUCTORY = "introductory"
    BASIC = "basic"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class AssignmentStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"


class InstanceStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    SUBMITTED = "submitted"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class AttemptStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class EventType(StrEnum):
    QUESTION = "question"
    RESPONSE = "response"
    EXPLANATION = "explanation"
    HINT_REQUESTED = "hint_requested"
    HINT_PROVIDED = "hint_provided"
    ASSISTANCE_RECORDED = "assistance_recorded"
    WORK_SUBMITTED = "work_submitted"
    PAUSED = "paused"
    RESUMED = "resumed"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


@dataclass(frozen=True)
class Hint:
    level: AssistanceLevel
    content: str

    def __post_init__(self) -> None:
        if self.level == AssistanceLevel.A0 or not self.content.strip():
            raise InvalidInputError(
                "Hints require a non-independent level and content."
            )


@dataclass(frozen=True)
class Assignment:
    assignment_id: str
    title: str
    description: str
    assignment_type: AssignmentType
    difficulty: AssignmentDifficulty
    language_id: str
    language_version: str
    curriculum_id: str
    curriculum_version: str
    objective_ids: tuple[str, ...]
    competency_ids: tuple[str, ...]
    knowledge_entity_ids: tuple[str, ...]
    prerequisites: tuple[str, ...]
    expected_proficiency: str
    expected_assistance: AssistanceLevel
    instructions: tuple[str, ...]
    constraints: tuple[str, ...]
    deliverables: tuple[str, ...]
    acceptance_criteria: tuple[str, ...]
    verification_requirements: tuple[str, ...]
    estimated_effort_minutes: int | None
    version: str
    created_at: str
    source: str
    knowledge_fingerprint: str
    competency_taxonomy_version: str
    hints: tuple[Hint, ...]
    status: AssignmentStatus = AssignmentStatus.DRAFT
    license: str | None = None
    attribution: tuple[str, ...] = ()
    schema_version: int = ASSIGNMENT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        for field_name in (
            "assignment_id",
            "curriculum_id",
            *self.objective_ids,
            *self.competency_ids,
            *self.knowledge_entity_ids,
            *self.prerequisites,
        ):
            _require_identifier(field_name, "assignment reference")
        for name, value in (
            ("assignment version", self.version),
            ("curriculum version", self.curriculum_version),
        ):
            if not _SEMVER.fullmatch(value):
                raise InvalidInputError(f"Invalid {name} {value!r}.")
        for name, value in (
            ("title", self.title),
            ("description", self.description),
            ("language_id", self.language_id),
            ("language_version", self.language_version),
            ("expected_proficiency", self.expected_proficiency),
            ("source", self.source),
            ("knowledge_fingerprint", self.knowledge_fingerprint),
            ("competency_taxonomy_version", self.competency_taxonomy_version),
        ):
            if not value.strip():
                raise InvalidInputError(f"Assignment {name} must not be empty.")
        if not self.objective_ids or not self.competency_ids:
            raise InvalidInputError(
                "Assignments must reference at least one curriculum objective "
                "and competency."
            )
        if any(not value.strip() for value in self.instructions):
            raise InvalidInputError("Assignment instructions must not be empty.")
        if not self.deliverables or not self.acceptance_criteria:
            raise InvalidInputError(
                "Assignments require deliverables and acceptance criteria."
            )
        if self.estimated_effort_minutes is not None and (
            self.estimated_effort_minutes < 1
        ):
            raise InvalidInputError("Estimated effort must be positive.")
        _require_timestamp(self.created_at)
        if self.schema_version != ASSIGNMENT_SCHEMA_VERSION:
            raise InvalidInputError(
                f"Unsupported assignment schema version {self.schema_version}."
            )
        levels = [hint.level for hint in self.hints]
        if levels != sorted(set(levels), key=lambda level: int(level[1])):
            raise InvalidInputError(
                "Assignment hint levels must be unique and ordered."
            )

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "schema_version": self.schema_version,
            "assignment_id": self.assignment_id,
            "title": self.title,
            "description": self.description,
            "assignment_type": self.assignment_type.value,
            "difficulty": self.difficulty.value,
            "language_id": self.language_id,
            "language_version": self.language_version,
            "curriculum_id": self.curriculum_id,
            "curriculum_version": self.curriculum_version,
            "objective_ids": list(self.objective_ids),
            "competency_ids": list(self.competency_ids),
            "knowledge_entity_ids": list(self.knowledge_entity_ids),
            "prerequisites": list(self.prerequisites),
            "expected_proficiency": self.expected_proficiency,
            "expected_assistance": self.expected_assistance.value,
            "instructions": list(self.instructions),
            "constraints": list(self.constraints),
            "deliverables": list(self.deliverables),
            "acceptance_criteria": list(self.acceptance_criteria),
            "verification_requirements": list(self.verification_requirements),
            "estimated_effort_minutes": self.estimated_effort_minutes,
            "version": self.version,
            "created_at": self.created_at,
            "source": self.source,
            "knowledge_fingerprint": self.knowledge_fingerprint,
            "competency_taxonomy_version": self.competency_taxonomy_version,
            "hints": [
                {"level": hint.level.value, "content": hint.content}
                for hint in self.hints
            ],
            "status": self.status.value,
            "license": self.license,
            "attribution": list(self.attribution),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> Assignment:
        _require_schema(raw, "assignment")
        return cls(
            assignment_id=_str(raw, "assignment_id"),
            title=_str(raw, "title"),
            description=_str(raw, "description"),
            assignment_type=AssignmentType(_str(raw, "assignment_type")),
            difficulty=AssignmentDifficulty(_str(raw, "difficulty")),
            language_id=_str(raw, "language_id"),
            language_version=_str(raw, "language_version"),
            curriculum_id=_str(raw, "curriculum_id"),
            curriculum_version=_str(raw, "curriculum_version"),
            objective_ids=_strings(raw, "objective_ids"),
            competency_ids=_strings(raw, "competency_ids"),
            knowledge_entity_ids=_strings(raw, "knowledge_entity_ids"),
            prerequisites=_strings(raw, "prerequisites"),
            expected_proficiency=_str(raw, "expected_proficiency"),
            expected_assistance=AssistanceLevel(_str(raw, "expected_assistance")),
            instructions=_strings(raw, "instructions"),
            constraints=_strings(raw, "constraints"),
            deliverables=_strings(raw, "deliverables"),
            acceptance_criteria=_strings(raw, "acceptance_criteria"),
            verification_requirements=_strings(raw, "verification_requirements"),
            estimated_effort_minutes=cast(int | None, raw["estimated_effort_minutes"]),
            version=_str(raw, "version"),
            created_at=_str(raw, "created_at"),
            source=_str(raw, "source"),
            knowledge_fingerprint=_str(raw, "knowledge_fingerprint"),
            competency_taxonomy_version=_str(raw, "competency_taxonomy_version"),
            hints=tuple(
                Hint(
                    AssistanceLevel(_str(item, "level")),
                    _str(item, "content"),
                )
                for item in _objects(raw, "hints")
            ),
            status=AssignmentStatus(_str(raw, "status")),
            license=cast(str | None, raw["license"]),
            attribution=_strings(raw, "attribution"),
        )


@dataclass(frozen=True)
class InteractionEvent:
    event_id: str
    occurred_at: str
    event_type: EventType
    detail: str | None = None
    assistance_level: AssistanceLevel | None = None
    assistance_source: str | None = None
    ai_generated_code: bool = False
    ai_modified_code: bool = False
    learner_implemented_independently: bool | None = None

    def __post_init__(self) -> None:
        _require_identifier(self.event_id, "event_id")
        _require_timestamp(self.occurred_at)
        if (self.ai_generated_code or self.ai_modified_code) and (
            self.assistance_level != AssistanceLevel.A4
        ):
            raise InvalidInputError("AI code assistance must be recorded at A4.")
        if self.assistance_source is not None and (
            self.assistance_source not in _ASSISTANCE_SOURCES
        ):
            raise InvalidInputError(
                f"Unknown assistance source {self.assistance_source!r}."
            )
        if self.assistance_level == AssistanceLevel.A0 and (
            self.assistance_source != "none"
            or self.ai_generated_code
            or self.ai_modified_code
        ):
            raise InvalidInputError(
                "A0 assistance records must disclose that no assistance was used."
            )
        if self.assistance_level == AssistanceLevel.A1 and (
            self.assistance_source not in {"documentation", "tool"}
        ):
            raise InvalidInputError(
                "A1 is limited to documentation or reference tools."
            )
        if self.assistance_level == AssistanceLevel.A4 and (
            self.assistance_source != "ai_provider"
        ):
            raise InvalidInputError("A4 requires an AI provider assistance source.")
        if self.event_type == EventType.ASSISTANCE_RECORDED and (
            self.assistance_level is None or self.assistance_source is None
        ):
            raise InvalidInputError(
                "Assistance events require a level and an assistance source."
            )

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "event_id": self.event_id,
            "occurred_at": self.occurred_at,
            "event_type": self.event_type.value,
            "detail": self.detail,
            "assistance_level": (
                self.assistance_level.value if self.assistance_level else None
            ),
            "assistance_source": self.assistance_source,
            "ai_generated_code": self.ai_generated_code,
            "ai_modified_code": self.ai_modified_code,
            "learner_implemented_independently": (
                self.learner_implemented_independently
            ),
        }


@dataclass(frozen=True)
class AssignmentEvidence:
    evidence_id: str
    source: str
    source_reference: str
    observed_at: str
    competency_id: str
    objective_id: str
    language_id: str
    language_version: str
    verification_method: str
    independently_verified: bool
    assistance_level: AssistanceLevel | None
    limitations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in (
            "evidence_id",
            "competency_id",
            "objective_id",
        ):
            _require_identifier(getattr(self, name), name)
        for name in (
            "source",
            "source_reference",
            "language_id",
            "language_version",
            "verification_method",
        ):
            if not getattr(self, name).strip():
                raise InvalidInputError(f"Evidence {name} must not be empty.")
        _require_timestamp(self.observed_at)
        if self.independently_verified and self.verification_method == "none":
            raise InvalidInputError(
                "Evidence without a verification method cannot be independently "
                "verified."
            )

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "evidence_id": self.evidence_id,
            "source": self.source,
            "source_reference": self.source_reference,
            "observed_at": self.observed_at,
            "competency_id": self.competency_id,
            "objective_id": self.objective_id,
            "language_id": self.language_id,
            "language_version": self.language_version,
            "verification_method": self.verification_method,
            "independently_verified": self.independently_verified,
            "assistance_level": (
                self.assistance_level.value if self.assistance_level else None
            ),
            "limitations": list(self.limitations),
        }


@dataclass(frozen=True)
class AssignmentAttempt:
    attempt_id: str
    number: int
    started_at: str
    status: AttemptStatus
    submitted_work_reference: str | None = None
    completed_at: str | None = None
    events: tuple[InteractionEvent, ...] = ()
    evidence: tuple[AssignmentEvidence, ...] = ()

    def __post_init__(self) -> None:
        _require_identifier(self.attempt_id, "attempt_id")
        _require_timestamp(self.started_at)
        if self.number < 1:
            raise InvalidInputError("Attempt number must be positive.")
        if self.completed_at is not None:
            _require_timestamp(self.completed_at)
        if self.status == AttemptStatus.COMPLETED and self.completed_at is None:
            raise InvalidInputError(
                "Completed attempts require a completion timestamp."
            )
        if self.status == AttemptStatus.SUBMITTED and not self.submitted_work_reference:
            raise InvalidInputError("Submitted attempts require a work reference.")

    @property
    def ai_guidance_count(self) -> int:
        """Hints an AI provider gave in this attempt (Q-038)."""
        return sum(
            1
            for event in self.events
            if event.event_type == EventType.HINT_PROVIDED
            and event.assistance_source == AI_PROVIDER_SOURCE
        )

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "attempt_id": self.attempt_id,
            "number": self.number,
            "started_at": self.started_at,
            "status": self.status.value,
            "submitted_work_reference": self.submitted_work_reference,
            "completed_at": self.completed_at,
            "events": [event.to_dict() for event in self.events],
            "evidence": [item.to_dict() for item in self.evidence],
        }


@dataclass(frozen=True)
class AssignmentInstance:
    instance_id: str
    assignment_id: str
    assignment_version: str
    student_id: str
    started_at: str
    status: InstanceStatus
    workspace_reference: str | None
    attempts: tuple[AssignmentAttempt, ...]
    completed_at: str | None = None
    schema_version: int = ASSIGNMENT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        _require_identifier(self.instance_id, "instance_id")
        _require_identifier(self.assignment_id, "assignment_id")
        _require_identifier(self.student_id, "student_id")
        if not _SEMVER.fullmatch(self.assignment_version):
            raise InvalidInputError("Invalid assignment instance version.")
        _require_timestamp(self.started_at)
        if self.completed_at is not None:
            _require_timestamp(self.completed_at)
        if self.status == InstanceStatus.COMPLETED and self.completed_at is None:
            raise InvalidInputError("Completed instances require a completion time.")
        if self.schema_version != ASSIGNMENT_SCHEMA_VERSION:
            raise InvalidInputError("Unsupported assignment instance schema version.")
        if not self.attempts:
            raise InvalidInputError("An assignment instance requires an attempt.")
        numbers = [attempt.number for attempt in self.attempts]
        if numbers != list(range(1, len(numbers) + 1)):
            raise InvalidInputError("Assignment attempt numbers must be sequential.")

    @property
    def current_attempt(self) -> AssignmentAttempt:
        return self.attempts[-1]

    def to_dict(self) -> dict[str, JsonValue]:
        return {
            "schema_version": self.schema_version,
            "instance_id": self.instance_id,
            "assignment_id": self.assignment_id,
            "assignment_version": self.assignment_version,
            "student_id": self.student_id,
            "started_at": self.started_at,
            "status": self.status.value,
            "workspace_reference": self.workspace_reference,
            "attempts": [item.to_dict() for item in self.attempts],
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> AssignmentInstance:
        _require_schema(raw, "assignment instance")
        attempts: list[AssignmentAttempt] = []
        for item in _objects(raw, "attempts"):
            events = tuple(
                InteractionEvent(
                    event_id=_str(event, "event_id"),
                    occurred_at=_str(event, "occurred_at"),
                    event_type=EventType(_str(event, "event_type")),
                    detail=cast(str | None, event["detail"]),
                    assistance_level=(
                        AssistanceLevel(cast(str, event["assistance_level"]))
                        if event["assistance_level"] is not None
                        else None
                    ),
                    assistance_source=cast(str | None, event["assistance_source"]),
                    ai_generated_code=cast(bool, event["ai_generated_code"]),
                    ai_modified_code=cast(bool, event["ai_modified_code"]),
                    learner_implemented_independently=cast(
                        bool | None, event["learner_implemented_independently"]
                    ),
                )
                for event in _nested_objects(item, "events")
            )
            evidence = tuple(
                AssignmentEvidence(
                    evidence_id=_str(entry, "evidence_id"),
                    source=_str(entry, "source"),
                    source_reference=_str(entry, "source_reference"),
                    observed_at=_str(entry, "observed_at"),
                    competency_id=_str(entry, "competency_id"),
                    objective_id=_str(entry, "objective_id"),
                    language_id=_str(entry, "language_id"),
                    language_version=_str(entry, "language_version"),
                    verification_method=_str(entry, "verification_method"),
                    independently_verified=cast(bool, entry["independently_verified"]),
                    assistance_level=(
                        AssistanceLevel(cast(str, entry["assistance_level"]))
                        if entry["assistance_level"] is not None
                        else None
                    ),
                    limitations=_strings(entry, "limitations"),
                )
                for entry in _nested_objects(item, "evidence")
            )
            attempts.append(
                AssignmentAttempt(
                    attempt_id=_str(item, "attempt_id"),
                    number=cast(int, item["number"]),
                    started_at=_str(item, "started_at"),
                    status=AttemptStatus(_str(item, "status")),
                    submitted_work_reference=cast(
                        str | None, item["submitted_work_reference"]
                    ),
                    completed_at=cast(str | None, item["completed_at"]),
                    events=events,
                    evidence=evidence,
                )
            )
        return cls(
            instance_id=_str(raw, "instance_id"),
            assignment_id=_str(raw, "assignment_id"),
            assignment_version=_str(raw, "assignment_version"),
            student_id=_str(raw, "student_id"),
            started_at=_str(raw, "started_at"),
            status=InstanceStatus(_str(raw, "status")),
            workspace_reference=cast(str | None, raw["workspace_reference"]),
            attempts=tuple(attempts),
            completed_at=cast(str | None, raw["completed_at"]),
        )


def new_event(
    event_type: EventType,
    *,
    detail: str | None = None,
    assistance_level: AssistanceLevel | None = None,
    assistance_source: str | None = None,
    ai_generated_code: bool = False,
    ai_modified_code: bool = False,
    learner_implemented_independently: bool | None = None,
    occurred_at: str,
) -> InteractionEvent:
    return InteractionEvent(
        event_id=f"event-{uuid4()}",
        occurred_at=occurred_at,
        event_type=event_type,
        detail=detail,
        assistance_level=assistance_level,
        assistance_source=assistance_source,
        ai_generated_code=ai_generated_code,
        ai_modified_code=ai_modified_code,
        learner_implemented_independently=learner_implemented_independently,
    )


def _require_identifier(value: str, name: str) -> None:
    if not _IDENTIFIER.fullmatch(value):
        raise InvalidInputError(f"Invalid {name} {value!r}.")


def _require_timestamp(value: str) -> None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidInputError(f"Invalid timestamp {value!r}.") from exc
    if parsed.tzinfo is None:
        raise InvalidInputError("Timestamps must include a timezone.")


def _require_schema(raw: dict[str, object], label: str) -> None:
    if raw.get("schema_version") != ASSIGNMENT_SCHEMA_VERSION:
        raise InvalidInputError(
            f"Unsupported {label} schema version {raw.get('schema_version')!r}."
        )


def _str(raw: dict[str, object], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str):
        raise InvalidInputError(f"Expected {key} to be text.")
    return value


def _strings(raw: dict[str, object], key: str) -> tuple[str, ...]:
    value = raw.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise InvalidInputError(f"Expected {key} to be a list of text.")
    return tuple(value)


def _objects(raw: dict[str, object], key: str) -> list[dict[str, object]]:
    value = raw.get(key)
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise InvalidInputError(f"Expected {key} to be a list of objects.")
    return cast(list[dict[str, object]], value)


def _nested_objects(raw: dict[str, object], key: str) -> list[dict[str, object]]:
    return _objects(raw, key)
