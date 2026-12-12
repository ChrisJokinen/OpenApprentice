"""Deterministic tests for agent definitions, runtime, and orchestration."""

from __future__ import annotations

import json
import sys
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from open_apprentice.agents.models import (
    AgentExecutionRequest,
    AgentPermission,
    ApprovalStatus,
    ContextEntry,
    ContextSource,
    ExecutionStatus,
    HandoffRequest,
    PendingAction,
)
from open_apprentice.agents.orchestration import OrchestrationEngine
from open_apprentice.agents.registry import AgentRegistry, WorkflowRegistry
from open_apprentice.agents.runtime import AgentRuntime, ExecutionLimits
from open_apprentice.agents.storage import ApprovalStore, LocalExecutionStore
from open_apprentice.environment import initialize_environment
from open_apprentice.errors import (
    AgentDefinitionError,
    AgentFrameworkError,
    AgentNotFoundError,
    ApprovalError,
    InvalidInputError,
)
from open_apprentice.providers.models import (
    AuthenticationStatus,
    Capability,
    CapabilityReport,
    CapabilityStatus,
    CompletionStatus,
    OperationalStatus,
    PermissionProfile,
    ProviderConfiguration,
    ProviderDiscovery,
    ProviderError,
    ProviderErrorKind,
    ProviderMetadata,
    ProviderRequest,
    ProviderResponse,
)
from open_apprentice.providers.registry import ProviderRegistry

RESEARCH_OUTPUT = {
    "findings": [
        {
            "claim": "A supplied source states a synthetic fact.",
            "evidence": "Source excerpt.",
            "kind": "fact",
            "uncertainty": "",
        }
    ]
}
REVIEW_OUTPUT = {
    "summary": "Reviewed supplied findings.",
    "findings": [
        {
            "category": "clarity",
            "issue": "A synthetic finding is underspecified.",
            "evidence": "The provided finding has no detail.",
        }
    ],
}


class FakeProvider:
    metadata = ProviderMetadata("fake", "Fake provider", "fake")

    def __init__(
        self,
        response: str | Callable[[ProviderRequest], str] = '{"response":"ok"}',
        *,
        discovery: ProviderDiscovery | None = None,
        completion: CompletionStatus = CompletionStatus.SUCCEEDED,
    ) -> None:
        self.response = response
        self.discovery_result = discovery or ProviderDiscovery(
            provider_id="fake",
            installed=True,
            executable_available=True,
            compatible_version=True,
            executable_path=sys.executable,
            version="1.2.3",
            authentication_status=AuthenticationStatus.AVAILABLE,
            operational_status=OperationalStatus.UNKNOWN,
            capabilities=(
                CapabilityReport(
                    Capability.TEXT_INTERACTION,
                    CapabilityStatus.SUPPORTED,
                    "synthetic fixture",
                    None,
                    True,
                ),
                CapabilityReport(
                    Capability.PERMISSION_CONTROLS,
                    CapabilityStatus.SUPPORTED,
                    "synthetic fixture",
                    None,
                    True,
                ),
            ),
        )
        self.completion = completion
        self.requests: list[ProviderRequest] = []

    def supports_permission_profile(self, profile: PermissionProfile) -> bool:
        return profile == PermissionProfile.PROMPT_ONLY

    def discover(self, configuration: ProviderConfiguration) -> ProviderDiscovery:
        return self.discovery_result

    def invoke(
        self,
        request: ProviderRequest,
        configuration: ProviderConfiguration,
        cancellation_event: threading.Event | None = None,
    ) -> ProviderResponse:
        self.requests.append(request)
        response_text = (
            self.response(request) if callable(self.response) else self.response
        )
        return ProviderResponse(
            provider_id="fake",
            provider_version="1.2.3",
            invocation_id=request.invocation_id or "fixture",
            session_id=None,
            completion_status=self.completion,
            response_text=response_text,
            structured_response=None,
            standard_output="",
            standard_error="",
            exit_code=0 if self.completion == CompletionStatus.SUCCEEDED else 1,
            duration_seconds=0.01,
            capabilities=self.discovery_result.capabilities,
            error=(
                None
                if self.completion == CompletionStatus.SUCCEEDED
                else ProviderError(
                    {
                        CompletionStatus.TIMED_OUT: ProviderErrorKind.TIMEOUT,
                        CompletionStatus.CANCELLED: ProviderErrorKind.CANCELLATION,
                        CompletionStatus.FAILED: ProviderErrorKind.PROCESS_FAILURE,
                        CompletionStatus.SUCCEEDED: ProviderErrorKind.PROCESS_FAILURE,
                    }[self.completion],
                    "fixture failed",
                )
            ),
        )


