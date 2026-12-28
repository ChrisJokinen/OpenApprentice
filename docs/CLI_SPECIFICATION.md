# OpenApprentice CLI and local environment

## Status and scope

This specification describes the local CLI implementation. It follows
the project charter and system architecture, and its CLI-specific decisions are
recorded in [ADR 0011](architecture/decisions/0011-initial-cli-and-environment.md).
The CLI manages configuration and local registrations and provides a bounded
local assignment workflow. It calls an AI provider only from `agent run`,
`workflow run`, `assignment tutor`, and `assessment evaluate`, each after
showing what will be sent and asking (Q-034), and runs learner code only in
`assessment verification run` (ADR 0005).

The CLI does not download packages other than pinned sandbox images through
`sandbox pull`, automatically transmit telemetry, or infer proficiency. It supports local
feedback reports, content proposals, purpose-specific privacy settings, and
human-entered aggregate candidates. An assignment record does not imply that
code was tested or a competency demonstrated.

## Installation and invocation

Python 3.11 or newer is required. Install the package with:

```sh
python -m pip install .
```

The primary executable is `apprentice`; `open-apprentice` is provided as an
alias. Both support `--help` and `--version`. The CLI uses the Python standard
library `argparse` for nested commands, validation, stable help, and low
dependency overhead. The base package adds PyYAML for human-authored YAML and
`jsonschema` for validation. No shell-completion dependency is included.

## Command hierarchy

The environment path is resolved from `--path`, then `OPEN_APPRENTICE_HOME`,
then the current working directory. `--path` may be placed before a command or
on its leaf command. The CLI does not search parent directories.

```text
apprentice --help
apprentice --version
apprentice [--path ENVIRONMENT] init [--workspace PATH] [--language go]
                     [--provider copilot|claude] [--mode MODE] [--yes]
apprentice [--path ENVIRONMENT] status
apprentice [--path ENVIRONMENT] doctor
apprentice [--path ENVIRONMENT] provider list|show
apprentice [--path ENVIRONMENT] provider select copilot|claude|none
apprentice [--path ENVIRONMENT] agent list|show AGENT_ID|validate|history
apprentice [--path ENVIRONMENT] agent run AGENT_ID --task TEXT [--input-file FILE]
                     [--context-file FILE]... [--provider ID] [--output FILE] [--yes]
apprentice [--path ENVIRONMENT] agent approval list|show APPROVAL_ID|reject APPROVAL_ID
apprentice [--path ENVIRONMENT] workflow list|validate
apprentice [--path ENVIRONMENT] workflow run WORKFLOW_ID --input-file FILE
                     [--provider ID] [--output FILE] [--yes]
apprentice [--path ENVIRONMENT] language list
apprentice [--path ENVIRONMENT] language add LANGUAGE [--version VERSION]
apprentice [--path ENVIRONMENT] language show LANGUAGE
apprentice [--path ENVIRONMENT] language select LANGUAGE
apprentice [--path ENVIRONMENT] language remove LANGUAGE [--yes]
apprentice [--path ENVIRONMENT] language discover [LANGUAGE] [--project PATH] [--network]
apprentice [--path ENVIRONMENT] language inspect|sources|evidence|status LANGUAGE
apprentice [--path ENVIRONMENT] language refresh LANGUAGE [--project PATH]
apprentice knowledge list
apprentice knowledge show LANGUAGE
apprentice knowledge validate LANGUAGE
apprentice knowledge completeness LANGUAGE
apprentice knowledge versions LANGUAGE
apprentice knowledge features LANGUAGE [--version VERSION]
apprentice knowledge feature LANGUAGE FEATURE_ID [--version VERSION]
apprentice knowledge changes LANGUAGE
apprentice knowledge diff LANGUAGE FROM_VERSION TO_VERSION
apprentice knowledge refresh LANGUAGE
apprentice [--path ENVIRONMENT] refresh [LANGUAGE] [--target-version VERSION]
                     [--previous-version VERSION] [--topic TOPIC] [--mode MODE]
                     [--scope SCOPE]
apprentice [--path ENVIRONMENT] migrate plan LANGUAGE --from VERSION --to VERSION
                     --goal GOAL [--topic TOPIC]
apprentice [--path ENVIRONMENT] migrate list|show|status|validate|diff|update|export
apprentice curriculum list|generate|show|validate|completeness|paths|objectives
apprentice curriculum diff|impact|history|review|approve|reject|publish|deprecate|archive
apprentice curriculum export|import
apprentice [--path ENVIRONMENT] assignment list|generate|show|approve|start
                     |status|hint|question|explain|assistance|submit|complete
                     |pause|resume|retry|abandon|history
apprentice [--path ENVIRONMENT] assignment tutor INSTANCE --question TEXT
                     [--context-file FILE]... [--provider ID] [--yes]
apprentice [--path ENVIRONMENT] learning path|next|gaps|history|explain
                     |interventions|plan|recommend|accept|reject|defer
                     |import|export
apprentice [--path ENVIRONMENT] retention status|list|due
apprentice [--path ENVIRONMENT] feedback list|create|show|edit|validate|approve
                     |export|delete|record-status
apprentice [--path ENVIRONMENT] feedback proposal list|create|show|edit
                     |validate|approve|export|delete
apprentice [--path ENVIRONMENT] statistics summary|language|curriculum
                     |assignments|assessments|record
apprentice [--path ENVIRONMENT] statistics export FILE [--yes]
apprentice [--path ENVIRONMENT] privacy status|inspect|settings|telemetry
                     |pending|preview|clear-pending|export
apprentice content validate PACKAGE_DIRECTORY
apprentice content manifest PACKAGE_DIRECTORY
apprentice [--path ENVIRONMENT] content install PACKAGE_DIRECTORY
apprentice [--path ENVIRONMENT] content upgrade PACKAGE_DIRECTORY
apprentice [--path ENVIRONMENT] content remove PACKAGE_ID@VERSION
apprentice [--path ENVIRONMENT] content list
apprentice [--path ENVIRONMENT] course list
apprentice [--path ENVIRONMENT] course add COURSE_DIRECTORY
apprentice [--path ENVIRONMENT] course show COURSE_ID
apprentice [--path ENVIRONMENT] course switch COURSE_ID
apprentice [--path ENVIRONMENT] course remove COURSE_ID [--yes]
apprentice [--path ENVIRONMENT] mode list
apprentice [--path ENVIRONMENT] mode select MODE
apprentice [--path ENVIRONMENT] start
apprentice [--path ENVIRONMENT] stop [--interrupted]
apprentice [--path ENVIRONMENT] progress
apprentice [--path ENVIRONMENT] profile show
apprentice [--path ENVIRONMENT] config show|validate|export DESTINATION.yaml
apprentice [--path ENVIRONMENT] records export DESTINATION.json
apprentice [--path ENVIRONMENT] records check
apprentice [--path ENVIRONMENT] records migrate [--apply] [--yes]
apprentice [--path ENVIRONMENT] workspace show|set PATH [--yes]
```

