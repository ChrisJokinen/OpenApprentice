# Development Guide

This guide establishes repository conventions for human contributors and AI
coding assistants. It describes development boundaries; it does not implement
the application.

## Authority and unresolved decisions

Read `docs/PROJECT_CHARTER.md` before proposing or implementing a change. The
charter defines the project's requirements. `docs/ARCHITECTURE.md` translates
them into a technical architecture, architecture decision records (ADRs) in
`docs/architecture/decisions/` record individual decisions and their status,
and each implemented section has a specification under `docs/`. The
[AI specification](../.ai-spec/README.md) indexes these sources as stable,
cited rules. This guide does not approve an ADR or infer decisions that its
status does not record. Record unresolved choices as open questions or ADRs
rather than silently making them requirements.

## Repository map and ownership

The initial structure is deliberately small. A directory is added when it has
an owned, reviewable responsibility; planned subsystems are documented here
until there is an approved design and concrete content.

| Path | Purpose and ownership |
| --- | --- |
| `.github/` | Maintainers own contribution intake and repository automation. |
| `.github/ISSUE_TEMPLATE/` | Maintainers own structured, privacy-safe feedback forms. |
| `.github/workflows/` | Maintainers own least-privilege checks for pull requests and pushes. |
| `docs/` | Contributors maintain project specifications and development documentation; charter changes require maintainer review. |
| `src/open_apprentice/` | Framework contributors own the installable Python package. Keep provider, language, curriculum, learning, and security boundaries explicit as those components are approved and implemented. |
| `src/open_apprentice/knowledge/` | Canonical typed language knowledge contracts and the storage interface; keep discovery evidence and learner data separate. |
| `src/open_apprentice/assessment/` | Section 13 assessment plans, attempts, evidence, verification records, and outcomes; consume Section 11/12 contracts without executing code or awarding proficiency. |
| `src/open_apprentice/refresher/` | Section 10 refresher and migration planning; consume the canonical knowledge and curriculum APIs and keep migration records local. |
| `plugins/php/` | The PHP language adapter, a separately installable distribution (`open-apprentice-php`) found through the `open_apprentice.languages` entry point; the core never imports it (ADR 0023). |
| `tests/unit/` | Contributors own deterministic tests for individual behavior. Add integration, contract, security, and end-to-end areas when those test suites have concrete responsibilities. |
| `scripts/` | Maintainers own repository-only validation and maintenance helpers; these are not application APIs. |
| `src/open_apprentice/agent_definitions/` | Canonical packaged provider-independent agent contracts; do not duplicate them in provider directories or runtime caches. |
| `src/open_apprentice/workflows/` | Canonical packaged sequential workflow definitions. |
| `src/open_apprentice/providers/` | Provider-specific translation/configuration, owned by adapter maintainers; never duplicate canonical responsibilities here. |
| `src/open_apprentice/schemas/` | Versioned machine-readable contracts, jointly owned by the contract's subsystem maintainers. |
| `courses/` (future) | Independently distributable curriculum packages, owned by course contributors and maintainers. Do not put student records or submissions here. |

Do not add empty subsystem directories or executable assignment files to the
trusted framework package. Course content and student-controlled data must
remain separate from framework code. The eventual package boundaries, ownership
assignments, and course distribution mechanism require architecture review.
No CODEOWNERS file is present because no component ownership assignments have
been approved.

## Python package and coding conventions

- Use the `src/` layout and import the package as `open_apprentice`; do not
  import modules by reaching into the repository root.
- Use lowercase `snake_case` module and package names, `PascalCase` classes,
  and `snake_case` functions, methods, and variables. Keep modules focused on
  one responsibility and split them before unrelated concerns accumulate.
- Use explicit type annotations on public functions, methods, and data
  boundaries. Prefer standard-library types and small explicit data models;
  avoid implicit global state and untyped dictionaries for stable contracts.
- Treat documented, exported APIs as public. Prefix implementation-only names
  with `_`; do not make a public interface internal or change its behavior
  without documenting the compatibility impact and obtaining review.
- Keep imports at module scope, grouped as standard library, third-party, and
  project imports. Avoid circular imports by placing shared contracts at the
  lowest appropriate layer and keeping dependencies directed inward.
