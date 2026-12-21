# Assessment and Verification Engine

## Status and boundaries

Section 13 adds local, schema-version-1 assessment definitions and learner
instances in `open_apprentice.assessment`. It consumes the Section 11
competency profile and the Section 12 assignment evidence contracts. It does
not replace the competency model, award proficiency, manage retention or
adaptive scheduling, execute learner code, or connect an AI grader.

The assessment package separates reusable definitions and plans, instance
attempt history, evidence references, verification records, criterion
findings, human review decisions, and competency-evidence submission. The
machine-generated outcome remains distinct from an appended human
finalization decision. Passing an assessment does not imply that a competency
was mastered.

| Dependency | Current use | Limitation |
| --- | --- | --- |
| Section 8 Language Knowledge Model | Exact language IDs and versions can be recorded by the definition and attempt. | No assessment-level language-version cross-check is wired to `KnowledgeStore`. |
| Section 11 Competency Model | Plan targets are validated against a local competency profile. Validated criterion evidence can be appended through `LocalCompetencyStore`. | Evidence submission does not create proficiency evaluations; there is no packaged Go taxonomy. |
| Section 12 Assignment Engine | `assignment_evidence_record` adapts assignment evidence into an assessment reference. | Imported assignment completion is always `unverified`; it does not prove correctness or independence. |
| Agent Framework and providers | No assessment integration is enabled. | The generic Review Assistant output does not satisfy the assessment-specific evidence/rubric contract. |
| Sandbox and execution | `assessment verification run` runs a `go test` requirement in the container sandbox (ADR 0005, FEATURE-021) and records the result. | Only test runners an adapter declares (Go: `go test`). `go vet` and course-provided test suites are not run. The evaluation engine itself never executes code. |
| CLI | Local import, validation, publication, start, evidence references, explanations, assistance, `go test` results from `go test -json` output, submission references, evaluation drafted by the Test Evaluator, status, history, results, review, retake, export, and deletion are exposed. | Findings entered directly by a person remain a typed Python API workflow. Accepted AI-drafted findings do not become competency evidence (Q-041). |

