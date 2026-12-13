# OpenApprentice System Architecture

## Status

This document translates the approved
[project charter](PROJECT_CHARTER.md) into a technical architecture.
It is a design specification, not an implementation plan. It does not
change requirements in the charter, and it does not approve the charter's
open questions.

## 1. Scope and goals

OpenApprentice is a local-first CLI framework for discovering programming
languages and toolchains, constructing and adapting curricula, teaching
through practical assignments, collecting competency evidence, and
maintaining student progress over time.

The architecture has four primary quality goals:

1. **Predictable core behavior:** configuration, files, schemas,
   toolchain detection, test execution, record storage, permissions,
   and privacy filtering use ordinary application code.
2. **Replaceable external capabilities:** AI providers, language
   integrations, runtimes, test tools, courses, and execution environments
   interact through explicit interfaces.
3. **Local student control:** student records remain on the student's
   system and are not required for repository feedback or framework
   operation.
4. **Evidence over AI opinion:** test results and deterministic
   observations are stored separately from AI explanations and
   recommendations. No single AI assessment grants mastery.

The current implementation is a Python 3.11 CLI with local agent and
provider contracts, Go discovery and a bounded knowledge model, curriculum
and migration planning, a local competency evidence/profile contract, and a
bounded local assignment definition/attempt workflow. Section 15 adds local
feedback reports, content proposals, consent controls, and user-entered
aggregate candidates, but no telemetry transmission. Assessment execution,
learner-code execution, and AI-driven educational workflows are not
implemented. Claude Code and additional languages must be implementable
through the same interfaces.

## 2. Architectural principles

### 2.1 Local-first

The default data plane is the student-controlled workstation. The framework
may cache public knowledge, but it must not require a hosted account,
centralized student database, or network service for core learning
operations.

Student profile and history data are never placed in framework, course,
or telemetry repositories. Filesystem locations for private records are
explicitly excluded from repository validation and Git ignore rules are
not treated as a security boundary.

### 2.2 Provider independence

Canonical agents and learning workflows do not depend on a provider SDK or
vendor model. Provider adapters translate canonical contracts into the
supported mechanisms of a provider CLI. The provider adapter is the only
component that knows vendor-specific authentication and invocation details.

Provider capabilities are capabilities, not assumptions. Native subagents
are optional. If a provider cannot represent a required handoff or tool
permission, the core may execute that role sequentially or reject the
workflow with an explainable capability error.

### 2.3 Language independence

Core learning logic contains no Go-specific or other language-specific
assumptions. Discovery, documentation source selection, version semantics,
toolchain inspection, and native test execution belong to language
adapters. Their capabilities are explicit and typed.

### 2.4 Deterministic verification

Compilers, runtimes, static analyzers, test runners, and test fixtures are
the sources of truth for executable behavior. AI may explain results and
recommend remediation, but may not convert uncertain or failed execution
into competency evidence.

### 2.5 Separation of concerns

The framework separates:

- canonical agents from provider implementations;
- language discovery from assessment;
- student records from public and aggregate data;
- AI-generated teaching content from verified facts;
- deterministic test evidence from AI observations;
- curriculum packages from framework release cycles;
- student adaptation from framework and curriculum improvement.

## 3. System context

```mermaid
flowchart LR
    Student[Student] --> CLI[OpenApprentice CLI]
    CLI --> Core[Core Orchestrator]

    Core --> Provider[AI Provider Adapters]
    Core --> Language[Language Intelligence]
    Core --> Curriculum[Curriculum Engine]
    Core --> Learning[Learning and Assignment]
    Core --> Competency[Competency and Assessment]
    Core --> Intelligence[Learning Intelligence]
    Core --> Records[Student Records]
    Core --> Sandbox[Execution Sandbox]
    Core --> Feedback[Local Feedback and Privacy Store]

    Provider --> AI[Local AI CLI]
    Language --> Sources[Official Documentation and Release Sources]
    Language --> Tools[Compilers, Interpreters and Runtimes]
    Curriculum --> Courses[Local or Distributed Course Packages]
    Sandbox --> Isolated[Isolated Execution Environment]

    Records -. private boundary .- Core
    Records -. no data access .- Feedback
    Feedback -->|explicit local export only| Review[User-controlled review]
```

The CLI is the sole human interface in the initial architecture. It may
read configuration and present progress, but it does not implement learning
policy. The core orchestrator coordinates subsystems and owns workflow state,
permissions, and lifecycle management.

## 4. Major subsystems

### 4.1 CLI and user environment

The CLI owns command parsing, process exit behavior, human-readable
diagnostics, prompts, and workspace selection. It initializes the framework,
loads typed configuration, selects providers and languages, starts and
resumes sessions, runs assessments, reports progress, and invokes
diagnostics.

The CLI must not read or infer secrets, execute student code, modify
competency records directly, or publish telemetry. Those operations belong
to their owning subsystems behind interfaces.

### 4.2 Core application and orchestration

The core owns configuration validation, session state transitions,
component lifecycle, canonical agent requests, event handoffs, permission
enforcement, and recoverable error handling.

Agent execution follows a staged request:

1. Validate the agent contract and provider capability.
2. Construct an input envelope containing only permitted data.
3. Request provider execution.
4. Observe status and timeout or cancellation behavior.
5. Validate output against the agent's versioned JSON Schema.
6. Apply handoff permission checks.
7. Persist status and evidence through authorized subsystems.

