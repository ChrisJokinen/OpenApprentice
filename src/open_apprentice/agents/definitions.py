"""Loading and structural validation for canonical YAML definitions."""

from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path
from typing import cast

import jsonschema
import yaml

from open_apprentice.agents.models import (
    AgentDefinition,
    AgentPermission,
    Schema,
    WorkflowDefinition,
    WorkflowStep,
)
from open_apprentice.errors import AgentDefinitionError
from open_apprentice.providers.models import Capability


def _schema(name: str) -> dict[str, object]:
    resource = files("open_apprentice").joinpath("schemas", name)
    with resource.open("r", encoding="utf-8") as stream:
        document = cast(dict[str, object], json.load(stream))
    jsonschema.Draft202012Validator.check_schema(document)
    return document


def _validate(document: object, schema: dict[str, object], source: str) -> None:
    if not isinstance(document, dict):
        raise AgentDefinitionError(f"{source}: expected a YAML object.")
    errors = sorted(
        jsonschema.Draft202012Validator(
            schema, format_checker=jsonschema.FormatChecker()
        ).iter_errors(document),
        key=lambda error: tuple(str(part) for part in error.path),
    )
    if errors:
        error = errors[0]
        location = ".".join(str(part) for part in error.path) or "document"
        raise AgentDefinitionError(f"{source}: invalid {location}: {error.message}")


def _read_yaml(path: Path, source: str) -> dict[str, object]:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise AgentDefinitionError(f"Could not load {source}: {exc}") from exc
    if not isinstance(document, dict):
        raise AgentDefinitionError(f"{source}: expected a YAML object.")
    return cast(dict[str, object], document)


def load_agent_document(document: object, source: str) -> AgentDefinition:
    schema = _schema("agent-definition.schema.json")
    _validate(document, schema, source)
    values = cast(dict[str, object], document)
    input_schema = cast(Schema, values["inputs"])
    output_schema = cast(Schema, values["outputs"])
    try:
        jsonschema.Draft202012Validator.check_schema(input_schema)
        jsonschema.Draft202012Validator.check_schema(output_schema)
        capabilities = tuple(
            str(value) for value in cast(list[object], values["capabilities"])
        )
        for value in capabilities:
            Capability(value)
        permissions = frozenset(
            AgentPermission(str(value))
            for value in cast(list[object], values["permissions"])
        )
    except (jsonschema.SchemaError, ValueError) as exc:
        raise AgentDefinitionError(
            f"{source}: invalid input/output contract: {exc}"
        ) from exc
    settings = cast(dict[str, object], values["execution_settings"])
    return AgentDefinition(
        agent_id=str(values["id"]),
        name=str(values["name"]),
        version=str(values["version"]),
        description=str(values["description"]),
        purpose=str(values["purpose"]),
        responsibilities=tuple(
            str(item) for item in cast(list[object], values["responsibilities"])
        ),
        input_schema=input_schema,
        output_schema=output_schema,
        instructions=str(values["instructions"]),
        capabilities=capabilities,
        permissions=permissions,
        constraints=tuple(
            str(item) for item in cast(list[object], values["constraints"])
        ),
        handoffs=frozenset(
            str(item) for item in cast(list[object], values["handoffs"])
        ),
        approval_requirements=frozenset(
            str(item) for item in cast(list[object], values["approval_requirements"])
        ),
        timeout_seconds=cast(int, settings["timeout_seconds"]),
        max_output_bytes=cast(int, settings["max_output_bytes"]),
        source=source,
    )


def load_workflow_document(document: object, source: str) -> WorkflowDefinition:
    schema = _schema("workflow-definition.schema.json")
    _validate(document, schema, source)
    values = cast(dict[str, object], document)
    input_schema = cast(Schema, values["inputs"])
    try:
        jsonschema.Draft202012Validator.check_schema(input_schema)
    except jsonschema.SchemaError as exc:
        raise AgentDefinitionError(
            f"{source}: invalid workflow input contract: {exc.message}"
        ) from exc
    raw_steps = cast(list[dict[str, object]], values["steps"])
    steps = tuple(
        WorkflowStep(
            step_id=str(step["id"]),
            agent_id=str(step["agent_id"]),
            input_mapping=cast(dict[str, str], step["input_mapping"]),
            required_capabilities=tuple(
                str(item) for item in cast(list[object], step["required_capabilities"])
            ),
            permissions=frozenset(
                AgentPermission(str(item))
                for item in cast(list[object], step["permissions"])
            ),
            approval_required=bool(step["approval_required"]),
            on_failure=str(step["on_failure"]),
        )
        for step in raw_steps
    )
    seen_steps: set[str] = set()
    for step in steps:
        if step.step_id in seen_steps:
            raise AgentDefinitionError(
                f"{source}: duplicate workflow step ID {step.step_id!r}."
            )
        for capability in step.required_capabilities:
            try:
                Capability(capability)
            except ValueError as exc:
                raise AgentDefinitionError(
                    f"{source}: unsupported capability {capability!r}."
                ) from exc
        for reference in step.input_mapping.values():
            parts = reference.split(".")
            if parts[0] == "steps" and (len(parts) < 3 or parts[1] not in seen_steps):
                raise AgentDefinitionError(
                    f"{source}: input mapping references a missing or later step "
                    f"{reference!r}."
                )
        seen_steps.add(step.step_id)
    return WorkflowDefinition(
        workflow_id=str(values["id"]),
        name=str(values["name"]),
        version=str(values["version"]),
        description=str(values["description"]),
        input_schema=input_schema,
        steps=steps,
        source=source,
    )


def read_agent_file(path: Path) -> AgentDefinition:
    return load_agent_document(_read_yaml(path, str(path)), str(path))


def read_workflow_file(path: Path) -> WorkflowDefinition:
    return load_workflow_document(_read_yaml(path, str(path)), str(path))