- Pass dependencies explicitly at subsystem boundaries. Use dependency
  injection where it makes external systems replaceable or tests deterministic;
  do not add a container or abstraction layer for simple local dependencies.
- Validate external input at the boundary and raise specific, actionable
  errors. Do not hide failures with broad exception catches, silent defaults,
  or success-shaped fallbacks. Catch exceptions only when the caller can
  recover or add useful context, and retain the original cause.
- Use module loggers for operational diagnostics. Do not log secrets, source
  submissions, student records, conversations, or other personal data. Avoid
  configuring global logging from library code.
- Access configuration through explicit typed settings/contracts and pass
  those settings to consumers. Do not read environment variables throughout
  business logic or use module-level mutable configuration.
- Keep public interfaces and modules small and purpose-specific. Extract a
  helper when it clarifies reused behavior, not merely to create another layer.

### Python version and packaging

The minimum supported Python version is **3.11**. This is a conservative
baseline for modern typing and standard-library capabilities while retaining
broad availability across developer environments; requiring the newest release
would needlessly narrow initial adoption. Test the minimum version in CI and
review the support floor when the architecture and release policy are approved.
`pyproject.toml` is the canonical PEP 621 project metadata and tool
configuration. The runtime dependencies are `jsonschema` and `PyYAML`; keep
that set minimal.

The CLI is exposed as the `apprentice` console command, with `open-apprentice`
as an alias, both backed by the `open_apprentice.cli:entrypoint` entry point.
Keep argument parsing and process exit behavior at the CLI boundary.
`open_apprentice/cli/` holds one module per command group, each with its own
parsers (`add_*_parser`) and handlers; `app.py` builds the parser in help
order and dispatches, and `_common.py` holds shared options and prompts. A new
command goes in its group's module and is listed in `app.py`.

## Configuration and structured data

- Use YAML for human-authored configuration and JSON for interchange and
  machine-generated data. Keep examples minimal and synthetic.
- Add JSON Schema (or a specifically approved equivalent) for versioned
  external contracts. Store schemas in `src/open_apprentice/schemas/` and
  validate both schema documents and representative examples in CI;
  `tests/unit/test_schemas.py` does this for the bundled schemas and
  `examples/`. Repository validation separately checks required files and
  JSON/YAML syntax.
- Put a schema version in every persisted or distributed configuration
  contract. Define compatibility and migration behavior before changing a
  released schema. Reject unsupported versions with an actionable validation
  error; never guess a migration.
- A new kind of local record under `.apprentice/` is added to the catalogue
  in `src/open_apprentice/records/kinds.py`, or `records check` reports it as
  unrecognized. A change to a record schema raises its version and adds a
  `MigrationStep` to `STEPS` in `src/open_apprentice/records/migration.py`,
  with tests, in the same change; a step keeps recorded history and declares
  any top-level field it removes.
- Apply defaults in one documented validation/loading boundary. Keep
  environment-specific overrides explicit and separate from committed
  defaults. Environment variable names should be uppercase with a stable
  `OPEN_APPRENTICE_` prefix.
- Never commit credentials, API keys, personal data, student learning records,
  or private submissions, including in examples and fixtures. Read secrets
  from the provider's supported credential mechanism or environment; never
  serialize or log them.
- Use stable lowercase `snake_case` identifiers for machine names and
  human-readable titles for display. Represent timestamps as RFC 3339 UTC
  values, versions using Semantic Versioning where the artifact is versioned,
  and enumerated values as documented lowercase strings.
- Configuration files should use descriptive lowercase names with a
  `.yaml`/`.yml` or `.json` extension and include a schema/version reference
  when governed by a versioned contract.

## Canonical agents and provider adapters

Canonical agent definitions are provider-independent YAML documents. Use
stable lowercase `snake_case` identifiers and an explicit semantic version.
Each definition must declare its identifier, version, role, responsibilities,
inputs, outputs, permissions, constraints, handoffs, error behavior, and when
human approval is required. State limitations and prohibited actions
explicitly. Do not include secrets or provider credentials.