These are implementation boundaries rather than claims that future systems
exist. In particular, provider permission profiles are not an execution
sandbox and do not authorize learner-code execution; only the sandbox
described in [Running tests in the sandbox](#running-tests-in-the-sandbox)
runs learner code.

## Definitions, plans, rubrics, and validation

`Assessment` is a reusable versioned definition. Its `AssessmentPlan` declares
target competency dimensions, curriculum objective IDs, tasks, evidence
requirements, verification requirements, observable rubric criteria, pass
conditions, and limitations. A criterion records what it measures, why it is
relevant, how it is observed, and which competency dimension and evidence
requirements it maps to. Criterion outcomes are categorical; there are no
aggregate percentages or inferred proficiency levels.

The current assessment taxonomy supports diagnostic, formative, summative,
practical implementation, debugging, code review, conceptual, interactive or
oral, independent challenge, and version compatibility assessments. A
definition may combine types. A rubric measures only the criteria explicitly
declared by its plan; it does not claim that one assessment covers every
competency dimension.

Plan validation checks internal references and, when provided, target
competencies, dimensions, objective mappings, language IDs, and versions
against the local profile or caller-provided reference sets. The CLI
`assessment validate` checks the current local profile. A definition cannot
be published or started unless competency and objective references validate.
The framework does not infer a competency taxonomy from a curriculum or
language knowledge model.

Rubric outcomes are `not_evaluated`, `insufficient_evidence`,
`not_demonstrated`, `partially_demonstrated`, `demonstrated`,
`exceeded_expectations`, and `requires_human_review`. Pass criteria explicitly
name required criteria and whether required verification, human review, and
independence are required. No rubric outcome is automatically converted to a
Section 11 proficiency level.

Assessment definitions and learner instances are JSON Schema 2020-12
documents under `src/open_apprentice/schemas/`. Unsupported schema versions
are rejected. Definitions are saved once per semantic version. Changing a
rubric requires a new assessment version; attempts retain the exact ID and
version evaluated.

## Lifecycle and attempt history

Assessment definitions use `draft`, `review_required`, `available`, and
`deprecated` lifecycle values. Instances separately track scheduled,
in-progress, submitted, verification, review, additional-evidence, completed,
cancelled, and abandoned states. Outcomes are recorded in an
`AssessmentResult`, not in the instance lifecycle field.

Each learner instance contains sequential attempts. Retakes append a new
attempt and retain previous evidence, verification results, findings,
assistance records, and review decisions. Submissions store references only;
the assessment store does not open referenced files or copy source trees.

Assessment records are stored privately under:

```text
.apprentice/assessments/definitions/<assessment-id>/<version>.json
.apprentice/assessments/instances/<instance-id>.json
```

Writes use the existing atomic local-write helper and mutation lock. Export
refuses to overwrite a file. Deletion removes one explicitly named instance
after confirmation; assessment definitions and competency records are not
deleted as a side effect.

## Evidence and provenance

`EvidenceRecord` stores a stable reference, origin, timestamp, assessment,
instance and attempt IDs, competency and dimension, language/version,
verifier/reviewer identity where known, method, assistance level, reliability
class, original/derived/interpreted relationship, observation, and
limitations. It does not duplicate learner code or conversations. Reliability
classes distinguish deterministic machine results, direct demonstrations,
learner explanations, AI interpretations, human observations, historical
evidence, and unverified evidence.

Conflicts are explicit records referencing at least two evidence IDs. They
remain in the attempt and require review; the evaluator does not select one
observation and discard the other. Missing assistance is represented as
unknown. A0/A1 performance is not considered independently demonstrated
merely because no assistance was logged. Independent pass conditions require
a complete, explicit assistance history in which every event is A0 or A1;
such an attempt is independent on its own (Q-003, Q-029). A2-A4 help never
establishes independence; a later independent reproduction is a separate
attempt.

`assignment_evidence_record` references an existing Section 12
`AssignmentEvidence` by its owning instance, attempt, and evidence IDs. It
preserves the original timestamp, language, objective, competency, assistance,
and limitations, but classifies the record as unverified. Assignment
completion alone cannot satisfy correctness, test, or independence claims.

## Verification

`VerificationResult` records the declared method and requirement, verifier,
toolchain and version, inputs, environment, diagnostics, timestamp, exit
status, timeout/resource-limit state, reproducibility, evidence references,
and limitations. Distinct states include not run, passed, failed, timed out,
resource limited, execution failure, infrastructure failure, and unsupported.
A passed record requires exit status zero and no timeout or resource limit.
Infrastructure failures and checks not run cannot be described as learner
failures.

The evaluation engine only records verification results; it does not
execute or authenticate the named verifier or confirm reproducibility. Runs
OpenApprentice performs come from `assessment verification run` (below) and
say how they were isolated in the record's `isolation` field: `container`,
or `none` for a learner's opt-in host run. Results read from a learner's own
`go test -json` file have no `isolation` value and say so in their
limitations.

## Evaluation, assistance, and review

`evaluate_attempt` accepts explicit criterion findings and checks that they
reference defined criteria and available evidence with matching competency
and dimension. It checks required evidence kinds, required verification
status, configured pass criteria, conflicts, AI interpretation markers, and
assistance policy. Missing or unsupported verification yields additional
evidence rather than a pass. An actual failed required verification or
not-demonstrated required criterion yields a failed outcome. Conflicts,
low-confidence findings, and AI interpretations require human review.

The outcome includes individual criterion findings, evidence and verification
references, assistance classification, categorical confidence, limitations,
unresolved issues, rationale, and recommendations. It does not expose
internal AI reasoning. The deterministic evaluator is a decision function
over supplied records; it does not observe learner behavior or independently
validate caller-supplied evidence.

Human reviewers can append decisions to accept or reject a finding, request
evidence, require reassessment, or finalize an outcome with an override
rationale. The original findings and original machine outcome remain
unchanged. A reviewer ID is a local audit label, not authentication or proof
of reviewer authority.

The A0-A4 assistance levels are imported from Section 11. Per-task
restrictions are validated when assistance is recorded. AI-generated or
AI-modified code must be recorded as A4 from an AI provider. Assisted
performance remains distinguishable from subsequent independent
reproduction; formative assistance is recorded but not inherently a failure.

## Competency integration

`submit_competency_evidence` appends criterion evidence through the existing
`LocalCompetencyStore`. It requires referenced profile competencies and
evidence, excludes AI-interpreted findings, and requires final human review
when the assessment result is review-gated. It does not create a
`CompetencyEvaluation`, set a proficiency level, or mark mastery. The
Competency Model remains the only owner of proficiency and evidence history.
Duplicate submissions are rejected by the existing evidence-ID uniqueness
check rather than silently replacing records.

## AI and provider limitations

The Test Evaluator is the only AI agent applied to assessments (FEATURE-023).
The assessment evaluator treats AI-attributed findings as advisory and
requires human review; it does not award competency mastery.

An eventual AI integration must use `AgentRuntime` and the existing provider
adapters, preserve evidence references, distinguish observations from
interpretations, validate output against an assessment-specific contract, and
never claim execution without a real verifier result. It must not upload
assessment material without the existing provider disclosure/permission
flow.

## CLI

```text
apprentice assessment list
apprentice assessment catalog
apprentice assessment import DEFINITION.json
apprentice assessment import --bundled ASSESSMENT_ID [--version VERSION]
apprentice assessment show ASSESSMENT_ID [--version VERSION]
apprentice assessment plan ASSESSMENT_ID [--version VERSION]
apprentice assessment validate ASSESSMENT_ID [--version VERSION]
apprentice assessment publish ASSESSMENT_ID [--version VERSION] [--yes]
apprentice assessment start ASSESSMENT_ID [--version VERSION]
apprentice assessment evidence add INSTANCE_ID --requirement REQ --reference REF [--kind KIND] [--observation TEXT] [--assistance LEVEL]
apprentice assessment explain INSTANCE_ID --requirement REQ (--text TEXT | --file PATH)
apprentice assessment assistance add INSTANCE_ID --task TASK --level LEVEL --source SOURCE --description TEXT [--criterion ID] [--code-generated]
apprentice assessment verification add INSTANCE_ID --requirement REQ --go-test-json FILE --go-version VERSION [--evidence-requirement REQ]
apprentice assessment submit INSTANCE_ID --deliverable NAME=REFERENCE
apprentice assessment status [INSTANCE_ID]
apprentice assessment history [ASSESSMENT_ID]
apprentice assessment results INSTANCE_ID
apprentice assessment review INSTANCE_ID --reviewer ID --decision DECISION --explanation TEXT
apprentice assessment retake INSTANCE_ID
apprentice assessment export INSTANCE_ID DESTINATION
apprentice assessment delete INSTANCE_ID [--yes]
```

`import` accepts a schema-valid `draft` or `review_required` definition, not
an already published assessment, and refuses a version that is already saved.
`import --bundled` takes the definition from the shipped catalog instead of a
file. `submit` stores references and does not read or execute
them.

`evidence add` records a reference for one of the plan's evidence
requirements. It writes one record per distinct competency and dimension of
the rubric criteria that cite the requirement, because the evaluator matches
evidence to a criterion by both. The kind defaults to the requirement's only
accepted kind. Test results and explanations have their own commands, and
tool-produced kinds cannot be entered by hand. Assistance on a record stays
unknown unless `--assistance` is given; nothing defaults to A0.

`explain` stores the learner's text with the attempt and adds
learner_explanation evidence that references it. `assistance add` declares
the help used on a task; A0 means none, and a level the task does not permit
is refused.

`verification add` reads the output of `go test -json ./...`, which the
learner runs, and derives the status from its events: passed only when every
package passes, failed on any package or build failure, timed out on a test
timeout, and not run when no package has tests. A file that is not a complete
`go test -json` run is refused. The status is never typed in. The result
records the run as learner-run and not sandboxed, and links test_result
evidence. Only `go test` requirements can be entered this way, and the Go
version must be one of the assessment's language versions (Q-027).

### Running tests in the sandbox

`assessment verification run INSTANCE --requirement go-test --project DIR`
asks the assessment's language adapter for a test plan (adapter contract
version 2, Q-030) and runs it in a container (ADR 0005):