The core does not interpret agent prose as authoritative output. Structured
recommendations remain recommendations until deterministic verification or
the authorized assessment component records them as evidence.

### 4.3 AI provider adapters

Provider adapters have no learning policy. They detect provider availability,
map canonical agent capabilities to provider mechanisms, invoke the provider
CLI, normalize output, preserve provider diagnostics, and return typed
capability or execution failures.

Section 5 implements the contract in `open_apprentice.providers`. Its explicit
registry supplies the Copilot CLI and Claude Code adapters, while a shared
process runner uses argument lists, bounded output, timeouts, cancellation,
and no shell. The existing provider registry YAML remains the configuration
boundary; provider selection is not an invocation and the existing CLI does
not perform a live provider test.

Provider adapters must not:

- access arbitrary student records;
- bypass agent tool permissions;
- modify student code or competency records outside an approved tool contract;
- select a provider silently;
- transmit private data to a provider unless the user and workflow authorize it.

Provider permission profiles are explicit and fail closed. Both initial
adapters support prompt-only and read-only profiles; workspace-write is
available only for Copilot CLI and is rejected by Claude Code until
workspace-scoped edit restrictions are verified. Neither adapter enables
command or general tool execution: provider permission flags are not a
sandbox, and provider processes do not run in the learner-code sandbox.

The provider-independent interface is capability-based: detect, authenticate
status, execute agent, cancel, inspect status, and normalized event handling.
Each provider declares supported native subagent behavior and tool
representations. Unsupported capabilities produce an explicit result.

### 4.4 Agent framework

The infrastructure demonstration agents and the Instructor and Test Evaluator
are implemented under the Section 6 framework. Their canonical, provider-independent YAML definitions live in
`src/open_apprentice/agent_definitions/`; the sequential workflow definition
lives in `src/open_apprentice/workflows/`. The `AgentRegistry` validates
definitions and rejects duplicate IDs, invalid targets, and static handoff
cycles. `AgentRuntime` uses the Section 5 `ProviderAdapter` contract, validates
inputs and outputs, and records minimized execution metadata locally.

The initial framework permission set is `read_context` and
`delegate_agents`. It always requests the provider's `prompt_only` profile.
No framework permission enables workspace access, file modification, command
execution, network retrieval, student records, or provider-specific tools.
These orchestration checks are not a sandbox and do not guarantee immunity to
prompt injection. The runtime does not retain prompts, inputs, source code, or
provider responses in execution records.

Sequential workflows map only initial inputs or previous-step outputs and
stop on failed required steps. Handoffs require an allowed destination,
explicit context and permissions, bounded execution state, and a
single-action human approval. The coordinator proposes plans but cannot
dispatch during its model invocation. See
[`AGENT_FRAMEWORK.md`](AGENT_FRAMEWORK.md) for executable contracts and
limitations.

The Instructor and Test Evaluator are implemented (FEATURE-023); the other
educational roles remain future work:

| Role | Primary responsibility | May directly modify |
| --- | --- | --- |
| Instructor | Explain concepts and guide work | Workspace lesson presentation |
| Assignment Designer | Propose assignments | Proposals only |
| Code Reviewer | Review evidence and code for specified purposes | Review output only |
| Test Evaluator | Interpret deterministic test results | Assessment evidence proposals |
| Learning Analyst | Analyze learning evidence | Analysis output only |
| Competency Assessor | Compare evidence against competency dimensions | Competency records |
| Curriculum Planner | Recommend a next learning path | Planning output only |
| Remediation Designer | Propose targeted remediation | Remediation proposals |
| Retention Analyst | Analyze recalled knowledge and retention | Retention analysis |
| Examiner | Conduct independent assessment | Exam protocol and evidence |
| Curriculum Evaluator | Review curriculum efficacy and weaknesses | Evaluation reports |

Educational agent definitions use the same provider-independent, versioned
contracts, and JSON Schema validates their structured outputs. The
language-neutral `open_apprentice.teaching` package builds their requests
from local records and applies their results: Instructor replies are checked
for code and recorded as AI assistance at a level the CLI sets (Q-038,
Q-039); Test Evaluator drafts are checked against the attempt and recorded
as AI interpretations that require human review (Q-040).

An agent may not broaden its permission set through prose. A provider
adapter that cannot faithfully represent a permission or handoff reports
incompatibility.

### 4.5 Language Intelligence Engine

The engine produces versioned discovery evidence for the Language Knowledge
Model; it is not itself that model. Its stages cover conservative language
identification, toolchain and environment inspection, official source
registration and optional retrieval, compiler/runtime introspection,
generated-fixture behavioral verification, optional AgentRuntime-backed
analysis, evidence validation, and local caching. Each stage reports
completion, partial availability, failure, or skip so one unavailable source
does not invalidate independent evidence.

Language adapters expose typed, version-aware results and explicit
unsupported or unavailable states. Evidence provenance and classification
remain separate from confidence and AI interpretation. Conflicting claims
are retained with source/version references, and a partial result is not
reported as complete intelligence.

The initial implementation supports Go only. Its adapter uses bounded,
shell-free Go commands and declaratively reads project metadata; it does not
execute project scripts. Documentation retrieval is opt-in, bounded, and
provenance-preserving. Behavioral verification uses generated fixtures only.
AI analysis uses the existing AgentRuntime/provider framework and cannot
promote its interpretations to verified facts. Implementation boundaries and
limitations are documented in the [Language Intelligence Engine guide](LANGUAGE_INTELLIGENCE.md).

