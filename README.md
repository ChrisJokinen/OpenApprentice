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
Installing language content from local content packages, beside the bundled
Go content, is described in [Content packages](docs/CONTENT_PACKAGES.md).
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
definitions and history, and `apprentice agent run` and `workflow run` call
the selected provider after showing what will be sent and asking first. Only
general demonstration agents and two educational agents exist: the
Instructor (`assignment tutor`) and the Test Evaluator (`assessment
evaluate`).

## License

OpenApprentice uses two licenses
([ADR 0010](docs/architecture/decisions/README.md#adr-0010-define-public-educational-material-licensing-and-attribution)):

- **Software** is under the [MIT License](LICENSE). This covers the source
  code, schemas, scripts, tests, agent definitions, and workflows, and
  everything else not listed below.
- **Original educational material** is under the
  [Creative Commons Attribution 4.0 International License](LICENSE-CONTENT)
  (CC BY 4.0). This covers the bundled knowledge models
  (`src/open_apprentice/knowledge/`), curricula and their archived knowledge
  snapshots (`src/open_apprentice/curricula/`), and competency taxonomies
  (`src/open_apprentice/taxonomies/`), and the assignments and assessments the
  project publishes. Attribute it to "OpenApprentice contributors".

Third-party documentation, specifications, and examples keep their own
licenses. The project copies them only when their license is recorded and
allows it, with attribution. Otherwise it cites them by link. A source recorded
with no license (`"license": null`) is cited by link and its text is never
copied.

You may use, change, and redistribute OpenApprentice for any purpose. You never
have to contribute changes, curricula, or learning statistics back.