- Rootless or rootful Podman, or rootful Docker; the record names which
  (Q-031). Rootless Docker is refused, as is running apprentice as root.
- The official golang image for the attempt's Go version, pinned by digest
  (Q-032). `apprentice sandbox pull go` downloads it; a run never does
  (`--pull never`).
- A disposable copy of the project mounted at `/work`, without `.git` or
  any `.apprentice` directory (a project inside `.apprentice` is refused), and
  a dependency cache at `/deps`. Nothing else is mounted, and only the
  plan's environment variables are passed, so the private record store and
  provider credentials are not visible.
- When `go.mod` has requirements, `go mod download` runs first in its own
  container with network, writing only the cache. The tests then run with
  no network and `GOPROXY=off`.
- 1 CPU, 1 GiB of memory without swap, 256 processes, and 120 seconds of
  wall time; `go test -timeout 90s` (Q-033). The container runs as the
  learner's uid and gid with a read-only root filesystem, all capabilities
  dropped, and no-new-privileges.
- Afterwards the container is removed, no container with the run's label may
  remain, and the copy is deleted without following links out of it. If
  cleanup cannot be confirmed, the run fails and nothing is recorded.

The status comes from the test output and the container state: wall-time
expiry is `timed_out`; an out-of-memory kill or output over 4 MiB is
`resource_limited`; output that disagrees with the exit code, or no usable
output, is `execution_failure`; a failed dependency step or runtime error is
`infrastructure_failure`. test_result evidence is linked to the record with
deterministic-machine reliability and unknown assistance.