### 4.6 Language Knowledge Model

Section 8 implements the canonical model as a typed Python API backed by
versioned, validated JSON documents. `KnowledgeStore` separates consumers
from packaged JSON storage. Entities cover features, syntax, semantics,
types, standard-library packages and APIs, toolchains, and shared concepts;
version states and graph relationships retain their own evidence references.

The model reuses Section 7's evidence taxonomy and validates entity/version/
evidence references, API package and type references, version ordering, and
technical dependency cycles. Unknown version state remains explicit. The Go
model is a declared, incomplete subset; discovery observations are reconciled
as local proposals and are not silently promoted to canonical assertions.
See the [Language Knowledge Model guide](LANGUAGE_KNOWLEDGE.md) for the
schema, update boundary, Go coverage, and limitations.

### 4.7 Curriculum Engine

The implemented local curriculum engine creates deterministic, LKM-backed
proposals, checks structure and knowledge references, stores revision
snapshots, and records local review decisions. It does not yet generate
assignments or perform competency mapping, AI-assisted curriculum generation,
or pedagogical verification. See the
[Curriculum specification](CURRICULUM_SPECIFICATION.md) for the actual
interface and limitations.

Course packages are content artifacts and can be distributed independently
of core releases. The initial package mechanism should remain simple:
versioned metadata plus Markdown lessons and structured JSON or YAML
assignment records. A package registry or package dependency resolver is
not approved without a demonstrated need.

Official publication requires human review and approval. AI-generated
material is a proposal until validation and review are complete.

### 4.7.1 Language refresher and version migration

Section 10 adds deterministic refresher and migration planning in
`open_apprentice.refresher`. It consumes exact-version LKM changes and existing
Section 9 objectives; it does not create another curriculum or knowledge
store. Familiarity evidence preserves source and uncertainty, while migration
plans are local immutable JSON revisions under `.apprentice/migrations/`.
No project source analysis, provider invocation, code rewriting, dependency
upgrade, assessment, or mastery inference is implemented. See
[ADR 0016](architecture/decisions/0016-language-refresher-and-version-migration.md)
and the [refresher](REFRESHER_SPECIFICATION.md) and
[migration](VERSION_MIGRATION_SPECIFICATION.md) specifications.

### 4.8 Learning and Assignment Engine

Section 12 implements the local assignment core in
`open_apprentice.assignments`: reusable versioned definitions, deterministic
draft generation from curriculum objectives and an exact LKM snapshot,
competency mappings from a local taxonomy, approved definitions, learner
instances, multiple attempts, static progressive hints, interaction and
assistance events, and unverified evidence references. Local assignment
commands are documented in the
[Assignment specification](ASSIGNMENT_SPECIFICATION.md).

Assistance is classified and recorded, including whether the student wrote,
modified, or explained submitted code and whether an AI generated or
reviewed portions. This record is evidence for independence analysis, not
an accusation or automatically a disqualifying conclusion.

The Instructor answers a learner's question about an assignment through the
selected provider (`assignment tutor`), with no code and recorded as AI
assistance. The implementation does not create or inspect assignment
workspaces, execute assignment code, or verify submissions. It does not publish generated proposals. A Go competency
taxonomy is not packaged; generation requires a reviewed local competency
profile mapping. Assignment evidence is not added to competency evidence or
evaluations.

### 4.9 Competency and Assessment Engine

Section 11 implements the typed competency taxonomy and local student
profile in `open_apprentice.competency`. Records distinguish language-specific,
shared, and engineering capabilities; dimension-level evaluations; explicit
assistance; provenance; evidence quality; confidence; and historical
interpretations. Deterministic analysis is advisory and does not create
evaluations. See the [Competency specification](COMPETENCY_SPECIFICATION.md).

Section 13 implements schema-versioned assessment definitions, plans,
instances, attempts, evidence references, verification records, criterion
findings, results, and append-only human review decisions in
`open_apprentice.assessment`. Local data is stored under
`.apprentice/assessments/`. Plans are validated against the existing
competency profile and objective mappings; results retain the assessment
version and do not assign proficiency levels.

The evaluator checks explicit criterion findings, evidence references,
required evidence kinds, caller-supplied verification records, conflicts,
confidence, assistance, and declared pass criteria. An assessment outcome is
not a competency proficiency or mastery decision. Validated evidence may be
appended to the existing Competency Model, but no competency evaluation or
proficiency is created automatically. Section 12 assignment completion is
adapted as unverified evidence only.

The current CLI imports, validates, publishes, starts, submits, reports,
reviews, retakes, exports, and deletes local assessment records, and records
evidence references, explanations, assistance, and learner-run `go test -json`
results (FEATURE-020). Typed APIs record other verification and criterion
findings. `assessment verification run` runs a `go test` requirement in the
container sandbox (section 4.13); other verification records are supplied by
callers. A catalog
of Go assessment definitions, at least one for each competency of the
bundled taxonomy, ships with the package (FEATURE-019, FEATURE-028). The Test Evaluator agent drafts criterion findings from
recorded results (`assessment evaluate`, FEATURE-023); the generic Review
Assistant is not an assessor. AI-attributed findings are advisory and require
review.

Reassessment appends an attempt and preserves previous results. The engine
does not implement retention or adaptive scheduling. See the
[Assessment specification](ASSESSMENT_SPECIFICATION.md) for record contracts,
CLI behavior, privacy boundaries, examples, and known limitations.