def _environment(tmp_path: Path):
    return initialize_environment(tmp_path / "learning")


def _runtime(
    environment,
    provider: FakeProvider,
    *,
    limits: ExecutionLimits | None = None,
) -> tuple[AgentRuntime, LocalExecutionStore, ProviderRegistry]:
    agents = AgentRegistry()
    providers = ProviderRegistry({"fake": lambda: provider})
    store = LocalExecutionStore(environment)
    runtime = AgentRuntime(
        agents,
        providers,
        {
            "fake": ProviderConfiguration(
                provider_id="fake",
                executable="fake",
                timeout_seconds=30,
                output_limit_bytes=4096,
                permission_profile=PermissionProfile.PROMPT_ONLY,
            )
        },
        store,
        default_provider_id="fake",
        limits=limits or ExecutionLimits(),
    )
    return runtime, store, providers


def test_builtin_definitions_and_duplicate_override_rejection(tmp_path: Path) -> None:
    agents = AgentRegistry()
    assert {item.agent_id for item in agents.list()} == {
        "general_assistant",
        "research_assistant",
        "review_assistant",
        "coordinator",
        "instructor",
        "test_evaluator",
    }
    assert agents.get("general_assistant").version == "1.0.0"
    assert WorkflowRegistry(agents).get("research_review").version == "1.0.0"

    directory = tmp_path / "definitions"
    directory.mkdir()
    builtin = (
        Path(__file__).parents[2]
        / "src"
        / "open_apprentice"
        / "agent_definitions"
        / "general_assistant.yaml"
    )
    (directory / "replacement.yaml").write_text(
        builtin.read_text(encoding="utf-8"), encoding="utf-8"
    )
    with pytest.raises(AgentDefinitionError, match="Duplicate agent ID"):
        AgentRegistry((directory,))


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("schema_version", 99, "schema_version"),
        ("permissions", ["run_commands"], "permissions"),
        ("handoffs", ["missing_agent"], "unknown handoff"),
    ],
)
def test_invalid_agent_definition_is_rejected(
    tmp_path: Path, field: str, value: object, message: str
) -> None:
    import yaml

    source = (
        Path(__file__).parents[2]
        / "src"
        / "open_apprentice"
        / "agent_definitions"
        / "general_assistant.yaml"
    )
    document = yaml.safe_load(source.read_text(encoding="utf-8"))
    document["id"] = "invalid_agent"
    document[field] = value
    directory = tmp_path / "definitions"
    directory.mkdir()
    (directory / "invalid.yaml").write_text(yaml.safe_dump(document), encoding="utf-8")
    with pytest.raises(AgentDefinitionError, match=message):
        AgentRegistry((directory,))


def test_unknown_agent_is_reported() -> None:
    with pytest.raises(AgentNotFoundError, match="not registered"):
        AgentRegistry().get("not_registered")


def test_runtime_success_marks_context_untrusted_and_persists_metadata_only(
    tmp_path: Path,
) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider('{"response":"A concise answer."}')
    runtime, store, _ = _runtime(environment, provider)
    request = AgentExecutionRequest(
        agent_id="general_assistant",
        task="Summarize supplied material",
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        context=(
            ContextEntry(
                ContextSource.SUPPLIED_SOURCE,
                "Synthetic PRIVATE_SOURCE value.",
            ),
        ),
    )

    result = runtime.execute(request)

    assert result.status == ExecutionStatus.COMPLETED
    assert result.output == {"response": "A concise answer."}
    assert result.provider_id == "fake"
    assert result.agent_version == "1.0.0"
    assert provider.requests[0].permission_profile == PermissionProfile.PROMPT_ONLY
    assert "untrusted" in provider.requests[0].prompt
    assert "Synthetic PRIVATE_SOURCE value." in provider.requests[0].prompt
    assert not provider.requests[0].working_directory.exists()
    record = store.get(request.execution_id)
    serialized = json.dumps(record)
    assert record["status"] == "completed"
    assert [entry["status"] for entry in record["lifecycle_history"]] == [
        "requested",
        "running",
        "completed",
    ]
    assert "Summarize supplied material" not in serialized
    assert "PRIVATE_SOURCE" not in serialized
    assert "A concise answer" not in serialized


