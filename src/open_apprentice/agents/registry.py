"""Trusted built-in agent and workflow discovery with conflict rejection."""

from __future__ import annotations

from collections.abc import Iterable
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import cast

import yaml

from open_apprentice.agents.definitions import (
    load_agent_document,
    load_workflow_document,
)
from open_apprentice.agents.models import (
    AgentDefinition,
    WorkflowDefinition,
    WorkflowStep,
)
from open_apprentice.errors import AgentDefinitionError, AgentNotFoundError


def _yaml_resources(directory: Traversable) -> Iterable[Traversable]:
    return sorted(
        (
            entry
            for entry in directory.iterdir()
            if entry.is_file() and entry.name.endswith((".yaml", ".yml"))
        ),
        key=lambda entry: entry.name,
    )


def _read_resource(resource: Traversable) -> dict[str, object]:
    source = str(resource)
    try:
        document = yaml.safe_load(resource.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise AgentDefinitionError(f"Could not load {source}: {exc}") from exc
    if not isinstance(document, dict):
        raise AgentDefinitionError(f"{source}: expected a YAML object.")
    return cast(dict[str, object], document)


class AgentRegistry:
    """Loads trusted package agents and optional, non-overriding definitions."""

    def __init__(self, directories: tuple[Path, ...] = ()) -> None:
        definitions: dict[str, AgentDefinition] = {}
        builtin = files("open_apprentice").joinpath("agent_definitions")
        for resource in _yaml_resources(builtin):
            definition = load_agent_document(_read_resource(resource), str(resource))
            self._register(definitions, definition)
        for directory in directories:
            if not directory.is_dir():
                raise AgentDefinitionError(
                    f"Agent definition directory does not exist: {directory}"
                )
            for path in sorted(directory.glob("*.yaml")):
                definition = load_agent_document(_read_resource(path), str(path))
                self._register(definitions, definition)
        self._validate_handoffs(definitions)
        self._definitions = definitions

    @staticmethod
    def _register(
        definitions: dict[str, AgentDefinition], definition: AgentDefinition
    ) -> None:
        if definition.agent_id in definitions:
            raise AgentDefinitionError(
                f"Duplicate agent ID {definition.agent_id!r}; definitions cannot "
                "replace a built-in or another registered agent."
            )
        definitions[definition.agent_id] = definition

    @staticmethod
    def _validate_handoffs(definitions: dict[str, AgentDefinition]) -> None:
        for definition in definitions.values():
            missing = definition.handoffs - definitions.keys()
            if missing:
                raise AgentDefinitionError(
                    f"Agent {definition.agent_id!r} references unknown handoff "
                    f"target(s): {', '.join(sorted(missing))}."
                )
            if definition.agent_id in definition.handoffs:
                raise AgentDefinitionError(
                    f"Agent {definition.agent_id!r} cannot hand off to itself."
                )
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(agent_id: str) -> None:
            if agent_id in visiting:
                raise AgentDefinitionError(
                    f"Circular agent handoff reference includes {agent_id!r}."
                )
            if agent_id in visited:
                return
            visiting.add(agent_id)
            for target in definitions[agent_id].handoffs:
                visit(target)
            visiting.remove(agent_id)
            visited.add(agent_id)

        for agent_id in definitions:
            visit(agent_id)

    def get(self, agent_id: str) -> AgentDefinition:
        try:
            return self._definitions[agent_id]
        except KeyError as exc:
            raise AgentNotFoundError(f"Agent {agent_id!r} is not registered.") from exc

    def list(self) -> tuple[AgentDefinition, ...]:
        return tuple(self._definitions[key] for key in sorted(self._definitions))

    def validate(self) -> tuple[AgentDefinition, ...]:
        return self.list()


class WorkflowRegistry:
    """Loads versioned sequential workflows and validates their agent references."""

    def __init__(
        self,
        agents: AgentRegistry,
        directories: tuple[Path, ...] = (),
    ) -> None:
        workflows: dict[str, WorkflowDefinition] = {}
        builtin = files("open_apprentice").joinpath("workflows")
        for resource in _yaml_resources(builtin):
            workflow = load_workflow_document(_read_resource(resource), str(resource))
            self._register(workflows, workflow, agents)
        for directory in directories:
            if not directory.is_dir():
                raise AgentDefinitionError(
                    f"Workflow directory does not exist: {directory}"
                )
            for path in sorted(directory.glob("*.yaml")):
                workflow = load_workflow_document(_read_resource(path), str(path))
                self._register(workflows, workflow, agents)
        self._workflows = workflows

    @staticmethod
    def _register(
        workflows: dict[str, WorkflowDefinition],
        workflow: WorkflowDefinition,
        agents: AgentRegistry,
    ) -> None:
        if workflow.workflow_id in workflows:
            raise AgentDefinitionError(
                f"Duplicate workflow ID {workflow.workflow_id!r}."
            )
        completed_steps: dict[str, WorkflowStep] = {}
        for step in workflow.steps:
            definition = agents.get(step.agent_id)
            if not step.permissions <= definition.permissions:
                raise AgentDefinitionError(
                    f"Workflow {workflow.workflow_id!r} step {step.step_id!r} "
                    "requests permissions not declared by its agent."
                )
            if not set(step.required_capabilities) <= set(definition.capabilities):
                raise AgentDefinitionError(
                    f"Workflow {workflow.workflow_id!r} step {step.step_id!r} "
                    "requires capabilities not declared by its agent."
                )
            input_properties = cast(
                dict[str, dict[str, object]],
                definition.input_schema.get("properties", {}),
            )
            required_inputs = set(
                cast(list[str], definition.input_schema.get("required", []))
            )
            missing_inputs = required_inputs - step.input_mapping.keys()
            if missing_inputs:
                missing_names = ", ".join(sorted(missing_inputs))
                raise AgentDefinitionError(
                    f"Workflow {workflow.workflow_id!r} step {step.step_id!r} "
                    f"does not map required input(s): {missing_names}."
                )
            unmapped_fields = step.input_mapping.keys() - input_properties.keys()
            if unmapped_fields:
                raise AgentDefinitionError(
                    f"Workflow {workflow.workflow_id!r} step {step.step_id!r} "
                    f"maps undeclared input(s): {', '.join(sorted(unmapped_fields))}."
                )
            for input_name, reference in step.input_mapping.items():
                source_schema = _source_schema(
                    workflow, reference, completed_steps, agents
                )
                target_schema = input_properties[input_name]
                if not _types_compatible(
                    source_schema.get("type"), target_schema.get("type")
                ):
                    raise AgentDefinitionError(
                        f"Workflow {workflow.workflow_id!r} step {step.step_id!r} "
                        f"maps an incompatible value to {input_name!r}."
                    )
            completed_steps[step.step_id] = step
        workflows[workflow.workflow_id] = workflow

    def get(self, workflow_id: str) -> WorkflowDefinition:
        try:
            return self._workflows[workflow_id]
        except KeyError as exc:
            raise AgentNotFoundError(
                f"Workflow {workflow_id!r} is not registered."
            ) from exc

    def list(self) -> tuple[WorkflowDefinition, ...]:
        return tuple(self._workflows[key] for key in sorted(self._workflows))

    def validate(self) -> tuple[WorkflowDefinition, ...]:
        return self.list()


def _source_schema(
    workflow: WorkflowDefinition,
    reference: str,
    completed_steps: dict[str, WorkflowStep],
    agents: AgentRegistry,
) -> dict[str, object]:
    parts = reference.split(".")
    if parts[0] == "input":
        schema = workflow.input_schema
        path = parts[1:]
    else:
        step_id = parts[1]
        if step_id not in completed_steps:
            raise AgentDefinitionError(
                f"Workflow {workflow.workflow_id!r} references a missing or later "
                f"step in {reference!r}."
            )
        previous_step = completed_steps[step_id]
        schema = agents.get(previous_step.agent_id).output_schema
        path = parts[3:]
    current = schema
    for field in path:
        properties = current.get("properties")
        if not isinstance(properties, dict) or field not in properties:
            raise AgentDefinitionError(
                f"Workflow {workflow.workflow_id!r} input mapping references "
                f"undeclared field in {reference!r}."
            )
        current = cast(dict[str, object], properties[field])
    return current


def _types_compatible(source: object, target: object) -> bool:
    if source is None or target is None:
        return True
    if isinstance(target, list):
        return source in target
    if isinstance(source, list):
        return all(item == target for item in source)
    return source == target
