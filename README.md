# OpenApprentice

An open-source, AI-driven programming apprenticeship framework that discovers
language knowledge, builds adaptive curricula, teaches through practical
assignments, evaluates demonstrated competency, and tracks long-term learning
progress.

## Development

New to the project? [Getting started](docs/GETTING_STARTED.md) sets up a local
Go study environment and says what works today.

Read the [project charter](docs/PROJECT_CHARTER.md) and
[development guide](docs/DEVELOPMENT.md) before contributing. Contribution
expectations and local checks are in [CONTRIBUTING.md](CONTRIBUTING.md).
Rules, open questions, and proposed work are tracked in the
[AI specification](.ai-spec/README.md), explained in the
[AI specification guide](docs/AI_SPEC.md); AI coding assistants start at
[AGENTS.md](AGENTS.md).
Do not submit student records, private learning data, credentials, or
submissions to this repository; see [SECURITY.md](SECURITY.md) for private
vulnerability reporting.

## CLI

Install the package in the active Python environment and run the CLI:

```sh
python -m pip install .
apprentice --help
apprentice init --path ./my-learning
```

`open-apprentice` is also available as an executable alias. See the
[CLI specification](docs/CLI_SPECIFICATION.md) for setup, commands, local
storage, and current scope.

The initial Go-only language discovery pipeline, its evidence contract, and
known limitations are described in the
[Language Intelligence Engine guide](docs/LANGUAGE_INTELLIGENCE.md).
The canonical, version-aware knowledge model and its deliberately limited Go
coverage are documented in the
[Language Knowledge Model guide](docs/LANGUAGE_KNOWLEDGE.md).
The local, reviewable curriculum proposal format and its Go limitations are
described in the [Curriculum specification](docs/CURRICULUM_SPECIFICATION.md).
The language refresher and version migration planner, including its evidence
and project-analysis limitations, are described in the
[Refresher specification](docs/REFRESHER_SPECIFICATION.md) and
[Version migration specification](docs/VERSION_MIGRATION_SPECIFICATION.md).
The local competency evidence model, student profile contract, and current
analysis limitations are described in the
[Competency specification](docs/COMPETENCY_SPECIFICATION.md).
The local assignment definitions, learner attempts, assistance records, and
execution limitations are described in the
[Assignment specification](docs/ASSIGNMENT_SPECIFICATION.md).
The local assessment plans, rubric outcomes, evidence provenance, verification
record boundaries, and human review limitations are described in the
[Assessment specification](docs/ASSESSMENT_SPECIFICATION.md).
The local-only repository feedback, content proposals, aggregate candidate
statistics, consent controls, and privacy limitations are described in the
[Privacy specification](docs/PRIVACY_SPECIFICATION.md) and
[data-flow assessment](docs/DATA_FLOW.md).

## AI provider adapters

Provider discovery, capabilities, configuration, and the typed invocation
contract are documented in
[Provider Adapters](docs/PROVIDER_ADAPTERS.md). The CLI currently discovers
providers and manages selection; it does not invoke them.

## Agent framework

The provider-independent agent runtime, local execution records, sequential
workflow, handoff controls, and approval API are documented in the
[Agent Framework guide](docs/AGENT_FRAMEWORK.md). The CLI can inspect agent
definitions and history; execution is currently available through the typed
Python API and does not implement AI-driven educational workflows.
