# ADR 0015: Local curriculum proposals and knowledge snapshots

## Status

Accepted for the scoped Section 9 implementation requested on 2026-12-06.
This does not settle organizational governance, licensing policy, assessments,
adaptive learning, or AI-assisted curriculum generation. Project approval of
bundled revisions is decided by ADR 0024.

## Context

The canonical LKM has a schema version and language metadata version, but no
versioned model-snapshot store. Curriculum revisions need an exact historical
baseline without pretending those existing version fields identify the entire
knowledge document. AI-provider and review identities also cannot establish
human authorization by themselves.

## Options considered

1. Archive a fingerprinted LKM snapshot with each curriculum revision.
2. Record only a fingerprint and require the old snapshot to be supplied later.
3. First extend the LKM store with historical model revisions.

## Decision

Use content-addressed SHA-256 snapshots, archived locally and included in
portable curriculum exports. Keep curriculum versions separate. Local review
records a reviewer identifier, comment, decision, and content digest; the
identifier is not authenticated. Require an explicit license before the local
published state. Publication permits distribution but does not transmit a
package. Initial generation is deterministic and does not invoke AI.

Go's initial proposal targets exactly `go1.27` and reports incomplete model
coverage. Unknown version states are not inherited. Keep review and generation
independent of student records and do not assign a default curriculum license.

## Consequences

Archived snapshots allow comparisons even if the packaged model changes, at
the cost of duplicated storage. Hashes identify serialized content, not human
identity or authoritative approval. Local event files detect content changes
through this API but are not an adversarially secure audit log. Human
educational, evidence, and license review remains necessary; organization-wide
approval rules remain unresolved.

## Human approval

The requester selected the snapshot, local reviewer, license, deterministic
generation, and Go-version options for Section 9. Separate organizational
governance and licensing decisions remain open.