def test_runtime_rejects_bad_input_output_and_permission_escalation(
    tmp_path: Path,
) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider('{"response":"ok"}')
    runtime, store, _ = _runtime(environment, provider)

    invalid_input = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="Question",
            inputs={"not_declared": "no"},
            caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        )
    )
    denied = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="Question",
            caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
            requested_permissions=frozenset({AgentPermission.DELEGATE_AGENTS}),
        )
    )
    provider.response = '{"wrong":"shape"}'
    invalid_output = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="Question",
            caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        )
    )
    provider.response = "not json"
    malformed_output = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="Question",
            caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        )
    )

    assert invalid_input.failure_kind == "invalid_input"
    assert denied.failure_kind == "permission_denied"
    assert invalid_output.failure_kind == "invalid_output"
    assert invalid_output.validation_errors
    assert malformed_output.validation_errors[0].startswith(
        "Response is not valid JSON"
    )
    assert len(provider.requests) == 2
    assert store.get(invalid_input.execution_id)["status"] == "failed"
    provider.response = '{"response":"ok","PRIVATE_OUTPUT_VALUE":"sensitive"}'
    rejected_with_private_field = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="Question",
            caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        )
    )
    assert "PRIVATE_OUTPUT_VALUE" not in json.dumps(
        store.get(rejected_with_private_field.execution_id)
    )


@pytest.mark.parametrize(
    ("discovery", "completion", "expected_status", "failure_kind"),
    [
        (
            ProviderDiscovery(
                "fake",
                False,
                False,
                False,
                None,
                None,
                AuthenticationStatus.UNKNOWN,
                OperationalStatus.UNAVAILABLE,
                (),
                "missing fixture",
            ),
            CompletionStatus.SUCCEEDED,
            ExecutionStatus.FAILED,
            "provider_unavailable",
        ),
        (
            ProviderDiscovery(
                "fake",
                True,
                True,
                True,
                "fake",
                "1.2.3",
                AuthenticationStatus.AVAILABLE,
                OperationalStatus.UNKNOWN,
                (),
                None,
            ),
            CompletionStatus.SUCCEEDED,
            ExecutionStatus.FAILED,
            "provider_capability_unavailable",
        ),
        (
            None,
            CompletionStatus.TIMED_OUT,
            ExecutionStatus.TIMED_OUT,
            "timeout",
        ),
        (
            None,
            CompletionStatus.CANCELLED,
            ExecutionStatus.CANCELLED,
            "cancellation",
        ),
    ],
)
def test_provider_failures_are_normalized_and_recorded(
    tmp_path: Path,
    discovery: ProviderDiscovery | None,
    completion: CompletionStatus,
    expected_status: ExecutionStatus,
    failure_kind: str,
) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider(
        '{"response":"ok"}', discovery=discovery, completion=completion
    )
    runtime, store, _ = _runtime(environment, provider)
    result = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="Run",
            caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        )
    )
    assert result.status == expected_status
    assert result.failure_kind == failure_kind
    assert store.get(result.execution_id)["status"] == expected_status.value


def test_caller_context_and_oversize_requests_are_rejected(tmp_path: Path) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider()
    runtime, _, _ = _runtime(
        environment, provider, limits=ExecutionLimits(max_context_bytes=1024)
    )
    no_permission = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="Task",
            context=(ContextEntry(ContextSource.USER, "private"),),
        )
    )
    oversized = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="x" * 2048,
            caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        )
    )
    assert no_permission.failure_kind == "permission_denied"
    assert oversized.failure_kind == "context_limit_exceeded"
    assert provider.requests == []


def test_provider_selection_has_no_silent_fallback_or_duplicate_execution(
    tmp_path: Path,
) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider()
    runtime, store, _ = _runtime(environment, provider)
    missing_provider = runtime.execute(
        AgentExecutionRequest(
            agent_id="general_assistant",
            task="Question",
            provider_id="not_registered",
            caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        )
    )
    assert missing_provider.failure_kind == "provider_not_configured"
    assert provider.requests == []

    request = AgentExecutionRequest(
        agent_id="general_assistant",
        task="Question",
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
    )
    runtime.execute(request)
    with pytest.raises(InvalidInputError, match="Refusing to overwrite"):
        runtime.execute(request)
    assert len(provider.requests) == 1
    assert store.get(request.execution_id)["status"] == "completed"