Mutating removals confirm interactively. Noninteractive removal requires
`--yes`. `--quiet` suppresses success notices, not command output or errors.
`--verbose` adds diagnostic detail without exposing profile data or records in
logs.

### Initialization

Interactive `init` asks for the environment directory and can optionally
register Go or select a provider. `init --path PATH` is suitable for automation;
it does not require an initial language, provider, or course. Optional initial
settings can be supplied as options. Initialization also reports available
development executables without invoking providers. An existing partial environment is
resumed by creating missing files only. Existing valid files are preserved;
invalid or conflicting files produce an error and are not overwritten.

An environment may be initialized before any language or course is installed.
The default workspace is `<environment>/workspace`; `--workspace PATH` selects
an external workspace. Existing configuration is not rewritten if a later
initialization uses a conflicting workspace path.
Relative workspace paths resolve from the current working directory.

When the environment is inside a Git repository, initialization adds scoped
ignore entries for `.apprentice/` and an in-environment workspace. It creates
a missing `.gitignore`; modifying an existing `.gitignore` requires interactive
confirmation or `--yes`. If permission is declined, initialization warns that
local data may be tracked. An external workspace is not automatically ignored.

### Providers

The built-in provider registry contains GitHub Copilot CLI (`copilot`) and
Claude Code (`claude`). Selection is metadata-only. `provider list` and
`provider show` perform read-only executable, version, help, and supported
authentication-status checks. They report installation, executable
availability, authentication/session status, operational status, and
capabilities separately. An unknown authentication or operational status is
not treated as available. These commands do not make a model request. No
credentials are requested, read, or stored by OpenApprentice.