Maintain a structured schema for agent contracts and validate every definition
against it. Adapter contract tests must show that provider-specific output
preserves canonical responsibilities, permission boundaries, handoffs, and
human approval requirements. Translation that cannot faithfully represent a
requirement must report incompatibility; it must not silently broaden
permissions or change the agent's role. Keep generated provider configurations
separate from canonical definitions and do not edit canonical source as a
provider-specific workaround.

## Language integrations

Add a language integration only through a stable interface approved by the
architecture. Keep language-specific discovery and toolchain behavior out of
general learning logic. Each integration should provide, where supported,
language and version metadata, compiler/interpreter and runtime detection,
authoritative documentation sources, discovery and introspection capabilities,
feature/version mapping, and deterministic validation tests.

Declare capabilities explicitly. Unsupported discovery or introspection must
return a typed, explainable unsupported-capability result; do not fabricate
facts or report partial discovery as success. Test version boundaries and
tool detection with controlled fixtures, and run tests against actual
compilers/runtimes when validating their real behavior. A developer adding Dart
must not need to alter Go-specific code.

## Curriculum packages

Curriculum packages are content artifacts, not framework modules. Each package
must eventually provide versioned metadata, a stable course identifier,
supported language and version ranges, compatible framework versions,
competency mappings, prerequisites, lessons, assignments, assessment
requirements, source provenance, validation status, licensing and attribution,
and declared course dependencies. Distinguish human-authored, AI-generated,
verified, and unverified material, and preserve sources and validation evidence.

Keep package validation independent of installation location so a course can
later be distributed from a separate repository without Git submodules. Define
compatibility as an explicit check against the selected language and framework
versions. Do not invent a package format, dependency resolver, or validation
state lifecycle until the architecture and curriculum contract are approved.
Do not embed learner-specific content, assignment submissions, or records in
course packages.

## Testing

Tests must be deterministic and should test observable behavior rather than
implementation details. Use mocks, recorded fixtures, and controlled adapters
for provider interactions; ordinary CI must not need a paid account, provider
CLI, or external AI service.

- **Unit:** test an individual function, class, or module with external
  dependencies isolated.
- **Integration:** test interactions between real local subsystems, with
  external services replaced by controlled fakes unless the test is explicitly
  opt-in.
- **Contract:** validate provider, language, agent/adapter, curriculum,
  assessment/competency, and telemetry/filtering interfaces in both directions
  where applicable.
- **Security/privacy:** test access boundaries, data isolation, telemetry
  minimization, sandbox restrictions, secret handling, and unsafe inputs.
  Security tests complement review and must not weaken controls to pass.
- **End-to-end:** exercise representative user workflows using local fixtures
  and controlled tools; keep these separate from fast unit checks as the suite
  grows.

Use actual compilers and runtimes for claims about their detection, version
behavior, execution, or output. Mark tests requiring an optional toolchain and
skip them with a clear reason when it is unavailable; ensure deterministic
fixture-based tests still cover the interface. Never make normal CI depend on
uncontrolled network access or live AI responses.

## AI coding assistants

These rules apply equally to people and AI coding assistants, including
Copilot CLI and Claude Code. No provider is required for repository
development.

The charter's requirements are indexed as stable, cited rules in the
[AI specification](../.ai-spec/README.md), which also records open questions,
known conflicts, traceability, and proposed work. Follow its
[workflow](../.ai-spec/WORKFLOW.md) and run `python scripts/check_ai_spec.py`
after changing it. Assistant entry points are [AGENTS.md](../AGENTS.md) and
[CLAUDE.md](../CLAUDE.md), which imports `AGENTS.md`.

1. Read the charter and applicable specifications; note missing or conflicting
   authority before implementation.
2. Inspect existing implementation, tests, and configuration before changing
   them.
3. Identify requirements, affected boundaries, dependencies, and unresolved
   decisions.
4. For a substantial change, write a feature specification before implementation.
5. Make an implementation plan and define tests and acceptance criteria.
6. Implement only the approved scope.
7. Run relevant tests and checks; report actual commands and outcomes.
8. Review the diff for regressions, unintended scope, privacy, and security.
9. Report verified results, assumptions, limitations, and outstanding work.