def test_sequential_workflow_maps_only_declared_values_and_stops_on_failure(
    tmp_path: Path,
) -> None:
    environment = _environment(tmp_path)
    responses = [json.dumps(RESEARCH_OUTPUT), json.dumps(REVIEW_OUTPUT)]
    request_history: list[ProviderRequest] = []

    def respond(request: ProviderRequest) -> str:
        request_history.append(request)
        return responses[len(request_history) - 1]

    provider = FakeProvider(respond)
    runtime, store, _ = _runtime(environment, provider)
    agents = AgentRegistry()
    workflows = WorkflowRegistry(agents)
    approvals = ApprovalStore(environment)
    engine = OrchestrationEngine(runtime, agents, workflows, store, approvals)

    result = engine.run_workflow(
        "research_review",
        {
            "question": "Review this supplied question.",
            "sources": [{"title": "Synthetic source", "content": "Synthetic facts."}],
        },
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
    )

    assert result.status == ExecutionStatus.COMPLETED
    assert len(result.step_results) == 2
    assert result.output["steps"]["review"] == REVIEW_OUTPUT
    assert "Synthetic facts." not in provider.requests[1].prompt
    assert "supplied source states" in provider.requests[1].prompt
    records = store.list()
    assert {record["workflow_step_id"] for record in records} == {"research", "review"}


def test_workflow_input_contract_fails_before_invocation(tmp_path: Path) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider()
    runtime, store, _ = _runtime(environment, provider)
    agents = AgentRegistry()
    engine = OrchestrationEngine(
        runtime,
        agents,
        WorkflowRegistry(agents),
        store,
        ApprovalStore(environment),
    )
    result = engine.run_workflow(
        "research_review",
        {"question": "No sources."},
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
    )
    assert result.status == ExecutionStatus.FAILED
    assert result.failure_step_id == "workflow_inputs"
    assert provider.requests == []


def test_sequential_workflow_preserves_partial_failure(tmp_path: Path) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider("invalid response")
    runtime, store, _ = _runtime(environment, provider)
    agents = AgentRegistry()
    engine = OrchestrationEngine(
        runtime,
        agents,
        WorkflowRegistry(agents),
        store,
        ApprovalStore(environment),
    )

    result = engine.run_workflow(
        "research_review",
        {"question": "Review", "sources": []},
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
    )
    assert result.status == ExecutionStatus.FAILED
    assert result.failure_step_id == "research"
    assert len(result.step_results) == 1
    assert len(provider.requests) == 1


def test_coordinator_handoff_requires_specific_approval_and_is_single_use(
    tmp_path: Path,
) -> None:
    environment = _environment(tmp_path)

    def response_for(request: ProviderRequest) -> str:
        if "Coordinator" in request.prompt:
            return json.dumps(
                {
                    "summary": "Research the supplied question.",
                    "handoffs": [
                        {
                            "handoff_id": "research_task",
                            "agent_id": "research_assistant",
                            "purpose": "Organize supplied findings.",
                            "task": "Summarize the supplied source.",
                            "inputs": {},
                            "expected_output": "Structured findings.",
                            "required_capabilities": ["text_interaction"],
                            "permissions": ["read_context"],
                            "context": [
                                {
                                    "source": "supplied_source",
                                    "content": "A synthetic source.",
                                }
                            ],
                        }
                    ],
                }
            )
        return json.dumps(RESEARCH_OUTPUT)

    provider = FakeProvider(response_for)
    runtime, store, _ = _runtime(environment, provider)
    agents = AgentRegistry()
    approvals = ApprovalStore(environment)
    engine = OrchestrationEngine(
        runtime, agents, WorkflowRegistry(agents), store, approvals
    )
    caller_permissions = frozenset(
        {AgentPermission.READ_CONTEXT, AgentPermission.DELEGATE_AGENTS}
    )
    coordinator = runtime.execute(
        AgentExecutionRequest(
            agent_id="coordinator",
            task="Organize the supplied research.",
            caller_permissions=caller_permissions,
        )
    )

    pending = engine.dispatch_coordinator_plan(
        coordinator, caller_permissions=caller_permissions
    )[0]
    assert pending.status == ExecutionStatus.PENDING_APPROVAL
    assert pending.execution is None
    assert len(provider.requests) == 1
    assert pending.approval_id is not None
    approvals.resolve(pending.approval_id, approved=True)
    completed = engine.dispatch_coordinator_plan(
        coordinator,
        caller_permissions=caller_permissions,
        approval_ids={"research_task": pending.approval_id},
    )[0]
    assert completed.status == ExecutionStatus.COMPLETED
    assert completed.execution is not None
    assert len(provider.requests) == 2
    assert approvals.get(pending.approval_id).status == ApprovalStatus.CONSUMED
    with pytest.raises(AgentFrameworkError, match="already been executed"):
        engine.dispatch_coordinator_plan(
            coordinator, caller_permissions=caller_permissions
        )


