"""Every kind of local record under .apprentice/ (FEATURE-025).

Each kind names where its files live, how they are stored, the schema
version this OpenApprentice writes, and how a record at that version is
validated: with the same packaged schema and model loader its store uses.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from open_apprentice.assessment.models import (
    assessment_from_dict,
    instance_from_dict,
)
from open_apprentice.assignments.models import (
    ASSIGNMENT_SCHEMA_VERSION,
    Assignment,
    AssignmentInstance,
)
from open_apprentice.competency.models import profile_from_dict
from open_apprentice.curriculum.models import Curriculum
from open_apprentice.curriculum.store import (
    REVIEW_EVENT_SCHEMA_VERSION,
    validate_review_event,
)
from open_apprentice.environment import (
    SCHEMAS,
    LocalEnvironment,
    packaged_validator,
    validate_document,
)
from open_apprentice.feedback.models import (
    AggregateEvent,
    ContentProposal,
    FeedbackReport,
)
from open_apprentice.knowledge.models import LanguageKnowledge
from open_apprentice.language_intelligence.cache import validate_evidence_references
from open_apprentice.refresher.store import LocalMigrationPlanStore

Document = dict[str, object]
Validator = Callable[[Document, LocalEnvironment], None]

# Not records: lock files, logs, the backups this package makes, and installed
# content packages, which `apprentice content list` checks (ADR 0026).
EXCLUDED_DIRECTORIES = ("tmp", "logs", "backups", "content")


@dataclass(frozen=True)
class RecordKind:
    kind: str
    pattern: re.Pattern[str]  # matched against the path relative to .apprentice/
    format: str  # "json" or "yaml"
    current_version: int
    validate: Validator

    def matches(self, relative: str) -> bool:
        return self.pattern.fullmatch(relative) is not None


def _schema_version(schema_file: str) -> int:
    """The version a packaged schema accepts, read from its `const`."""
    schema = cast(dict[str, object], packaged_validator(schema_file).schema)
    properties = cast(dict[str, dict[str, object]], schema["properties"])
    return cast(int, properties["schema_version"]["const"])


def _contract(
    contract: str, loader: Callable[[Document], object] | None = None
) -> Validator:
    def validate(document: Document, environment: LocalEnvironment) -> None:
        validate_document(document, contract)
        if loader is not None:
            loader(document)

    return validate


def _loader(loader: Callable[[Document], object]) -> Validator:
    def validate(document: Document, environment: LocalEnvironment) -> None:
        loader(document)

    return validate


def _review_event(document: Document, environment: LocalEnvironment) -> None:
    validate_review_event(document)


def _migration_plan(document: Document, environment: LocalEnvironment) -> None:
    LocalMigrationPlanStore(environment).validate_document(document)


def _kind(
    kind: str,
    pattern: str,
    validate: Validator,
    *,
    contract: str | None = None,
    schema_file: str | None = None,
    version: int | None = None,
) -> RecordKind:
    schema = schema_file or (SCHEMAS[contract] if contract else None)
    current = version if version is not None else _schema_version(cast(str, schema))
    record_format = "yaml" if pattern.endswith(r"\.yaml") else "json"
    return RecordKind(kind, re.compile(pattern), record_format, current, validate)


_NAME = r"[^/]+"

RECORD_KINDS: tuple[RecordKind, ...] = (
    _kind("config", r"config\.yaml", _contract("config"), contract="config"),
    _kind("student", r"student\.yaml", _contract("student"), contract="student"),
    _kind("state", r"state\.json", _contract("state"), contract="state"),
    _kind(
        "provider_registry",
        r"providers/providers\.yaml",
        _contract("providers"),
        contract="providers",
    ),
    _kind(
        "language_registry",
        r"languages/registry\.yaml",
        _contract("languages"),
        contract="languages",
    ),
    _kind(
        "language",
        rf"languages/{_NAME}/language\.yaml",
        _contract("language"),
        contract="language",
    ),
    _kind(
        "course_registry",
        r"courses/registry\.yaml",
        _contract("courses"),
        contract="courses",
    ),
    _kind(
        "session",
        rf"records/sessions/{_NAME}\.json",
        _contract("session"),
        contract="session",
    ),
    _kind(
        "agent_execution",
        rf"records/agent-executions/{_NAME}\.json",
        _contract("agent_execution"),
        contract="agent_execution",
    ),
    _kind(
        "agent_approval",
        rf"records/agent-approvals/{_NAME}\.json",
        _contract("agent_approval"),
        contract="agent_approval",
    ),
    _kind(
        "language_discovery",
        rf"cache/language-intelligence/discovery/{_NAME}\.json",
        _contract("language_discovery", validate_evidence_references),
        contract="language_discovery",
    ),
    _kind(
        "competency_profile",
        r"competency/profile\.json",
        _contract("competency_profile", profile_from_dict),
        contract="competency_profile",
    ),
    _kind(
        "adaptive_learning",
        r"adaptive_learning/records\.json",
        _contract("adaptive_learning"),
        contract="adaptive_learning",
    ),
    _kind(
        "assessment_definition",
        rf"assessments/definitions/{_NAME}/{_NAME}\.json",
        _contract("assessment_definition", assessment_from_dict),
        contract="assessment_definition",
    ),
    _kind(
        "assessment_instance",
        rf"assessments/instances/{_NAME}\.json",
        _contract("assessment_instance", instance_from_dict),
        contract="assessment_instance",
    ),
    _kind(
        "assignment_definition",
        rf"assignments/definitions/{_NAME}/{_NAME}\.json",
        _loader(Assignment.from_dict),
        version=ASSIGNMENT_SCHEMA_VERSION,
    ),
    _kind(
        "assignment_instance",
        rf"assignments/instances/{_NAME}\.json",
        _loader(AssignmentInstance.from_dict),
        version=ASSIGNMENT_SCHEMA_VERSION,
    ),
    _kind(
        "knowledge_snapshot",
        rf"curricula/knowledge-snapshots/{_NAME}\.json",
        _loader(LanguageKnowledge.from_dict),
        schema_file="language-knowledge.schema.json",
    ),
    _kind(
        "curriculum_review_event",
        rf"curricula/{_NAME}/{_NAME}\.events/{_NAME}\.json",
        _review_event,
        version=REVIEW_EVENT_SCHEMA_VERSION,
    ),
    _kind(
        "curriculum",
        rf"curricula/(?!knowledge-snapshots/){_NAME}/{_NAME}\.json",
        _loader(Curriculum.from_dict),
        schema_file="curriculum.schema.json",
    ),
    _kind(
        "feedback_report",
        rf"feedback/reports/{_NAME}\.json",
        _loader(FeedbackReport.from_dict),
        contract="feedback_report",
    ),
    _kind(
        "aggregate_feedback",
        rf"feedback/aggregates/{_NAME}\.json",
        _loader(AggregateEvent.from_dict),
        contract="aggregate_feedback",
    ),
    _kind(
        "aggregate_export_record",
        rf"feedback/aggregate-exports/{_NAME}\.json",
        _contract("aggregate_export_record"),
        contract="aggregate_export_record",
    ),
    _kind(
        "content_proposal",
        rf"feedback/proposals/{_NAME}\.json",
        _loader(ContentProposal.from_dict),
        contract="content_proposal",
    ),
    _kind(
        "privacy_settings",
        r"privacy/settings\.json",
        _contract("privacy_settings"),
        contract="privacy_settings",
    ),
    _kind(
        "migration_plan",
        rf"migrations/{_NAME}/{_NAME}\.json",
        _migration_plan,
        schema_file="migration-plan.schema.json",
    ),
)


def kind_for(relative: str) -> RecordKind | None:
    """The kind whose files include this path, if any."""
    for record_kind in RECORD_KINDS:
        if record_kind.matches(relative):
            return record_kind
    return None


def kind_named(kind: str) -> RecordKind:
    for record_kind in RECORD_KINDS:
        if record_kind.kind == kind:
            return record_kind
    raise KeyError(kind)
