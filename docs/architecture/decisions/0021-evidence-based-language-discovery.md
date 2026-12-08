# ADR 0021: Evidence-based language discovery pipeline

- **Status:** Accepted for the scoped Section 7 implementation by the
  maintainer on 2026-12-08. This decision does not approve CLI-exposed AI
  analysis, discovery for languages other than Go, or execution of untrusted
  project code.
- **Human approval:** Maintainer acceptance recorded on 2026-12-08; security
  review of any expansion beyond the scoped implementation is still required.
- **Numbering:** Formerly numbered 0013, which duplicated the agent framework
  ADR; renumbered to 0021 on 2026-12-08.

## Context

OpenApprentice needs language and version evidence that later knowledge-model
and curriculum components can consume. Registered languages, pretrained
model output, and executable version strings alone are insufficient. The
system must preserve provenance, distinguish observation from inference,
support partial/offline operation, and avoid executing untrusted project code.
The initial implementation targets Go.

## Options considered

1. A staged discovery engine with language adapters, authoritative source
   metadata, bounded optional retrieval, controlled toolchain inspection,
   generated-fixture verification, typed evidence, and local validated
   results.
2. One Go-specific command that gathers informal output and caches it as
   language knowledge.
3. AI-only synthesis of language facts using provider knowledge.
4. Defer discovery until the complete Language Knowledge Model exists.

## Recommendation

Use the staged, adapter-based engine and treat its output as discovery
evidence, not as the Language Knowledge Model. Prefer official sources and
supported toolchain interfaces; preserve applicable versions, provenance,
uncertainty, and conflicts. Keep AI output classified as inference. Make
network retrieval explicit, cache locally, and limit behavioral checks to
generated fixtures. Start with Go rather than creating incomplete adapters.

## Consequences

- Later language models and curricula can consume traceable evidence without
  treating model output as fact.
- Partial results remain useful when tools or network access are unavailable.
- Source licensing remains explicit; unknown terms do not grant reproduction
  rights.
- Adapter contracts add schema and compatibility maintenance.
- Current discovery coverage is limited to Go and does not provide full
  language semantics or a strong execution sandbox.
- The existing CLI remains provider-invocation-free; optional AI analysis is
  exposed only through the typed AgentRuntime interface.

## Human approval

This ADR is proposed and requires architecture, security, and maintainer
review. It does not approve any unresolved sandbox guarantee, license for
third-party content, AI data handling policy, curriculum design, or student
assessment behavior.