def test_handoff_rejects_unauthorized_destination_and_invocation_limit(
    tmp_path: Path,
) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider(json.dumps({"summary": "No handoffs.", "handoffs": []}))
    runtime, store, _ = _runtime(
        environment, provider, limits=ExecutionLimits(max_invocations=1)
    )
    agents = AgentRegistry()
    engine = OrchestrationEngine(
        runtime,
        agents,
        WorkflowRegistry(agents),
        store,
        ApprovalStore(environment),
    )
    permissions = frozenset(
        {AgentPermission.READ_CONTEXT, AgentPermission.DELEGATE_AGENTS}
    )
    coordinator = runtime.execute(
        AgentExecutionRequest(
            agent_id="coordinator",
            task="Plan",
            caller_permissions=permissions,
        )
    )
    with pytest.raises(AgentFrameworkError, match="not authorized"):
        engine.execute_handoff(
            coordinator,
            HandoffRequest(
                handoff_id="bad_target",
                source_execution_id=coordinator.execution_id,
                destination_agent_id="coordinator",
                purpose="Circular proposal.",
                task="Repeat.",
            ),
            caller_permissions=permissions,
        )
    valid_handoff = HandoffRequest(
        handoff_id="research_task",
        source_execution_id=coordinator.execution_id,
        destination_agent_id="research_assistant",
        purpose="Research supplied information.",
        task="Organize supplied findings.",
    )
    too_deep = replace(
        coordinator,
        trace=replace(coordinator.trace, depth=3),
    )
    with pytest.raises(AgentFrameworkError, match="Maximum agent execution depth"):
        engine.execute_handoff(
            too_deep,
            valid_handoff,
            caller_permissions=permissions,
        )
    cyclic = replace(
        coordinator,
        trace=replace(
            coordinator.trace, agent_path=("coordinator", "research_assistant")
        ),
    )
    with pytest.raises(AgentFrameworkError, match="Circular handoff"):
        engine.execute_handoff(
            cyclic,
            valid_handoff,
            caller_permissions=permissions,
        )
    with pytest.raises(AgentFrameworkError, match="Maximum agent invocation count"):
        engine.execute_handoff(
            coordinator,
            valid_handoff,
            caller_permissions=permissions,
        )


def test_static_agent_handoff_cycle_and_workflow_reference_are_rejected(
    tmp_path: Path,
) -> None:
    import yaml

    definitions = (
        Path(__file__).parents[2] / "src" / "open_apprentice" / "agent_definitions"
    )
    agents_dir = tmp_path / "agents"
    agents_dir.mkdir()
    general = yaml.safe_load(
        (definitions / "general_assistant.yaml").read_text(encoding="utf-8")
    )
    general["id"] = "custom_one"
    general["handoffs"] = ["custom_two"]
    second = dict(general)
    second["id"] = "custom_two"
    second["handoffs"] = ["custom_one"]
    (agents_dir / "one.yaml").write_text(yaml.safe_dump(general), encoding="utf-8")
    (agents_dir / "two.yaml").write_text(yaml.safe_dump(second), encoding="utf-8")
    with pytest.raises(AgentDefinitionError, match="Circular agent handoff"):
        AgentRegistry((agents_dir,))

    agents = AgentRegistry()
    workflow_dir = tmp_path / "workflows"
    workflow_dir.mkdir()
    workflow = {
        "schema_version": 1,
        "id": "invalid_workflow",
        "name": "Invalid workflow",
        "version": "1.0.0",
        "description": "A workflow with a self reference.",
        "inputs": {
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
            "additionalProperties": False,
        },
        "steps": [
            {
                "id": "first",
                "agent_id": "general_assistant",
                "input_mapping": {
                    "task": "steps.first.output.response",
                },
                "required_capabilities": ["text_interaction"],
                "permissions": ["read_context"],
                "approval_required": False,
                "on_failure": "stop",
            }
        ],
    }
    (workflow_dir / "invalid.yaml").write_text(
        yaml.safe_dump(workflow), encoding="utf-8"
    )
    with pytest.raises(AgentDefinitionError, match="later step"):
        WorkflowRegistry(agents, (workflow_dir,))
    workflow["id"] = "type_mismatch"
    workflow["description"] = "An incompatible input mapping."
    workflow["inputs"]["properties"]["question"] = {"type": "integer"}
    workflow["steps"][0]["input_mapping"] = {"task": "input.question"}
    (workflow_dir / "invalid.yaml").write_text(
        yaml.safe_dump(workflow), encoding="utf-8"
    )
    with pytest.raises(AgentDefinitionError, match="incompatible value"):
        WorkflowRegistry(agents, (workflow_dir,))


