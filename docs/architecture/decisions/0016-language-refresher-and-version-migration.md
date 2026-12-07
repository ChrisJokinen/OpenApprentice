# ADR 0016: Language refresher and version migration planning

## Status

Accepted for the scoped Section 10 implementation requested on 2026-12-06.
This decision does not approve project rewriting, project execution, student
assessment, AI-authored knowledge, or a complete compatibility analyzer.

## Context

Sections 7–9 provide Go discovery evidence, a canonical exact-version
Language Knowledge Model, deterministic curriculum generation, and local
curriculum snapshots. No learner-history or assessment store exists, and the
Go model represents a selected subset of release history. Section 10 must add
refresher and migration planning without creating a parallel curriculum or
claiming unsupported project compatibility.

## Options considered

1. Consume typed Section 8 and Section 9 contracts, with local versioned JSON
   migration records.
2. Create a separate refresher curriculum and migration knowledge store.
3. Add AI as a required analyzer or execute project builds during planning.

## Decision

- Implement typed requests, familiarity evidence/baselines, refresher plans,
  version comparisons, deterministic impact classifications, and migration
  plans in `open_apprentice.refresher`.
- Use exact LKM versions/order, intermediate release records, original
  evidence IDs, and a model fingerprint; expose gaps instead of inferring
  absent changes.
- Reuse existing curriculum objectives and prerequisites. Generate an
  in-memory Section 9 curriculum when a refresher needs an unbundled
  proficiency level; do not silently publish it.
- Persist migration plan revisions as local immutable JSON snapshots under
  `.apprentice/migrations/`, validated with a versioned schema and atomic
  writes.
- Keep project analysis, AI explanations, source rewriting, dependency
  updates, compiler execution, and student assessment outside this
  implementation.

## Consequences

- The planner works offline and does not require an AI provider.
- Self-reported familiarity is distinguishable from assessment verification;
  no automatic mastery is inferred.
- Go migration results are bounded by the current model's representative
  release history and incomplete coverage.
- Plan tasks and completion statuses are records for human review, not
  evidence of successful builds or proficiency.
- Additional project analysis requires separate language-specific,
  deterministic, read-only capability and tests.

## Human approval

The requester authorized the scoped Section 10 implementation by providing
the implementation specification. Future project execution, code changes,
source transmission, or assessment require separate authorization and design.
