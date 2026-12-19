# Architecture Decision Records

<!-- markdownlint-configure-file {"MD024": {"siblings_only": true}} -->

This directory records expensive or difficult-to-reverse architecture
choices. ADRs are required for architecture changes under
`docs/DEVELOPMENT.md`.

## Workflow

Use sequential identifiers, short filenames, and the following status
values:

- Proposed
- Accepted
- Rejected
- Superseded

An ADR must record context, options considered, recommendation,
consequences, and human approval requirements. It must not resolve an
open charter question unless the charter is also changed and approved.

ADRs 0001 to 0010 are recorded inline below; later ADRs have their own
files. The maintainer reviewed every Proposed ADR on 2026-12-08; amended
ADRs record what changed in their Status section. Accepting an ADR does not
resolve unrelated charter questions.

## ADR index

| ID | Decision title | Status | Human approval |
| --- | --- | --- | --- |
| 0001 | Use Python 3.11 as the initial core implementation | Accepted | Maintainer, 2026-12-08 |
| 0002 | Use provider adapter and capability interfaces | Accepted | Maintainer, 2026-12-08 |
| 0003 | Use versioned JSON and YAML contracts with JSON Schema | Accepted | Maintainer, 2026-12-08 |
| 0004 | Store student records locally with append-oriented evidence | Accepted | Maintainer, 2026-12-08 |
| 0005 | Use container-based sandboxing with explicitly tested guarantees | Accepted, amended | Maintainer, 2026-12-08 (Q-002); 2026-12-11 (Q-031 to Q-033) |
| 0006 | Use modular, independently distributable curriculum packages | Accepted, amended | Maintainer, 2026-12-08 (Q-015) |
| 0007 | Separate aggregate telemetry from student records | Accepted, amended | Maintainer, 2026-12-08 (Q-004) |
| 0008 | Use canonical YAML agent contracts and sequential orchestration | Accepted, amended | Maintainer, 2026-12-08 (ADR 0013) |
| 0009 | Use Git and GitHub for framework distribution and course repositories | Accepted, amended | Maintainer, 2026-12-08 (Q-006, Q-014, Q-015) |
| 0010 | Define public educational material licensing and attribution | Accepted, amended | Maintainer, 2026-12-08 (Q-005) |
| 0011 | Initial CLI and local environment | Accepted | Requester approval for initial CLI scope |
| 0012 | Implement provider adapters without tool execution | Accepted | Explicit Section 5 implementation request |
| 0013 | [Provider-independent agent framework](0013-agent-framework.md) | Accepted, amended | Explicit Section 6 implementation request; CLI execution, maintainer, 2026-12-11 (Q-034 to Q-036) |
| 0014 | Canonical language knowledge model | Accepted | Explicit Section 8 implementation request |
| 0015 | Local curriculum proposals and knowledge snapshots | Accepted, amended | Explicit Section 9 design choices; ADR 0024 pointer added by the maintainer, 2026-12-10 |
| 0016 | Language refresher and version migration planning | Accepted | Explicit Section 10 implementation request |
| 0017 | Local competency evidence and student profile | Accepted | Maintainer, 2026-12-08, for Section 11 scope |
| 0018 | Local assessment plans, evidence, and outcomes | Accepted | Maintainer, 2026-12-08, for Section 13 scope |
| 0019 | Deterministic adaptive learning and retention | Accepted, amended | Maintainer, 2026-12-08, for Section 14 scope; ADR 0025, 2026-12-13 |
| 0020 | Local repository feedback and privacy controls | Accepted | Maintainer, 2026-12-08, for Section 15 scope |
| 0021 | [Evidence-based language discovery pipeline](0021-evidence-based-language-discovery.md) (formerly a duplicate 0013) | Accepted | Maintainer, 2026-12-08, for Section 7 scope |
| 0022 | [Local assignment definitions and attempts](0022-local-assignment-definitions-and-attempts.md) | Accepted | Maintainer, 2026-12-08, retroactive for Section 12 |
| 0023 | [Language adapter interface, registry, and plugins](0023-language-adapter-interface-and-plugins.md) | Accepted, amended | Maintainer, 2026-12-08 (Q-013 to Q-015); 2026-12-11 (Q-030) |
| 0024 | [Project approval of bundled curricula](0024-project-approval-of-bundled-curricula.md) | Accepted | Maintainer, 2026-12-10 (Q-019 to Q-021) |
| 0025 | [Difficulty recommendations and learning interventions](0025-difficulty-recommendations-and-interventions.md) | Accepted | Maintainer, 2026-12-13 (Q-050 to Q-053) |
| 0026 | [Local content packages](0026-local-content-packages.md) | Accepted, amended | Maintainer, 2026-12-17 (Q-075 to Q-078; Q-079; Q-080, Q-081; Q-082, Q-083) |

