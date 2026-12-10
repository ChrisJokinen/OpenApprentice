# ADR 0024: Project approval of bundled curricula

## Status

Accepted by the maintainer on 2026-12-10, from the decisions recorded as AI
specification questions Q-019, Q-020, and Q-021, for work item WORK-002. The
rule that a shipped approval record is never removed was added at
acceptance. Accepting this decision does not approve any curriculum revision;
each approval record still requires the maintainer's review.

## Context

ADR 0015 made curriculum review a local lifecycle: append-only events in the
learner's environment, each bound to the revision's content digest. It left
organization-wide approval unresolved. Q-006 has since settled it: project
content merges only through a pull request a maintainer approves, and
AI-generated content names a human reviewer (Q-018).

The bundled Go curriculum `go-go1-27-curriculum@0.1.0` is `generated`.
Adaptive learning requires an approved or published curriculum, so each
learner must approve the bundled curriculum locally before
`apprentice learning plan` works.

The project cannot approve it by editing the file. Review events record the
content digest, which covers every field except `status`. Editing a shipped
revision makes every stored review history for it fail with "Curriculum
content changed after review." A new bundled revision has a second problem:
`curriculum generate` saves local revisions under the same id with the next
patch version, so a bundled `0.1.x` revision can collide with a learner's
own.

## Decision

Record the project's approval of a bundled curriculum revision as a separate
packaged record, one JSON file per revision under
`src/open_apprentice/curricula/approvals/`, validated by
`curriculum-approval.schema.json`. A record names the curriculum id and
version, the revision's content digest, and the review: status `approved`,
reviewer, date, and method. This matches the competency taxonomy's review
block.

- The record is added only after the maintainer has reviewed the revision
  in its pull request (Q-006, Q-018, Q-021).
- The store loads records with the bundled curricula. A record that fails
  its schema, names no bundled revision, duplicates another record for the
  same revision, or carries a different digest is a packaging error, and the
  store refuses to load.
- With no local review events, a project-approved revision's effective
  status is `approved`. A local history, if one exists, governs exactly as
  before (Q-020). Local events recorded after a project approval continue
  from `approved`.
- Only bundled revisions can carry a project approval. An imported package
  is still stored as an unreviewed local draft, and its declared review
  history stays untrusted.
- `curriculum show` and `curriculum history` report the project approval
  separately from local events.

## Options considered

1. A separate approval record bound to the existing revision's digest
   (chosen).
2. A new bundled revision with the approval and license in the file. This
   needs a schema field, a store exception for shipped approved files, a
   version that local generation cannot produce, and a new taxonomy version
   to move its curriculum reference.
3. Keep approval local only. Every learner then approves project content
   themselves, which the governance answer in Q-006 makes unnecessary.

## Consequences

- The curriculum file, its digest, and the taxonomy's reference to 0.1.0 do
  not change, and no stored review history breaks.
- Once shipped, a project approval record is never removed or changed.
  Learners' local events may continue from `approved`, and removing the
  record would make those histories invalid. Withdrawing an approval needs a
  later decision, for example a deprecation record.
- The record is reviewed in a pull request; it is not an authenticated
  signature. Anyone who changes installed package files can change it, just
  as they can change the curriculum.
- Publication still requires an explicit license. The bundled Go 0.1.0 has
  none in its file, so local publication of it stays refused.
- Approval records for curricula from installed content packages are not
  covered; content-package loading (WORK-013) decides that.

## Human approval

Given by the maintainer on 2026-12-10. The design choices were made by the
maintainer the same day (Q-019 to Q-021).
