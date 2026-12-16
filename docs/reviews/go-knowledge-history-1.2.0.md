# Review: Go knowledge model version history (metadata version 1.2.0)

- Reviewer: ChrisJokinen (maintainer)
- Date: 2026-12-16
- Method: reviewed in two batches in the WORK-016 pull request (Q-006,
  FEATURE-032): the historical version states with their notes, then the
  change records.
- Outcome: **approved**. Both batches were approved as drafted.

The notes and change descriptions were drafted with AI assistance from the
official sources below. Nothing is copied from them beyond short identifiers
and quoted option names.

## What was added

- Six evidence records:
  - `go-spec-118`, `go-spec-123` and `go-spec-126`: the specification at
    release tags go1.18, go1.23.0 and go1.26.0, each with a content hash;
  - `go-source-118`, `go-source-123` and `go-source-126`: package and command
    documentation in the source tree at those tags.
- Version states for go1.18, go1.23 and go1.26. Of the 168 states, 158 cite
  that version's specification or source tree. Ten stay `unknown`, each with
  the reason; nothing is inherited from another version (Q-065).
  `encoding/json/v2` is `experimental` in go1.26.
- Eight version changes from the Go 1.26 and 1.27 release notes:

  | Change | Entity | Type |
  | --- | --- | --- |
  | `change-go126-generic-self-reference` | type-constraint | modified |
  | `change-go126-go-command` | tool-go | behavior_changed |
  | `change-go127-struct-literal-keys` | type-struct | modified |
  | `change-go127-function-type-inference` | feature-generics | modified |
  | `change-go127-go-command` | tool-go | behavior_changed |
  | `change-go127-go-test` | tool-go-test | behavior_changed |
  | `change-go127-gofmt` | tool-gofmt | behavior_changed |
  | `change-go127-go-vet` | tool-go-vet | behavior_changed |

- A corrected grammar reference: `syntax-declarations` cited `#Declarations`,
  which no version of the specification has. It now cites
  `#Declarations_and_scope`.
- Metadata version 1.2.0.

The go1.27 version states are unchanged. Version states record availability,
and curriculum validation treats a state that differs from the approved one as
an error, so changes are recorded only as change records.

## Checks

- Every known historical state was checked against the downloaded source it
  cites: its specification section, or its documentation file at that tag.
- The notes' claims about `new` and generic methods match the Allocation and
  Method declarations sections of each version's specification.
- The release notes of go1.18, go1.23, go1.26 and go1.27 deprecate or remove
  no modeled entity (Q-064).
- The bundled curricula 0.1.0 and 0.2.0 validate against the new model without
  errors.

## Known limits

- Go 1.19–1.22, 1.24 and 1.25 are not modeled (Q-066). Changes in them, such as
  per-iteration loop variables in 1.22, appear only in notes.
- Tool changes in go1.18 and go1.23 are not recorded.
- Package members are not modeled, so member-level deprecations, such as
  `reflect.Ptr` becoming `reflect.Pointer` in 1.18, are out of scope.
