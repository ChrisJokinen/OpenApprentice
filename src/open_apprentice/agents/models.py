"""Typed contracts for provider-independent agent execution."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from threading import Event
from typing import TypeAlias
from uuid import uuid4

from open_apprentice.providers.models import JsonValue


class AgentPermission(StrEnum):
    READ_CONTEXT = "read_context"
    DELEGATE_AGENTS = "delegate_agents"


class TrustClassification(StrEnum):
    UNTRUSTED = "untrusted"


class ContextSource(StrEnum):
    USER = "user"
    SUPPLIED_SOURCE = "supplied_source"
    AGENT_OUTPUT = "agent_output"
    WORKSPACE_FILE = "workspace_file"
    RETRIEVED_DOCUMENT = "retrieved_document"


class ExecutionStatus(StrEnum):
    REQUESTED = "requested"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CONSUMED = "consumed"


JsonObject: TypeAlias = dict[str, JsonValue]
Schema: TypeAlias = dict[str, object]


@dataclass(frozen=True)
class AgentDefinition:
    agent_id: str
    name: str
    version: str
    description: str
    purpose: str
    responsibilities: tuple[str, ...]
    input_schema: Schema
    output_schema: Schema
    instructions: str
    capabilities: tuple[str, ...]
    permissions: frozenset[AgentPermission]
    constraints: tuple[str, ...]
    handoffs: frozenset[str]
    approval_requirements: frozenset[str]
    timeout_seconds: int
    max_output_bytes: int
    source: str


@dataclass(frozen=True)
class ContextEntry:
    source: ContextSource
    content: str
    content_type: str = "text/plain"
    trust: TrustClassification = TrustClassification.UNTRUSTED
    permissions: frozenset[AgentPermission] = field(
        default_factory=lambda: frozenset({AgentPermission.READ_CONTEXT})
    )
    metadata: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class AgentExecutionRequest:
    agent_id: str
    task: str
    inputs: JsonObject = field(default_factory=dict)
    context: tuple[ContextEntry, ...] = ()
    provider_id: str | None = None
    requested_capabilities: tuple[str, ...] = ()
    caller_permissions: frozenset[AgentPermission] = field(default_factory=frozenset)
    requested_permissions: frozenset[AgentPermission] = field(default_factory=frozenset)
    timeout_seconds: int | None = None
    execution_id: str = field(default_factory=lambda: str(uuid4()))
    workflow_id: str | None = None
    workflow_step_id: str | None = None
    cancellation_event: Event | None = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class ExecutionTrace:
    agent_path: tuple[str, ...] = ()
    depth: int = 0
    invocation_count: int = 0
    started_monotonic: float = 0.0


@dataclass(frozen=True)
class AgentExecutionResult:
    execution_id: str
    agent_id: str
    agent_version: str | None
    provider_id: str | None
    provider_version: str | None
    status: ExecutionStatus
    output: JsonValue | None
    validation_errors: tuple[str, ...]
    duration_seconds: float | None
    failure_kind: str | None
    failure_message: str | None
    effective_permissions: frozenset[AgentPermission]
    handoff_history: tuple[dict[str, JsonValue], ...] = ()
    approval_history: tuple[dict[str, JsonValue], ...] = ()
    trace: ExecutionTrace = field(default_factory=ExecutionTrace, compare=False)


@dataclass(frozen=True)
class AgentExecutionRecord:
    execution_id: str
    agent_id: str
    agent_version: str | None
    provider_id: str | None
    provider_version: str | None
    status: ExecutionStatus
    requested_at: str
    started_at: str | None = None
    completed_at: str | None = None
    duration_seconds: float | None = None
    failure_kind: str | None = None
    validation_errors: tuple[str, ...] = ()
    effective_permissions: frozenset[AgentPermission] = field(default_factory=frozenset)
    handoff_history: tuple[dict[str, JsonValue], ...] = ()
    approval_history: tuple[dict[str, JsonValue], ...] = ()
    workflow_id: str | None = None
    workflow_step_id: str | None = None


@dataclass(frozen=True)
class HandoffRequest:
    handoff_id: str
    source_execution_id: str
    destination_agent_id: str
    purpose: str
    task: str
    inputs: JsonObject = field(default_factory=dict)
    context: tuple[ContextEntry, ...] = ()
    requested_capabilities: tuple[str, ...] = ("text_interaction",)
    requested_permissions: frozenset[AgentPermission] = frozenset(
        {AgentPermission.READ_CONTEXT}
    )
    expected_output: str = "The destination agent's declared output contract."


@dataclass(frozen=True)
class HandoffResult:
    status: ExecutionStatus
    approval_id: str | None
    execution: AgentExecutionResult | None
    message: str


@dataclass(frozen=True)
class ApprovalRecord:
    approval_id: str
    execution_id: str
    action: str
    context_digest: str
    status: ApprovalStatus
    created_at: str
    expires_at: str
    resolved_at: str | None = None
    lifecycle_history: tuple[dict[str, str], ...] = ()


@dataclass(frozen=True)
class PendingAction:
    """An action awaiting a human decision, with exactly what it would send.

    Given to an approver in the same process; never stored (ADR 0013, Q-035).
    """

    approval: ApprovalRecord
    action: str
    agent_id: str
    purpose: str
    task: str
    inputs: JsonObject
    context: tuple[ContextEntry, ...] = ()


# Shown a pending action, returns True to approve it and False to reject it.
Approver: TypeAlias = Callable[[PendingAction], bool]


@dataclass(frozen=True)
class WorkflowStep:
    step_id: str
    agent_id: str
    input_mapping: dict[str, str]
    required_capabilities: tuple[str, ...]
    permissions: frozenset[AgentPermission]
    approval_required: bool
    on_failure: str


@dataclass(frozen=True)
class WorkflowDefinition:
    workflow_id: str
    name: str
    version: str
    description: str
    input_schema: Schema
    steps: tuple[WorkflowStep, ...]
    source: str


@dataclass(frozen=True)
class WorkflowExecutionResult:
    workflow_id: str
    workflow_version: str
    status: ExecutionStatus
    step_results: tuple[AgentExecutionResult, ...]
    output: JsonValue | None
    failure_step_id: str | None
    failure_message: str | None
    workflow_execution_id: str
    approval_id: str | None = None