### 4.10 Learning Intelligence Engine

Section 14 provides the deterministic local implementation in
`open_apprentice.adaptive_learning`. It consumes approved curriculum paths,
the Section 11 competency profile, existing assignment attempts, and
assessment outcomes to derive a proposed path, explainable recommendations,
prerequisite gaps, and configurable retention schedules. Existing competency
evaluations remain authoritative; assignment completion and assessment
outcomes never directly award or remove proficiency.

Learning state is derived, while versioned local path, recommendation,
decision, and retention history is stored atomically under
`.apprentice/adaptive_learning/records.json`. Learner decisions are appended
separately. The engine is not an AI agent, does not execute assignments or
assessments, and does not implement automatic difficulty changes or
provider-based recommendations. It suggests a difficulty from executed
assessment results and tracks interventions the learner accepts (ADR 0025). See the
[Adaptive Learning specification](ADAPTIVE_LEARNING_SPECIFICATION.md) for
the evidence policy, supported CLI, and limitations.

### 4.11 Student Records

The Section 11 implementation stores competency definitions, evidence,
evaluations, and profile metadata separately from existing student preference
YAML under `.apprentice/competency/profile.json`. It uses schema version 1,
atomic local writes, append APIs, and confirmed deletion of that one profile
file. Assessment definitions and attempts live separately under
`.apprentice/assessments/`; validated assessment findings may append
competency evidence without mutating earlier evidence or evaluations.
Adaptive learning proposals, learner recommendation decisions, adaptation
history, and retention review history are stored separately under
`.apprentice/adaptive_learning/records.json`; they do not replace competency,
assessment, or assignment records.

Student records are a local, versioned, append-oriented store:

- profile and preferences;
- selected languages and versions;
- competency records;
- assessment evidence;
- attempts and hint/assistance levels;
- learning progress;
- retention results;
- independent reassessment history.

Historical assessment records are immutable or append-only in normal
operation. Corrections add a supersession or correction record rather than
rewriting evidence and should preserve source and provenance.

The initial format is YAML or JSON with JSON Schema validation. The
system may add a local database later only if demonstrated requirements
for querying or integrity justify it.

### 4.12 Repository Feedback and Telemetry

Section 15 implements local structured feedback reports, evidence-referenced
content proposals, manually entered aggregate candidates, separate consent
settings, deterministic schema/privacy checks, review, preview, export, and
local deletion. The default master telemetry switch and every purpose are
disabled. No network sender, retry queue, destination, background reporting,
or GitHub API integration exists.

Repository feedback is separate from telemetry and may include framework
bug reports, feature requests, usability feedback, and reviewed curriculum
proposals. Student-private data is never included by this interface.

The feedback and statistics stores have no dependency on or direct access to
the Student Records store. Statistics accept only a strict, user-entered
aggregate shape with fixed dimensions and broad time windows. Cohort and
category suppression are local gates, not an anonymity guarantee; contributor
independence is a human attestation, not verified by the application. The
architecture does not authorize direct aggregation over individual learner
records. A future sender requires a separately reviewed destination, consent
policy, cohort accounting method, and security/privacy approval.

### 4.13 Execution and Security Sandbox

All student code, downloaded dependencies, packages, and AI-generated code
are untrusted. The `open_apprentice.sandbox` package implements the contract
below for language adapters that declare test execution (adapter contract
version 2, ADR 0005, ADR 0023, FEATURE-021). It is used by
`assessment verification run`; assignment commands do not execute learner
code.

The sandbox interface provides:

- prepare and verify an isolated workspace;
- install dependencies from pinned or controlled sources when authorized;
- execute the configured compiler/test process;
- capture structured output and resource usage;
- enforce limits and terminate on violation;
- dispose of temporary state.

Container isolation is the default; the guarantees it provides (no
network for tests, only a disposable copy and a dependency cache mounted,
the Q-033 limits, verified cleanup) are tested against real runtimes in
`tests/sandbox/test_guarantees.py`. Documentation must not claim stronger
guarantees than the implementation and platform enforce, and records name
the runtime and whether it is rootless. Rootless Docker is refused.

## 5. Component responsibility matrix

| Component | Produces | Consumes | Validates | Stores | May modify |
| --- | --- | --- | --- | --- | --- |
| CLI | Commands, human output | Configuration, session and progress state | CLI arguments and workspace | Configuration display only | Workspace selection |
| Core Orchestrator | Workflow events, execution requests | Validated configuration and workflow state | Contracts and permissions | Session state | Component lifecycle and workflow state |
| Provider Adapter | Canonical-normalized agent results | Canonical agent request | Provider availability and output | Provider run diagnostics | Provider config; adapter-generated config |
| Agent Framework | Agent definitions and structured plans | Evidence and task context | Agent contracts and permissions | Agent status and history | Approved agent-owned output |
| Language Engine | Language facts and toolchain reports | Official sources and local tools | Provenance and version applicability | Language cache | Public cache only |
| Knowledge Model | Versioned facts and review proposals | Discovery and validation evidence | Schemas, references, versions, provenance | Packaged knowledge and local proposals | Explicitly reviewed knowledge only |
| Curriculum Engine | Proposed courses and assignments | Knowledge and learning evidence | Curriculum and assignment schemas | Course cache | Course packages under approved rules |
| Refresher and Migration | Refresher plans, change impact, migration plans | Canonical knowledge, curriculum objectives, optional familiarity evidence | Version order, evidence references, migration-plan schema | Local immutable migration revisions | Migration-plan revisions only; no project writes |
| Learning Engine | Sessions, attempts, hints, feedback | Curriculum and student evidence | Assignment and submission metadata | Attempt state | Attempt and lesson state |
| Competency Engine | Competency conclusions and gaps | Assessment evidence | Evidence completeness and thresholds | Competency/evidence records | Authorized competency records |
| Learning Intelligence | Strength, weakness and next-step analysis | Multiple assessment records | Evidence sufficiency | Analysis results | Private analysis results |
| Student Records | Student-local records | Subsystem results | JSON Schema and record versions | Profile and all private history | Student-private data |
| Telemetry | Aggregate transfer payload | Aggregate metrics only | Allowlist and thresholds | Queue | Queue and opt-in settings |
| Sandbox | Test output and resource diagnostics | Workspace and test commands | Sandbox policy | Temporary evidence | Isolated workspace only |

