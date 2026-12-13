# ADR 0019: Deterministic adaptive learning and retention

## Status

Accepted for the scoped Section 14 implementation by the maintainer on
2026-12-08. This decision does not approve automatic difficulty adjustment,
intervention delivery, or AI-assisted adaptation.

Amended by [ADR 0025](0025-difficulty-recommendations-and-interventions.md)
on 2026-12-13: the engine may recommend a difficulty and record learner-
accepted interventions. Automatic difficulty changes and AI-assisted
adaptation remain excluded.

## Context

Sections 8–13 provide local contracts for versioned knowledge, curricula,
competency evidence, assignment attempts, and assessment outcomes. Important
limits remain: the repository has no bundled Go competency taxonomy,
assessment/assignment evidence is not a general proficiency producer, and
there is no retention assessment runner or adaptive-specific AI output
contract. The engine must preserve component ownership, avoid invented
mastery, and keep learner records local.

## Options considered

1. Derive proposed paths from existing evidence using deterministic,
   explainable rules and store adaptive history separately.
2. Add competency, curriculum, assignment, or assessment state to one new
   adaptive-owned record and treat it as authoritative.
3. Use a weighted score or AI model to infer learner ability and
   automatically reorder or skip the curriculum.

## Recommendation

Implement option 1 in `open_apprentice.adaptive_learning`. Derive
`LearningState` from approved curriculum paths and the existing competency,
assignment, and assessment contracts. Only qualifying existing competency
evaluations can establish an objective as demonstrated; assessment and
assignment data inform recommendations but cannot modify competency records.
Use categorical priorities and explicit confidence, preserve evidence
references, and make path/recommendation decisions inspectable and learner
controllable.

Persist versioned adaptive records locally and atomically under
`.apprentice/adaptive_learning/records.json`. Store path and adaptation
history, learner actions, recommendations, and retention records separately
from competency and assessment records. Use the existing atomic-write helper
and mutation lock; do not add a database, provider call, or telemetry path.

Use configurable initial retention intervals of 1, 3, 7, 14, 30 and 60 days
as experimentation defaults only. Retention outcomes remain separate from
proficiency; a failed check triggers reassessment and never removes a
historical competency evaluation.

Do not implement automatic difficulty changes, a new assignment system,
retention assessment execution, or AI recommendations until their underlying
evidence contracts and execution boundaries exist.

## Consequences

- The engine can recommend a diagnostic when mappings or evidence are
  insufficient rather than assume either ability or inability.
- Curriculum sequencing can use declared paths, mandatory prerequisites,
  optional objectives, and exact target-language/version evidence.
- Cross-language relationships remain verification hypotheses; target
  proficiency is never copied.
- Adaptation remains local, auditable, and reversible through preserved
  history, but local files are not a tamper-proof governance system.
- No empirical claim is made for default retention intervals or categorical
  recommendation priorities.
- A bundled competency taxonomy, automated evidence collection, safe
  assignment execution, retention assessment runner, robust preference
  model, and validated AI recommendation contract remain future work.

## Human approval

Maintainers, an education reviewer, and a privacy reviewer should review the
evidence threshold, schema, retention policy, learner controls, and local
record lifecycle before release. Security review is required before adding
external data transmission or learner-code execution. AI proposals require
their own validated output contract and explicit learner disclosure.
