# Language Intelligence Engine

## Scope and status

The Language Intelligence Engine collects version-aware evidence consumed by
the Section 8 Language Knowledge Model. It is not that model: it does not
produce curricula, lessons, assignments, competency assessments, or student
profiles. Go is the only implemented language adapter. Language registration
alone does not mean that discovery has run or that a language is fully
discovered.

The implementation supports conservative Go identification, toolchain and
environment inspection, official source registration, optional bounded
documentation retrieval, generated-fixture behavioral verification, evidence
classification, result validation, and local caching. Discovery is partial
when material evidence is unavailable. It does not claim complete language
specification coverage.

## Pipeline and contracts

`LanguageDiscoveryEngine.discover` coordinates independently reportable
stages. The public contracts are typed Python models in
`open_apprentice.language_intelligence.models`; persisted discovery results
are validated against `language-discovery.schema.json`.

```mermaid
flowchart TD
    I[Explicit choice, registration, project markers] --> ID[Language identification]
    ID --> T[Go toolchain and version discovery]
    T --> E[Environment and project inspection]
    E --> S[Official source registry]
    S --> R{Network enabled?}
    R -->|No| C[Use cached metadata or report unavailable]
    R -->|Yes| D[Bounded documentation retrieval]
    C --> V[Generated-fixture behavioral check]
    D --> V
    V --> A{AI analysis requested?}
    A -->|No| EV[Validate evidence and result]
    A -->|Yes| AI[AgentRuntime-backed analysis]
    AI --> EV
    EV --> OUT[Versioned partial or complete discovery result]
    OUT --> CACHE[Local discovery cache]
    OUT --> NEXT[Section 8 Language Knowledge Model]
```

Identification reads known manifest names and source-file suffixes; it does
not execute project scripts. An explicit selection takes precedence. Project
manifest evidence is stronger than a source suffix. The current supported
identifier is `go`; unsupported language adapters are not implied by the
extensible interface.

Toolchain records distinguish missing, non-executable, version-unknown,
available, incompatible, and failed states. Go inspection records the active
`go` version separately from the `go.mod` `go` and `toolchain` directives.
Versioned Go executables found beside the active executable are inventoried
but not selected automatically. A project/toolchain discrepancy is retained
as a conflict rather than silently resolved.

Go inspection uses argument-list subprocess calls through the shared process
executor with timeouts, output bounds, and a controlled environment. It uses
`go version`, an allowlisted `go env -json`, `go list -m -json`, and
`go list -e -json ./...`; module downloads are disabled and only package
metadata is retained. The adapter also records `gofmt` availability. It does
not execute project targets or build scripts.

## Sources, retrieval, and provenance

The Go registry contains official entries for the language specification,
Go documentation, standard library, release history, and `go` command
documentation. Each source records its publisher, canonical URL, source
category, authority, retrieval method, version applicability, attribution, and
license/restriction metadata. License information is currently unknown; the
engine does not infer a reuse license from public availability.

```mermaid
flowchart LR
    REG[Registered source metadata] --> NET[Opt-in HTTP(S) retrieval]
    NET --> CHECK[Timeout, size, content type, redirect checks]
    CHECK --> PARSE[Text/HTML/JSON/XML validation and short extraction]
    PARSE --> PROV[URL, timestamp, hash, validators, revision, license status]
    PROV --> META[Local metadata cache]
    META --> RET[RetrievedSource with provenance]
    RET --> EVID[Evidence references and Section 8 handoff]
```

Retrieval is disabled by default. Requests are restricted to HTTP(S), have a
timeout and a 1 MiB maximum body, reject unsupported content types and
malformed structured documents, preserve the final canonical URL, compute a
SHA-256 content hash, and retain at most a short excerpt. The local cache
stores metadata and that excerpt, not a documentation collection. ETag and
Last-Modified validators are used for conditional requests; unchanged
responses update the check time without inventing a new revision. Cache
invalidation is available through the typed cache interfaces.

No authentication or access-control bypass is attempted. Retrieved material
is evidence for analysis, not content for automatic republication. Unknown
license or attribution terms remain explicit gaps.

## Introspection and behavioral verification

```mermaid
flowchart LR
    PATH[Resolved Go executables] --> VER[Version and usability checks]
    VER --> ENV[Allowlisted go env]
    ENV --> MOD[Declarative go.mod and module metadata]
    MOD --> PKG[Package metadata]
    PKG --> FIND[Version-scoped introspection findings]
    VER --> FIX[Generated test fixture in temporary directory]
    FIX --> TEST[Bounded go test invocation]
    TEST --> RESULT[Pass, fail, or indeterminate verification record]
```

