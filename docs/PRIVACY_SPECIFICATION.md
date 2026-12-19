# Repository feedback, learning statistics, and privacy

## Status and scope

The Section 15 implementation is local-only. It provides structured feedback
drafts, content-improvement proposals, manually entered aggregate statistics,
purpose-specific local consent, privacy inspection, preview, export, and
deletion. It does **not** implement a network sender, background upload, GitHub
API integration, or automatic issue creation. See
[the data-flow assessment](DATA_FLOW.md) for the pre-implementation inventory
and external call paths.

The design follows the local-first charter and the proposed
[ADR 0020](architecture/decisions/0020-local-feedback-and-privacy-controls.md).
Human maintainer, privacy, security, and education review is still required.

## Two independent data loops

### Private student learning loop

Student preferences and profiles, competencies, assessments, submissions,
assignment interactions, hints, recommendations, retention history, and
learning records remain in their existing `.apprentice/` stores. Section 15
does not enumerate, read, copy, or export those stores to build feedback or
statistics. The privacy inspection inventory identifies their locations and
classifications without showing their contents.

### Framework improvement loop

Framework feedback is authored as a local report. Aggregate statistics are
entered as already-aggregated cohort counts with fixed categories. Content
correction proposals are local, evidence-referenced drafts. Each has a
separate storage path under `.apprentice/feedback/`. User inspection and
approval precede a local export. No code path sends these records to GitHub,
an analytics service, a provider, or any other destination.

An aggregate can highlight an area for investigation; it is not proof that a
lesson, assignment, language feature, or assessment is defective. Educational
changes require human review and are never applied automatically.

## Data classification and governance

| Class | Examples | Storage and permitted use | Sharing |
| --- | --- | --- | --- |
| A — Public framework information | Source, schemas, public curriculum identifiers, language knowledge | Tracked repository/package data under applicable licensing and review | Public distribution under existing project governance |
| B — Local operational information | CLI logs, local configuration, broad tool versions, consent settings, local curriculum review metadata | Local environment and owning subsystem; logs are bounded and omit payloads | No automatic sharing; explicit user-controlled export only |
| C — Private student information | Profiles, submissions, conversations, assessment results, competencies, histories, individual statistics | Existing student-local stores; Section 15 has no access to their contents | Never framework telemetry or repository feedback |
| D — Potentially sensitive derived information | Individual difficulty observations, unique learning sequences, rare combinations, small cohorts, detailed timestamps | Private/local unless sufficiently aggregated and reviewed | Never exported as an individual event; unknown or small cohorts are suppressed |
| E — Approved aggregate framework feedback | A cohort aggregate approved under a separately reviewed sharing policy | Produced only by `statistics export` after the data owner approves it; never transmitted | No automatic transmission is implemented. An export is not a claim of anonymity, and submitting it is a manual step. |

Feedback prose, content proposals, curriculum reviewer identifiers/comments,
and aggregate candidates are treated as Class D while local, even when they
refer only to public content. Moving them through a deterministic
validator does not reclassify them. Human approval authorizes that specific
document for local export; it does not prove that the text is anonymous.

## Feedback reports and lifecycle

`apprentice feedback create` records a report locally. Categories include
framework defects, CLI usability, documentation, language-knowledge
corrections, curriculum, lessons, assignments, assessments, instruction,
feature requests, and privacy/security concerns. Reports may contain a
description, expected/actual behavior, reproduction steps, public identifiers,
language version, and a small allowlist of broad diagnostic fields. Source
code, submissions, conversations, profiles, credentials, environment
variables, machine IDs, and arbitrary diagnostic blobs have no report fields.

Reports are locally stored under `.apprentice/feedback/reports/` with an
append-only status history. The supported sequence is draft → privacy
validation → user review → explicit approval → local export. A user may record
that a public issue was subsequently submitted or reviewed; this only updates
local status metadata and does not contact the destination. Reports may be
edited before approval or deleted locally.

Privacy validation rejects schema-unknown fields and flags known patterns for
email addresses, credentials, learner identifier labels, and machine paths.
Free-form text still requires human review: pattern checks cannot reliably
detect names, source code, unique circumstances, or every indirect identifier.
Approval and export each show the full report and require an explicit
confirmation. Export refuses to overwrite an existing file and never submits
it.