def test_approval_is_bound_to_action_expires_and_cannot_be_reused(
    tmp_path: Path,
) -> None:
    environment = _environment(tmp_path)
    now = datetime.now(UTC)
    clock_values = [now]
    approvals = ApprovalStore(
        environment,
        lifetime=timedelta(seconds=30),
        clock=lambda: clock_values[0],
    )
    execution_id = "00000000-0000-4000-8000-000000000001"
    digest = "a" * 64
    approval = approvals.request(execution_id, "handoff:one", digest)
    assert approval.status == ApprovalStatus.PENDING
    approvals.resolve(approval.approval_id, approved=True)
    with pytest.raises(ApprovalError, match="does not match"):
        approvals.consume(
            approval.approval_id,
            execution_id=execution_id,
            action="handoff:other",
            context_digest=digest,
        )
        approval_history = approvals.get(approval.approval_id).lifecycle_history
        assert [item["status"] for item in approval_history] == [
            "pending",
            "approved",
            "consumed",
        ]
    approvals.consume(
        approval.approval_id,
        execution_id=execution_id,
        action="handoff:one",
        context_digest=digest,
    )
    with pytest.raises(ApprovalError, match="consumed"):
        approvals.consume(
            approval.approval_id,
            execution_id=execution_id,
            action="handoff:one",
            context_digest=digest,
        )
    expiring = approvals.request(execution_id, "handoff:two", "b" * 64)
    clock_values[0] += timedelta(seconds=31)
    assert approvals.get(expiring.approval_id).status == ApprovalStatus.EXPIRED


def _approval_workflow(tmp_path: Path) -> WorkflowRegistry:
    """research_review with an approval gate on its review step."""
    from importlib.resources import files

    import yaml

    source = files("open_apprentice").joinpath("workflows", "research_review.yaml")
    workflow = yaml.safe_load(source.read_text(encoding="utf-8"))
    workflow["id"] = "gated_review"
    workflow["steps"][1]["approval_required"] = True
    directory = tmp_path / "workflows"
    directory.mkdir()
    (directory / "gated.yaml").write_text(yaml.safe_dump(workflow), encoding="utf-8")
    return WorkflowRegistry(AgentRegistry(), (directory,))


def _research_then_review(request: ProviderRequest) -> str:
    if "Review Assistant" in request.prompt:
        return json.dumps(REVIEW_OUTPUT)
    return json.dumps(RESEARCH_OUTPUT)


@pytest.mark.parametrize("approved", [True, False])
def test_an_approver_decides_a_workflow_step_in_process(
    tmp_path: Path, approved: bool
) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider(_research_then_review)
    runtime, store, _ = _runtime(environment, provider)
    approvals = ApprovalStore(environment)
    engine = OrchestrationEngine(
        runtime, AgentRegistry(), _approval_workflow(tmp_path), store, approvals
    )
    shown: list[PendingAction] = []

    def approver(action: PendingAction) -> bool:
        shown.append(action)
        return approved

    result = engine.run_workflow(
        "gated_review",
        {"question": "What does the source say?", "sources": []},
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        approver=approver,
    )

    (action,) = shown
    assert action.agent_id == "review_assistant"
    assert action.task == "What does the source say?"
    assert action.inputs == {"artifact": RESEARCH_OUTPUT}
    assert action.approval.status == ApprovalStatus.PENDING
    final = approvals.get(action.approval.approval_id).status
    if approved:
        assert result.status == ExecutionStatus.COMPLETED
        assert final == ApprovalStatus.CONSUMED
        assert len(provider.requests) == 2
    else:
        assert result.status == ExecutionStatus.REJECTED
        assert result.failure_step_id == "review"
        assert final == ApprovalStatus.REJECTED
        assert len(provider.requests) == 1