## ADR 0001: Use Python 3.11 as the initial core implementation

### Status

Accepted by the maintainer on 2026-12-08, with the support-floor policy added to the
consequences.

### Context

The repository has a Python 3.11 `src/open_apprentice` package, strict typing
conventions, pytest, Ruff, and mypy. The initial proof of concept requires
CLI behavior, JSON/YAML handling, schema validation, local process
orchestration, provider invocation, and tests.

### Options considered

1. Python 3.11 with the standard library and minimal dependencies.
2. Go for the framework and Go POC.
3. A managed cross-language runtime or web service.

### Recommendation

Use Python 3.11 for the core. Keep provider-specific dependencies optional.
Do not add a web server or database.

### Consequences

- Existing repository conventions and package metadata remain coherent.
- Provider and language packages can be added through interfaces.
- Process startup, packaging, and runtime performance may differ from a
  compiled CLI.
- Python 3.11 is the minimum supported version. The floor follows CPython
  support: when a Python version reaches end of life, the next release raises
  the floor (3.11 to 3.12 after October 2027).

### Human approval

Required from maintainers before implementation establishes the runtime
baseline. Given on 2026-12-08.

## ADR 0002: Use provider adapter and capability interfaces

### Status

Accepted by the maintainer on 2026-12-08. ADR 0012 implements the provider adapters and
ADR 0013 the agent framework on top of them.

### Context

GitHub Copilot CLI and Claude Code may provide different authentication,
agent, subagent, tool, cancellation, and output mechanisms.

### Options considered

1. Vendor-neutral provider adapter with capability declarations.
2. Provider-specific branches in core learning logic.
3. A provider-independent library that abstracts every AI CLI uniformly.

### Recommendation

Use provider adapter interfaces with capability declarations and normalized
results. Where native subagents are unavailable, support sequential
orchestration.

### Consequences

- Core learning logic is not provider-specific.
- Some provider-native features cannot be represented.
- Adapter contract tests and provider capability fixtures are required.
- Provider credentials remain in provider-supported mechanisms.
- Known violation: environment detection and `doctor` keep their own table of
  provider names instead of reading the provider registry (AI specification
  conflict C-008). ADR 0023 and FEATURE-016 remove it.

### Human approval

Required from architecture maintainers and a provider integration reviewer.
Given by the maintainer on 2026-12-08.

## ADR 0003: Use versioned JSON and YAML contracts with JSON Schema

### Status

Accepted by the maintainer on 2026-12-08, with the dependency statement corrected and a
migration rule added.

### Context

Configuration, agent contracts, records, curricula, and telemetry require
machine validation and compatibility between independently released
components.

### Options considered

1. YAML configuration plus JSON interchange and JSON Schema validation.
2. Unstructured dictionaries with runtime Python types.
3. A relational database and server-side schemas.

### Recommendation

Use YAML for human-authored configuration and Markdown plus JSON/YAML for
structured content. Use JSON for machine records and interchange and JSON
Schema for versioned external contracts.

### Consequences

- Cross-version compatibility requires migration and validation policies.
  A record or contract with an unsupported schema version is refused, never
  read on a best-effort basis. Every schema version bump ships with a tested
  migration step (work item WORK-011).
- External contracts become reviewable public interfaces.
- PyYAML is a runtime dependency, because packaged agent and workflow
  definitions are YAML.
- Database migration is not initially required.

### Human approval

Required from maintainers for the first released contract. Given on
2026-12-08.

## ADR 0004: Store student records locally with append-oriented evidence

### Status

Accepted by the maintainer on 2026-12-08, with a revisit condition added.

### Context

The charter requires local-first operation, retention history, evidence
provenance, export, and deletion. No centralized student database is
approved.

### Options considered

1. Local versioned JSON/YAML files.
2. Local SQLite.
3. Hosted account and database service.

### Recommendation

Start with versioned local JSON/YAML records. Preserve historical evidence
through append-only entries or supersession records. Use SQLite only if
demonstrated query or integrity needs justify it.

### Consequences

- No server infrastructure or account service is required.
- Individual file corruption and concurrent writes need explicit handling.
- Records require export and deletion workflows.
- Providers and telemetry must not receive direct record access.
- Revisit this decision if any single record file exceeds 5 MB or a record
  write measurably slows the CLI. The adaptive learning `records.json` is the
  first candidate to split.

### Human approval

Required from maintainers and a privacy reviewer. Given by the maintainer on
2026-12-08.

