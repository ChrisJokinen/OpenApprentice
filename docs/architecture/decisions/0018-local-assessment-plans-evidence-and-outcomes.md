# ADR 0018: Local assessment plans, evidence, and outcomes

## Status

Accepted for the scoped Section 13 implementation by the maintainer on
2026-12-08. This decision does not approve learner-code execution, a sandbox,
a shipped assessment catalog, or an AI assessor. Sandbox guarantees are
decided separately in the AI specification (question Q-002).

## Context

Section 11 provides the canonical competency taxonomy, assistance levels,
provenance-aware evidence, proficiency scale, and local history store. Section
12 provides local assignment attempts and unverified evidence references.
Neither section grades an assessment. The repository has no approved
learner-code sandbox, no shipped Go competency taxonomy, and no
assessment-specific educational agent. The project requires local student
records, evidence-based decisions, distinct machine and human findings, and
historical attempt preservation.

## Options considered

1. Add an assessment-owned, versioned definition/plan and append-preserving
   attempt store that consumes Section 11/12 interfaces.
2. Store assessment state inside the competency profile or assignment
   records.
3. Treat test pass/fail or generic AI code review as the assessment result.
4. Execute learner code directly as a temporary substitute for the missing
   sandbox.

## Recommendation

Implement option 1 in `open_apprentice.assessment`, using JSON Schema
version 1, private local JSON records, the existing atomic-write helper, and
the shared mutation lock. Assessment outcomes remain categorical and
criterion-level. Competency evidence is appended through the Section 11
store without assigning proficiency or mastery. Assignment completion is
adapted as explicitly unverified evidence.

Verification results are structured records supplied by an embedding caller;
the assessment engine does not execute code or claim that a verifier ran.
Conflicting evidence, AI-attributed interpretations, low confidence, and
declared policy gates require human review. Review decisions append a reviewer
label, rationale, evidence references, and optional final outcome without
rewriting findings or machine outcomes. The label is not authenticated.

The CLI manages local definitions and attempts but does not invoke providers
or execute verification. Evidence, assistance, verification, explanations,
and criterion findings are available through typed Python APIs. No generic
Review Assistant is repurposed as an educational grader.

## Consequences

- Assessment definitions, criteria, evidence, verification, decisions, and
  outcomes remain separate from competency proficiency.
- Retakes preserve prior attempts and results, with no arbitrary retake cap.
- Student records remain local by default and use the repository's existing
  local-file security mechanisms.
- There is no approved execution guarantee, automated compiler/test/static
  analysis integration, assessment catalog, or shipped Go taxonomy.
- Verification result fields are caller assertions and are not authenticated
  by the framework.
- No live AI assessment is implemented; the existing agent output contract is
  insufficient for traceable criterion-level findings.
- The CLI cannot yet collect rubric evidence or criterion findings. These
  require a typed API caller.
- Assessment evidence submission does not automatically create a competency
  evaluation or mastery outcome.

## Human approval

Maintainers, an education reviewer, and a privacy reviewer should review the
assessment and evidence schemas, publication policy, local data retention,
review governance, and user-facing outcome language before release. Security
review and a separately approved sandbox contract are required before
implementing learner-code execution. AI assessment requires an
assessment-specific agent/output contract and explicit provider data
disclosure.
