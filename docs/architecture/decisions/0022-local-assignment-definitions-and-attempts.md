# ADR 0022: Local assignment definitions and attempts

## Status

Accepted for the scoped Section 12 implementation by the maintainer on
2026-12-08. Written retroactively: Section 12 was merged without an ADR, and
this record summarizes the decisions that implementation already made, as
described in the [Assignment specification](../../ASSIGNMENT_SPECIFICATION.md).
This decision does not approve learner-code execution, a sandbox, live
provider instruction, or converting assignment evidence into competency
evidence.

## Context

Sections 8, 9, and 11 provide versioned language knowledge, curriculum
objectives, and a local competency profile with assistance levels. The
charter requires teaching through practical assignments, distinguishing
independent work from AI-assisted work, and keeping learner records local.
When Section 12 was built there was no approved sandbox, no educational
agent, and no assessment engine, so an assignment could be defined and
attempted but not verified.

## Options considered

1. Local, versioned assignment definitions separate from learner attempts,
   with assistance recorded per attempt and evidence labeled unverified.
2. Assignments as curriculum package content only, with no local attempt
   records until verification exists.
3. Provider-generated assignments and feedback from the start.

## Decision

Use option 1.

- An `Assignment` is a reusable, versioned definition that records the exact
  curriculum and language versions, objectives, competencies, knowledge
  entity IDs, deliverables, criteria, verification requirements, license, and
  attribution. An `AssignmentInstance` is one learner's attempt history
  against one definition version.
- Generation is deterministic. It requires a reviewed objective-to-competency
  mapping in the local profile and produces a draft that a person must
  explicitly approve. No answer key or solution is generated.
- Hints are staged, deterministic, and non-solution. External assistance is
  recorded at A0–A4 with its source; AI code assistance is always A4.
- Definitions and instances are private local JSON files under
  `.apprentice/assignments/`, written atomically under the shared mutation
  lock.
- Submission stores a reference, not code. Completion is a learner action and
  is never described as tested, passing, or mastery. Completion evidence is
  labeled unverified and is not competency evidence.

## Consequences

- The learning loop has a stable record format for attempts and assistance
  that assessment, adaptive learning, and a future execution sandbox can
  consume.
- Assignments cannot be generated until a reviewed competency taxonomy and
  objective mappings exist.
- No assignment result demonstrates competency until a verified assessment
  interprets it; learner-code execution remains a separate decision.
- Assignment content generated locally is a proposal, not published
  curriculum material.

## Human approval

Maintainer acceptance for the scoped Section 12 implementation was recorded
on 2026-12-08. Extending assignments to execute learner code or to call a
provider requires its own reviewed decision.