Do not invent test results, claim checks passed without running them, suppress
failing tests to obtain a green build, silently change public interfaces,
modify unrelated modules, introduce unjustified dependencies, weaken security
controls, expose secrets or student data, or make unapproved architectural
changes. Report assumptions and unresolved questions. AI-generated changes
receive the same review and acceptance criteria as human contributions.

## Dependencies and supply chain

- Keep runtime dependencies minimal. A provider-specific package belongs in
  that provider's optional extra, not in the base install.
- Declare direct dependencies and justified version ranges in `pyproject.toml`.
  Avoid unbounded incompatible upgrades; review license and maintenance status
  before adoption.
- Use a lock file only for a concrete application/deployment workflow that
  needs reproducible resolution. Do not add a library lock file to this
  reusable framework prematurely; pin CI tool actions and constrain dev tools.
- Run vulnerability and license checks as release/review practices when the
  dependency set warrants them. Review automated dependency update proposals;
  do not merge them without tests and compatibility review.

## Documentation and architecture

Document public modules and interfaces, configuration and compatibility,
agent contracts, language integrations, curriculum metadata, and user-facing
workflows. Explain limitations, failure behavior, and privacy implications.
Keep examples synthetic and executable where practical.

Substantial features need a feature specification before implementation.
Architecture changes require an updated architecture document and an ADR that
records context, alternatives, decision, consequences, and status. Update
affected user and developer documentation with behavior changes. Do not use
this guide to imply approval for unresolved charter questions such as provider
selection, curriculum licensing, mastery thresholds, telemetry disclosure
limits, or sandbox guarantees.

## Git, review, and releases

- Use short descriptive branch names: `feature/<topic>`, `fix/<topic>`,
  `docs/<topic>`, or `chore/<topic>`.
- Use imperative commit subjects, preferably Conventional Commit prefixes
  (`feat:`, `fix:`, `docs:`, `test:`, `build:`, `ci:`, `chore:`). Keep each
  change focused. A contributor or authorized maintainer controls whether
  commits are created.
- Pull requests must use the repository template, identify related issues or
  specifications, explain scope and compatibility, list tests actually run,
  update documentation, and disclose security/privacy effects and limitations.
- Review for correctness, tests, architecture boundaries, accessibility of
  documentation, licensing/attribution, and privacy. Security-sensitive
  changes require explicit security review.
- Do not merge your own change without the repository's applicable review
  policy. Branch protection and a minimum number of reviewers have not yet
  been approved.
- Use Semantic Versioning for published software releases once public API
  stability is defined. Tag releases as `vMAJOR.MINOR.PATCH`; only an
  authorized maintainer creates tags and publishes releases. Release
  governance and curriculum version compatibility still require an ADR.

## Privacy and repository hygiene

Student records, source submissions, private lesson histories, conversations,
and provider credentials do not belong in this repository. Telemetry must be
opt-in, minimized, and aggregated before transmission as required by the
charter. `.gitignore` is a convenience, not a privacy control: inspect staged
changes, use synthetic fixtures, and rely on automated secret scanning in CI.
If sensitive material is accidentally committed, stop sharing it and follow
`SECURITY.md`; deleting a working-tree file alone does not remove repository
history or revoke a credential.

## Licensing and attribution

The existing `LICENSE` is MIT for software. Do not replace it as part of
unrelated work. Educational material owned by the project is licensed under
CC BY 4.0 (ADR 0010, `LICENSE-CONTENT`). Set `"license": "CC-BY-4.0"` in new
project-original curricula and competency taxonomies. Never edit a shipped
curriculum revision in place, not even its license: review histories record
its content digest, so publish a new revision instead. The bundled Go
curriculum 0.1.0 predates ADR 0010 and keeps `"license": null`; the README
license statement covers it and the bundled knowledge models, whose format has
no license field. Its revisions 0.2.0 and 0.3.0 declare `"CC-BY-4.0"`. Identify the license and
attribution for each curriculum package and third-party source; a third-party
source recorded with `"license": null` is cited by link only. Public
availability is not permission to copy or redistribute documentation,
specifications, examples, or course content.
Preserve required notices and source links and check redistribution terms.