Each guarantee is checked against a real runtime by
`tests/sandbox/test_guarantees.py`, which continuous integration runs with
Docker and rootless Podman (SECURITY-007).

PHP tests run the same way with the PHP adapter plugin (FEATURE-044), with
these differences:

- The image is the official `composer` image pinned by digest, because the
  `php` images cannot unpack Composer packages. It carries one PHP version
  (8.5); an attempt for another version is refused.
  `apprentice sandbox pull php` downloads it.
- The project must commit a `composer.lock` that includes
  `phpunit/phpunit`; otherwise the run is refused before anything starts.
- The dependency step runs `composer install --no-scripts --no-plugins`
  with network, installing into `/deps`, so Composer scripts and plugins do
  not run while the network is on. A lock entry without a dist archive
  falls back to cloning its source with git or Mercurial; that fallback is
  not restricted. Packages come from Packagist and the download addresses in
  the lock file, pinned to exact versions and commits. Unlike Go's checksum
  database, Composer has no central record of package checksums, and many
  lock entries carry none.
- The tests run offline with `php vendor/bin/phpunit --teamcity` under
  `timeout`, the copy's `vendor` replaced by a link to the prepared one so
  the project's `phpunit.xml` bootstrap finds it. The status comes from
  PHPUnit's TeamCity lines: a failed or erroring test is `failed`, no tests
  is `not_run`, and output that stops before the suites finish is
  `execution_failure`.
- `plugins/php/tests/test_php_sandbox.py` runs passing, failing, and
  offline PHPUnit projects in the real sandbox in continuous integration.

Without a usable container runtime, `--unisolated` runs the learner's own
project on the host against a disposable copy, using the host toolchain. The
record has `isolation: none` and a limitation stating that the run had
network access and the learner's environment. `--unisolated` is refused when
a runtime is usable.

## Drafted findings from the Test Evaluator

`assessment evaluate INSTANCE` asks the Test Evaluator agent, through the
selected provider, to explain a submitted attempt's recorded results and
draft criterion findings (Q-026, Q-040). It sends the rubric criteria, the
recorded verifications (requirement, method, status, diagnostics, toolchain
version), and the evidence records (identifier, kind, competency, dimension,
reliability, observation). It sends no learner files. The CLI shows what will
be sent and asks first (Q-034).

Each draft is checked against the attempt before anything is recorded: an
unknown criterion or evidence identifier, two findings for one criterion, or
evidence for another competency or dimension refuses the whole draft. An
accepted draft becomes criterion findings interpreted by
`ai:test_evaluator VERSION`, and the attempt is evaluated; AI
interpretations always make the outcome `requires_human_review`. The command
prints the explanation, the findings, and the outcome, and the learner or a
reviewer accepts or rejects each finding with `assessment review`, which
requires `--override-rationale` because the result needs review. An attempt
that is not submitted, or already has a result, is refused before anything
is sent. Accepted AI-drafted findings are not submitted as competency
evidence (Q-041).

## Shipped catalog

A starter catalog of Go assessment definitions ships inside the package under
`src/open_apprentice/assessments/`, one file per definition version, named
`<assessment_id>-<version>.json` (FEATURE-019). `apprentice assessment catalog`
lists it; `apprentice assessment import --bundled ID` copies a definition into
the local store, after which the local validate, publish, and start workflow
applies. A shipped file that fails its schema or schema version, is misnamed,
or repeats another's id and version is a packaging error.