## ADR 0005: Use container-based sandboxing with explicitly tested guarantees

### Status

Accepted by the maintainer on 2026-12-08, amended to the sandbox answer recorded as AI
specification question Q-002, and on 2026-12-11 to the runtime, image, and
limit answers recorded as Q-031, Q-032, and Q-033. Implemented for `go test`
by WORK-004 (FEATURE-021); each guarantee below is tested against real
runtimes before it is claimed.

### Context

Student code and downloaded dependencies are potentially untrusted.
The charter leaves the required sandbox guarantee unresolved.

### Options considered

1. Containers or equivalent isolation with explicitly tested limits.
2. Direct host subprocess execution.
3. Remote hosted execution.

### Recommendation

Run code in a container by default (rootless Podman, or Docker; rootful
runtimes are allowed and recorded as such, rootless Docker is refused,
Q-031) through a sandbox
contract. The container always runs as a non-root user with a read-only root
filesystem, all capabilities dropped, and no-new-privileges. The image is the
language's official image pinned by digest and pulled only by an explicit
command (Q-032). The required guarantees, each tested before it is claimed:

- no network access;
- the private record store and provider credentials are never mounted;
- the code runs against a disposable copy of the workspace;
- CPU, memory, process-count, and wall-time limits: 1 CPU, 1 GiB of memory
  without swap, 256 processes, and 120 seconds, with the test runner's own
  90-second timeout (Q-033);
- cleanup is verified after each run.

Dependencies are fetched in a separate preparation step with network allowed
(for Go, `go mod download` through the module proxy and checksum database);
tests then run offline in the sandbox.

Without a container runtime, a learner may explicitly opt in to running
their own code unisolated on the host. The run is recorded as
`isolation: none`. Course-provided code never runs unisolated.

### Consequences

- Container support becomes a prerequisite for isolation.
- The opt-in host run is clearly labeled as unisolated, in the CLI and in
  the recorded result.
- Test execution becomes more complex and slower.
- Unsupported isolation modes refuse to run course-provided code.

### Human approval

Required from security and maintainer reviewers. The guarantees, fallback
policy, and dependency step were approved by the maintainer on 2026-12-08
(Q-002). The runtime policy, image pinning, and limit values were approved
by the maintainer on 2026-12-11 (Q-031 to Q-033). The guarantee tests are
`tests/sandbox/test_guarantees.py`. Rootless Docker is refused (Q-031 as
amended on 2026-12-11), so the tests cover every supported runtime.

## ADR 0006: Use modular independently distributable curriculum packages

### Status

Accepted by the maintainer on 2026-12-08, aligned with the content decision recorded as AI
specification question Q-015 and with ADR 0023.

### Context

Curriculum content must evolve separately from framework releases and may
have a different license.

### Options considered

1. Small versioned course packages in separate repositories.
2. All curricula in the primary framework repository.
3. A centralized course registry and hosted package platform.

### Recommendation

Use versioned course packages with metadata, Markdown lessons, structured
assignment data, license and attribution, and compatibility declarations.
Defer registries and dependency resolution until demonstrated need.

### Consequences

- Packages require validation and compatibility checks.
- Community distribution is possible without framework releases.
- Initial discovery and installation may remain local or Git-based.
- Student records cannot be embedded in a package.
- Package content (knowledge models, curricula, competency taxonomies,
  assessments) is untrusted data, validated before use (SECURITY-009), and
  project-original content is licensed CC BY 4.0 (ADR 0010).
- Content packages are separate from language adapter code. Adapters never
  ship content (ADR 0023).
- The Go content bundled in the core package is a transitional exception
  until content package loading is built (work item WORK-013).

### Human approval

Required from curriculum governance and maintainer reviewers. Given by the
maintainer on 2026-12-08.

## ADR 0007: Separate aggregate telemetry from student records

### Status

Accepted by the maintainer on 2026-12-08, amended to the aggregation answer recorded as AI
specification question Q-004. ADR 0020 implements the local privacy
controls.

### Context

Telemetry must be opt-in, minimized, aggregate, and unable to expose
student information or re-identify small cohorts.

### Options considered

1. A local privacy filter and allowlisted aggregate payload.
2. Direct framework access to student records for telemetry queries.
3. Per-student or event-based transmission.

### Recommendation

Telemetry receives aggregate metrics only through a privacy-filtering
boundary. It has no direct Student Records API. Payloads require allowlist
validation and local user review.

### Consequences

- Adding a statistic requires a privacy review and contract change.
- Small cohorts require suppression and combination safeguards: a minimum
  cohort of 10 (courses may raise it, never lower it), ISO-week time
  buckets, fixed categories, and complement suppression.