Repository issue templates remain available for manual contribution. They
warn against private information but do not guarantee safe content. GitHub
Issues are public framework feedback, not student records; the submitting
account is associated with a public issue. OpenApprentice does not create
issues or pull requests and cannot recall information a user has already
submitted.

## Curriculum, assignment, assessment, and knowledge proposals

`apprentice feedback proposal create` creates a local structured proposal.
Knowledge corrections must identify the language and version, affected
knowledge ID, current knowledge version, supporting evidence, and one or more
HTTPS authoritative sources. Evidence labels distinguish `verified_fact` from
`interpretation`; an AI interpretation is not promoted to a verified fact.

Curriculum, assignment, and assessment proposals identify a public curriculum
revision and objective and record the suspected problem, proposed change,
evidence, expected benefit, potential consequences, and validation
requirements. `proposal validate`, `proposal approve`, and `proposal export`
provide local privacy checks and human review. No command modifies packaged
language knowledge, curricula, assignments, rubrics, or assessments.
Official sources, current knowledge snapshots, affected content, and
educational consequences still require human verification. Statistics may
motivate a proposal but never rewrite authoritative content.

Proposals are stored under `.apprentice/feedback/proposals/`. Their free-form
content remains Class D until reviewed. A successful export is a file only;
there is no automatic repository submission or publication workflow.

## Aggregate statistics and suppression

The statistics command accepts only a fixed event type, public identifiers,
one broad ISO week (`YYYY-Www`), a cohort size, and a complete map of
predefined outcome categories. It rejects student identifiers, unknown
dimensions/categories, arbitrary text, invalid category partitions, and
unapproved event types through strict schemas and typed validation.

The initial minimum cohort size is 10. Users may raise it, but not lower it
below 10 or below a previously selected value. A statistic is discarded rather
than stored when the cohort or any non-zero category/complement is below the
threshold. There is one fixed dimension set per event type, one record per
event type, public content identifier, and ISO week, regardless of curriculum,
language version, or framework version, and no arbitrary date-range queries.
This intentionally blocks common overlapping subgroups and limits repeated
subtraction queries. Reports show counts without percentages or inferred
quality scores.

Counts are entered as already-aggregated data and the CLI requires the user to
attest that they represent distinct contributors. OpenApprentice cannot verify
independence, completeness, cohort membership, or the user's attestation. The
threshold is a conservative suppression rule, **not an anonymity guarantee**.
Unusual language/version and content combinations may still be identifying,
so no automatic transfer is enabled; a manual export is the data owner's
decision. Differential privacy is not implemented and no
noise is added.

The local record includes an internal random record ID and creation time. The
previewed transfer-shaped payload excludes both, uses only the ISO week as its
time value, includes a non-unique purpose/notice consent reference, and has no
stable machine or learner identifier. It is schema-validated before display.
The exact preview is still a candidate, not an available network request.

## Manual aggregate export

`apprentice statistics export FILE [--yes]` writes the locally recorded
aggregates that clear the current minimum cohort size to a file the data owner
can submit by hand as a GitHub issue or pull request. It sends nothing.

- Only aggregates that are not suppressed under the current minimum cohort
  size are included, so raising the threshold after recording leaves earlier
  aggregates out. Each item uses the aggregate-payload format: no aggregate ID
  and no creation time.
- The document has `schema_version`, `export_type`, `framework_version`,
  `submission` (`manual_issue_or_pull_request`), `provenance`
  (`human_entered_aggregate_counts`), and `aggregates`. It holds no export
  time and no identifiers.
- The `learning_statistics` purpose consent must be enabled. The telemetry
  master switch is not required, because nothing is transmitted.
- The command prints the whole document and asks the data owner to confirm
  before writing. Outside a terminal it needs `--yes`; without it, nothing is
  written. If consent, the threshold, or the stored aggregates change before
  the write, it refuses and asks for a new run instead of writing what was
  shown.
