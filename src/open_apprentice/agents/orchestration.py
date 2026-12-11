"""Bounded sequential workflows and approval-gated agent handoffs."""

from __future__ import annotations

import hashlib
import json
import time
from threading import Event
from typing import cast
from uuid import UUID, uuid4, uuid5

import jsonschema

from open_apprentice.agents.models import (
    AgentExecutionRequest,
    AgentExecutionResult,
    AgentPermission,
    ApprovalRecord,
    ApprovalStatus,
    Approver,
    ContextEntry,
    ContextSource,
    ExecutionStatus,
    ExecutionTrace,
    HandoffRequest,
    HandoffResult,
    PendingAction,
    TrustClassification,
    WorkflowDefinition,
    WorkflowExecutionResult,
)
from open_apprentice.agents.registry import AgentRegistry, WorkflowRegistry
from open_apprentice.agents.runtime import AgentRuntime
from open_apprentice.agents.storage import ApprovalStore, ExecutionStore
from open_apprentice.errors import AgentFrameworkError, ApprovalError
from open_apprentice.providers.models import JsonValue


class OrchestrationEngine:
    """Runs bounded, sequential agent workflows and explicit handoffs."""

    def __init__(
        self,
        runtime: AgentRuntime,
        agents: AgentRegistry,
        workflows: WorkflowRegistry,
        execution_store: ExecutionStore,
        approvals: ApprovalStore,
    ) -> None:
        self.runtime = runtime
        self.agents = agents
        self.workflows = workflows
        self.execution_store = execution_store
        self.approvals = approvals

    def run_workflow(
        self,
        workflow_id: str,
        inputs: dict[str, JsonValue],
        *,
        caller_permissions: frozenset[AgentPermission],
        provider_id: str | None = None,
        cancellation_event: Event | None = None,
        workflow_execution_id: str | None = None,
        approval_ids: dict[str, str] | None = None,
        approver: Approver | None = None,
    ) -> WorkflowExecutionResult:
        workflow = self.workflows.get(workflow_id)
        run_id = workflow_execution_id or str(uuid4())
        try:
            UUID(run_id)
        except ValueError as exc:
            raise AgentFrameworkError("Workflow execution ID must be a UUID.") from exc
        approval_ids = approval_ids or {}
        started = time.monotonic()
        completed: dict[str, AgentExecutionResult] = {}
        invocation_count = 0
        input_errors = list(
            jsonschema.Draft202012Validator(workflow.input_schema).iter_errors(inputs)
        )
        if input_errors:
            return self._workflow_failure(
                workflow,
                run_id,
                completed,
                "workflow_inputs",
                "Initial values do not match the workflow input contract.",
                ExecutionStatus.FAILED,
            )
        for step in workflow.steps:
            if invocation_count >= self.runtime.limits.max_invocations:
                return self._workflow_failure(
                    workflow,
                    run_id,
                    completed,
                    step.step_id,
                    "Maximum invocation count reached.",
                    ExecutionStatus.FAILED,
                )
            if time.monotonic() - started >= self.runtime.limits.max_duration_seconds:
                return self._workflow_failure(
                    workflow,
                    run_id,
                    completed,
                    step.step_id,
                    "Maximum workflow duration reached.",
                    ExecutionStatus.TIMED_OUT,
                )
            if not step.permissions <= caller_permissions:
                return self._workflow_failure(
                    workflow,
                    run_id,
                    completed,
                    step.step_id,
                    "Workflow step requests permissions not authorized by its caller.",
                    ExecutionStatus.REJECTED,
                )
            try:
                mapped = _map_inputs(step.input_mapping, inputs, completed)
            except AgentFrameworkError as exc:
                return self._workflow_failure(
                    workflow,
                    run_id,
                    completed,
                    step.step_id,
                    str(exc),
                    ExecutionStatus.FAILED,
                )
            task = mapped.pop("task", None)
            if not isinstance(task, str):
                return self._workflow_failure(
                    workflow,
                    run_id,
                    completed,
                    step.step_id,
                    "Each workflow step must map a string input to task.",
                    ExecutionStatus.FAILED,
                )
            execution_id = str(uuid5(UUID(run_id), step.step_id))
            if step.approval_required:
                approval_action = f"workflow_step:{workflow.workflow_id}:{step.step_id}"
                digest = _context_digest({"task": task, "inputs": mapped})
                approval_id = approval_ids.get(step.step_id)
                try:
                    approval = (
                        self.approvals.get(approval_id)
                        if approval_id
                        else self.approvals.request(
                            execution_id, approval_action, digest
                        )
                    )
                    approval = self._decide(
                        approval,
                        approver,
                        execution_id=execution_id,
                        digest=digest,
                        action=approval_action,
                        agent_id=step.agent_id,
                        purpose=f"Workflow {workflow.workflow_id} step {step.step_id}",
                        task=task,
                        inputs=mapped,
                    )
                    if approval.status == ApprovalStatus.PENDING:
                        return self._workflow_failure(
                            workflow,
                            run_id,
                            completed,
                            step.step_id,
                            "Human approval is pending for this workflow step.",
                            ExecutionStatus.PENDING_APPROVAL,
                            approval_id=approval.approval_id,
                        )
                    if approval.status != ApprovalStatus.APPROVED:
                        return self._workflow_failure(
                            workflow,
                            run_id,
                            completed,
                            step.step_id,
                            f"Workflow step approval is {approval.status.value}.",
                            ExecutionStatus.REJECTED,
                            approval_id=approval.approval_id,
                        )
                    self.approvals.consume(
                        approval.approval_id,
                        execution_id=execution_id,
                        action=approval_action,
                        context_digest=digest,
                    )
                except ApprovalError as exc:
                    return self._workflow_failure(
                        workflow,
                        run_id,
                        completed,
                        step.step_id,
                        str(exc),
                        ExecutionStatus.REJECTED,
                    )
            invocation_count += 1
            trace = ExecutionTrace(
                agent_path=(step.agent_id,),
                depth=0,
                invocation_count=invocation_count,
                started_monotonic=started,
            )
            result = self.runtime.execute(
                AgentExecutionRequest(
                    agent_id=step.agent_id,
                    task=task,
                    inputs=mapped,
                    provider_id=provider_id,
                    caller_permissions=caller_permissions,
                    requested_permissions=step.permissions,
                    execution_id=execution_id,
                    workflow_id=workflow.workflow_id,
                    workflow_step_id=step.step_id,
                    cancellation_event=cancellation_event,
                ),
                trace=trace,
            )
            completed[step.step_id] = result
            if result.status != ExecutionStatus.COMPLETED:
                overall_status = (
                    ExecutionStatus.CANCELLED
                    if result.status == ExecutionStatus.CANCELLED
                    else ExecutionStatus.TIMED_OUT
                    if result.status == ExecutionStatus.TIMED_OUT
                    else ExecutionStatus.FAILED
                )
                return self._workflow_failure(
                    workflow,
                    run_id,
                    completed,
                    step.step_id,
                    result.failure_message or "Required workflow step failed.",
                    overall_status,
                )
        return WorkflowExecutionResult(
            workflow_id=workflow.workflow_id,
            workflow_version=workflow.version,
            status=ExecutionStatus.COMPLETED,
            step_results=tuple(completed.values()),
            output={
                "steps": {
                    step_id: result.output for step_id, result in completed.items()
                }
            },
            failure_step_id=None,
            failure_message=None,
            workflow_execution_id=run_id,
        )

    def execute_handoff(
        self,
        source: AgentExecutionResult,
        handoff: HandoffRequest,
        *,
        caller_permissions: frozenset[AgentPermission],
        provider_id: str | None = None,
        approval_id: str | None = None,
        cancellation_event: Event | None = None,
        approver: Approver | None = None,
    ) -> HandoffResult:
        source_record = self.execution_store.get(source.execution_id)
        if (
            handoff.source_execution_id != source.execution_id
            or source.status != ExecutionStatus.COMPLETED
            or source_record["status"] != ExecutionStatus.COMPLETED.value
            or source_record["agent_id"] != source.agent_id
        ):
            raise AgentFrameworkError(
                "Handoff requires a completed, recorded source execution."
            )
        source_definition = self.agents.get(str(source_record["agent_id"]))
        destination = self.agents.get(handoff.destination_agent_id)
        history = source_record["handoff_history"]
        if isinstance(history, list) and any(
            isinstance(event, dict)
            and event.get("handoff_id") == handoff.handoff_id
            and "child_execution_id" in event
            for event in history
        ):
            raise AgentFrameworkError(
                f"Handoff {handoff.handoff_id!r} has already been executed."
            )
        allowed_source_permissions = frozenset(
            AgentPermission(str(value))
            for value in cast(list[object], source_record["effective_permissions"])
        )
        if (
            AgentPermission.DELEGATE_AGENTS not in allowed_source_permissions
            or AgentPermission.DELEGATE_AGENTS not in caller_permissions
            or destination.agent_id not in source_definition.handoffs
        ):
            raise AgentFrameworkError(
                "This source agent or caller is not authorized for the "
                "requested handoff."
            )
        if (
            not handoff.handoff_id
            or not handoff.purpose.strip()
            or not handoff.task.strip()
            or not handoff.expected_output.strip()
        ):
            raise AgentFrameworkError(
                "Handoff ID, purpose, task, and expected output are required."
            )
        if handoff.destination_agent_id in source.trace.agent_path:
            raise AgentFrameworkError("Circular handoff detected.")
        next_depth = source.trace.depth + 1
        next_invocation = source.trace.invocation_count + 1
        if next_depth > self.runtime.limits.max_depth:
            raise AgentFrameworkError("Maximum agent execution depth reached.")
        if next_invocation > self.runtime.limits.max_invocations:
            raise AgentFrameworkError("Maximum agent invocation count reached.")
        elapsed = time.monotonic() - source.trace.started_monotonic
        if elapsed >= self.runtime.limits.max_duration_seconds:
            raise AgentFrameworkError("Maximum orchestration duration reached.")
        if not set(handoff.requested_capabilities) <= set(destination.capabilities):
            raise AgentFrameworkError(
                "Handoff requests a capability not declared by the destination agent."
            )
        destination_permissions = (
            destination.permissions
            & caller_permissions
            & allowed_source_permissions
            & handoff.requested_permissions
        )
        if destination_permissions != handoff.requested_permissions:
            raise AgentFrameworkError(
                "Handoff permissions exceed the destination, source, or caller grant."
            )
        if any(
            entry.trust != TrustClassification.UNTRUSTED
            or not entry.permissions <= destination_permissions
            for entry in handoff.context
        ):
            raise AgentFrameworkError(
                "Handoff context must be untrusted and authorized for the destination."
            )
        action = f"handoff:{handoff.handoff_id}:{destination.agent_id}"
        digest = _context_digest(
            {
                "source_agent": source.agent_id,
                "destination_agent": destination.agent_id,
                "purpose": handoff.purpose,
                "task": handoff.task,
                "inputs": handoff.inputs,
                "expected_output": handoff.expected_output,
                "context": [
                    {
                        "source": entry.source.value,
                        "content_type": entry.content_type,
                        "content": entry.content,
                        "metadata": list(entry.metadata),
                    }
                    for entry in handoff.context
                ],
                "permissions": sorted(
                    item.value for item in handoff.requested_permissions
                ),
                "capabilities": sorted(handoff.requested_capabilities),
            }
        )
        approval = (
            self.approvals.get(approval_id)
            if approval_id
            else self.approvals.request(source.execution_id, action, digest)
        )
        approval = self._decide(
            approval,
            approver,
            execution_id=source.execution_id,
            digest=digest,
            action=action,
            agent_id=destination.agent_id,
            purpose=handoff.purpose,
            task=handoff.task,
            inputs=handoff.inputs,
            context=handoff.context,
        )
        self.execution_store.append_event(
            source.execution_id,
            "handoff_history",
            {
                "handoff_id": handoff.handoff_id,
                "destination_agent_id": destination.agent_id,
                "status": approval.status.value,
            },
        )
        if approval.status == ApprovalStatus.PENDING:
            self.execution_store.append_event(
                source.execution_id,
                "approval_history",
                {"approval_id": approval.approval_id, "status": "pending"},
            )
            return HandoffResult(
                ExecutionStatus.PENDING_APPROVAL,
                approval.approval_id,
                None,
                "Handoff requires specific human approval before dispatch.",
            )
        if approval.status != ApprovalStatus.APPROVED:
            return HandoffResult(
                ExecutionStatus.REJECTED,
                approval.approval_id,
                None,
                f"Handoff approval is {approval.status.value}.",
            )
        self.approvals.consume(
            approval.approval_id,
            execution_id=source.execution_id,
            action=action,
            context_digest=digest,
        )
        self.execution_store.append_event(
            source.execution_id,
            "approval_history",
            {"approval_id": approval.approval_id, "status": "approved"},
        )
        trace = ExecutionTrace(
            agent_path=source.trace.agent_path + (destination.agent_id,),
            depth=next_depth,
            invocation_count=next_invocation,
            started_monotonic=source.trace.started_monotonic,
        )
        child = self.runtime.execute(
            AgentExecutionRequest(
                agent_id=destination.agent_id,
                task=handoff.task,
                inputs=handoff.inputs,
                context=handoff.context,
                provider_id=provider_id or source.provider_id,
                caller_permissions=destination_permissions,
                requested_permissions=handoff.requested_permissions,
                execution_id=str(uuid4()),
                cancellation_event=cancellation_event,
            ),
            trace=trace,
        )
        self.execution_store.append_event(
            source.execution_id,
            "handoff_history",
            {
                "handoff_id": handoff.handoff_id,
                "destination_agent_id": destination.agent_id,
                "child_execution_id": child.execution_id,
                "status": child.status.value,
            },
        )
        return HandoffResult(
            child.status,
            approval.approval_id,
            child,
            "Handoff execution completed."
            if child.status == ExecutionStatus.COMPLETED
            else child.failure_message or "Handoff execution failed.",
        )

    def proposed_handoffs(
        self, coordinator_result: AgentExecutionResult
    ) -> tuple[HandoffRequest, ...]:
        if coordinator_result.agent_id != "coordinator":
            raise AgentFrameworkError("Only the coordinator produces handoff plans.")
        if coordinator_result.status != ExecutionStatus.COMPLETED:
            raise AgentFrameworkError("Coordinator plan is not a validated result.")
        output = coordinator_result.output
        if not isinstance(output, dict):
            raise AgentFrameworkError("Coordinator output is not a structured object.")
        raw_handoffs = output.get("handoffs")
        if not isinstance(raw_handoffs, list):
            raise AgentFrameworkError("Coordinator output has no handoff plan.")
        proposed: list[HandoffRequest] = []
        for item in raw_handoffs:
            if not isinstance(item, dict):
                raise AgentFrameworkError("Coordinator handoff entry is malformed.")
            entry = item
            context_values = entry.get("context")
            if not isinstance(context_values, list):
                raise AgentFrameworkError("Coordinator context must be a list.")
            context: list[ContextEntry] = []
            for value in context_values:
                if not isinstance(value, dict):
                    raise AgentFrameworkError("Coordinator context entry is malformed.")
                context_entry = value
                try:
                    source_value = context_entry["source"]
                    content_value = context_entry["content"]
                    if not isinstance(source_value, str) or not isinstance(
                        content_value, str
                    ):
                        raise ValueError
                    source = ContextSource(source_value)
                    content = content_value
                except (KeyError, ValueError) as exc:
                    raise AgentFrameworkError(
                        "Coordinator context source is not supported."
                    ) from exc
                context.append(
                    ContextEntry(
                        source=source,
                        content=content,
                        trust=TrustClassification.UNTRUSTED,
                    )
                )
            input_values = entry.get("inputs")
            capability_values = entry.get("required_capabilities")
            permission_values = entry.get("permissions")
            if (
                not isinstance(input_values, dict)
                or not isinstance(capability_values, list)
                or not isinstance(permission_values, list)
            ):
                raise AgentFrameworkError("Coordinator handoff contract is malformed.")
            try:
                requested_permissions = frozenset(
                    AgentPermission(str(value)) for value in permission_values
                )
            except ValueError as exc:
                raise AgentFrameworkError(
                    "Coordinator requested an unsupported permission."
                ) from exc
            proposed.append(
                HandoffRequest(
                    handoff_id=_required_text(entry, "handoff_id"),
                    source_execution_id=coordinator_result.execution_id,
                    destination_agent_id=_required_text(entry, "agent_id"),
                    purpose=_required_text(entry, "purpose"),
                    task=_required_text(entry, "task"),
                    inputs=input_values,
                    context=tuple(context),
                    requested_capabilities=tuple(
                        str(value) for value in capability_values
                    ),
                    requested_permissions=requested_permissions,
                    expected_output=_required_text(entry, "expected_output"),
                )
            )
        return tuple(proposed)

    def dispatch_coordinator_plan(
        self,
        coordinator_result: AgentExecutionResult,
        *,
        caller_permissions: frozenset[AgentPermission],
        provider_id: str | None = None,
        approval_ids: dict[str, str] | None = None,
        approver: Approver | None = None,
    ) -> tuple[HandoffResult, ...]:
        approval_ids = approval_ids or {}
        return tuple(
            self.execute_handoff(
                coordinator_result,
                handoff,
                caller_permissions=caller_permissions,
                provider_id=provider_id,
                approval_id=approval_ids.get(handoff.handoff_id),
                approver=approver,
            )
            for handoff in self.proposed_handoffs(coordinator_result)
        )

    def _decide(
        self,
        approval: ApprovalRecord,
        approver: Approver | None,
        *,
        execution_id: str,
        digest: str,
        action: str,
        agent_id: str,
        purpose: str,
        task: str,
        inputs: dict[str, JsonValue],
        context: tuple[ContextEntry, ...] = (),
    ) -> ApprovalRecord:
        """Let an in-process approver decide a pending approval (Q-035).

        The record must be for exactly this action, so a decision about the
        shown action can never resolve an unrelated approval.
        """
        if approver is None or approval.status != ApprovalStatus.PENDING:
            return approval
        if (
            approval.execution_id != execution_id
            or approval.action != action
            or approval.context_digest != digest
        ):
            raise ApprovalError("Approval does not match this specific action.")
        approved = approver(
            PendingAction(
                approval=approval,
                action=action,
                agent_id=agent_id,
                purpose=purpose,
                task=task,
                inputs=inputs,
                context=context,
            )
        )
        return self.approvals.resolve(approval.approval_id, approved=approved is True)

    @staticmethod
    def _workflow_failure(
        workflow: WorkflowDefinition,
        run_id: str,
        completed: dict[str, AgentExecutionResult],
        step_id: str,
        message: str,
        status: ExecutionStatus,
        *,
        approval_id: str | None = None,
    ) -> WorkflowExecutionResult:
        return WorkflowExecutionResult(
            workflow_id=workflow.workflow_id,
            workflow_version=workflow.version,
            status=status,
            step_results=tuple(completed.values()),
            output={"steps": {key: value.output for key, value in completed.items()}},
            failure_step_id=step_id,
            failure_message=message,
            workflow_execution_id=run_id,
            approval_id=approval_id,
        )


