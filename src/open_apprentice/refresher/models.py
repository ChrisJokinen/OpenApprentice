"""Typed refresher and version migration planning contracts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import cast

from open_apprentice.curriculum.models import ProficiencyLevel
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import JsonValue


class RefresherMode(StrEnum):
    COMPREHENSIVE = "comprehensive"
    QUICK = "quick"
    TOPICS = "topics"
    ADVANCED = "advanced"
    PRACTICAL = "practical"
    VERSION_AWARE = "version_aware"


class RefresherScope(StrEnum):
    COMPLETE = "complete"
    TOPICS = "topics"
    STANDARD_LIBRARY = "standard_library"
    TOOLCHAIN = "toolchain"
    PROJECT_CONTEXT = "project_context"


class FamiliarityState(StrEnum):
    UNKNOWN = "unknown"
    NOT_PREVIOUSLY_COVERED = "not_previously_covered"
    PREVIOUSLY_COVERED = "previously_covered"
    SELF_REPORTED_FAMILIAR = "self_reported_familiar"
    REQUIRES_REFRESH = "requires_refresh"
    EVIDENCE_SUGGESTS_FAMILIARITY = "evidence_suggests_familiarity"
    INDEPENDENTLY_VERIFIED = "independently_verified"


class FamiliaritySource(StrEnum):
    SELF_REPORT = "self_report"
    CURRICULUM_PROGRESS = "curriculum_progress"
    ASSESSMENT = "assessment"
    PROJECT_INSPECTION = "project_inspection"
    FUTURE_ASSESSMENT = "future_assessment"


class LearningEvidenceType(StrEnum):
    RECOGNITION = "recognition"
    RECALL = "recall"
    EXPLANATION = "explanation"
    PRACTICAL_APPLICATION = "practical_application"
    INDEPENDENT_IMPLEMENTATION = "independent_implementation"
    TROUBLESHOOTING = "troubleshooting"


class MigrationGoal(StrEnum):
    COMPATIBILITY_ONLY = "compatibility_only"
    COMPATIBILITY_AND_RECOMMENDED = "compatibility_and_recommended"
    MODERNIZATION = "modernization"
    COMPREHENSIVE = "comprehensive"
    TARGETED = "targeted"


class ChangeClassification(StrEnum):
    ADDED = "added"
    CHANGED = "changed"
    DEPRECATED = "deprecated"
    REMOVED = "removed"
    EXPERIMENTAL = "experimental"
    COMPATIBILITY = "compatibility"
    TOOLCHAIN = "toolchain"
    ECOSYSTEM = "ecosystem"
    RECOMMENDATION = "recommendation"


class ImpactLevel(StrEnum):
    INFORMATIONAL = "informational"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class ActionRequirement(StrEnum):
    MANDATORY = "mandatory"
    RECOMMENDED = "recommended"
    OPTIONAL = "optional"
    INFORMATIONAL = "informational"
    INVESTIGATE = "investigate"
    UNKNOWN = "unknown"


class MigrationStatus(StrEnum):
    DRAFT = "draft"
    READY_FOR_REVIEW = "ready_for_review"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    AWAITING_VERIFICATION = "awaiting_verification"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    ABANDONED = "abandoned"


class TaskStatus(StrEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    DEFERRED = "deferred"


@dataclass(frozen=True)
class RefresherRequest:
    language_id: str
    target_version: str | None = None
    previous_versions: tuple[str, ...] = ()
    last_used: str | None = None
    prior_experience: str | None = None
    familiar_areas: tuple[str, ...] = ()
    strong_areas: tuple[str, ...] = ()
    topics: tuple[str, ...] = ()
    target_proficiency: ProficiencyLevel | None = None
    study_time_minutes: int | None = None
    mode: RefresherMode = RefresherMode.COMPREHENSIVE
    scope: RefresherScope = RefresherScope.COMPLETE
    project_context_available: bool = False
    ai_assistance_available: bool = False

    def __post_init__(self) -> None:
        if not self.language_id.strip():
            raise InvalidInputError("language_id must not be empty.")
        if self.study_time_minutes is not None and self.study_time_minutes < 1:
            raise InvalidInputError("study_time_minutes must be positive.")
        if any(
            not value.strip()
            for value in (*self.familiar_areas, *self.strong_areas, *self.topics)
        ):
            raise InvalidInputError("Refresher areas and topics must not be empty.")
        if (
            self.mode == RefresherMode.TOPICS
            or self.scope == RefresherScope.TOPICS
        ) and not self.topics:
            raise InvalidInputError(
                "Topic mode requires at least one requested topic."
            )


@dataclass(frozen=True)
class FamiliarityEvidence:
    entity_id: str
    state: FamiliarityState
    source: FamiliaritySource
    evidence_type: LearningEvidenceType | None = None
    recorded_at: str | None = None
    reference: str | None = None
    detail: str | None = None

    def __post_init__(self) -> None:
        if not self.entity_id.strip():
            raise InvalidInputError("Familiarity evidence requires an entity_id.")
        if (
            self.state == FamiliarityState.INDEPENDENTLY_VERIFIED
            and self.source != FamiliaritySource.ASSESSMENT
        ):
            raise InvalidInputError(
                "Only assessments may mark knowledge independently verified."
            )
        if (
            self.state == FamiliarityState.INDEPENDENTLY_VERIFIED
            and (not self.reference or not self.reference.strip())
        ):
            raise InvalidInputError(
                "Independently verified familiarity requires an assessment reference."
            )


@dataclass(frozen=True)
class BaselineEntry:
    entity_id: str
    state: FamiliarityState
    evidence_sources: tuple[FamiliaritySource, ...]
    evidence_types: tuple[LearningEvidenceType, ...]
    revisit: bool
    skip_initially: bool
    confirm: bool
    affected_by_version_change: bool
    rationale: str


@dataclass(frozen=True)
class RefresherPlan:
    plan_id: str
    language_id: str
    language_version: str
    curriculum_id: str
    curriculum_version: str
    generated_at: str
    request: RefresherRequest
    baseline: tuple[BaselineEntry, ...]
    objective_ids: tuple[str, ...]
    skipped_objective_ids: tuple[str, ...]
    verification_objective_ids: tuple[str, ...]
    prioritization_reasons: tuple[str, ...]
    knowledge_fingerprint: str


@dataclass(frozen=True)
class ChangeAssessment:
    change_id: str
    entity_id: str
    entity_name: str
    entity_kind: str
    source_change_type: str
    previous_version: str | None
    release: str
    classifications: tuple[ChangeClassification, ...]
    description: str
    impact_level: ImpactLevel
    action_requirement: ActionRequirement
    potential_code_impact: str | None
    potential_behavior_impact: str | None
    curriculum_objective_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    verification_status: str
    rationale: str


@dataclass(frozen=True)
class VersionComparison:
    language_id: str
    source_version: str
    target_version: str
    release_sequence: tuple[str, ...]
    changes: tuple[ChangeAssessment, ...]
    evidence_gaps: tuple[str, ...]


@dataclass(frozen=True)
class MigrationTask:
    task_id: str
    title: str
    category: str
    action: str
    required: bool
    impact_level: ImpactLevel
    change_ids: tuple[str, ...]
    objective_ids: tuple[str, ...]
    prerequisites: tuple[str, ...] = ()
    status: TaskStatus = TaskStatus.NOT_STARTED
    verification_reference: str | None = None


@dataclass(frozen=True)
class MigrationPlan:
    schema_version: int
    plan_id: str
    revision: int
    previous_revision: int | None
    language_id: str
    source_version: str
    target_version: str
    goal: MigrationGoal
    status: MigrationStatus
    created_at: str
    updated_at: str
    knowledge_schema_version: int
    knowledge_metadata_version: str
    knowledge_fingerprint: str
    curriculum_id: str | None
    curriculum_version: str | None
    release_sequence: tuple[str, ...]
    changes: tuple[ChangeAssessment, ...]
    tasks: tuple[MigrationTask, ...]
    unresolved_questions: tuple[str, ...]
    known_risks: tuple[str, ...]
    human_decisions: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, JsonValue]:
        value = json.loads(json.dumps(asdict(self)))
        return cast(dict[str, JsonValue], value)

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> MigrationPlan:
        changes = cast(list[dict[str, object]], raw["changes"])
        tasks = cast(list[dict[str, object]], raw["tasks"])
        return cls(
            schema_version=cast(int, raw["schema_version"]),
            plan_id=cast(str, raw["plan_id"]),
            revision=cast(int, raw["revision"]),
            previous_revision=cast(int | None, raw["previous_revision"]),
            language_id=cast(str, raw["language_id"]),
            source_version=cast(str, raw["source_version"]),
            target_version=cast(str, raw["target_version"]),
            goal=MigrationGoal(cast(str, raw["goal"])),
            status=MigrationStatus(cast(str, raw["status"])),
            created_at=cast(str, raw["created_at"]),
            updated_at=cast(str, raw["updated_at"]),
            knowledge_schema_version=cast(int, raw["knowledge_schema_version"]),
            knowledge_metadata_version=cast(str, raw["knowledge_metadata_version"]),
            knowledge_fingerprint=cast(str, raw["knowledge_fingerprint"]),
            curriculum_id=cast(str | None, raw["curriculum_id"]),
            curriculum_version=cast(str | None, raw["curriculum_version"]),
            release_sequence=tuple(cast(list[str], raw["release_sequence"])),
            changes=tuple(
                ChangeAssessment(
                    change_id=cast(str, item["change_id"]),
                    entity_id=cast(str, item["entity_id"]),
                    entity_name=cast(str, item["entity_name"]),
                    entity_kind=cast(str, item["entity_kind"]),
                    source_change_type=cast(str, item["source_change_type"]),
                    previous_version=cast(str | None, item["previous_version"]),
                    release=cast(str, item["release"]),
                    classifications=tuple(
                        ChangeClassification(value)
                        for value in cast(list[str], item["classifications"])
                    ),
                    description=cast(str, item["description"]),
                    impact_level=ImpactLevel(cast(str, item["impact_level"])),
                    action_requirement=ActionRequirement(
                        cast(str, item["action_requirement"])
                    ),
                    potential_code_impact=cast(
                        str | None, item["potential_code_impact"]
                    ),
                    potential_behavior_impact=cast(
                        str | None, item["potential_behavior_impact"]
                    ),
                    curriculum_objective_ids=tuple(
                        cast(list[str], item["curriculum_objective_ids"])
                    ),
                    evidence_ids=tuple(cast(list[str], item["evidence_ids"])),
                    verification_status=cast(str, item["verification_status"]),
                    rationale=cast(str, item["rationale"]),
                )
                for item in changes
            ),
            tasks=tuple(
                MigrationTask(
                    task_id=cast(str, item["task_id"]),
                    title=cast(str, item["title"]),
                    category=cast(str, item["category"]),
                    action=cast(str, item["action"]),
                    required=cast(bool, item["required"]),
                    impact_level=ImpactLevel(cast(str, item["impact_level"])),
                    change_ids=tuple(cast(list[str], item["change_ids"])),
                    objective_ids=tuple(cast(list[str], item["objective_ids"])),
                    prerequisites=tuple(cast(list[str], item["prerequisites"])),
                    status=TaskStatus(cast(str, item["status"])),
                    verification_reference=cast(
                        str | None, item["verification_reference"]
                    ),
                )
                for item in tasks
            ),
            unresolved_questions=tuple(
                cast(list[str], raw["unresolved_questions"])
            ),
            known_risks=tuple(cast(list[str], raw["known_risks"])),
            human_decisions=tuple(cast(list[str], raw["human_decisions"])),
        )