## 6. Permission model

At minimum, every agent request carries:

- `agent_id`;
- `agent_semantic_version`;
- `request_id`;
- `workflow_id`;
- `input_scope`;
- `allowed_tools`;
- `filesystem_scope`;
- `network_policy`;
- `record_permissions`;
- `human_approval_requirement`;
- `provider_capability_requirements`;
- `timeout`;

Permissions are deny-by-default. The framework does not grant an agent
access based on its role name alone. Student source code is included only
if required by the task and authorization policy.

For example, the Code Reviewer receives student code and assessment context
for review but cannot change records or publish data. The Competency Assessor
may propose and write authorized competency evidence but cannot execute
network requests or change curriculum. The Curriculum Planner may recommend
paths but cannot publish curricula or change historical assessments.

## 7. System workflows

### 7.1 Learning session workflow

```mermaid
sequenceDiagram
    actor Student
    participant CLI
    participant Core
    participant Learning
    participant Curriculum
    participant Provider
    participant Sandbox
    participant Assessment
    participant Records

    Student->>CLI: Start or resume session
    CLI->>Core: SessionRequest
    Core->>Records: Load authorized student state
    Records-->>Core: Profile and progress
    Core->>Curriculum: Resolve learning path
    Curriculum-->>Learning: Lesson and assignment
    Learning-->>Student: Present task and hints
    Student->>Learning: Submit response
    Learning->>Provider: Request review if authorized
    Provider-->>Learning: Explanation and observations
    Learning->>Sandbox: Execute assignment tests
    Sandbox-->>Assessment: Deterministic test evidence
    Assessment->>Records: Store evidence and independence metadata
    Assessment-->>Core: Result and gaps
    Core-->>Student: Feedback and next action
```

Resume operations must reconstruct session state from validated records.
If provider execution fails, the session remains resumable and the
assignment may continue with deterministic tools or cached explanations.

### 7.2 Language discovery workflow

```mermaid
flowchart TD
    A[Identify language and project evidence] --> B[Inspect tools and versions]
    B --> C[Inspect environment and project metadata]
    C --> D[Register sources and optionally retrieve]
    D --> E[Run safe generated-fixture checks]
    E --> F[Optional AI interpretation]
    F --> G[Validate evidence links and conflicts]
    G --> H[Persist structured discovery result]
    H --> I[Section 8 Language Knowledge Model]
```

Discovery source retrieval and local inspection happen before AI
interpretation. Retrieval failure is recorded as unavailable; it must not
be replaced with an assumed fact. The discovery result is evidence input to
Section 8, not a complete knowledge graph. See the
[Language Intelligence Engine guide](LANGUAGE_INTELLIGENCE.md) for contracts
and the Go implementation's current limits.

### 7.3 Curriculum generation workflow

```mermaid
flowchart LR
    K[Verified Language Knowledge] --> P[Curriculum Planner]
    C[Course and Competency Metadata] --> P
    E[Assessment Evidence] --> P
    P --> G[Generated Curriculum Proposal]
    G --> V[Schema and Source Validation]
    V --> T[Example and Assignment Validation]
    T --> H[Human Review]
    H -->|Approved| Pub[Published Course Package]
    H -->|Rejected or changed| P
    Pub --> D[Independent Course Distribution]
```

Curriculum generation consumes learning evidence only within the local
student improvement boundary. Framework-wide aggregate evidence is not
allowed to contain student identities or records.

### 7.4 Assessment and adaptive learning workflow

```mermaid
flowchart TD
    A[Attempt submitted] --> B[Collect assistance metadata]
    B --> C[Deterministic test execution]
    C --> D[Structured test evidence]
    D --> E[Competency evidence store]
    E --> F[AI code or explanation review]
    F --> G[AI observations and uncertainty]
    G --> H[Competency Assessor]
    D --> H
    H --> I[Evidence-based competency result]
    I --> J[Learning Intelligence]
    J --> K[Observed facts and inferred gaps]
    K --> L[Curriculum Planner]
    L --> M[Adapted next assignment]
```

The assessor must receive assistance metadata and historical evidence.
It must not create a competency award solely from AI prose or assignment
completion.

### 7.5 Privacy and telemetry information flow

