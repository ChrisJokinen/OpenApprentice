# ADR 0020: Local repository feedback and privacy controls

## Status

Accepted for the scoped Section 15 local-only implementation by the
maintainer on 2026-12-08. This decision does not approve a telemetry sender,
network submission, or a central statistics store. Aggregate sharing policy is
decided separately in the AI specification (question Q-004).

## Context

The charter requires local-first student records, purpose-specific opt-in,
pre-transmission aggregation, structured repository feedback, and human
review. The existing Section 4–14 implementation has no telemetry sender or
GitHub API client. Student/assignment/assessment data are stored in separate
local stores, and the proposed architecture diagram previously showed those
records flowing to a telemetry aggregation component.

The project has not approved a telemetry destination, an independent cohort
accounting method, or an external deletion policy. A local installation cannot
verify that ten observations represent ten independent learners without
tracking or importing participant identifiers.

## Options considered

1. Read student stores directly, aggregate events locally, and submit
   telemetry after consent.
2. Collect per-person observations with pseudonymous contributor keys and
   aggregate them locally.
3. Keep student stores inaccessible; accept only a strict, human-entered
   aggregate shape and locally authored feedback, with no network sender.

## Decision

Implement option 3 for this section. Feedback reports, content proposals,
privacy settings, and aggregate candidates have separate local stores under
`.apprentice/feedback/` and `.apprentice/privacy/`. The feedback and
statistics services have no dependency on student-record stores.

Use strict versioned JSON Schemas and fixed event types/fields. Aggregate
counts must partition a minimum cohort of ten, and non-zero categories and
their complements below the configured threshold are suppressed. Dimensions
and ISO-week windows are fixed by event type; repeated scopes are rejected.
Contributor independence is explicitly human-attested and is not presented as
verified anonymity. The configured threshold can be increased, not lowered.

Consent is stored locally, defaults off, and is split by purpose. Consent
withdrawal blocks future eligibility but retains locally stored candidates
until the user explicitly clears them. There is no network destination,
sender, automatic retry, GitHub integration, or external submission in this
implementation. Feedback and content proposals require local privacy checks,
complete-payload review, and explicit approval before local export. Exports
are not submissions and do not change authoritative content.

## Consequences

- Student records cannot be queried by the Section 15 stores, and no
  individual learning events are emitted.
- Statistics depend on manual, human-attested aggregate counts; the
  application cannot verify their provenance or contributor independence.
- Thresholding, fixed dimensions, and broad time windows reduce some risks but
  do not guarantee anonymity. Differential privacy is not implemented.
- Feedback prose remains potentially sensitive even after known-pattern
  validation; human review is mandatory.
- Users can prepare local reports and proposals without telemetry consent.
- Any future sender requires an approved destination, reviewed consent and
  cohort policy, explicit network controls, security/privacy review, and tests
  proving the actual transmission boundary.

## Human approval

Maintainers, a privacy reviewer, a security reviewer, and an education
reviewer should confirm event definitions, cohort policy, report workflow,
retention, consent wording, and any future destination before release.
