# Review: Go assessments for curriculum 0.3.0 and taxonomy 1.1.0

- Reviewer: ChrisJokinen (maintainer)
- Date: 2026-12-16
- Method: two batches in the WORK-016 assessments pull request (Q-006, Q-023,
  Q-072, Q-073, FEATURE-035):
  1. three new definitions, one for each competency that taxonomy 1.1.0 adds;
  2. a 1.1.0 revision of each of the seven definitions whose competencies
     gain objectives in taxonomy 1.1.0.
- Outcome: **approved**. Batch 1 was approved as drafted, then changed at the
  batch 2 review, as described below. Batch 2 was approved as drafted.

The definitions were drafted with AI assistance from the curriculum 0.3.0
objectives, taxonomy 1.1.0, and the approved format of the earlier
definitions ([review](go-assessments-1.0.0.md)). They ship as `draft`, with
the reviewer named in `provenance`. Every 1.0.x definition is unchanged.

Each definition's curriculum objectives are exactly the ones its competency
maps to in taxonomy 1.1.0, and its dimensions are ones the competency
declares. Every 0.3.0 objective is now covered by a definition.

## Batch 1: new definitions, version 1.0.0

| Assessment | Competency | Objectives |
| --- | --- | --- |
| `go-strings-and-text-practical` | `go-strings-and-text` | strings and runes, `strings`, `strconv` |
| `go-files-and-io-practical` | `go-files-and-io` | `io`, `os` |
| `go-time-practical` | `go-time` | `time` |

- Strings: `Reverse` by runes, `ParseScores` with `strings.Cut` and
  `strconv.Atoi`, which wraps the parse error, and `FormatScores` with
  `strings.Builder`. The debugging task is a `Capitalize` that indexes bytes,
  so `"élan"` gives `"Ã\xa9lan"`.
- Files and I/O: `Count` from any `io.Reader`, `CountFile`, `WriteReport` to
  an `io.Writer`, and `Concat` with `io.Copy`, which closes each file before
  the next. The debugging task is a missing-file check written as
  `err == os.ErrNotExist`, which misses the `*fs.PathError` that
  `os.ReadFile` returns.
- Time: `ParseSlot` with `time.ParseInLocation`, `Label`, `Overlaps` for
  slots that exclude their end, `Weekly` with `AddDate` across the New York
  daylight-saving change, and `Timed` with `time.Since`. It has no debugging
  task, because `go-time` declares no troubleshooting dimension.

### Change made at the batch 2 review

The strings definition first asked for a rune-aware `Truncate`, which is
nearly the task `go-testing-practical` already sets, on the same string. A
learner taking both would solve the same task twice. At the batch 2 review,
the maintainer replaced it with `Reverse`, which reverses by runes
(`"héllo"` gives `"olléh"`).

## Batch 2: revisions, version 1.1.0

| Assessment | New objectives | What the revision adds |
| --- | --- | --- |
| `go-declarations-and-scope-practical` | constant expressions, conversions, zero values | Bit flags with `1 << iota`; an untyped `1 << 100`; `WholeKB`, which truncates toward zero; a `Counter` whose zero value is ready, judged on the reasoning dimension. |
| `go-arrays-slices-maps-practical` | built-in functions, `maps` | `Words` with `slices.Sorted(maps.Keys(...))`; `Merge`, which returns a new non-nil map; `Top` bounded with `min` and `max`; questions on `clear` and `maps.Clone(nil)`. |
| `go-interfaces-practical` | method sets | A debugging task: assigning an `Email` value to a `Notifier` whose method has a pointer receiver. |
| `go-generics-practical` | `cmp` | `SortedBy` with `cmp.Compare`; a two-key sort with `cmp.Or`; why `cmp.Compare` is used rather than `<` when a key can be NaN. |
| `go-concurrency-practical` | `sync` | `Stats` under `sync.Mutex` from 100 goroutines; `Memo` with `sync.Once` from 50 goroutines; when a mutex beats a channel. |
| `go-testing-practical` | `testing` | `t.Errorf` for table cases and `t.Fatalf` for a precondition, and the choice between them. |
| `go-toolchain-practical` | Go modules | A build with `go 1.21` in `go.mod` that rejects range over an int; questions on the `module`, `go`, and `require` directives, `go get`, and `go mod tidy`. |

## Verification

Reference solutions written to the instructions ran on `golang:1.27.5`, with
no network. For the revisions, only the parts the revision adds were run. In
each run, `gofmt -l` was empty, `go vet` reported nothing, and `go test`
passed. The runs confirmed every expected value in the rubrics, including:

- the compiler message "Email does not implement Notifier (method Notify has
  pointer receiver)";
- the message "requires go1.22 or later (-lang was set to go1.21; check
  go.mod)";
- `Add(7*24*time.Hour)` giving 10:00 across the daylight-saving change,
  while `AddDate` keeps 09:00;
- `cmp.Compare` ordering NaN first, while `NaN < 1` is false.

The reference solutions are not shipped.

## Known limits

- The toolchain definition cannot run a real `go get` or `go mod tidy`,
  because the sandbox has no network. Those commands are asked about in the
  explanation.
- The sandbox does not run `go vet` or the race detector, so the concurrency
  revision's mutex is judged by reading the code.
- Package members and signatures (the knowledge model's `apis` area) are
  still not modeled. They are the remaining WORK-016 work.