The catalog has at least one definition for each of the 21 competencies of
`go-go1-27-competencies` 1.1.0. FEATURE-019 added the pilot, FEATURE-028 the
rest of the 18 competencies of 1.0.0, and FEATURE-035 the three competencies
1.1.0 adds. Each definition's curriculum objectives are the ones its
competency maps to in one taxonomy version: 1.0.x definitions follow 1.0.0,
and the new definitions and the 1.1.0 revisions follow 1.1.0 (Q-072).
Without `--version`, `import --bundled` takes the highest version shipped.
With an initialized environment, `assessment catalog` and `import --bundled`
also include definitions from installed
[content packages](CONTENT_PACKAGES.md) (ADR 0026).

| Assessment | Competency | Tasks |
| --- | --- | --- |
| `go-program-structure-practical` | `go-program-structure` | Build a module with a library package and a testable command; explain modules, imports, and start-up. |
| `go-declarations-and-scope-practical` | `go-declarations-and-scope` | Declare iota constants and format sizes; diagnose a shadowed error; explain zero values, new, and scope. |
| `go-control-flow-practical` | `go-control-flow` | Implement a grading switch and a loop with break and continue; explain the control flow. |
| `go-functions-and-methods-practical` | `go-functions-and-methods` | Compose function values, build closures, write stack methods; explain closures and receivers. |
| `go-arrays-slices-maps-practical` | `go-arrays-slices-maps` | Count and rank words; remove values without aliasing; diagnose an append aliasing surprise; explain. |
| `go-strings-and-text-practical` | `go-strings-and-text` | Reverse text by runes, parse and format scores with strings and strconv; diagnose byte indexing; explain bytes and runes. |
| `go-structs-and-type-declarations-practical` | `go-structs-and-type-declarations` | Model products with named types and embedding; explain embedding versus inheritance. |
| `go-pointers-and-memory-practical` | `go-pointers-and-memory` | Change accounts through pointers; diagnose a range loop that changes copies; explain values, pointers, and garbage collection. |
| `go-interfaces-practical` | `go-interfaces` | Satisfy a small interface, combine and inspect implementations; explain satisfaction and nil interfaces. |
| `go-error-handling-practical` | `go-error-handling` | Parse configuration with sentinel and typed errors; wrap and inspect them; explain when to panic. |
| `go-generics-practical` | `go-generics` | Write constrained generic functions and a set with a generic method; explain when generics fit. |
| `go-concurrency-practical` | `go-concurrency` | Run bounded, cancellable work and stream values; explain synchronization and cancellation. |
| `go-iterators-practical` | `go-iterators` | Write and compose `iter.Seq` and `iter.Seq2` iterators; explain the protocol. |
| `go-reflection-practical` | `go-reflection` | Validate structs from their tags with reflect; explain reflection's costs. |
| `go-formatted-io-practical` | `go-formatted-io` | Format money with a Stringer and an aligned table; explain fmt's verbs. |
| `go-files-and-io-practical` | `go-files-and-io` | Count from any io.Reader, read and concatenate files; diagnose a missing-file check; explain readers and writers. |
| `go-time-practical` | `go-time` | Parse, format, and compare appointment slots across a daylight-saving change; explain layouts and calendar arithmetic. |
| `go-json-practical` | `go-json` | Encode and decode with `encoding/json/v2`, rejecting unknown members; explain its defaults and errors. |
| `go-http-practical` | `go-http` | Serve and fetch notes with net/http, tested with httptest; explain handlers, bodies, and timeouts. |
| `go-toolchain-practical` | `go-toolchain` | Repair a supplied module with go vet, gofmt, and go test; explain what each tool checks. |
| `go-testing-practical` | `go-testing` | Write table-driven tests and an example for a supplied function, then use the failures to fix it. |

Version 1.0.1 of `go-control-flow-practical` and `go-error-handling-practical`
applies the pilot review's notes: the stop check in `SumUntil` comes first,
and an empty key is a syntax error. Version 1.0.1 of
`go-formatted-io-practical` names the `Line` value its explanation question
formats, so the expected `%#v` answer is defined. Each 1.0.0 is unchanged.

Version 1.1.0 of seven definitions maps the objectives their competencies
gain in taxonomy 1.1.0 (FEATURE-035, Q-072), and each 1.0.0 is unchanged:

- `go-declarations-and-scope-practical`: bit flags with `1 << iota`, an
  untyped constant, numeric conversions, and a type whose zero value is ready
  to use, judged on the reasoning dimension.
- `go-arrays-slices-maps-practical`: sorted keys and merging with the `maps`
  package, and the built-in functions `min`, `max`, and `clear`.
- `go-interfaces-practical`: a debugging task on a value whose method set
  lacks a pointer-receiver method.