def _map_inputs(
    mapping: dict[str, str],
    workflow_inputs: dict[str, JsonValue],
    completed: dict[str, AgentExecutionResult],
) -> dict[str, JsonValue]:
    result: dict[str, JsonValue] = {}
    for destination, reference in mapping.items():
        parts = reference.split(".")
        if parts[0] == "input":
            value: JsonValue = cast(JsonValue, workflow_inputs)
            parts = parts[1:]
        else:
            step_id = parts[1]
            if step_id not in completed:
                raise AgentFrameworkError(
                    f"Workflow input {reference!r} is unavailable."
                )
            step_output = completed[step_id].output
            if step_output is None:
                raise AgentFrameworkError(
                    f"Workflow step {step_id!r} produced no validated output."
                )
            value = step_output
            parts = parts[3:]
        for part in parts:
            if not isinstance(value, dict) or part not in value:
                raise AgentFrameworkError(
                    f"Workflow input mapping {reference!r} could not be resolved."
                )
            value = value[part]
        result[destination] = value
    return result


def _context_digest(value: object) -> str:
    normalized = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _required_text(value: dict[str, JsonValue], key: str) -> str:
    item = value.get(key)
    if not isinstance(item, str):
        raise AgentFrameworkError(f"Coordinator handoff field {key!r} must be text.")
    return item
