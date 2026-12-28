# Curriculum generation and management

## Status and boundaries

Section 9 provides a local, deterministic curriculum proposal mechanism. It
does not teach, assess, grade, infer student competency, call AI providers,
collect student data, or publish to a remote service. Generated objectives
are proposals, not validated instructional content. In particular, the
generator's generic wording and classification need human educational review.

The Go proposal targets **only go1.27**. Its coverage is limited to the
entities and evidence in the checked-in Language Knowledge Model (LKM); it
does not establish coverage of all Go language rules or library APIs. See
[Language Knowledge Model](LANGUAGE_KNOWLEDGE.md) for the source model and
its limitations. Three revisions are bundled. Each ships a project approval
record (see
[Project approval of bundled revisions](#project-approval-of-bundled-revisions)).

- **0.1.0** is the generated proposal. It has no license in its file; the
  repository's CC BY 4.0 statement covers it. The maintainer approved it on
  2026-12-10 with notes for the next revision
  ([review](reviews/go-go1-27-curriculum-0.1.0.md)).
- **0.2.0** applies those notes. It is CC-BY-4.0 and was approved on
  2026-12-15 ([review](reviews/go-go1-27-curriculum-0.2.0.md)). Compared with
  0.1.0:
  - its outcomes are plain and observable;
  - it declares 62 justified prerequisites;
  - it uses beginner, intermediate, and advanced levels;
  - it requires `fmt` and `errors`;
  - its specialization paths hold every related objective.

  It keeps the same 56 objective IDs (Q-058), so competency taxonomy 1.0.0
  and the shipped assessments apply to it unchanged.
- **0.3.0** adds an objective for each of the 16 entities in knowledge
  metadata 1.4.0 and carries a snapshot of that model. It was approved on
  2026-12-16 ([review](reviews/go-knowledge-entities-1.4.0.md)). Compared with
  0.2.0:
  - the 56 objectives keep their IDs and authored fields, and only their
    knowledge references are refreshed;
  - 33 new justified prerequisites bring the total to 95;
  - interface satisfaction now requires method sets;
  - the core path still leaves out every standard-library package except
    `fmt` and `errors`.

  Competency taxonomy 1.1.0 maps it. As the latest revision, 0.3.0 is what
  commands use when no version is given. A locally generated revision
  continues from it as 0.3.1. Local generation only increments the patch
  number, so it never produces a bundled version.

## Domain and interchange

`open_apprentice.curriculum.models` defines a curriculum, stable learning
objectives, topics, modules, shared learning paths, and explicit relationships.
Objectives carry observable outcome wording, target level, dimension,
importance, language-specific/shared/ecosystem/tooling classification, exact
knowledge entity and evidence identifiers, assertion and version states, and
mandatory prerequisite IDs. A module groups topics and objectives; paths
reference shared modules and objectives rather than copying content.

The package uses JSON and `schemas/curriculum.schema.json`, schema version 1.
Unsupported schema versions and unknown top-level properties are rejected;
extension values are data, never executable instructions. IDs are stable
within a curriculum, and curriculum versions are independent of language
versions and LKM schema or metadata versions. Compatibility is exact, not a
range inferred from a newer release. No automatic schema migration is
implemented.

`CurriculumStore` exposes `list()` and `get(id, version)` for future consumers;
returned typed objects expose metadata, objectives, relationships, paths,
evidence references, and status. This interface is not a competency profile
or assessment API.

## Proficiency and objective standards

Curriculum target levels are **foundation** (recognition), **beginner**
(basic working programs), **intermediate** (practical application),
**advanced** (complex features and trade-offs), and **professional**
(engineering judgment, maintainability, and reliability). These are goals,
not certifications or evidence that a learner has reached a level.

Write outcomes as observable, specific actions, reference the relevant LKM
entities, avoid combining unrelated skills, and prefer independently
assessable capabilities. Do not equate language-specific mechanisms merely
because they map to a shared programming concept. The generated wording is
a conservative template based on entity type, not a complete objective-writing
or educational-quality validator. Since FEATURE-031 the templates use no
internal jargon, write capitalized names in lower case and type names in the
plural ("Declare and use arrays in Go code"), and keep code identifiers such as
`gofmt` as they are. Without a per-entity phrasing they cannot cover every
name: for Go they still produce "Use go command" and "error interfaces"
(Q-063). The bundled revisions keep their own approved wording. The generator assigns the requested level
to its objectives; it does **not** infer a pedagogically sound depth or
filter content by level. Human reviewers must check appropriateness.

Supported generation context values are `learn_from_scratch`,
`language_refresher`, `version_upgrade`, `proficiency_assessment`,
`targeted_competency_improvement`, and `advanced_study`. They are curriculum
contexts only. Except for version-upgrade filtering, these values label a
request and do not yet change the selected material. No individual gaps or
student history are used. Version-upgrade generation requires a source
version and uses recorded LKM changes; changes not representable at the
target version are reported as gaps, not silently treated as covered.

## Generation, sequencing and validation

`generate_curriculum(knowledge, request)` checks the requested language and
exact version, filters supported entity states and source-backed assertions,
groups entities by kind, builds shared paths, and records the model fingerprint
and known gaps. Included/excluded category filters match LKM category or entity
kind. A supplied study-time value is recorded but not used to invent effort
estimates. No network or AI access is required.

Only documented, observed, or behaviorally verified LKM assertions with
recognized evidence are included, and inferred assertions that cite
secondary-source evidence, such as a security or design reference that the
language's own documentation does not cover (C-014). An inferred assertion
backed only by official documentation, and an AI interpretation, are not
included. Each objective's knowledge reference keeps the entity's assertion
status and evidence, so a curriculum distinguishes verified language facts
from secondary-source teaching. Unknown and removed version states are not
treated as available. An LKM technical dependency is not automatically a
teaching prerequisite: its identifier is retained as unresolved for review.
An explicitly version-scoped, evidence-backed LKM learning-sequence
`requires` or `depends_on` edge becomes a mandatory curriculum relationship.
Paths include mandatory prerequisite closure, and prerequisite ordering is
topological. Cycles cause an explicit error. Other relationship types and
unsupported or missing sequencing decisions require review.

Structural validation checks schema, duplicate IDs, references, topic/module
membership, required/optional partitions, prerequisites, and cycles.
Knowledge validation checks language/version, knowledge and evidence
references, assertion and version states, unreachable objectives, path
prerequisites, and coverage against eligible entities in the declared
categories and version. A report contains `invalid`, `incomplete`, `valid`,
or `valid_with_warnings` plus individual errors, warnings, entity IDs, the
eligible-entity denominator, and unknown-version exclusions. This denominator
is **not** the size of the language. It does not evaluate factual correctness
of prose, pedagogical suitability, duplicate skills, all conflict conditions,
or whether a curriculum achieves professional readiness. A human must review
warnings and inspect knowledge evidence.

## Revisions, provenance and review

Each revision records the LKM schema version, language metadata version,
and SHA-256 fingerprint of canonical, sorted JSON. The exact LKM snapshot is
archived locally under `.apprentice/curricula/knowledge-snapshots/`; the
bundled Go proposal has its own packaged snapshot. This is a curriculum
snapshot identity, **not** a new LKM revision number. Generated revisions use
new patch versions and link to their prior version; no existing revision is
overwritten. A comparison reports changed objective, module, path, and
relationship IDs. The impact report compares the archived snapshot with the
current LKM for referenced entities, evidence, and relationships and reports
affected objectives, modules, and paths. It is advisory and does not rewrite
or republish a curriculum.

The local lifecycle is `draft`/`generated` → `under_review` → `approved` →
`published` → `deprecated`/`archived`. A reviewer can reject a proposal under
review back to `generated`; comments and decisions are append-only local
events. Each event binds the revision's content digest, local reviewer ID,
comment, time, and, for approval, the validation report. Modified content after
review is rejected by the store. A reviewer ID is a local identifier, **not**
authenticated identity or proof of human consent. Local files are not a
tamper-proof governance system. Concurrent writers and operating-system-level
access control are not coordinated by this release.

Approval requires review and no validation errors; warnings remain visible to
the reviewer. Publication requires an explicit license and approval. Published
means approved for distribution, not transmitted or hosted. Consequential CLI
actions require interactive confirmation or `--yes`. A later change must use
a new revision. Actual organizational review and licensing governance remain
outside this local workflow.

## Project approval of bundled revisions

The project approves a bundled revision with a separate packaged record under
`src/open_apprentice/curricula/approvals/`, validated by
`schemas/curriculum-approval.schema.json` (ADR 0024). The record names the
curriculum id and version, the revision's content digest, and the review:
status `approved`, reviewer, date, and method. The maintainer adds it only
after reviewing the revision in its pull request; the reviewer is the
maintainer's GitHub handle. The curriculum file itself never changes, because
local review events bind its content digest. A shipped approval record is
never removed or changed.

With no local review events, a project-approved revision's status is
`approved`, so `apprentice learning plan` can use it. If the learner already
has a local review history for that revision, the local history governs
exactly as before. Local events recorded after a project approval continue
from `approved`. Publication still requires an explicit license in the file.

A record that fails its schema, names no bundled revision, duplicates
another, or carries a different digest is a packaging error, and the
curriculum store refuses to load. `curriculum show` prints the project
approval, and `curriculum history` prints a JSON object with
`project_approval` (including `applies`, which is false when a local history
governs) and `local_events`. The record is reviewed through a pull request;
it is not an authenticated signature. Imported packages never receive a
project approval.

### Curricula from installed content packages

An installed [content package](CONTENT_PACKAGES.md) can add curricula, their
knowledge snapshots, and approval records in the same format (ADR 0026). A
package's record counts when its digest matches, so the curriculum is
`approved` as with a project approval. `curriculum show` labels it as the
package's approval, naming the package, and never as a project approval.
`curriculum history` adds the package label as `source` (Q-076).
`curriculum show` also prints each revision's source: `bundled`, `local`, or
the package label.

## Import, export, and privacy

Export writes one inspectable JSON package including the curriculum, review
history, and its exact fingerprinted LKM snapshot. It refuses to overwrite a
file. Import accepts an existing non-symlink JSON file up to 5 MiB, validates
the schema, references, and snapshot fingerprint, preserves the source file,
and stores a new local **draft**. Imported review history is retained as
untrusted metadata and never confers local approval. Unsupported snapshots or
invalid structures are rejected. No imported commands, links, or instructions
are executed.

Package text is untrusted and may contain private information or unsuitable
claims. There is no automatic secret or personal-data detection: authors and
reviewers must not place credentials or student records in curricula, comments,
extensions, or shared exports. This subsystem adds no telemetry. The license
for original curriculum material must be explicitly provided; LKM source
attribution and source-license limitations are retained in the snapshot.
Public availability is not permission to republish third-party material.

## CLI

All commands use an initialized local environment and support `--path`.

```text
apprentice curriculum list
apprentice curriculum show ID [--version REVISION]
apprentice curriculum generate --language go --language-version go1.27
apprentice curriculum validate ID [--version REVISION]
apprentice curriculum completeness ID [--version REVISION]
apprentice curriculum objectives ID [--version REVISION]
apprentice curriculum paths ID [--version REVISION]
apprentice curriculum impact ID [--version REVISION]
apprentice curriculum diff ID REVISION_A REVISION_B
apprentice curriculum history ID [--version REVISION]
apprentice curriculum review ID --reviewer LOCAL_ID --comment TEXT
apprentice curriculum approve ID --reviewer LOCAL_ID --comment TEXT --yes
apprentice curriculum reject ID --reviewer LOCAL_ID --comment TEXT --yes
apprentice curriculum publish ID --reviewer LOCAL_ID --comment TEXT --yes
apprentice curriculum deprecate ID --reviewer LOCAL_ID --comment TEXT --yes
apprentice curriculum archive ID --reviewer LOCAL_ID --comment TEXT --yes
apprentice curriculum export ID PATH [--version REVISION]
apprentice curriculum import PATH
```

`generate` also accepts `--level`, `--mode`, `--from-version`,
`--include-category`, `--exclude-category`, `--audience`,
`--study-time-minutes`, `--license`, and `--attribution`. Consult command help
for exact values. If no version is supplied, generation chooses the final
declared current version; it never infers applicability to other versions.
The `review`, `approve`, and related commands operate on the latest revision
unless `--version` is supplied.

## Go proposal coverage

The latest bundled revision, 0.3.0, contains 72 objectives mapped one-to-one
to the 72 known Go 1.27 LKM entities of metadata 1.4.0. They are grouped into
six modules: shared concepts, language mechanics/semantics, types, language
features, standard library, and toolchain.
It has six paths, including shared core and concept-focused alternatives.
Referenced evidence is limited to the LKM's official specification and
documentation records; their source retrieval timestamps and hashes are
missing. 0.1.0 and 0.2.0 snapshot metadata 1.0.0, which has no examples.
0.3.0 snapshots 1.4.0, which has one verified example per entity, per-version
history, and technical relationships. No entity is marked behaviorally
verified. Package overviews are not full API knowledge.

The current model, metadata 1.5.0, adds 34 standard-library member (API)
entities that have no objectives (Q-090, FEATURE-041). 0.3.0 still validates
against its 1.4.0 snapshot, but `curriculum validate` and `curriculum
approve` check the current model, so they report 0.3.0 as `incomplete` and
list the 34 API entities as missing; `incomplete` does not block approval.
A curriculum generated from the current model gets one objective per entity,
106 in all, with the API members in the standard-library module, for its
reviewer to keep or remove.

Entire grammar coverage, complete standard-library APIs, detailed testing and
debugging skills, synchronization patterns, performance guarantees,
historical version boundaries, and unsupported or unmodeled topics remain
gaps. Generic template outcomes do not turn those gaps into supported
instruction. The proposal requires human review and is not published.