- `go-generics-practical`: sorting with `cmp.Compare` and `cmp.Or`.
- `go-concurrency-practical`: shared counts under `sync.Mutex`, and
  initialization with `sync.Once`.
- `go-testing-practical`: `t.Errorf` for table cases and `t.Fatalf` for a
  precondition.
- `go-toolchain-practical`: a build that the `go` line in `go.mod` rejects,
  and reading a `go.mod` file's directives.

Each definition requires independent work (A0 or A1) and a passing `go test`
verification to pass, and keeps the learner's explanation as separate
evidence, as Q-003 requires for independence. None sets a proficiency level:
one passing attempt is one independent demonstration. No hidden test suite
ships; `go test` runs the learner's own tests, whose coverage of the listed
cases is judged by reading them.

A shipped definition is `review_required` until the maintainer reviews it in
its pull request, and `draft` afterwards, with the reviewer named in
`provenance` (Q-006, Q-023). The maintainer approved the pilot on 2026-12-11
([review notes](reviews/go-assessment-pilot-1.0.0.md)), so a learner can import,
validate, publish, and start each pilot definition. The maintainer approved
the FEATURE-028 definitions and the 1.0.1 revisions together on 2026-12-14
(Q-054; [review notes](reviews/go-assessments-1.0.0.md)), and the FEATURE-035
definitions and 1.1.0 revisions in their pull request on 2026-12-16 (Q-073;
[review notes](reviews/go-assessments-1.1.0.md)), so every shipped
definition is a `draft`. `apprentice assessment catalog` shows each
definition's lifecycle. Definitions declare `license` `CC-BY-4.0` and an
`attribution`; these schema fields are optional for other definitions
(Q-025).

## Example typed workflow

The complete synthetic definition and lifecycle fixtures live in
`tests/unit/test_assessment.py`. A caller first creates an `Assessment` whose
plan contains explicit tasks, evidence requirements, verification
requirements, rubric, and pass criteria; saves it; validates its competency
references against a local profile; publishes it; starts an instance; then
records learner and verifier evidence. The following illustrates a
verification record only; constructing this object does not run a test:

```python
VerificationResult(
    verification_id="verify-unit-tests-01",
    requirement_id="run-tests",
    method="tests",
    verifier_id="approved-local-verifier",
    toolchain="go test",
    toolchain_version="go1.27.3",
    input_references=("workspace/main.go",),
    environment="caller-provided execution environment",
    status=VerificationStatus.PASSED,
    diagnostics="",
    occurred_at="2026-12-07T00:15:00Z",
    exit_status=0,
    timed_out=False,
    resource_limited=False,
    reproducible=None,
    evidence_ids=(),
    limitations=("The assessment engine did not execute this verifier.",),
)
```

After evidence has been recorded, `evaluate_attempt` consumes criterion
findings and returns an `AssessmentResult` such as:

```text
outcome: additional_evidence_required
criterion implementation: demonstrated (evidence: evidence-source-01)
verification run-tests: not_run
confidence: moderate
limitations: required verification was not completed successfully
```

This is a report shape, not a claim that the example check ran. A `passed`
assessment outcome means only that the plan's explicit criteria and pass
conditions were met using the supplied records; it is not competency mastery.

## Known limitations

- Only `go test` runs in the sandbox; there is no compiler, static-analysis, or course-provided test-suite integration.
- Rootless Docker is not supported by the sandbox.
- Verification results are caller-supplied records; verifier identity is not authenticated.
- Each Go competency has one shipped assessment, so a second independent demonstration (Q-003) needs another task from elsewhere.
- The sandbox does not run `go vet`, `gofmt`, or the race detector; the toolchain and concurrency assessments judge those by reading (Q-055, Q-057). The toolchain assessment's command transcript is learner-recorded `other` evidence, marked unverified.
- The Test Evaluator sees recorded results only, never learner code (Q-040).
- Only the Test Evaluator drafts findings from the CLI; findings a person enters directly still need the typed API.
- Accepted AI-drafted findings do not become competency evidence (Q-041).
- A `go test` result entered from the CLI is read from a learner-run output file; OpenApprentice does not confirm which code was tested.
- Language versions can be recorded but are not checked against the Language Knowledge Model automatically.
- Human reviewer IDs are labels; there is no identity or authorization service.
- Result confidence is categorical and is not a probability.
- Retention, decay, spaced repetition, and adaptive scheduling are excluded.