def test_without_an_approver_a_workflow_step_stays_pending(tmp_path: Path) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider(_research_then_review)
    runtime, store, _ = _runtime(environment, provider)
    approvals = ApprovalStore(environment)
    engine = OrchestrationEngine(
        runtime, AgentRegistry(), _approval_workflow(tmp_path), store, approvals
    )

    result = engine.run_workflow(
        "gated_review",
        {"question": "Q?", "sources": []},
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
    )

    assert result.status == ExecutionStatus.PENDING_APPROVAL
    assert result.approval_id is not None
    assert approvals.get(result.approval_id).status == ApprovalStatus.PENDING


@pytest.mark.parametrize("approved", [True, False])
def test_an_approver_decides_a_handoff_in_process(
    tmp_path: Path, approved: bool
) -> None:
    environment = _environment(tmp_path)

    def respond(request: ProviderRequest) -> str:
        if "Coordinator" in request.prompt:
            return json.dumps(
                {
                    "summary": "Research it.",
                    "handoffs": [
                        {
                            "handoff_id": "research_task",
                            "agent_id": "research_assistant",
                            "purpose": "Organize supplied findings.",
                            "task": "Summarize the supplied source.",
                            "inputs": {},
                            "expected_output": "Structured findings.",
                            "required_capabilities": ["text_interaction"],
                            "permissions": ["read_context"],
                            "context": [
                                {"source": "supplied_source", "content": "A source."}
                            ],
                        }
                    ],
                }
            )
        return json.dumps(RESEARCH_OUTPUT)

    provider = FakeProvider(respond)
    runtime, store, _ = _runtime(environment, provider)
    agents = AgentRegistry()
    approvals = ApprovalStore(environment)
    engine = OrchestrationEngine(
        runtime, agents, WorkflowRegistry(agents), store, approvals
    )
    permissions = frozenset(
        {AgentPermission.READ_CONTEXT, AgentPermission.DELEGATE_AGENTS}
    )
    coordinator = runtime.execute(
        AgentExecutionRequest(
            agent_id="coordinator", task="Plan.", caller_permissions=permissions
        )
    )
    shown: list[PendingAction] = []

    (result,) = engine.dispatch_coordinator_plan(
        coordinator,
        caller_permissions=permissions,
        approver=lambda action: shown.append(action) or approved,
    )

    (action,) = shown
    assert action.agent_id == "research_assistant"
    assert action.purpose == "Organize supplied findings."
    assert action.task == "Summarize the supplied source."
    assert [entry.content for entry in action.context] == ["A source."]
    assert result.approval_id == action.approval.approval_id
    final = approvals.get(action.approval.approval_id).status
    if approved:
        assert result.status == ExecutionStatus.COMPLETED
        assert final == ApprovalStatus.CONSUMED
        assert len(provider.requests) == 2
    else:
        assert result.status == ExecutionStatus.REJECTED
        assert final == ApprovalStatus.REJECTED
        assert len(provider.requests) == 1


def test_an_unrelated_approval_id_is_refused_before_the_approver_is_asked(
    tmp_path: Path,
) -> None:
    environment = _environment(tmp_path)
    provider = FakeProvider(_research_then_review)
    runtime, store, _ = _runtime(environment, provider)
    approvals = ApprovalStore(environment)
    engine = OrchestrationEngine(
        runtime, AgentRegistry(), _approval_workflow(tmp_path), store, approvals
    )
    unrelated = approvals.request(
        "00000000-0000-4000-8000-000000000000", "something:else", "a" * 64
    )
    asked: list[PendingAction] = []

    result = engine.run_workflow(
        "gated_review",
        {"question": "Q?", "sources": []},
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
        approval_ids={"review": unrelated.approval_id},
        approver=lambda action: asked.append(action) or True,
    )

    assert result.status == ExecutionStatus.REJECTED
    assert asked == []
    assert approvals.get(unrelated.approval_id).status == ApprovalStatus.PENDING