- Only an organization or instructor aggregates, over their own cohort.
- The data owner approves each export; project maintainers approve which
  categories and schemas the project accepts.
- Submission is manual, as an issue or pull request reviewed by maintainers.
  There is no automatic sender; adding one requires a new ADR.
- Framework analysis may have less detail than direct record access.

### Human approval

Required from privacy and maintainer reviewers. The safeguards, approvers,
and manual submission route were approved by the maintainer on 2026-12-08
(Q-004).

## ADR 0008: Use canonical YAML agent contracts and sequential orchestration

### Status

Accepted by the maintainer on 2026-12-08, amended to match ADR 0013, which
implements it. The original title was "Use canonical Markdown/YAML agent
contracts and sequential fallback".

### Context

Agents need stable responsibilities and provider-independent permission
boundaries. Providers may not support native subagents.

### Options considered

1. Canonical versioned Markdown/YAML contracts and sequential fallback.
2. Provider-native agent definitions in core.
3. Embedding agent prompts and permissions in application code.

### Recommendation

Use canonical, versioned agent and workflow contracts in YAML, validated by
JSON Schema, with JSON Schema for structured inputs and outputs. Markdown is
used only for human documentation of agents, not as a contract. Provider
adapters translate contracts.

Sequential orchestration is the only mode. Native provider subagents are not
used until a provider declares that capability and tests show it cannot
broaden an agent's permissions; that change needs its own decision.

### Consequences

- Adapter translation and capability compatibility require tests.
- Canonical contracts become public reviewable interfaces.
- Provider-specific output cannot silently broaden permissions.
- Agent orchestration remains explicit and recoverable.
- The developer-workflow wrappers in `.claude/agents/` and `.github/agents/`
  (AI specification question Q-010) help contributors work on this
  repository. They are not product agent contracts and are not loaded by
  OpenApprentice.

### Human approval

Required from architecture and agent maintainers. Given by the maintainer on
2026-12-08.

## ADR 0009: Use Git and GitHub for framework distribution and course repositories

### Status

Accepted by the maintainer on 2026-12-08, amended for the decisions recorded
as AI specification questions Q-004, Q-006, Q-014, and Q-015.

### Context

The project is MIT-licensed and open source. The charter allows
independent curriculum distribution and community feedback.

### Options considered

1. Git and GitHub for source and optional course repositories.
2. A hosted course registry or web service.
3. Framework-only distribution with embedded curricula.

### Recommendation

Use Git and GitHub as the source, review, and course-repository channel:

- Framework code and language adapter packages install as Python packages,
  with pip from a clone or a Git URL. Adapters are discovered through the
  `open_apprentice.languages` entry-point group (ADR 0023).
- Content packages live in Git repositories and are loaded as untrusted data.
  Their format is defined by work item WORK-013 under ADR 0006.
- Project content changes merge only through a pull request approved by a
  maintainer (Q-006).
- Aggregate statistics are submitted manually as an issue or pull request
  (ADR 0007, Q-004).

Defer publishing to PyPI, hosted registries, and automatic package
resolution.

### Consequences

- Users require Git to obtain repository-based courses.
- Course installation remains simple and auditable.
- GitHub is not a student database.
- PyPI publishing, registry discovery, and version resolution require a
  future ADR.

### Human approval

Required from maintainers. Given on 2026-12-08. No student-data use is
approved through GitHub.

## ADR 0010: Define public educational material licensing and attribution

### Status

Accepted by the maintainer on 2026-12-08, amended to the licensing answer
recorded as AI specification question Q-005. Applying the license to the
repository and to bundled content is work item WORK-018.

### Context

The charter proposes CC BY 4.0 for project-owned original educational
material, while third-party source and example licenses must be preserved.

### Options considered

1. CC BY 4.0 for project-owned original material.
2. MIT for both software and educational material.
3. Mixed or package-specific licensing selected per contribution.

### Recommendation

License the project's original educational material (competency
taxonomies, assignments, assessments, curricula, knowledge models) under
CC BY 4.0. Software stays under the MIT license. Contributions are accepted
under the license of what they change (inbound equals outbound).

Copy third-party material only when its license is recorded and permits
reuse, with attribution. Cite a source whose license is unknown by link and
never copy it. Do not assume public availability grants reuse permission.

### Consequences

- Curriculum packages need explicit license metadata.
- Publication cannot proceed for unclear ownership or attribution.
- The MIT license remains unchanged for software.
- Bundled content created before this decision has no license metadata;
  WORK-018 adds the CC BY 4.0 license text and fills it in.

### Human approval

Required from maintainers and charter governance approval. Given by the
maintainer on 2026-12-08 (Q-005).