- It refuses when no aggregate is eligible and when the destination file or
  a symbolic link already exists there; it never overwrites. A missing parent
  folder is created. A destination that cannot be written gives
  `Could not write export: <path>`.
- Each export writes a local log entry under
  `.apprentice/feedback/aggregate-exports/` with the export ID, time,
  destination, and aggregate count. If that entry cannot be written, the new
  export file is removed and the command says so. The entry is listed by
  `privacy inspect`;
  the destination path may reveal local account names, and
  `privacy clear-pending` does not delete it.

An export is not a claim of anonymity. The minimum cohort size is a
suppression rule, and the data owner remains responsible for what they submit.

## Consent and transmission boundary

Telemetry is disabled by default. The local settings file
`.apprentice/privacy/settings.json` stores a master telemetry switch, separate
purpose choices for framework diagnostics, curriculum feedback, aggregate
learning statistics, language knowledge, and feature usage, a consent history,
and the minimum cohort threshold. Consent changes are explicit, purpose
specific, locally inspectable, and revocable. Feature-usage statistics are not
currently collected even if that purpose is enabled.

Enabling consent does not create a sender. `privacy preview` always reports
`transmission_available: false`, `will_transmit: false`, and identifies the
missing destination/sender. There are no background reports, network retries,
GitHub API requests, or uploads. Public documentation retrieval
(`language discover --network`) and explicit provider invocation are separate
existing capabilities, not telemetry; see [DATA_FLOW.md](DATA_FLOW.md).

On consent withdrawal, future previews are blocked. Existing locally retained
aggregate candidates remain on disk but cannot be transmitted (there is no
sender); `privacy clear-pending` deletes them independently. Feedback drafts,
content proposals, and student records are not deleted by consent changes.
Consent cannot recall information already exported or submitted outside the
application.

## Inspection, export, deletion, and retention

```text
apprentice privacy status
apprentice privacy inspect
apprentice privacy settings
apprentice privacy settings --purpose learning_statistics --enable
apprentice privacy telemetry enable|disable
apprentice privacy pending
apprentice privacy preview [AGGREGATE_ID]
apprentice privacy clear-pending
apprentice privacy export DESTINATION.json

apprentice feedback list|create|show|edit|validate|approve|export|delete
apprentice feedback proposal list|create|show|edit|validate|approve|export|delete
apprentice statistics summary|language|curriculum|assignments|assessments
apprentice statistics record ...
apprentice statistics export FILE [--yes]
```

`privacy inspect` reports locations, counts, classifications, sharing status,
configured external destinations, and locally recorded external submission
references without reading private student contents. `privacy preview` prints
the exact allowlisted payload and
transmission blockers. `privacy export` includes privacy settings and aggregate
candidates only; per-report and per-proposal exports are separate and do not
include student records.

| Data | Retention and deletion |
| --- | --- |
| Student records | Existing subsystem policies and explicit store-level controls; Section 15 does not change or delete them. No single global student-record retention period is established by this feature. |
| Migration backups | Retained in `.apprentice/backups/` until the learner deletes them; never deleted automatically, including when the original record is deleted. |
| Operational logs | Existing bounded rotation: 1 MB per file and up to three backups, local only. |
| Aggregate statistics/candidates | Retained locally until `privacy clear-pending`; there is no automatic expiry. |
| Feedback drafts and content proposals | Retained locally until individually deleted or their containing environment is removed. |
| Consent settings/history | Retained locally until the user removes the settings file or environment; revocation is appended and does not clear unrelated data. |
| Submission status metadata | Retained in the local report until that report is deleted. |
| Public issues or external exports | Outside OpenApprentice's control after sharing. Local deletion does not delete external copies. |

## Examples

These are synthetic and contain no learner data.

### 1. Locally recorded assignment feedback

```text
apprentice feedback create --category assignment_issue \
  --component assignments --public-reference go-basics:arrays \
  --description "The public instructions omit the stated prerequisite." \
  --expected "The prerequisite is listed before the exercise."
```

This creates only `.apprentice/feedback/reports/<id>.json`; it is not a
student attempt and is not sent.

### 2. Aggregate language-feature difficulty

For a synthetic twenty-person cohort, split evenly across two categories:

