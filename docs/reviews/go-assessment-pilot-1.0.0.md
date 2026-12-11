# Review: Go assessment pilot 1.0.0

The maintainer reviewed the three pilot assessment definitions for WORK-003
(FEATURE-019) in [pull request #23](https://github.com/ChrisJokinen/OpenApprentice/pull/23)
on 2026-12-11. The definitions were drafted with AI assistance; this review is
the human review that Q-006 and Q-018 require. After approval, the definitions
ship as `draft` with the reviewer named in `provenance` (Q-023).

| Assessment | Competency | Decision |
| --- | --- | --- |
| `go-control-flow-practical@1.0.0` | `go-control-flow` | approved as is |
| `go-arrays-slices-maps-practical@1.0.0` | `go-arrays-slices-maps` | approved as is |
| `go-error-handling-practical@1.0.0` | `go-error-handling` | approved as is |

## Cross-cutting decisions

- The verification method labels are `go test` (required) and `go vet`
  (optional). The WORK-004 verifier records exactly these strings, because
  the evaluator matches them exactly.
- No hidden test suite ships. `go test` runs the learner's own tests, and
  whether they cover the listed cases is judged by reading them.

## Solvability check

On 2026-12-11, after approval, reference solutions written to each
definition's instructions, with the tests the instructions require, were run
on go1.27.5. They were kept out of the repository so that the answers are not
shipped.

| Assessment | `go test` | `go vet` | `gofmt -l` |
| --- | --- | --- | --- |
| `go-control-flow-practical` | pass | clean | clean |
| `go-arrays-slices-maps-practical` | pass, with `slices.SortFunc` | clean | clean |
| `go-error-handling-practical` | pass | clean | clean |

The aliasing program prints `[1 2 99 4]`. Both suggested fixes, `a[:2:2]` and
`slices.Clone(a[:2])`, leave `a` as `[1 2 3 4]`.

## Notes for a later revision (1.0.1)

- `go-control-flow-practical`: the instructions do not say what `SumUntil`
  does when `stop` is negative, that is, whether the value is skipped or
  stops the loop. Say that the stop check comes first.
- `go-error-handling-practical`: the instructions do not say whether `Parse`
  accepts a line such as `=value` with an empty key. Say that an empty key is
  a syntax error, or that it is allowed.

## Known limits at approval

- Gaps each definition lists: labeled break and continue, goto, and
  fallthrough; multidimensional arrays, the maps package, and slices of
  structs; recover, errors.Join, and custom `Is` methods.
