"""`agent` and `workflow` commands and the consent session they share."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping
from pathlib import Path

from open_apprentice.agents import console as agent_console
from open_apprentice.agents.models import (
    AgentExecutionRequest,
    AgentExecutionResult,
    ExecutionStatus,
    HandoffResult,
    PendingAction,
)
from open_apprentice.agents.orchestration import OrchestrationEngine
from open_apprentice.agents.registry import AgentRegistry, WorkflowRegistry
from open_apprentice.agents.runtime import AgentRuntime
from open_apprentice.agents.storage import ApprovalStore, LocalExecutionStore
from open_apprentice.cli._common import (
    CommandContext,
    CommandFactory,
    add_common_options,
    add_run_options,
    ask,
    json_text,
)
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
)
from open_apprentice.errors import (
    AgentFrameworkError,
    ExternalCommandError,
    InvalidInputError,
)
from open_apprentice.local import (
    LocalServices,
)
from open_apprentice.providers.registry import ProviderRegistry, provider_configuration
from open_apprentice.teaching.code_check import code_in_reply
from open_apprentice.teaching.instructor import (
    INSTRUCTOR_ID,
)


class AgentSession:
    """The runtime and engine for one CLI run, with the provider resolved."""

    def __init__(
        self,
        args: argparse.Namespace,
        environment: LocalEnvironment,
        services: LocalServices,
    ) -> None:
        if getattr(args, "output", None) is not None and args.output.exists():
            raise InvalidInputError(f"Output file {args.output} already exists.")
        document = services.providers()
        providers = ProviderRegistry()
        provider_id = args.provider or document.get("selected_provider")
        if not provider_id:
            raise InvalidInputError(
                "No provider is selected; run `apprentice provider select ID` "
                "or pass --provider."
            )
        configured = {item["id"] for item in document["providers"]}
        if provider_id not in providers.identifiers() or provider_id not in configured:
            raise InvalidInputError(
                f"Provider {provider_id!r} is not available; see "
                "`apprentice provider list`."
            )
        self.provider_id = str(provider_id)
        name = providers.get(self.provider_id).metadata.name
        self.provider_label = f"{self.provider_id} ({name})"
        self.args = args
        self.agents = AgentRegistry()
        self.workflows = WorkflowRegistry(self.agents)
        self.store = LocalExecutionStore(environment)
        self.approvals = ApprovalStore(environment)
        self.runtime = AgentRuntime(
            self.agents,
            providers,
            {self.provider_id: provider_configuration(document, self.provider_id)},
            self.store,
            default_provider_id=self.provider_id,
        )
        self.engine = OrchestrationEngine(
            self.runtime, self.agents, self.workflows, self.store, self.approvals
        )
        # Questions and answers use stdin and stderr, so stdout (the result
        # JSON) may be redirected without losing them.
        self.interactive = sys.stdin.isatty() and sys.stderr.isatty()

    def consent(self, summary: str) -> None:
        """Ask before anything is sent (Q-034); --yes answers for scripts."""
        print(summary, file=sys.stderr)
        if self.args.yes:
            return
        if not self.interactive:
            raise InvalidInputError(
                "Sending to an AI provider needs your confirmation; run this in a "
                "terminal or pass --yes."
            )
        if not ask("Send? [y/N] "):
            raise InvalidInputError("Nothing was sent.")

    def approver(self, action: PendingAction) -> bool:
        """Show the exact action and ask (Q-035); --yes never answers this."""
        print(
            agent_console.describe_action(action, self.provider_label), file=sys.stderr
        )
        return ask("Approve? [y/N] ")

    def finish(self, document: Mapping[str, object], succeeded: bool) -> int:
        """Print the result first; it exists nowhere else (records are metadata)."""
        text = json_text(document)
        print(text, flush=True)
        if self.args.output is not None:
            try:
                atomic_write(self.args.output, text + "\n", overwrite=False)
            except OSError as exc:
                raise InvalidInputError(
                    f"Could not write {self.args.output} "
                    f"({exc.strerror or exc}); the result is printed above."
                ) from exc
        return 0 if succeeded else 1


def run_agent(
    args: argparse.Namespace, environment: LocalEnvironment, services: LocalServices
) -> int:
    definition = AgentRegistry().get(args.agent_id)
    inputs = agent_console.load_input_file(args.input_file)
    agent_console.check_agent_inputs(definition, args.task, inputs)
    context = agent_console.load_context_files(args.context_file)
    session = AgentSession(args, environment, services)
    session.consent(
        agent_console.agent_consent(
            session.provider_label, definition, args.task, inputs, context
        )
    )
    result = session.runtime.execute(
        AgentExecutionRequest(
            agent_id=definition.agent_id,
            task=args.task,
            inputs=inputs,
            context=context,
            provider_id=session.provider_id,
            caller_permissions=definition.permissions,
        )
    )
    if definition.agent_id == INSTRUCTOR_ID:
        refuse_instructor_code(session, result)
    handoffs: list[HandoffResult] = []
    dispatched = True
    if result.status == ExecutionStatus.COMPLETED and definition.handoffs:
        # One at a time, so a refused later handoff keeps earlier results,
        # which exist nowhere else.
        try:
            for proposal in session.engine.proposed_handoffs(result):
                handoffs.append(
                    session.engine.execute_handoff(
                        result,
                        proposal,
                        caller_permissions=definition.permissions,
                        provider_id=session.provider_id,
                        approver=session.approver if session.interactive else None,
                    )
                )
        except AgentFrameworkError as exc:
            # The validated plan is still the learner's result; print it.
            dispatched = False
            print(f"The handoff plan could not be dispatched: {exc}", file=sys.stderr)
        for handoff in handoffs:
            if handoff.status == ExecutionStatus.PENDING_APPROVAL:
                print(
                    f"Approval {handoff.approval_id} is pending and nothing was "
                    "dispatched for it. It cannot be resumed later; reject it with "
                    f"`apprentice agent approval reject {handoff.approval_id}`.",
                    file=sys.stderr,
                )
    succeeded = (
        result.status == ExecutionStatus.COMPLETED
        and dispatched
        and all(item.status == ExecutionStatus.COMPLETED for item in handoffs)
    )
    return session.finish(
        agent_console.agent_document(result, tuple(handoffs)), succeeded
    )


def refuse_instructor_code(session: AgentSession, result: AgentExecutionResult) -> None:
    """Never show an Instructor reply that contains code (BUSINESS-003, Q-039).

    Applied wherever the Instructor runs, so `agent run instructor` cannot
    bypass it. The run is recorded as failed and the reply is not printed.
    """
    if result.status != ExecutionStatus.COMPLETED:
        return
    reason = code_in_reply(result.output)
    if reason is None:
        return
    session.store.update(
        result.execution_id,
        status=ExecutionStatus.FAILED,
        failure_kind="code_in_reply",
    )
    kind = reason.split(" (", 1)[0]
    raise ExternalCommandError(
        f"The Instructor's reply contained code ({kind}), so it was not shown "
        "and nothing was recorded. Ask again, perhaps about a smaller step."
    )


def run_workflow(
    args: argparse.Namespace, environment: LocalEnvironment, services: LocalServices
) -> int:
    agents = AgentRegistry()
    workflow = WorkflowRegistry(agents).get(args.workflow_id)
    inputs = agent_console.load_input_file(args.input_file)
    agent_console.check_workflow_inputs(workflow.input_schema, inputs)
    session = AgentSession(args, environment, services)
    session.consent(
        agent_console.workflow_consent(
            session.provider_label,
            workflow.workflow_id,
            workflow.version,
            [step.agent_id for step in workflow.steps],
            inputs,
        )
    )
    permissions = frozenset(
        permission for step in workflow.steps for permission in step.permissions
    )
    result = session.engine.run_workflow(
        workflow.workflow_id,
        inputs,
        caller_permissions=permissions,
        provider_id=session.provider_id,
        approver=session.approver if session.interactive else None,
    )
    if result.status == ExecutionStatus.PENDING_APPROVAL:
        print(
            f"Approval {result.approval_id} for step {result.failure_step_id} is "
            "pending; the workflow stopped and cannot be resumed later. Reject it "
            f"with `apprentice agent approval reject {result.approval_id}`.",
            file=sys.stderr,
        )
    return session.finish(
        agent_console.workflow_document(workflow, result),
        result.status == ExecutionStatus.COMPLETED,
    )


def run_approval(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    approvals = ApprovalStore(environment)
    if args.approval_command == "list":
        records = approvals.list()
        if not records:
            print("No approvals recorded.")
        for record in records:
            current = approvals.get(record.approval_id)
            print(
                f"{current.approval_id}: {current.status.value} — {current.action}; "
                f"execution {current.execution_id}; expires {current.expires_at}"
            )
        return 0
    if args.approval_command == "reject":
        record = approvals.resolve(args.approval_id, approved=False)
        print(f"Approval {record.approval_id} is {record.status.value}.")
        return 0
    record = approvals.get(args.approval_id)
    print(f"ID: {record.approval_id}")
    print(f"Status: {record.status.value}")
    print(f"Action: {record.action}")
    print(f"Execution: {record.execution_id}")
    print(f"Created: {record.created_at}")
    print(f"Expires: {record.expires_at}")
    print(f"Resolved: {record.resolved_at or 'not yet'}")
    print(f"Context digest: {record.context_digest}")
    return 0


def add_agent_parser(command: CommandFactory) -> None:
    agent_parser = command("agent", "inspect, run, and approve agents")
    agent_commands = agent_parser.add_subparsers(dest="agent_command", required=True)
    for action, help_text in (
        ("list", "list registered agents"),
        ("validate", "validate registered agent definitions"),
        ("history", "show local agent execution history"),
    ):
        leaf = agent_commands.add_parser(action, help=help_text)
        add_common_options(leaf)
    agent_show = agent_commands.add_parser("show", help="show agent metadata")
    agent_show.add_argument("agent_id")
    add_common_options(agent_show)
    agent_run = agent_commands.add_parser(
        "run", help="run an agent with the selected AI provider (asks first)"
    )
    agent_run.add_argument("agent_id")
    agent_run.add_argument("--task", required=True)
    agent_run.add_argument(
        "--input-file", type=Path, help="JSON object of further agent inputs"
    )
    agent_run.add_argument(
        "--context-file",
        type=Path,
        action="append",
        default=[],
        help="a text file to send as untrusted context (repeatable)",
    )
    add_run_options(agent_run)
    agent_approval = agent_commands.add_parser(
        "approval", help="inspect or reject handoff and workflow-step approvals"
    )
    approval_commands = agent_approval.add_subparsers(
        dest="approval_command", required=True
    )
    approval_list = approval_commands.add_parser("list", help="list approvals")
    add_common_options(approval_list)
    for action, help_text in (
        ("show", "show one approval"),
        ("reject", "reject a pending approval"),
    ):
        leaf = approval_commands.add_parser(action, help=help_text)
        leaf.add_argument("approval_id")
        add_common_options(leaf)


def add_workflow_parser(command: CommandFactory) -> None:
    workflow_parser = command("workflow", "inspect and run registered workflows")
    workflow_commands = workflow_parser.add_subparsers(
        dest="workflow_command", required=True
    )
    for action, help_text in (
        ("list", "list registered sequential workflows"),
        ("validate", "validate registered workflow definitions"),
    ):
        leaf = workflow_commands.add_parser(action, help=help_text)
        add_common_options(leaf)
    workflow_run = workflow_commands.add_parser(
        "run", help="run a workflow with the selected AI provider (asks first)"
    )
    workflow_run.add_argument("workflow_id")
    workflow_run.add_argument(
        "--input-file", type=Path, required=True, help="JSON object of inputs"
    )
    add_run_options(workflow_run)


def run_agent_command(args: argparse.Namespace, context: CommandContext) -> int:
    environment = context.environment
    registry = AgentRegistry()
    if args.agent_command == "list":
        for definition in registry.list():
            print(f"{definition.agent_id}: {definition.name} ({definition.version})")
    elif args.agent_command == "show":
        definition = registry.get(args.agent_id)
        print(f"ID: {definition.agent_id}")
        print(f"Name: {definition.name}")
        print(f"Version: {definition.version}")
        print(f"Description: {definition.description}")
        print(f"Purpose: {definition.purpose}")
        print(f"Capabilities: {', '.join(definition.capabilities) or 'none'}")
        permissions = (
            ", ".join(sorted(item.value for item in definition.permissions)) or "none"
        )
        print(f"Permissions: {permissions}")
        print(f"Handoffs: {', '.join(sorted(definition.handoffs)) or 'none'}")
        print("Constraints:")
        for constraint in definition.constraints:
            print(f"- {constraint}")
    elif args.agent_command == "validate":
        agent_definitions = registry.validate()
        print(f"Validated {len(agent_definitions)} agent definitions.")
    else:
        records = LocalExecutionStore(environment).list()
        if not records:
            print("No agent executions recorded.")
        for record in records:
            print(
                f"{record['execution_id']}: {record['agent_id']} "
                f"({record['agent_version'] or 'unknown'}) — "
                f"{record['status']}; provider "
                f"{record['provider_id'] or 'not selected'}"
            )
    return 0


def run_workflow_command(args: argparse.Namespace, context: CommandContext) -> int:
    agents = AgentRegistry()
    workflows = WorkflowRegistry(agents)
    if args.workflow_command == "validate":
        workflow_definitions = workflows.validate()
        print(f"Validated {len(workflow_definitions)} workflow definitions.")
    else:
        for workflow in workflows.list():
            print(f"{workflow.workflow_id}: {workflow.name} ({workflow.version})")
    return 0