The adapter records the command/method, applicable version, toolchain,
fixture identifier, expected and actual outcomes, bounded output, and
timestamp. The behavioral check is a small generated arithmetic test, not
project or student code. If a usable toolchain is missing, no test runs and
the result reports that the behavior is unverified. A passing fixture is
limited evidence about that test; it does not prove general language
semantics.

The process contract uses argument arrays, no shell, a configurable timeout,
bounded captured output, and fixed environment overrides that disable
automatic Go toolchain switching and module downloads. It does not install
tools, change PATH, or mutate system configuration. Strong OS/container
sandboxing is not implemented here; arbitrary or untrusted code must not be
passed to this mechanism.

## Evidence and AI-assisted analysis

Evidence uses separate classifications for official specification, official
documentation, toolchain observation, behavioral verification, secondary
source, AI inference, and unknown. Findings link to evidence IDs and retain
applicable versions and optional confidence. Confidence never replaces source
provenance. Conflicts preserve competing claims and their evidence/version
references; unresolved information is listed rather than filled with
assumptions.

```mermaid
flowchart TD
    SRC[Retrieved source excerpts and provenance] --> TASK[Typed analysis task with language, version, objective, schema]
    OBS[Toolchain and experiment evidence] --> TASK
    TASK --> AR[Existing AgentRuntime and general_assistant]
    AR --> CAND[Candidate claims and evidence references]
    CAND --> VALID[Validate schema and evidence IDs]
    VALID --> CLASS[Keep every AI claim classified as AI inference]
    CLASS --> OUT[Store interpretation separately from source evidence]
```

AI analysis is optional and is invoked through the existing
`AgentLanguageAnalyzer`/`AgentRuntime` integration. Provider CLIs are not
called directly. The analyzer receives the source excerpt, provenance,
language/version, objective, output schema, and uncertainty requirements.
Returned JSON and evidence references are validated. AI findings remain
`AI_INFERENCE`; they do not overwrite source records or become verified facts.
The CLI does not expose a live AI-analysis command because provider execution
is outside its current contract.

## Result, caching, and CLI

`DiscoveryResult` includes a stable discovery ID, language identity and
detection evidence, status, installed and project-declared versions,
toolchains, minimized environment values, project/module metadata, source
inventory and retrieval records, introspection, behavioral checks, evidence,
findings, conflicts, AI execution references, stage statuses, unresolved
questions, timestamps, and engine version. It is a discovery-evidence
contract for Section 8, not the canonical Language Knowledge Model. The
model's Go seed, typed query API, schema, and proposal-only reconciliation are
described in the [Language Knowledge Model guide](LANGUAGE_KNOWLEDGE.md).

Results and source metadata are stored under the local `.apprentice/cache/`
tree, separate from student records and workspace source. Discovery cache
reads and writes validate the JSON Schema and evidence references. Network
refresh is explicit. `language status` distinguishes registration from cached
discovery and reports the gaps; `language discover` works offline by default.

```text
apprentice language discover [go] [--project PATH] [--network]
apprentice language inspect go
apprentice language sources go
apprentice language evidence go
apprentice language status go
apprentice language refresh go [--project PATH]
```

`--network` opts into public documentation requests; `refresh` always makes
network retrieval explicit. The engine can still return partial results when
Go is missing or documentation cannot be retrieved. No live network or AI
calls are made by ordinary unit tests.

## Adding an adapter

Add a language-specific adapter behind the discovery engine rather than
adding language behavior to general learning logic. Register explicit
language markers and authoritative sources; represent unsupported
introspection as unavailable; use the shared process and retrieval contracts;
associate findings with versions; and test missing executables, timeouts,
malformed output, offline behavior, and generated-only verification fixtures.
Do not add an adapter that reports capabilities it cannot inspect. The core
currently contains a Go adapter only.

## Known limitations

- Go is the sole implemented adapter; no other language is claimed as
  discovered.
- Go package/module metadata and selected environment keys are collected,
  not a complete compiler capability matrix or language feature database.
- Go source version applicability is not yet resolved to individual retrieved
  documentation pages; retrieved source version and revision may be unknown.
- The source registry currently supplies no known license declarations;
  results correctly show unknown license metadata.
- Network retrieval is bounded and source-level; it is not a full-site crawler
  or a documentation mirror.
- The generated behavior check is a narrow smoke test and is not an
  adversarial sandbox.
- AI analysis is an optional API integration and is not exposed as a CLI
  command or required for discovery.
- Discovery is not a curriculum, assessment, learner profile, or complete
  Language Knowledge Model.