```mermaid
flowchart LR
    subgraph LocalEnvironment[Student-controlled boundary]
        Records[Private Student Records]
        Aggregate[Human-entered aggregate counts]
        Feedback[Local feedback reports and proposals]
        Consent[Local consent and allowlist validation]
        Preview[Exact payload preview]
    end

    User[User] -->|manually entered totals| Aggregate
    Aggregate --> Consent
    Feedback -->|human review and explicit approval| Preview
    Consent --> Preview
    Preview -->|local file export only| User
    Records -. no API or read path .- Feedback
    Records -. no API or read path .- Aggregate
    Preview -. no sender or destination .- Network[External destination]
```

The implementation does not read or aggregate individual student records.
Feedback and aggregate exports are local files only. A user may separately
submit a reviewed export to a public repository; that manual action is outside
the application and cannot be recalled here.

## 8. Data architecture

| Data category | Default location | Sharing |
| --- | --- | --- |
| Framework configuration | Local workspace and user config | No |
| Provider configuration | Local provider config or provider CLI | No |
| Student profile | Local student records | No |
| Competency records | Local student records | No |
| Assessment evidence | Local student records | No |
| Assignment history | Local student records | No |
| Retention and assistance history | Local student records | No |
| Language knowledge | Local cache or distributed package | Public material where licensed |
| Curriculum | Local course installation or course repository | According to course license |
| Migration plans | Local `.apprentice/migrations/` revisions | Local export only; no automatic upload |
| Agent definitions | Framework or provider adapter package | Public project material |
| Aggregate feedback candidates | Local `.apprentice/feedback/aggregates/` | No automatic transmission; reviewed local export only |
| Framework feedback and proposals | Local `.apprentice/feedback/` | User-reviewed local export; manual submission only |

### 8.1 Record formats

- YAML: human-authored configuration and curricula.
- JSON: machine-generated records, provider interchange, telemetry
  payloads, and assignment metadata.
- Markdown: human-readable lessons and canonical agent definitions.
- JSON Schema or an equivalent: versioned external and persisted contracts.

JSON Schema or equivalent validation is required for:

- framework and provider configuration;
- agent contracts;
- agent outputs;
- language facts;
- curriculum package metadata;
- assignment, attempt, and evidence records;
- competency records;
- telemetry payloads.

Every persisted and distributed versioned contract contains a stable
identifier and semantic or schema version. Unsupported versions must
produce an actionable error. New fields should be additive where possible.
Record migrations must preserve historical evidence and provide a
compatibility report. `open_apprentice.records` implements this for local
records: a catalogue of every record kind, `records check` as the report,
and `records migrate`, which applies registered migration steps
explicitly, all or none, with the originals kept in a backup (FEATURE-025).

### 8.2 Storage boundaries

No database server or hosted service is required initially. The local
record store is responsible for atomic writes, backup or repair behavior,
schema migration, data export, and deletion.

Package metadata and public source facts may be cached or distributed.
Student records, private lessons, submissions, source code, AI
conversation data, and telemetry queues must remain outside public
repositories.

The framework should support export and complete deletion of a student's
records. Export must be deterministic and include evidence provenance
where available. Deletion must remove private records and not leave
copies in the provider, sandbox, or telemetry components unless a separate
authorized retention behavior is explicitly disclosed.

## 9. Information ownership and access

| Information | Owner | Read | Write | Prohibited readers |
| --- | --- | --- | --- | --- |
| Framework configuration | Local user | CLI, Core | CLI or config service | Providers, telemetry |
| Provider credentials | Provider CLI or local secret mechanism | Provider Adapter | Provider credential mechanism | Core, agents, telemetry |
| Student profile | Student | Authorized learning components | Student Records | Telemetry, course packages |
| Competency records | Student | Assessment and Learning Intelligence | Competency Engine | Provider Adapter by default, telemetry |
| Assessment evidence | Student | Assessment, Learning, authorized agents | Assessment Engine | Telemetry, course packages |
| Assignment submissions | Student | Learning, Sandbox, authorized reviewer | Learning and Sandbox | Telemetry, public repositories |
| AI conversations | Student unless provider policy differs | Authorized provider and workflow | Provider mechanism | Telemetry, course packages |
| Language knowledge | Public package owner | Language Engine, Curriculum | Language Intelligence | No restriction for licensed public material |
| Course material | Course owner | Curriculum and Learning | Human-authorized publisher | Student records |
| Aggregate candidates | Local user | Feedback/privacy CLI | Local human-entered aggregate recorder | Network destinations and student-record APIs |

## 10. Learning and telemetry loops

### 10.1 Student improvement loop

Student activity produces assignment attempts and deterministic and
assessed evidence. The Learning Intelligence Engine identifies observed
strengths and gaps, including knowledge, implementation, reasoning,
testing, engineering, independence, and retention gaps. It distinguishes
facts from inference and recommends a teaching approach. The Curriculum
Planner uses that evidence to adapt the next learning activity.

Student-private evidence does not leave the local device for this loop.

### 10.2 Framework and curriculum improvement loop

User-entered aggregate counts and locally authored feedback can identify
areas for review. Aggregate candidates require a minimum cohort and fixed
dimensions; they are not derived from individual records and cannot be
transmitted by the current implementation. Feedback may be exported only
after local validation and explicit user review. Content proposals can
recommend changes, but official changes require human review and approval.

The two loops are isolated: the framework loop has no API to query individual
student records or retrieve submissions, histories, or AI conversations.

## 11. Extensibility

Extensions must use stable interfaces and versioned contracts. Initially,
implementations may be in-tree; a generalized plugin loader should not be
introduced until there is a demonstrated need.

