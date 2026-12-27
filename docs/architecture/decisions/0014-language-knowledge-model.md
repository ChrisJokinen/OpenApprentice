# ADR 0014: Canonical language knowledge model

## Status

Accepted for the scoped Section 8 implementation requested on 2026-12-06.
This decision does not approve curriculum generation, student assessment,
AI-authored canonical facts, or a complete language specification ingestion
pipeline.

Amended by the developer on 2026-12-26 (FEATURE-054): a version state may be
`absent` when the evidence shows the entity did not exist yet. See
[Absent version state](#absent-version-state).

## Context

Section 7 already provides validated, versioned discovery evidence but does
not produce a reusable language knowledge model. Section 8 requires typed
queries, version-specific knowledge, provenance, explicit incomplete coverage,
and future extensibility without adding a database or coupling consumers to
one storage format.

## Options considered

1. A versioned JSON interchange document with JSON Schema, typed Python domain
   models, validation, and a storage interface.
2. Store assertions directly in the discovery cache and extend its schema.
3. Add a graph database or a general knowledge-ingestion platform.

## Decision

- Keep discovery results immutable as Section 7 evidence and represent the
  canonical knowledge in a separate schema-version-1 JSON model.
- Use typed entities and relationships with explicit language-version states,
  evidence references, source classifications, and uncertainty.
- Use exact, declared version snapshots and report unknown states rather than
  imposing semantic-version ordering or inheriting facts silently.
- Keep the initial store file-based and expose a storage interface to
  consumers; do not add a graph database.
- Reconcile discovery results into review proposals. Append provenance only
  through an explicit API call; do not promote candidate claims or overwrite
  existing assertions automatically.
- Populate Go only for an explicitly declared subset supported by official
  source records. Preserve source limitations and do not claim full coverage.
- Keep the knowledge CLI read-only except for local reconciliation proposals.

## Consequences

- Consumers can query the canonical model without parsing discovery cache
  documents or knowing where packaged JSON is stored.
- A request for an unmodeled language version fails explicitly; a known
  version with an unknown entity state returns `unknown`.
- Historical model snapshots, source hashes, and complete API inventories
  remain follow-up work; this release does not infer them.
- Human review is required before discovery candidates alter canonical
  assertions.
- Future storage implementations can replace packaged JSON through the
  `KnowledgeStore` interface without changing entity semantics.

## Absent version state

Amendment of 2026-12-26, approved by the developer in FEATURE-054 for
WORK-031.

- `absent` is a version state: a cited source shows the entity does not exist
  in that version, because the version's specification, source tree, or API
  files do not have it, or a release note names a later version that adds it.
- An absent state must cite its evidence and is valid only in versions before
  every version in which the entity exists. A version after a removal is
  `removed`, not `absent`.
- `unknown` keeps its meaning: no source settles the question. A known version
  with no recorded state for an entity still returns `unknown`.
- Consumers treat `absent` as unavailable, as they treat `removed` and
  `unknown`, but do not report it as unknown coverage.

## Human approval

The requester authorized this scoped implementation by providing the
Section 8 implementation specification. This decision does not resolve
unrelated charter questions or approve later learning subsystems.
