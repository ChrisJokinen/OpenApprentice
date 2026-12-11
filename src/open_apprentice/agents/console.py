"""Building CLI agent requests and presenting runs and approvals (FEATURE-022).

Nothing here talks to a provider or a terminal; the CLI does both. What the
learner is shown before consenting (Q-034) and before approving (Q-035) is
built here so it can be tested exactly.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import cast

import jsonschema

from open_apprentice.agents.models import (
    AgentDefinition,
    AgentExecutionResult,
    ContextEntry,
    ContextSource,
    HandoffResult,
    JsonObject,
    PendingAction,
    WorkflowDefinition,
    WorkflowExecutionResult,
)
from open_apprentice.errors import InvalidInputError
from open_apprentice.providers.models import JsonValue

# Context files are sent whole; the runtime's request limit (64 KiB by
# default) bounds them, and this stops a huge file being read at all.
MAX_CONTEXT_FILE_BYTES = 1_048_576


def load_input_file(path: Path | None) -> JsonObject:
    """The JSON object in an --input-file, or no inputs."""
    if path is None:
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidInputError(
            f"Input file {path} must hold a JSON object: {exc}."
        ) from exc
    if not isinstance(value, dict):
        raise InvalidInputError(f"Input file {path} must hold a JSON object.")
    return cast(JsonObject, value)


def load_context_files(paths: list[Path]) -> tuple[ContextEntry, ...]:
    """Each named file as untrusted supplied-source text; nothing else is read."""
    entries: list[ContextEntry] = []
    for path in paths:
        if not path.is_file():
            raise InvalidInputError(f"Context file {path} is not a file.")
        if path.stat().st_size > MAX_CONTEXT_FILE_BYTES:
            raise InvalidInputError(f"Context file {path} is larger than 1 MiB.")
        try:
            content = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            raise InvalidInputError(f"Context file {path} is not UTF-8 text.") from exc
        entries.append(
            ContextEntry(
                source=ContextSource.SUPPLIED_SOURCE,
                content=content,
                metadata=(("name", path.name),),
            )
        )
    return tuple(entries)


def check_agent_inputs(
    definition: AgentDefinition, task: str, inputs: JsonObject
) -> None:
    """Refuse inputs the agent's contract rejects, before anything is sent."""
    if "task" in inputs:
        raise InvalidInputError("Give the task with --task, not in the input file.")
    _check_contract(definition.input_schema, {"task": task, **inputs}, "agent")


def check_workflow_inputs(schema: dict[str, object], inputs: JsonObject) -> None:
    _check_contract(schema, inputs, "workflow")


def agent_consent(
    provider: str,
    definition: AgentDefinition,
    task: str,
    inputs: JsonObject,
    context: tuple[ContextEntry, ...],
) -> str:
    """What one agent run will send, shown before asking (Q-034)."""
    context_bytes = sum(_size(entry.content) for entry in context)
    files = f"{len(context)} file{'' if len(context) == 1 else 's'}"
    lines = [
        f"This sends a request to {provider}:",
        f"  agent {definition.agent_id} {definition.version}",
        f"  task {_size(task)} bytes, inputs {_json_size(inputs)} bytes, "
        f"context {files}, {context_bytes} bytes",
    ]
    if definition.handoffs:
        lines.append(
            "  Any handoff it proposes is shown to you for approval before it is sent."
        )
    lines.append(_TERMS)
    return "\n".join(lines)


def workflow_consent(
    provider: str,
    workflow_id: str,
    version: str,
    agent_ids: list[str],
    inputs: JsonObject,
) -> str:
    """What a workflow run will send, shown before asking (Q-034)."""
    return "\n".join(
        [
            f"This sends requests to {provider}:",
            f"  workflow {workflow_id} {version}: agents {', '.join(agent_ids)}",
            f"  inputs {_json_size(inputs)} bytes; each step's output is sent to "
            "the next step",
            _TERMS,
        ]
    )


def describe_action(action: PendingAction, provider: str) -> str:
    """The exact action awaiting approval, in full (Q-035).

    The fields come from an agent, so control characters are shown escaped:
    a terminal sequence or a line break cannot hide or fake part of the
    action. Context keeps its lines, each indented under its entry. Only the
    display is escaped; the request is sent as it is.
    """
    inputs = json.dumps(action.inputs, ensure_ascii=False, sort_keys=True)
    lines = [
        f"Approval needed: {_shown(action.action)}",
        f"  Agent: {_shown(action.agent_id)}",
        f"  Purpose: {_shown(action.purpose)}",
        f"  Task: {_shown(action.task)}",
        f"  Inputs: {_shown(inputs)}",
        f"  Context ({len(action.context)} item(s), untrusted):",
    ]
    for entry in action.context:
        content = "\n      ".join(_shown(line) for line in entry.content.split("\n"))
        lines.append(f"    [{entry.source.value}] {content}")
    lines.append(f"Approving sends this to {provider}.")
    return "\n".join(lines)


def _shown(text: str) -> str:
    """Text with every control or format character escaped, for a terminal."""
    return "".join(
        ch.encode("unicode_escape").decode("ascii")
        if unicodedata.category(ch)[0] == "C"
        else ch
        for ch in text
    )


def agent_document(
    result: AgentExecutionResult, handoffs: tuple[HandoffResult, ...] = ()
) -> JsonObject:
    """The printed and --output result of `agent run` (Q-036)."""
    document = _execution(result)
    document["handoffs"] = [
        {
            "status": item.status.value,
            "approval_id": item.approval_id,
            "message": item.message,
            **(
                {
                    "agent_id": item.execution.agent_id,
                    "execution_id": item.execution.execution_id,
                    "output": item.execution.output,
                }
                if item.execution
                else {}
            ),
        }
        for item in handoffs
    ]
    return document


def workflow_document(
    workflow: WorkflowDefinition, result: WorkflowExecutionResult
) -> JsonObject:
    """The printed and --output result of `workflow run` (Q-036)."""
    # Step results are the completed steps, in the workflow's order.
    step_ids = [step.step_id for step in workflow.steps]
    return {
        "workflow_id": result.workflow_id,
        "workflow_version": result.workflow_version,
        "workflow_execution_id": result.workflow_execution_id,
        "status": result.status.value,
        "failure_step_id": result.failure_step_id,
        "failure": result.failure_message,
        "approval_id": result.approval_id,
        "steps": {
            step_id: _execution(step)
            for step_id, step in zip(step_ids, result.step_results, strict=False)
        },
    }


def _execution(result: AgentExecutionResult) -> JsonObject:
    return {
        "agent_id": result.agent_id,
        "agent_version": result.agent_version,
        "execution_id": result.execution_id,
        "provider_id": result.provider_id,
        "status": result.status.value,
        "output": result.output,
        "failure": result.failure_message,
        "validation_errors": list(result.validation_errors),
    }


def _check_contract(
    schema: dict[str, object], value: dict[str, JsonValue], kind: str
) -> None:
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(value))
    if errors:
        details = "; ".join(error.message for error in errors[:3])
        raise InvalidInputError(
            f"The inputs do not match the {kind} input contract: {details}."
        )


def _size(text: str) -> int:
    return len(text.encode("utf-8"))


def _json_size(value: JsonObject) -> int:
    return _size(json.dumps(value, ensure_ascii=False)) if value else 0


_TERMS = "The provider handles it under its own terms and may use your subscription."