| Extension | Interface | Distribution | Framework change |
| --- | --- | --- | --- |
| AI provider | Provider adapter contract | Optional package or adapter repository | Add registration and contract support if not already generic |
| Language discovery | Language adapter contract | Optional package or course repository | No core change for conforming adapter |
| Runtime/compiler | Toolchain adapter contract | Optional package or system discovery | No core change for conforming adapter |
| Assessment tool | Evidence collector contract | Optional package | No core change for conforming tool |
| Curriculum | Versioned course package | Independent repository or package | No core change for compatible package |
| Agent definition | Canonical agent contract | Framework or agent package | Framework change only for new core permissions or handoffs |
| Learning mode | Workflow definition and policy contract | Course/framework package | Core change only for a new workflow primitive |
| Telemetry destination | Destination and payload contract | Optional adapter | No core change for compatible aggregate payload |
| Execution environment | Sandbox contract | Optional package or platform integration | No core change for conforming environment |

An extension is independently distributable only if it declares compatible
framework and language versions, licensing and attribution, permissions,
supported capabilities, and a schema. Community additions require
documented tests and review.

## 12. Defined interfaces

The architecture requires, at minimum, the following interfaces:

- `ConfigurationStore`: load, validate, merge, export, and migrate
  configuration.
- `ProviderAdapter`: detect, inspect capabilities, authenticate status,
  execute agent, normalize output, cancel, and report typed failures.
- `AgentRuntime`: request execution, track status, enforce timeout,
  validate output, and execute handoffs.
- `AgentDefinitionRegistry`: discover and validate canonical versioned
  agent contracts.
- `LanguageAdapter`: detect languages and versions, inspect toolchains,
  retrieve sources, map features, and declare capabilities.
- `SourceRetriever`: retrieve official sources and return provenance,
  licensing metadata, retrieval status, and content.
- `KnowledgeModelStore`: read and write version-scoped facts, provenance,
  validation evidence, and deprecation metadata.
- `CurriculumStore`: discover, validate, install, switch, and report
  curriculum package compatibility.
- `LearningSessionStore`: manage session state, attempts, hints,
  submissions, and session recovery.
- `EvidenceCollector`: collect deterministic evidence and normalized test
  output without interpreting competency.
- `CompetencyStore`: manage versioned competency definitions and
  append-only historical evidence.
- `LearningIntelligence`: analyze evidence across enough history to
  distinguish observation from inference and recommend a learning action.
- `AdaptiveLearningEngine`: derive a learner-specific proposed path and
  traceable recommendations from curriculum and local learner evidence,
  without writing competency outcomes.
- `AdaptiveLearningStore`: atomically preserve path, learner-decision,
  adaptation, and retention history locally.
- `StudentRecordStore`: export, delete, validate, migrate, and read
  authorized student data.
- `Sandbox`: prepare, execute, limit, capture, terminate, and dispose.
- `TelemetryFilter`: validate opt-in state, aggregate, suppress,
  minimize, and present an exact outgoing-data candidate. Current code has no
  transmission or retry implementation.
- `TelemetryDestination`: future interface only; no destination is currently
  configured or called.

Interface implementations must raise specific typed errors. Provider
adapters must not expose provider-native exceptions as protocol failures.
Core and domain services should not depend on concrete provider or
language packages.

## 13. Error handling and reliability

| Failure | Required behavior |
| --- | --- |
| AI provider unavailable | Preserve session and local state; offer deterministic tools or retry; do not award mastery |
| Authentication failure | Return provider-specific remediation without logging credentials or tokens |
| Agent execution failure | Preserve partial status, classify failure, stop unsafe handoffs, and remain resumable |
| Invalid agent output | Reject output, report contract violations, and require retry or human review |
| Missing compiler/runtime | Return a capability result and diagnostics; never synthesize successful tests |
| Unsupported language version | Reject or isolate unsupported claims with a typed version-compatibility error |
| Documentation unavailable | Preserve prior cache provenance and mark facts unverified or stale |
| Curriculum validation failure | Reject publication and preserve the proposed package separately |
| Assignment test failure | Record deterministic failure and assistance metadata; do not interpret it as an AI success |
| Sandbox failure | Mark execution invalid, do not award competency, and preserve safe diagnostics |
| Invalid student record | Reject loading or migration, offer export/repair paths, and avoid silent defaults |
| Telemetry transmission failure | Keep the queue, back off, expose status, and never resend private data |

The framework should use local caching and explicit stale data markers.
Provider outages must not corrupt or delete assignment history.
Structural errors must fail closed for security, privacy, publication, and
competency decisions.

## 14. Security boundaries

- The default filesystem boundary is local to the student's workspace.
- Student private records are readable only by authorized local
  learning components.
- Provider adapters receive the minimum task context and no credential
  access beyond the provider CLI mechanism.
- Agents receive deny-by-default permissions and cannot change their own
  tool scope.
- Sandboxes receive no default access to the student's private record
  store or provider credentials.
- Network access is disabled unless the active workflow, package source,
  or provider mechanism explicitly requires it.
- Curriculum packages are untrusted content for security purposes.
  Publication modifies public material only after human approval.
- Telemetry never receives student source, submissions, private histories,
  AI conversations, or unapproved public feedback.
- Secrets are read from provider-supported mechanisms or environment
  variables. They are never persisted in records or logs.
