# ADR 0017: Local competency evidence and student profile

## Status

Accepted for the scoped Section 11 implementation by the maintainer on
2026-12-08. This decision does not approve a shipped competency taxonomy or
AI-assisted evaluation. Mastery evidence thresholds are decided separately in
the AI specification (question Q-003).

## Context

Sections 8–10 provide versioned language knowledge, stable curriculum
objectives, and refresher/migration planning, but no assignment evidence
producer, assessment system, or learner competency history exists. The
charter requires local-first, evidence-based records, separation of assisted
and independent work, and preservation of historical interpretations.

## Options considered

1. Keep learner competency data in one schema-versioned local JSON record,
   with append-oriented evidence/evaluation entries and typed interfaces.
2. Introduce a database server or hosted student service.
3. Infer learner competency from curriculum completion, refresher familiarity,
   or migration task status.

## Decision

Implement a typed competency taxonomy and evidence/evaluation contracts,
persisted separately from existing student preference YAML and shared course
data under `.apprentice/competency/`. Reuse Section 8 knowledge entity IDs,
Section 9 objective IDs, Section 10 history references, and existing atomic
local writes. Preserve assistance disclosures, explicit provenance,
uncertainty, and historical evaluations. Keep deterministic analysis
advisory; do not generate or verify assessment results and do not integrate
AI analysis in this section.

## Consequences

- The model works offline and needs no new runtime dependency or account.
- Initial typed contracts must be reviewed before future sections depend on
  their stable public shape.
- Assignment and assessment subsystems remain necessary to populate useful
  evidence; no Go competency bundle is inferred from incomplete knowledge.
- Import supports only the current schema until an explicit migration is
  designed. Profile deletion does not remove independent exports or backups.
- Current analysis thresholds are transparent policy defaults, not validated
  educational measurements.

## Human approval

Maintainers and a privacy reviewer should review the data contract, export
defaults, deletion behavior, and initial evidence thresholds before release.
