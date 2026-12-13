# ADR 0025: Difficulty recommendations and learning interventions

## Status

Accepted by the maintainer on 2026-12-13, from the decisions recorded as AI
specification questions Q-050 to Q-053, for work item WORK-009. Amends
[ADR 0019](0019-deterministic-adaptive-learning-and-retention.md).

## Context

ADR 0019 did not approve automatic difficulty adjustment or intervention
delivery "until their underlying evidence contracts and execution
boundaries exist". Since then, assessments run learner code in a tested
container sandbox (ADR 0005, WORK-004) and record deterministic outcomes, and
results drafted by AI are marked so they can be excluded (Q-026, Q-041).
Assignment completion is still reported by the learner and is not a
reliable success measure. `LearningIntervention` was a record shape that
nothing created.

## Decision

The adaptive engine recommends a difficulty and records interventions; it
never changes an assignment, a curriculum, or a competency record.

- **Signal.** Only assessment results with an outcome of passed, partially
  passed, or failed, on assessments mapped to the objective, count. A result
  with any finding interpreted by AI, or citing AI-interpreted evidence, does
  not count. Self-reported assignment completion never counts. A pass counts
  as independent only when the attempt recorded assistance and every
  recorded level is A0 or A1.
- **Difficulty.** For each objective, the engine walks its counting results
  in time order from `introductory`: two consecutive independent passes
  move one level up; two consecutive failures, or one failure with A2 or
  higher assistance, move one level down; anything else holds and resets
  both runs. Levels stop at `introductory` and `expert`. The thresholds are
  policy defaults with no empirical validation. The recommendation names the
  results it used and why; the learner still chooses with
  `assignment generate --difficulty`.
- **Interventions.** Accepting a targeted-practice, independent-practice,
  or prerequisite-review recommendation records an intervention with its
  target gap, intended outcome, selected activity, and the evidence that
  would close it. Each later plan links new matching results and
  evaluations to it and closes it when that evidence exists. Interventions
  are listed with `learning interventions`. No AI is involved.

## Options considered

1. Recommend only, from executed and evaluated evidence (chosen).
2. Make the recommended difficulty the generator's default: rejected for
   now; the learner keeps the choice explicit.
3. Count self-reported assignment completion: rejected; it is not verified.
4. Create interventions automatically for every gap: rejected; the learner
   decides which work to take on.

## Consequences

- Difficulty and intervention decisions are local, deterministic, and
  inspectable; their evidence references are stored with them.
- Assisted or AI-interpreted work can only hold or lower a recommendation.
- Until more assessments exist (WORK-020), most objectives have no counting
  result, so the recommendation is `introductory` with that stated.
- The adaptive record keeps schema version 1: the new recommendation and
  intervention fields are optional additions its schema already allows.
- Automatic difficulty changes and AI-assisted adaptation remain excluded.

## Human approval

Given by the maintainer on 2026-12-13 (Q-050 to Q-053).