- A provider adapter is not allowed to change student competency records
  or publish curriculum content unless the canonical agent contract and
  core permission policy explicitly permit that operation.

Sandbox guarantees and resource limits require a security-specific
architecture decision and verification. The implementation must not claim
container isolation or "safe" execution until those guarantees are tested.

## 15. Technology evaluation

### Baseline recommendation

| Area | Recommendation | Rationale |
| --- | --- | --- |
| Core CLI | Python 3.11 | Existing package and development baseline; strong typing, CLI, schema, and test ecosystem |
| Agent definitions | Markdown with structured YAML/JSON metadata | Human-readable and reviewable; provider adapters translate canonical contracts |
| Configuration | YAML | Appropriate for human-authored, explicitly validated configuration |
| Interchange and records | JSON | Stable machine-generated interchange and straightforward JSON Schema support |
| Schemas | JSON Schema or approved equivalent | Existing standards, versioning support, and machine validation |
| Course material | Markdown plus JSON/YAML metadata | Separates prose from structured course and assignment contracts |
| Student records | Local YAML/JSON files | Adequate for one local student and avoids premature database complexity |
| Testing | Python plus native language tools | Deterministic unit and integration tests plus real compiler/runtime behavior |
| Distribution | Git, GitHub, and optional course packages | Matches existing open-source workflow and independent content distribution |
| Execution isolation | Container or equivalent sandbox | Stronger isolation than unrestricted subprocess execution |
| AI execution | Official provider CLIs | Matches charter requirement and provider-supported authentication |

Alternatives:

- Go could be used for the CLI and gain static binaries, but the repository
  is already established as a Python 3.11 project and has a Python package
  baseline. No requirement justifies a rewrite.
- SQLite is preferable to a database server once local query, integrity,
  migration, or large-history requirements are demonstrated. It would be
  a storage implementation change, not a core domain redesign.
- TOML may be used for a tool-native configuration file in a future
  implementation, but YAML is already the development convention and
  human-authored course configuration.
- A plugin loader or web service is not recommended initially. Both add
  lifecycle, security, discovery, and deployment requirements before
  demonstrated needs exist.
- WASM or OS sandbox APIs may supplement containers if platform
  requirements demonstrate lower-level or cross-platform isolation needs.
  They do not replace a reviewed sandbox policy.

## 16. Initial proof-of-concept boundary

The proof of concept should add only the components needed to demonstrate:

- CLI initialization and configuration validation;
- GitHub Copilot CLI integration using provider-supported authentication;
- Go executable and version detection;
- retrieval and provenance recording for official Go documentation;
- construction of a small version-aware Go knowledge model;
- generation of a basic proposed curriculum;
- creation of one practical assignment;
- execution of student tests in a sandbox;
- local recording of deterministic evidence and assistance metadata;
- a basic recommendation for the next learning activity.

The POC must prove that Claude Code and another language can be added
through provider and language interfaces. It must not require the provider
to implement native subagents or require language-specific logic in the core.

## 17. Risks and unresolved decisions

### Risks

| Risk | Mitigation |
| --- | --- |
| Provider CLI capabilities differ | Capability declarations, typed incompatibility, and sequential fallback |
| Official sources change or have unclear applicability | Provenance, retrieval timestamps, version ranges, cache staleness, and validation |
| AI produces plausible but false language facts | Separate AI prose from verified facts and require deterministic validation |
| A sandbox is treated as safe without verification | Explicit sandbox guarantee ADR, platform tests, and resource-limit verification |
| Student records leak into telemetry or GitHub | Separate stores and interfaces, allowlisted payload contract, no direct telemetry-record access |
| Small cohorts allow re-identification | Suppression, local review, cohort thresholds, and combination safeguards |
| Curriculum publication bypasses oversight | Human approval state and no direct agent publication permission |
| Historical assessments are overwritten | Append-only evidence and explicit correction/supersession records |
| A plugin system becomes a dependency/security burden | Start with explicit optional packages and adapters, no dynamic loader |
| Local files are interpreted as durable or consistent | Atomic writes, schema migration, repair/export, and backup guidance |

### Overengineering indicators

The architecture should be simplified if no requirement demonstrates:

- hosted services or centralized accounts;
- a database server;
- dynamic third-party plugin loading;
- distributed course dependency resolution;
- real-time multi-user orchestration;
- provider-specific concepts in core workflow code;
- arbitrary general-purpose agent tool creation.

### Unresolved charter decisions

These decisions require human approval and must not be inferred by
implementation:

- initial POC provider and minimum provider capabilities;
- ownership and default license for original educational material;
- attribution and licensing rules for third-party material;
- competency thresholds and sufficient evidence;
- assistance disclosure and independent-mastery criteria;
- telemetry definitions, small-cohort thresholds, re-identification
  safeguards, destination approval, and review;
- sandbox guarantee and resource limits;
- curriculum, source, and governance review process;
- public repository and framework governance roles.

## 18. Architecture review criteria

The architecture is complete only if implementation:

- preserves explicit subsystem boundaries;
- introduces minimal dependencies;
- provides provider-independent agent execution;
- keeps language discovery out of core learning logic;
- retains records locally by default;
- filters private data before telemetry;
- uses deterministic verification;
- provides testable contracts and fixture-based provider/language tests;
- supports schema and record version evolution;
- recovers sessions after provider and network failures;
- distributes curricula independently;
- keeps student adaptation separate from framework improvement.
