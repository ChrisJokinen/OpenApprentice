# Language Intelligence Engine

## Scope and status

The Language Intelligence Engine collects version-aware evidence consumed by
the Section 8 Language Knowledge Model. It is not that model: it does not
produce curricula, lessons, assignments, competency assessments, or student
profiles. Go is the only built-in language adapter; PHP is an installable
plugin ([The PHP adapter](#the-php-adapter)). Language registration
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
manifest evidence is stronger than a source suffix. Markers come from the
loaded language adapters; the only built-in adapter is Go.

Toolchain records distinguish missing, non-executable, version-unknown,
available, incompatible, and failed states. Go inspection records the active
`go` version separately from the `go.mod` `go` and `toolchain` directives.
Versioned Go executables found beside the active executable are inventoried
but not selected automatically. A project/toolchain discrepancy is retained
as a conflict rather than silently resolved. A `go` or `gofmt` that `PATH`
finds inside the project, or that links to a file there, is recorded as not
executable and never run; versioned executables that resolve into the
project are skipped.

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
tools, change PATH, or mutate system configuration. This discovery mechanism
has no OS or container isolation; arbitrary or untrusted code must not be
passed to it. Learner tests run only through the sandbox (ADR 0005).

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
apprentice language discover [LANGUAGE] [--project PATH] [--network]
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

## Language adapters

Language behavior lives in a language adapter; the engine, discovery cache,
identification, documentation lookup, environment detection, `doctor`, and
the CLI's language choices read adapters from
`open_apprentice.language_intelligence.registry` and contain no
language-specific code ([ADR 0023](architecture/decisions/0023-language-adapter-interface-and-plugins.md)).
A test fails the build if a core module compares a language identifier to a
literal.

An adapter implements the `LanguageAdapter` contract in
`open_apprentice.language_intelligence.contract`, version 2. Version 1
adapters still load; only version 2 adapters may declare test execution
(Q-030):

| Member | Purpose |
| --- | --- |
| `language_id`, `display_name`, `contract_version` | Identity and the contract version it was built for. |
| `capabilities` | What it can do: identification, toolchain detection, project inspection, documentation sources, and (version 2) test execution. |
| `markers` | Manifest file names and source suffixes, read without running anything. |
| `probe` | The primary executable and how to read its version, for quick checks. |
| `discover(project_path)` | A `LanguageInspection` with every matching toolchain and the declared version or version constraint. |
| `report(inspection, observed_at)` | Evidence, findings, conflicts, and stage notes in the adapter's own words. |
| `documentation_sources()` | Authoritative sources with authority, versions, and license. |
| `sandbox_images()` | Test execution only: container images pinned by digest, one per toolchain version. |
| `test_execution_plan(version, project, timeout)` | Test execution only: the image, an optional dependency step (run with network), the offline test command, and environments for the container and for an opt-in host run. |
| `summarize_test_output(output)` | Test execution only: the status, packages, failed tests, and diagnostics read from the runner's output, or a refusal. |

The core sandbox runs the plan (ADR 0005); an adapter never starts a
container itself. The Go adapter pins the official golang image and runs
`go test -json`.

Calling a capability an adapter does not declare raises
`UnsupportedCapabilityError`, naming the language and the operation; a
language with no adapter is refused the same way. No partial result is
reported as success.

### Installing a third-party adapter

A separately installed package adds a language by exposing a factory in the
`open_apprentice.languages` entry-point group. The factory takes a process
executor and returns the adapter; an adapter class whose constructor takes
the executor qualifies:

```toml
[project.entry-points."open_apprentice.languages"]
php = "open_apprentice_php.adapter:PhpLanguageAdapter"
```

This is the PHP adapter's own declaration; see [The PHP adapter](#the-php-adapter).

**An installed adapter is code that OpenApprentice runs.** It is imported
whenever a command reads the registry, and it runs its own discovery
commands. Install adapters only from sources you trust, as with any Python
package. Adapters are never loaded from course or content packages, and they
ship no knowledge models, curricula, or taxonomies; those are content.

The registry refuses an adapter for a language that is already provided, an
adapter built for a contract version it does not support, and a
documentation source ID another adapter already uses, because source
metadata shares one cache. Only adapters that declare identification take
part in automatic identification, and only adapters that declare toolchain
detection are probed by `init`, `doctor`, and `language status`; their
results are reported per language, apart from host and provider facts. An adapter that
fails to import or is refused is reported and skipped; Go and the rest of the
CLI keep working. `apprentice doctor` and `apprentice language list` show
every loaded adapter with its language, distribution name and version, and
whether it is built in or third-party, followed by any that failed and why.

### Writing an adapter

Represent unsupported introspection as unavailable; use the shared process
and retrieval contracts; associate findings with versions; and test missing
executables, timeouts, malformed output, offline behavior, and generated-only
verification fixtures. Do not declare a capability the adapter cannot
provide. The Go adapter, `open_apprentice.language_intelligence.go`, is the
reference implementation of a built-in adapter, and the PHP adapter below of
a plugin.

### The PHP adapter

The PHP adapter is a separate distribution, `open-apprentice-php`, kept in
this repository under [`plugins/php/`](../plugins/php/README.md) and
installed with `python -m pip install ./plugins/php` (FEATURE-042). The core
never imports it; a test fails the build if a core module names it. It
declares contract version 2 with identification, toolchain detection,
project inspection, documentation sources, and test execution (FEATURE-044).
No PHP knowledge model, curriculum, or taxonomy exists yet (WORK-025).

| Concern | What the adapter does |
| --- | --- |
| Identification | `composer.json` at the project root, or a top-level `.php` file. |
| Declared version | `require.php` from `composer.json`, read only if it is a regular file of at most 1 MiB, exactly as written. |
| Toolchains | `php` and every versioned interpreter on `PATH` (`php8.3`, `php83`) outside the project, labelled by the name `PATH` found and listed once per file, each with its version from `php -n --version`, plus `composer --version`. Two interpreters with the same version get distinct ids, the second suffixed with its file name. |
| Compatibility | Each interpreter is checked against the constraint using Composer's syntax (`^`, `~`, `8.2.*`, comparisons, `8.1 - 8.3`, AND by space or comma, OR by `\|\|`). One that does not satisfy it is `incompatible` and reported as a conflict. A constraint the adapter cannot read, such as one with a stability flag, a stray comma, or an operator split by a space, is an unresolved question, never a guess. A pre-release interpreter is recorded with its marker (`8.4.0RC1`) and not judged against the constraint; a distribution build suffix such as `-1ubuntu2.19` is not a pre-release. |
| Introspection | `PHP_VERSION`, `PHP_OS_FAMILY`, and `PHP_INT_SIZE`, printed by fixed code through `php -n -r`. |
| Verification | `php -n -l` on a generated file; no project file is read by PHP or executed. |
| Test execution | PHPUnit in the official `composer` image pinned by digest, which carries one PHP version (8.5); see [Running tests in the sandbox](ASSESSMENT_SPECIFICATION.md#running-tests-in-the-sandbox). |
| Documentation | The PHP Manual, its language reference, and its migration guides (CC BY 3.0, the PHP Documentation Group), and the PHP 8 ChangeLog and the RFC wiki (license not asserted, cited by link only). PHP has no maintained formal specification, so none is registered. |

Every command runs from a new temporary directory, never the project. A
`php` or `composer` that `PATH` finds inside the project, such as
`vendor/bin/composer` added by direnv, is reported as not executable and is
not run.
Commands also run with a `PATH` that leaves out project and relative
folders, because Composer starts through `#!/usr/bin/env php`, which would
otherwise find a `php` in a project folder on `PATH`.
`php` runs with `-n`, so no `php.ini` and no `auto_prepend_file` is read;
Composer runs with `--no-plugins`, `--no-interaction`, and
`COMPOSER_DISABLE_NETWORK=1`. Composer itself is a PHP program and uses the
learner's normal PHP configuration to start.

## Known limitations

- Go is the only built-in adapter. PHP is an installable plugin covering
  discovery, documentation sources, and test execution on one PHP version;
  there is no PHP learning content.
- Go package/module metadata and selected environment keys are collected,
  not a complete compiler capability matrix or language feature database.
- Go source version applicability is not yet resolved to individual retrieved
  documentation pages; retrieved source version and revision may be unknown.
- The Go sources declare no license, and the PHP ChangeLog and RFC wiki
  none either; results show their license as unknown. Only the PHP Manual
  sources declare one (CC BY 3.0).
- Network retrieval is bounded and source-level; it is not a full-site crawler
  or a documentation mirror.
- The generated behavior check is a narrow smoke test and is not an
  adversarial sandbox.
- AI analysis is an optional API integration and is not exposed as a CLI
  command or required for discovery.
- Discovery is not a curriculum, assessment, learner profile, or complete
  Language Knowledge Model.