Provider invocation is exposed through the typed Python adapter contract, not
through this CLI. No provider test command is provided because it would make a
real request and may consume a user's provider subscription. `provider select
none` clears the selection. Provider settings live in the existing
`.apprentice/providers/providers.yaml` registry; defaults are applied when that
document is loaded, and existing settings are preserved.

### Agent definitions and orchestration

`agent list`, `agent show AGENT_ID`, and `agent validate` inspect the
provider-independent built-in definitions. `workflow list` and `workflow
validate` inspect the built-in sequential workflow. `agent history` lists
minimized local execution metadata under
`.apprentice/records/agent-executions/`. These commands do not call a provider.

`agent run AGENT_ID --task TEXT` runs one agent with the selected provider,
or the one named with `--provider`; there is no fallback. `--input-file`
gives further inputs as a JSON object, checked against the agent's input
contract before anything is sent. Each `--context-file PATH` is read as UTF-8
text (at most 1 MiB) and sent as untrusted context; no other file is read.
`workflow run WORKFLOW_ID --input-file FILE` runs a registered sequential
workflow.

These two commands send data to an AI provider and may use the learner's
subscription (ADR 0013, amended by Q-034). Before sending, they print the
provider, the agent or agents, and the bytes of task, input, and context, and
ask. `--yes` skips the question for scripts. Without a terminal and without
`--yes` they refuse.

When a coordinator proposes a handoff, or a workflow step requires approval,
the exact action is printed in full and the learner approves or rejects it
there (Q-035). `--yes` never approves an action. Without a terminal the
approval stays pending, the run stops, and the command names the approval.
Because records never hold the task or context, a pending approval cannot be
resumed later. `agent approval list`, `agent approval show ID`, and
`agent approval reject ID` inspect and close approval records.

The result is printed to standard output as JSON: status, execution IDs,
validated output, failure details, and any handoff or step results. Messages
and questions go to standard error. `--output FILE` also writes the JSON to a
new file; apprentice keeps no other copy (Q-036). The exit status is 0 only
when the run and every dispatched handoff completed. See the
[Agent Framework](AGENT_FRAMEWORK.md) for the runtime, approvals, data
handling, and limitations.

### Assignments

`assignment` manages local draft definitions and learner attempts. Generation
requires an existing curriculum objective and a competency mapping in the
local competency profile; it loads the exact archived Language Knowledge
Model snapshot referenced by that curriculum. Drafts are not published and
require explicit local approval before starting. The commands provide
progressive static hints, record learner interactions and assistance, and
preserve retries and evidence references under `.apprentice/assignments/`.

Apart from `tutor`, these commands do not call an AI provider. None of them
modify or inspect workspace files, or run tests, compilers, scripts, or
learner code. `submit` records only the
learner-provided work reference; `complete` is an explicit workflow status and
not a verification or competency result. `tutor` asks the Instructor agent
for guidance on the attempt, never code, and records the reply as A2 or A3
assistance from an AI provider (Q-037 to Q-039). See the
[Assignment specification](ASSIGNMENT_SPECIFICATION.md).

### Assessments

`assessment` manages schema-versioned local definitions and learner attempts
under `.apprentice/assessments/`. Definitions must declare objectives,
competencies, tasks, evidence requirements, verification requirements,
observable rubric criteria, pass criteria, and limitations. `validate` and
`publish` require a local competency profile with matching objective mappings.
Attempts preserve submissions, evidence references, verification records,
assistance, criterion findings, human review decisions, and retakes.

The current `assessment` commands are `list`, `catalog`, `import`, `show`,
`plan`, `validate`, `publish`, `start`, `submit`, `status`, `history`,
`results`, `review`, `retake`, `export`, `delete`, `evidence add`, `explain`,
`assistance add`, `verification add`, `verification run`, and `evaluate`.
`catalog` lists the definitions that ship with OpenApprentice, and
`import --bundled ASSESSMENT_ID [--version VERSION]` copies one into the local
store; `import DEFINITION.json` reads a file instead. Import accepts a `draft`
or `review_required` definition, never an `available` one, and never replaces
a saved version. Only a `draft` can be published. `submit` records `NAME=REFERENCE` values and does not
open, copy, compile, or execute learner files. `review` appends a local
reviewer label and decision; the label is not authenticated.

`evidence add`, `explain`, and `assistance add` record evidence references,
written explanations, and declared assistance for the current attempt.
`verification add` reads learner-run `go test -json` output and derives the
result from its events; the record says the run was learner-run and not
sandboxed. `verification run INSTANCE --requirement REQ [--project DIR]
[--evidence-requirement REQ] [--unisolated]` runs the requirement's tests
in the container sandbox and records the result, its isolation, the
runtime, the pinned image digest, and the limits. `--unisolated` runs the
learner's own project on the host, recorded as `isolation: none`, and is
accepted only when no container runtime is usable. `evaluate INSTANCE
[--provider ID] [--yes]` asks the Test Evaluator agent to explain a
submitted attempt's recorded results and draft criterion findings; it sends
criteria, verifications, and evidence records but no learner files, and asks
first (Q-034, Q-040). The drafts are recorded as AI interpretations, so the
result requires human review; accept or reject each with `review --decision
accept_finding|reject_finding --criterion ID --override-rationale TEXT`. Accepted drafts do not become
competency evidence (Q-041). Passing an assessment does not award competency
proficiency or mastery. See the
[Assessment specification](ASSESSMENT_SPECIFICATION.md) for record contracts,
examples, privacy boundaries, and incomplete functionality.

### Sandbox

`sandbox status` reports the container runtime (Podman preferred, then
Docker; rootless Docker is reported as not usable) and whether it is
rootless, the limits, and each language's pinned
sandbox images and whether they are present. `sandbox pull LANGUAGE`
downloads that language's pinned images by digest; it is the only command
that downloads images. Neither command needs an initialized environment.
See the [Assessment specification](ASSESSMENT_SPECIFICATION.md#running-tests-in-the-sandbox)
for the guarantees and how each is tested.

### Languages

Language IDs come from an in-tree metadata registry (initially Go). Adding a
language records an optional user-supplied version and selects it only when no
language is currently selected. `language select` explicitly changes selection.
Removing a language removes its registration but preserves session history and
workspace files. Registration, project detection, installed toolchain
availability, and completed discovery are distinct states.

The Go-only Language Intelligence Engine supports `language discover`,
`inspect`, `sources`, `evidence`, `status`, and `refresh`. Discovery uses local
tools and cache by default; `discover --network` explicitly enables public
documentation retrieval, and `refresh` always reports that it is retrieving
official documentation over the network. The engine records partial results,
version differences, provenance, and missing evidence instead of treating
registration or executable detection as complete intelligence. It inspects
projects declaratively and does not execute project scripts. Its behavioral
check uses only a generated fixture. See the [Language Intelligence Engine
guide](LANGUAGE_INTELLIGENCE.md) for retrieval limits, evidence classes,
caching, and current limitations.

Language discovery does not invoke AI from the CLI. Optional AI analysis is
available through the typed AgentRuntime-backed Python integration and keeps
model output classified as inference. Neither CLI command performs a live
provider request.

### Language knowledge

`knowledge list`, `show`, `validate`, `completeness`, `versions`, `features`,
`feature`, `changes`, and `diff` read the bundled canonical Language
Knowledge Model. These commands do not require a registered language, student
profile, or live provider. Queries use exact language-version identifiers:
unknown versions fail explicitly, and entities with unknown or absent
availability are not reported as available for that version.

`knowledge refresh LANGUAGE` requires an initialized environment and a cached
Section 7 discovery result. It writes a local reconciliation proposal under
`.apprentice/cache/language-knowledge/`. The command does not retrieve sources,
invoke AI, or update the bundled model; candidate claims and conflicts require
human review. See the [Language Knowledge Model guide](LANGUAGE_KNOWLEDGE.md)
for the model schema, validation, provenance, scope, and limitations.

### Refresher and migration

`refresh` selects objectives from the existing curriculum for an explicit or
current model version, with optional topic, familiarity, mode, proficiency,
and last-use context. It outputs a structured plan and does not save learner
baseline data. When no exact bundled curriculum exists, the Section 9
generator supplies an in-memory curriculum; no curriculum is published.
Unknown familiarity is not treated as beginner knowledge, and self-reported
familiarity is not verified.

`migrate plan` requires exact `--from` and `--to` versions and an explicit
goal. It uses Section 8's declared version order, represents intermediate
releases, retains evidence IDs, and stores an immutable local plan revision.
`migrate update` appends a revision for task progress, plan status, or human
decision notes; completion is not an assessment or compatibility result.
Recording approval requires `--reviewer`, `--decision`, and interactive
confirmation or `--yes`; the reviewer ID is a local label, not authentication.
`migrate validate` checks the saved plan contract and reports whether its
knowledge fingerprint matches the current model. `migrate export` refuses
overwrite. No project compatibility analyzer, AI invocation, build/test,
source modification, or dependency upgrade is performed. See
[Language refresher](REFRESHER_SPECIFICATION.md),
[Version migration](VERSION_MIGRATION_SPECIFICATION.md),
[change classifications](VERSION_CHANGE_CLASSIFICATION.md), and
[project compatibility limits](PROJECT_COMPATIBILITY_ANALYSIS.md).

### Courses

Curriculum proposal generation, local review, snapshot-backed versioning and
JSON interchange are separate from course registration. Their exact command
arguments, review safeguards, and limitations are documented in the
[Curriculum specification](CURRICULUM_SPECIFICATION.md).

`course add COURSE_DIRECTORY` registers an existing local directory containing
a valid version-1 `course.yaml`. The manifest must include `id`, `name`,
`language_id`, and `supported_versions`; its language must already be
registered. Registration stores the resolved path and metadata; it does not
copy, download, or execute course content. Switching a course also selects its
registered language to keep the environment consistent. Removing one deletes
only its registration and clears active selection; it never deletes the course
directory or student history.

### Content packages

`content validate`, `content install`, `content upgrade`, `content remove`,
and `content list` check, install, upgrade, remove, and list local content
packages (ADR 0026). `content upgrade` replaces an installed package with a
higher version of the same package and refuses a downgrade or a version that
drops content your records use.
`content manifest` writes a package's file list for its author. `content
validate` and `content manifest` need no environment. After a package passes,
both print one line per taxonomy naming the
[engineering areas](COMPETENCY_SPECIFICATION.md#engineering-areas) it does
not cover yet, or saying it covers every area; this report never fails the
package. `content remove`
refuses while records or another installed package use the package. An
installed package is a copy under `content/`, separate from the course
registry. The format, checks, and loading rules are in
[Content packages](CONTENT_PACKAGES.md).

### Modes and sessions

Supported mode IDs are:

| ID | Display label |
| --- | --- |
| `learn_from_scratch` | Learn from scratch |
| `language_refresher` | Language refresher |
| `version_upgrade` | Version upgrade |
| `proficiency_assessment` | Proficiency assessment |
| `targeted_competency_improvement` | Targeted competency improvement |
| `advanced_study` | Advanced study |

`beginner` is not an alias. Selecting a mode changes configuration only.
Starting a session requires a selected registered language; an active course is
optional. Each session has a UUID and UTC start/end timestamps and is stored in
its own JSON file. A concurrent active session is rejected. If interruption
leaves a session active, `stop --interrupted` closes its record without
inventing lesson progress. Plain `stop` records completion.

### Status, progress, profile, and export

`status` reports framework version, environment, config validity and issues,
provider, language integration availability/version conflicts, active course,
workspace, and record availability. It does not display profile values.
`progress` shows selected mode, languages, courses, student-record availability,
session count, and last session date; competency and mastery remain unavailable.
`profile show` displays the optional local student profile. `records export`
exports session records as JSON and refuses to overwrite an existing file;
`records check` and `records migrate` are described under
[Record compatibility and migration](#record-compatibility-and-migration).
`workspace show` displays the configured source-workspace location;
`workspace set PATH` creates and selects a separate directory, rejects paths
inside or containing `.apprentice/`, and applies the same Git-ignore consent
policy as initialization. Relative `workspace set` paths resolve from the
current working directory. `doctor` can run without an initialized environment
to report host tool availability and missing local structure. The tools it
checks come from the provider registry and the loaded language adapters. Both
`doctor` and `language list` list each loaded language adapter with its
distribution, version, and built-in or third-party origin, and report any
adapter that failed to load, which is skipped. `LANGUAGE` is any language a
loaded adapter provides; Go is built in.

`config show` distinguishes user configuration, framework defaults, and
environment-specific paths. Secret-like keys in unknown compatible fields are
redacted. `config validate` validates configuration, registries, profile,
framework state, and session records. `config export` writes a sanitized copy
of the main user configuration and refuses to overwrite an existing file.

`learning plan CURRICULUM_ID` derives and stores a proposed path using an
approved or published curriculum and existing competency, assessment, and
assignment records. The learning mode chosen with `mode select` shapes the
path; `--mode MODE` overrides it for one plan (FEATURE-026, see
[Adaptive learning](ADAPTIVE_LEARNING_SPECIFICATION.md#learning-modes)).
The path records the mode, and `learning path` shows it. A curriculum is approved either by local review or by a
project approval shipped with a bundled revision (ADR 0024). Select an alternate curriculum route with `--curriculum-path`; choose
a curriculum revision with `--version`. Planning does not make the path active
or change competency records. `learning path|next|gaps|history|explain` inspect
local results. `learning accept|reject|defer RECOMMENDATION_ID` appends the
learner's decision and optional `--note`. Adaptive records can be explicitly
exported and imported; import refuses to overwrite existing adaptive history.

`retention list|status|due` shows locally scheduled reviews. Retention review
activities are not executed by the CLI because there is no assessment runner
for them yet. Review outcomes can be recorded through the typed adaptive
learning API; they do not alter competency proficiency.

## Local environment structure

```text
environment/
├── .apprentice/
│   ├── config.yaml
│   ├── student.yaml
│   ├── state.json
│   ├── providers/providers.yaml
│   ├── languages/registry.yaml
│   ├── languages/<id>/language.yaml
│   ├── courses/registry.yaml
│   ├── content/<package-id>/<version>/
│   ├── records/sessions/<uuid>.json
│   ├── records/agent-executions/<uuid>.json
│   ├── records/agent-approvals/<uuid>.json
│   ├── assignments/definitions/<assignment-id>/<version>.json
│   ├── assignments/instances/<instance-id>.json
│   ├── adaptive_learning/records.json
│   ├── feedback/
│   │   ├── reports/
│   │   ├── proposals/
│   │   └── aggregates/
│   ├── privacy/settings.json
│   ├── cache/
│   ├── logs/apprentice.log
│   └── tmp/
├── .gitignore                 # only when Git ignore protection is needed
└── workspace/                 # default; may be external
```

Schemas are versioned JSON Schema documents bundled in the Python package under
`open_apprentice/schemas/`. Safe synthetic examples are in `examples/`.
Configuration and registries are YAML; generated session records and local
state are JSON. Every persisted contract contains `schema_version: 1`.

The environment root contains framework configuration, local registrations,
profile, and records. Student source code belongs in the separate workspace,
never under `.apprentice/`. The student profile is not a competency record.
Personal profile fields are optional; no date of birth, address, employer, or
proficiency declaration is collected.

Unknown fields are retained by validation and ordinary load/save operations
when the supported schema permits them. Unsupported schema versions are rejected
with an actionable message. No migration is guessed or applied automatically;
the CLI preserves the original file and asks for explicit migration.

### Record compatibility and migration

`records check` reads every file under `.apprentice/` except `tmp/`, `logs/`,
`backups/`, and the installed content packages in `content/`, without
following symbolic links, and reports each one that
is not current: `migratable` (an older version this CLI can migrate),
`newer` (written by a newer OpenApprentice; never downgraded), `no_path` (an
older version with no migration), `invalid` (unreadable, including a record
nested more than 100 levels deep, a symbolic link, not an object, no schema
version, or failing validation; a directory that
cannot be listed is reported invalid too), or `unrecognized` (not a known
kind of record; listed, not checked). Current records are validated with the
same schema and loader their store uses. A linked `config.yaml` is reported
like any other record rather than stopping the check. The exit status is 4 if
any record has a version this CLI cannot use, otherwise 1 if any is invalid,
otherwise 0 (FEATURE-025).

`records migrate` shows what would be migrated and changes nothing (Q-045).
With `--apply` it migrates every old record or none: it refuses while any
record is newer, has no migration, or is invalid; runs each migration step in
memory and checks that the step set the new version and removed only the
fields it declares, so recorded history is kept; and validates every result.
It then asks for confirmation (`--yes` skips the question; with no terminal
and no `--yes` it refuses with exit status 2). Before writing, it re-reads the
records under the store locks, which every record writer takes, and refuses
if any record was added, removed, or changed since the plan; it copies each
original to `.apprentice/backups/migration-<UTC time>/` with a
`manifest.json` naming each record's kind, versions, steps, and SHA-256
digest (Q-044). A failed write restores every original it may have replaced.
Backups are never deleted automatically.

No record schema has changed yet, so this release has no migration steps
(Q-042): `records migrate` reports that every record is current.

## Configuration and examples

- `config.yaml`: workspace path, selected language, active course, learning mode.
- `student.yaml`: optional display name and preferences, objectives, selected
  modes, UTC creation timestamp, and schema version.
- `providers/providers.yaml`: registered provider metadata, selected default,
  executable overrides, permission profile, timeout, and bounded output limits.
- `languages/registry.yaml`: registered language IDs and optional versions.
- `courses/registry.yaml`: local course metadata and installation locations.
- `state.json`: active session identifier.
- `records/sessions/*.json`: lifecycle timestamps, language/course/mode IDs,
  and lifecycle status only.
- `records/agent-executions/*.json` and `records/agent-approvals/*.json`:
  minimized framework lifecycle and approval metadata; no prompts or
  provider-response payloads.

No example contains personal information, credentials, or student records.

## Environment detection

Detection reports operating system, CPU architecture, Python, Git, Copilot CLI,
Claude Code, and Go. It is read-only and uses `shutil.which` plus
`subprocess.run` with fixed argument lists, captured output, and a four-second
timeout. It does not invoke a shell or interpolate user input. Missing optional
executables are warnings, not installation requests. No software is installed
or system settings changed.

For a registered language with an explicitly selected version, basic
version-prefix comparison reports a conflict with detected Go. No compiler
introspection or version discovery beyond the executable's version output is
performed.

## Exit codes and errors

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 1 | Filesystem/internal operational failure or diagnostics errors |
| 2 | Invalid input, unsafe path, or declined destructive action |
| 3 | Missing/uninitialized environment |
| 4 | Unsupported runtime or schema version |
| 5 | External command failure |
| 130 | User interruption |

Expected failures are concise and actionable, with a diagnostic identifier.
Python tracebacks are shown only with `--verbose`. Diagnostics distinguish
errors from optional-tool warnings. Removal commands state that source files
and learning history are preserved.

## Extension interfaces

The CLI depends on small typed Python `Protocol` interfaces for configuration
validation, provider/language/course registries, environment detection, session
management, and student record access. Language adapters are the one
extension point loaded from installed packages: the registry reads the
`open_apprentice.languages` entry-point group, so an installed plugin such as
the PHP adapter adds a language to every `language` command without a core
change ([ADR 0023](architecture/decisions/0023-language-adapter-interface-and-plugins.md)).
Providers have no plugin loader, and course content is installed as data
content packages ([ADR 0026](architecture/decisions/0026-local-content-packages.md)), never as code.

Provider invocation implements the Section 5 `ProviderAdapter` contract;
selection remains metadata-only. Language registration does not implement
language discovery or introspection. Course registration does not implement
`CurriculumStore` behavior beyond local metadata registration.

## Logging, security, and privacy

Logs are bounded (1 MB per file, three rotations) and contain only timestamp,
level, event category, and diagnostic ID. They exclude credentials, profile
contents, source code, student records, conversations, and session payloads.
Student data stays local; the CLI has no telemetry transmission or external
feedback submission service. Statistics are human-entered cohort aggregates,
not analytics over private learner records.

`statistics export FILE [--yes]` writes the aggregates that clear the minimum
cohort size to a new file for manual submission as an issue or pull request. It
requires the `learning_statistics` purpose consent (not the telemetry switch),
prints the whole document, and asks for confirmation; outside a terminal it
needs `--yes`. It creates a missing parent folder, refuses an existing file, and
logs each export under `.apprentice/feedback/aggregate-exports/`. It sends
nothing.

Managed paths reject traversal and symlinked control files/directories. Writes
use same-directory atomic replacement. Initialization creates missing files
only, with owner-only permissions where supported. Git ignore rules are scoped
to the environment. Workspace source is never placed in `.apprentice/`.
Permission guarantees vary by platform; the CLI does not claim Windows ACL
equivalence to POSIX mode bits.

Tool detection is read-only. The CLI does not install software, execute
student code, invoke AI providers, request provider credentials, or send
student information to a network service. Provider adapter invocation is
available to an explicit Python caller only; it uses the provider tool's
supported authentication mechanism and may consume subscription resources.

## Deliberate limitations

This release does not provide curriculum downloads or lesson delivery,
provider authentication or CLI invocation, student-code execution, telemetry
transmission, accounts, hosted services, IDE integrations, or automatic schema
migration. The assignment, assessment, competency, learning, and retention
commands manage local records only: they do not execute code, invoke a
provider, or treat a recorded result as demonstrated competency. Language introspection and
discovery are limited to the Go adapter documented in the
[Language Intelligence Engine guide](LANGUAGE_INTELLIGENCE.md); other
languages are not presented as supported.
