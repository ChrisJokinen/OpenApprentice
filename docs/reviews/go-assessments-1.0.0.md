# Review: Go assessments 1.0.0 and pilot revisions 1.0.1

The maintainer reviewed the 15 assessment definitions added by WORK-020
(FEATURE-028) and the 1.0.1 revisions of two pilot definitions on 2026-12-14,
one definition at a time. The definitions were drafted with AI assistance;
this review is the human review that Q-006 and Q-018 require, done for all of
them together as Q-054 decided. They had shipped as `review_required` in
[pull request #33](https://github.com/ChrisJokinen/OpenApprentice/pull/33),
and [pull request #34](https://github.com/ChrisJokinen/OpenApprentice/pull/34)
fixed the toolchain assessment's evidence before review. All 17 were approved,
16 with the changes below. The approval commit applies the changes, moves each
definition to `draft`, and names the reviewer in `provenance` (Q-023). None of
the definitions had been approved before, so they were changed in place
rather than given new versions.

| Assessment | Competency | Decision |
| --- | --- | --- |
| `go-program-structure-practical@1.0.0` | `go-program-structure` | approved with changes |
| `go-declarations-and-scope-practical@1.0.0` | `go-declarations-and-scope` | approved with changes |
| `go-functions-and-methods-practical@1.0.0` | `go-functions-and-methods` | approved with changes |
| `go-structs-and-type-declarations-practical@1.0.0` | `go-structs-and-type-declarations` | approved with changes |
| `go-pointers-and-memory-practical@1.0.0` | `go-pointers-and-memory` | approved with changes |
| `go-interfaces-practical@1.0.0` | `go-interfaces` | approved with changes |
| `go-generics-practical@1.0.0` | `go-generics` | approved as is |
| `go-concurrency-practical@1.0.0` | `go-concurrency` | approved with changes |
| `go-iterators-practical@1.0.0` | `go-iterators` | approved with changes |
| `go-reflection-practical@1.0.0` | `go-reflection` | approved with changes |
| `go-formatted-io-practical@1.0.0` | `go-formatted-io` | approved with changes |
| `go-json-practical@1.0.0` | `go-json` | approved with changes |
| `go-http-practical@1.0.0` | `go-http` | approved with changes |
| `go-toolchain-practical@1.0.0` | `go-toolchain` | approved with changes |
| `go-testing-practical@1.0.0` | `go-testing` | approved with changes |
| `go-control-flow-practical@1.0.1` | `go-control-flow` | approved with changes |
| `go-error-handling-practical@1.0.1` | `go-error-handling` | approved with changes |

## Changes made at approval

### Answers the rubric got wrong

Three changes correct an answer that the draft rubric marked as right. Each
was confirmed by running Go 1.27.5.

- `go-declarations-and-scope-practical`: assigning to the outer `err` with
  `=` does not fix the shadowing bug on its own, because `Total` then returns
  1 and the error, not 0. The fix indicator now requires that a bad line
  return 0 and the strconv error.
- `go-formatted-io-practical`: on a `Line`, `%q` prints `Qty` as `'\x02'`, and
  `go vet` (run by `go test`) rejects the call. The question now asks about
  `%q` on `Name`. The `%#v` indicator now states that Go-syntax formatting
  does not call `String`, so `Price` shows as `150`.
- `go-json-practical`: a round trip of a `Book` with nil `Authors` decodes an
  empty, non-nil slice, so `reflect.DeepEqual` fails for a correct
  implementation. The round trip now uses a book with an author, and the
  explanation asks why the nil case differs.

### Gaps in the instructions

- `go-program-structure-practical`: the expected test values are stated,
  including `round1(-2.25)` = -2.3. The `go run` step is now an explanation
  question, so it produces evidence.
- `go-structs-and-type-declarations-practical`: `Price` is never negative.
- `go-interfaces-practical`: `Multi` skips nil entries and `Emails` skips a
  nil `*Email`, with a test case for each.
- `go-concurrency-practical`: `Generate` may send a few values after
  cancellation, because `select` chooses at random among ready cases, and
  tests must allow that. `testing/synctest` is allowed.
- `go-iterators-practical`: `Lines` trims a trailing `\n` or `\r\n`, and the
  expected results are stated.
- `go-reflection-practical`: fields of embedded structs are not checked, and
  `Validate(nil)` is a required test case.
- `go-http-practical`: a body of exactly 1024 bytes is accepted (201).
- `go-testing-practical`: each case names its string and expected result.
- `go-error-handling-practical@1.0.1`: the first `=` separates key and value
  (`k=a=b` gives `a=b`).

### Rubric and explanation

- `go-declarations-and-scope-practical`: the buggy `Total` is shown as a
  formatted code block. The zero-value indicator includes dereferencing a nil
  pointer.
- `go-functions-and-methods-practical`: the explanation asks which receiver
  kind Stack should use in real code, since Go style usually keeps one per
  type.
- `go-structs-and-type-declarations-practical`: the explanation asks what an
  ambiguous promoted selector (`p.ID` from two embedded types) does.
- `go-pointers-and-memory-practical`: the buggy `Raise` is shown as a code
  block. The explanation asks why returning a local variable's address is
  safe (escape analysis and garbage collection).
- `go-concurrency-practical`: the explanation asks why values can follow
  `cancel`. A limitation states that a peak-concurrency test cannot prove
  the bound, so the bound is judged by reading the code.
- `go-reflection-practical`: the difficulty is `intermediate`, not
  `advanced`; the task is modest even though the topic is advanced.
- `go-json-practical`: a test case and a question cover v2's case-sensitive
  name matching and its rejection of duplicate names, compared with v1.
- `go-http-practical`: the store may use a mutex or any other
  synchronization.
- `go-toolchain-practical`: the generic final run step is removed, because the
  task already runs every tool.
- `go-testing-practical`: the diagnosis indicator no longer assumes the order
  of the test cases.
- `go-control-flow-practical@1.0.1` and `go-error-handling-practical@1.0.1`:
  an indicator checks the rule from the pilot review (the stop check first;
  an empty key is a syntax error).

## Later revision: go-formatted-io-practical 1.0.1

Copilot's review of
[pull request #35](https://github.com/ChrisJokinen/OpenApprentice/pull/35)
found that the new `%#v` indicator expects `Price` to show as `150`, but the
question did not name the `Line` to format, so a correct answer with another
value could fail it. The pull request merged before the fix, so the fix ships
as 1.0.1 and 1.0.0 is unchanged. In 1.0.1 the question formats
`Line{Name: "Pen", Qty: 2, Price: 150}`, and the indicator gives the expected
output: `{Pen 2 $1.50}` for `%v`, `{Name:Pen Qty:2 Price:$1.50}` for `%+v`,
and `"Pen"` for `%q` on `Name`, as measured on go1.27.5. The maintainer
approved 1.0.1 on 2026-12-14.

## Solvability check

After the changes, reference solutions written to each definition's
instructions were run on go1.27.5. They were kept out of the repository so
that the answers are not shipped.

- Every solution passes `go test`, and `go vet` and `gofmt -l` report
  nothing.
- Before approval, `go-http`, `go-concurrency`, `go-json`, and
  `go-generics` also passed in `golang:1.27.5` with `--network none` on one
  CPU.
- The `go-concurrency` tests passed with `-count=200 -cpu=1,2,4` and
  `-race -count=50`.
- The code supplied by `go-declarations-and-scope`, `go-pointers-and-memory`,
  `go-toolchain`, and `go-testing` compiles and fails as their debugging tasks
  describe.

## Known limits at approval

- Each competency has one shipped assessment, so a second independent
  demonstration (Q-003) needs another task.
- The sandbox runs only `go test`. `go vet`, `gofmt`, the race detector, and
  the toolchain transcript are judged by reading (Q-055, Q-057).
- Each definition lists its own gaps.
