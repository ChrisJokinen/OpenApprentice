# Review: Go absent version states, knowledge model 1.6.0

- Reviewer: ChrisJokinen (maintainer)
- Date: pending
- Method: one batch in the WORK-031 pull request (FEATURE-054): every row
  this version changes from `unknown` to `absent`.
- Outcome: **pending maintainer review**.

Knowledge model 1.6.0 adds no fact. Each of the 24 rows below was already
`unknown` with a note that says the entity is not in that version's
specification, source tree, or api files. FEATURE-054 adds the `absent`
state for that case, so each row is now `absent` and cites the record its
note names: the tagged specification (`go-spec-1NN`), the documentation in
the source tree at the tag (`go-source-1NN`), or the api files at the tag
(`go-api-1NN`). Each entity's own evidence now lists those records too. The
notes are unchanged.

A script drafted the conversion from the notes, with AI assistance (Claude
Code, 2026-12-26). `tests/unit/test_knowledge_history.py`,
`tests/unit/test_knowledge_apis.py`, and
`tests/unit/test_knowledge_entities.py` check each state and its evidence.

## Converted rows

| Entity | Absent in | Evidence | Note |
| --- | --- | --- | --- |
| `feature-generic-methods` | go1.18 | `go-spec-118` | Not in the go1.18 specification: the go1.27 specification's Language versions appendix lists method type parameters under Go 1.27. |
| `feature-generic-methods` | go1.23 | `go-spec-123` | Not in the go1.23 specification: the go1.27 specification's Language versions appendix lists method type parameters under Go 1.27. |
| `feature-generic-methods` | go1.26 | `go-spec-126` | Not in the go1.26 specification: the go1.27 specification's Language versions appendix lists method type parameters under Go 1.27. |
| `feature-range-over-functions` | go1.18 | `go-spec-118` | Not in the go1.18 specification: the Language versions appendix lists iterator functions as range expressions under Go 1.23. |
| `feature-new-initializer` | go1.18 | `go-spec-118` | The go1.18 specification's new takes only a type; the expression operand arrived in go1.26. |
| `feature-new-initializer` | go1.23 | `go-spec-123` | The go1.23 specification's new takes only a type; the expression operand arrived in go1.26. |
| `stdlib-slices` | go1.18 | `go-source-118` | Not in the go1.18 standard library: src/slices is absent at tag go1.18. |
| `stdlib-iter` | go1.18 | `go-source-118` | Not in the go1.18 standard library: src/iter is absent at tag go1.18. |
| `stdlib-json-v2` | go1.18 | `go-source-118` | Not in the go1.18 standard library: src/encoding/json/v2 is absent at tag go1.18. |
| `stdlib-json-v2` | go1.23 | `go-source-123` | Not in the go1.23 standard library: src/encoding/json/v2 is absent at tag go1.23.0. |
| `stdlib-maps` | go1.18 | `go-source-118` | Not in the go1.18 standard library: src/maps is absent at tag go1.18. |
| `stdlib-cmp` | go1.18 | `go-source-118` | Not in the go1.18 standard library: src/cmp is absent at tag go1.18. |
| `api-cmp-compare` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.21. |
| `api-cmp-less` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.21. |
| `api-cmp-or` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.22. |
| `api-cmp-ordered` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.21. |
| `api-iter-seq` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.23. |
| `api-iter-seq2` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.23. |
| `api-maps-keys` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.23. |
| `api-maps-values` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.23. |
| `api-slices-all` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.23. |
| `api-slices-index` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.21. |
| `api-slices-sortfunc` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.21. |
| `api-slices-sorted` | go1.18 | `go-api-118` | Not listed in the api files at tag go1.18; added in go1.23. |

## What stays unknown

No Go row is `unknown` any more: every modeled entity has a state, with
evidence, in each of go1.18, go1.23, go1.26, and go1.27. A version with no
row would still read as `unknown`.

## Curricula

The approved curriculum 0.3.0 keeps its knowledge 1.4.0 snapshot and still
validates. `tests/unit/test_knowledge_entities.py` checks that the current
model differs from that snapshot only by the members 1.5.0 added and by these
rows.