```text
apprentice statistics record --type language_feature_difficulty \
  --week 2026-W48 --cohort-size 20 --language-id go \
  --language-version go1.27 --content-id feature-generics \
  --confirm-independent-contributors \
  --count syntax=10 --count semantics=10 --count types=0 \
  --count standard_library=0 --count concurrency=0 --count tooling=0 \
  --count version_migration=0
```

The user supplies an aggregate rather than individual events. The contributor
count is attested, not verified; the statistic remains local.

### 3. Report reviewed before export

```text
apprentice feedback validate <feedback-id>
apprentice feedback show <feedback-id>
apprentice feedback approve <feedback-id>
apprentice feedback export <feedback-id> ./reviewed-feedback.json
```

The full report is displayed before approval and again before export. The
result is a local JSON file; a separate manual action is required to submit it.

### 4. Suppressed small cohort

For an assignment cohort of nine, the recorder returns a suppression error
and does not save the event. A cohort of twenty with category counts `19` and
`1` is also discarded because one category and its complement are below the
threshold. No suppressed count is printed as an aggregate statistic.

### 5. Curriculum improvement proposal

```text
apprentice feedback proposal create --type curriculum_improvement \
  --affected-id objective-arrays --curriculum-id go-basics \
  --curriculum-version 1.0.0 --objective-id objective-arrays \
  --problem "The objective has no example of slice bounds." \
  --proposed-change "Add a reviewed bounds-checking example." \
  --expected-benefit "Learners can connect indexing syntax to runtime behavior." \
  --potential-consequences "An example may require a new prerequisite." \
  --validation-requirements "Review against the current Go specification." \
  --evidence verified_fact=https://go.dev/ref/spec
```

The proposal remains a local draft; it does not change the curriculum.

### 6. Exact privacy preview

The following is a synthetic preview shape. Values are illustrative:

```json
{
  "transmission_available": false,
  "will_transmit": false,
  "consent_and_threshold_eligible": false,
  "blocking_reasons": [
    "Telemetry master switch is disabled.",
    "Purpose consent for learning_statistics is disabled.",
    "No external telemetry destination or sender is configured."
  ],
  "payload": {
    "schema_version": 1,
    "event_type": "language_feature_difficulty",
    "purpose": "learning_statistics",
    "framework_version": "0.1.0",
    "language_id": "go",
    "language_version": "go1.27",
    "curriculum_id": null,
    "content_id": "feature-generics",
    "aggregate_category": {
      "syntax": 10,
      "semantics": 10,
      "types": 0,
      "standard_library": 0,
      "concurrency": 0,
      "tooling": 0,
      "version_migration": 0
    },
    "aggregate_count": 20,
    "time_window": "2026-W48",
    "privacy_classification": "potentially_sensitive_derived",
    "validation_status": "validated_locally",
    "consent_reference": null,
    "provenance": "human_entered_aggregate_counts",
    "contributor_count_basis": "human_attested"
  }
}
```

The stored random aggregate ID and exact local creation timestamp are not in
this payload. Even a consent-eligible payload cannot be transmitted by this
implementation.

## Migration backups

`apprentice records migrate --apply` copies every record it is about to
change to `.apprentice/backups/migration-<UTC time>/` before writing
(FEATURE-025, Q-044). These copies are private student records (class C):
they stay local, feedback never reads or transmits them, and OpenApprentice
never deletes them. Deleting a record elsewhere, such as the competency
profile, does not delete its copies in a backup; the learner deletes a
backup folder when it is no longer needed. `privacy inspect` lists the
backups.

## Limitations

- Cohort counts are human supplied and not independently verified. This is
  not automated aggregation over learner records.
- Thresholding and schema allowlists reduce exposure but do not guarantee
  anonymity or prevent every re-identification attack.
- Free-form privacy checks are deterministic pattern checks plus human review;
  they cannot detect every sensitive statement or source-code fragment.
- There is no differential privacy, remote endpoint, network submission,
  retry queue, central statistics store, identity system, or external deletion
  mechanism.
- No feedback, proposal, or aggregate automatically changes curriculum,
  language knowledge, assessment definitions, or framework code.
