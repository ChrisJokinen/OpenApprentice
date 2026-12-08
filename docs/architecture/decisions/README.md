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

The decisions below are proposed records unless explicitly marked Accepted.
They do not resolve unrelated charter questions.

## ADR index

| ID | Decision title | Status | Human approval |
| --- | --- | --- | --- |
| 0001 | Use Python 3.11 as the initial core implementation | Proposed | Maintainers |
| 0002 | Use provider adapter and capability interfaces | Proposed | Architecture and maintainer review |
| 0003 | Use versioned JSON and YAML contracts with JSON Schema | Proposed | Maintainer review |
| 0004 | Store student records locally with append-oriented evidence | Proposed | Privacy and maintainer review |
| 0005 | Use container-based sandboxing with explicitly tested guarantees | Proposed | Security and maintainer approval |
| 0006 | Use modular, independently distributable curriculum packages | Proposed | Maintainer and licensing review |
| 0007 | Separate aggregate telemetry from student records | Proposed | Privacy and maintainer approval |
| 0008 | Use canonical Markdown/YAML agent contracts and sequential fallback | Proposed | Architecture and provider review |
| 0009 | Use Git and GitHub for framework distribution and course repositories | Proposed | Maintainer review |
| 0010 | Define public educational material licensing and attribution | Proposed | Required charter and governance approval |
| 0011 | Initial CLI and local environment | Accepted | Requester approval for initial CLI scope |
| 0012 | Implement provider adapters without tool execution | Accepted | Explicit Section 5 implementation request |
| 0013 | [Provider-independent agent framework](0013-agent-framework.md) | Accepted | Explicit Section 6 implementation request |
| 0014 | Canonical language knowledge model | Accepted | Explicit Section 8 implementation request |
| 0015 | Local curriculum proposals and knowledge snapshots | Accepted | Explicit Section 9 design choices |
| 0016 | Language refresher and version migration planning | Accepted | Explicit Section 10 implementation request |
| 0017 | Local competency evidence and student profile | Accepted | Maintainer, 2026-12-08, for Section 11 scope |
| 0018 | Local assessment plans, evidence, and outcomes | Accepted | Maintainer, 2026-12-08, for Section 13 scope |
| 0019 | Deterministic adaptive learning and retention | Accepted | Maintainer, 2026-12-08, for Section 14 scope |
| 0020 | Local repository feedback and privacy controls | Accepted | Maintainer, 2026-12-08, for Section 15 scope |
| 0021 | [Evidence-based language discovery pipeline](0021-evidence-based-language-discovery.md) (formerly a duplicate 0013) | Accepted | Maintainer, 2026-12-08, for Section 7 scope |
| 0022 | [Local assignment definitions and attempts](0022-local-assignment-definitions-and-attempts.md) | Accepted | Maintainer, 2026-12-08, retroactive for Section 12 |

## ADR 0001: Use Python 3.11 as the initial core implementation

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
- Python 3.11 remains a minimum support floor until a release policy says
  otherwise.

### Human approval

Required from maintainers before implementation establishes the runtime
baseline.

## ADR 0002: Use provider adapter and capability interfaces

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

### Human approval

Required from architecture maintainers and a provider integration reviewer.

## ADR 0003: Use versioned JSON and YAML contracts with JSON Schema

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
- External contracts become reviewable public interfaces.
- YAML dependencies remain limited to development and configuration.
- Database migration is not initially required.

### Human approval

Required from maintainers for the first released contract.

## ADR 0004: Store student records locally with append-oriented evidence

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

### Human approval

Required from maintainers and a privacy reviewer.

## ADR 0005: Use container-based sandboxing with explicitly tested guarantees

### Context

Student code and downloaded dependencies are potentially untrusted.
The charter leaves the required sandbox guarantee unresolved.

### Options considered

1. Containers or equivalent isolation with explicitly tested limits.
2. Direct host subprocess execution.
3. Remote hosted execution.

### Recommendation

Do not execute untrusted code directly on the host. Use a sandbox contract
and container or equivalent isolation where available. Define platform
guarantees and test filesystem, network, resource, process, and cleanup
restrictions before claiming security.

### Consequences

- Container support becomes a prerequisite for strong isolation.
- Rootless or platform fallback behavior needs a clear security statement.
- Test execution becomes more complex and slower.
- Unsupported isolation modes must refuse to run untrusted code.

### Human approval

Required from security and maintainer reviewers. The exact guarantees,
fallback policy, and resource limits require explicit approval.

## ADR 0006: Use modular independently distributable curriculum packages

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

### Human approval

Required from curriculum governance and maintainer reviewers.

## ADR 0007: Separate aggregate telemetry from student records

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
- Small cohorts require suppression and combination safeguards.
- A queue and retry mechanism is needed for opt-in transmission.
- Framework analysis may have less detail than direct record access.

### Human approval

Required from privacy and maintainer reviewers. Metric definitions,
thresholds, destinations, and re-identification safeguards require explicit
approval.

## ADR 0008: Use canonical Markdown/YAML agent contracts and sequential fallback

### Context

Agents need stable responsibilities and provider-independent permission
boundaries. Providers may not support native subagents.

### Options considered

1. Canonical versioned Markdown/YAML contracts and sequential fallback.
2. Provider-native agent definitions in core.
3. Embedding agent prompts and permissions in application code.

### Recommendation

Use canonical contracts in Markdown or YAML with JSON Schema for structured
inputs and outputs. Provider adapters translate contracts. The core supports
sequential orchestration when native subagents are unavailable.

### Consequences

- Adapter translation and capability compatibility require tests.
- Canonical contracts become public reviewable interfaces.
- Provider-specific output cannot silently broaden permissions.
- Agent orchestration remains explicit and recoverable.

### Human approval

Required from architecture and agent maintainers.

## ADR 0009: Use Git and GitHub for framework distribution and course repositories

### Context

The project is MIT-licensed and open source. The charter allows
independent curriculum distribution and community feedback.

### Options considered

1. Git and GitHub for source and optional course repositories.
2. A hosted course registry or web service.
3. Framework-only distribution with embedded curricula.

### Recommendation

Use Git and GitHub for framework distribution and independent course
repositories. Defer hosted registries and automatic package resolution.

### Consequences

- Users require Git to obtain repository-based courses.
- Course installation remains simple and auditable.
- GitHub is not a student database.
- Registry discovery and version resolution require a future ADR.

### Human approval

Required from maintainers. No student-data use is approved through GitHub.

## ADR 0010: Define public educational material licensing and attribution

### Context

The charter proposes CC BY 4.0 for project-owned original educational
material, while third-party source and example licenses must be preserved.

### Options considered

1. CC BY 4.0 for project-owned original material.
2. MIT for both software and educational material.
3. Mixed or package-specific licensing selected per contribution.

### Recommendation

Do not apply a default license until human approval. For approved
project-owned material, use a dedicated course or material license record
and preserve third-party licensing and attribution. Do not assume public
availability grants reuse permission.

### Consequences

- Curriculum packages need explicit license metadata.
- Publication cannot proceed for unclear ownership or attribution.
- The MIT license remains unchanged for software.
- A license migration will require review if a default is later approved.

### Human approval

Required from maintainers and charter governance approval.
