# Review: new Go entities, curriculum 0.3.0, and taxonomy 1.1.0

- Reviewer: ChrisJokinen (maintainer)
- Date: 2026-12-16
- Method: three batches in the WORK-016 new-entities pull request (Q-006,
  Q-069, FEATURE-034):
  1. the 16 knowledge entities with their version states and examples;
  2. the 16 curriculum objectives with their prerequisites and learning paths;
  3. the competency taxonomy revision.
- Outcome: **approved** as drafted, all three batches.

Entity descriptions, examples, objectives, and competency groupings were
drafted with AI assistance. The Go specification, the Go source tree at each
modeled tag, and the Go 1.23 release notes were the sources.

## Knowledge model, metadata version 1.4.0

The model gains 16 entities (Q-070), which brings it to 72:

- Language fundamentals:
  - constant expressions and `iota`;
  - strings, bytes, and runes;
  - built-in functions;
  - conversions;
  - zero values;
  - method sets and receivers.
- Standard-library packages: `strings`, `strconv`, `io`, `os`, `sync`,
  `time`, `testing`, `maps`, and `cmp`.
- Tooling: Go modules and `go.mod`.

Version states:

- Each fundamental cites the specification section of each version
  (`go-spec-118` to `go-spec-127`).
- Each package and `go.mod` cites the source tree at each tag (`go-source-118`,
  `go-source-123`, `go-source-126`). For go1.27, they cite the package index
  (`go-stdlib-127`) or the go command reference (`go-command-127`).
- `maps` and `cmp` stay unknown in go1.18, where `src/maps` and `src/cmp` do
  not exist. Both packages arrived in Go 1.21, which is not modeled.
- The go1.23 state of `maps` cites the Go 1.23 release notes for its iterator
  functions.
- The built-in functions' go1.18 state notes that `clear`, `min`, and `max`
  are absent from that specification.

Method sets stay a separate entity from interface satisfaction. One new
relationship, interface satisfaction depends on method sets, cites the "Basic
interfaces" section of all four specifications.

Each new entity has one example, written for OpenApprentice under CC-BY-4.0.
The examples ran on golang:1.27.5:

- 15 are Example functions that pass `go test`, `go vet`, and `gofmt -l`.
- The `go.mod` example is checked with `go list -m`, through a new `TestGoMod`
  in `tests/sandbox/test_example_runs.py`.

## Curriculum go-go1-27-curriculum 0.3.0

0.3.0 is a new bundled revision derived from 0.2.0. Revisions 0.1.0 and 0.2.0
and their approval records are unchanged.

- The 56 objectives of 0.2.0 keep their IDs and every authored field: title,
  outcome, level, dimension, importance, and prerequisites. Only their
  knowledge references change, to the metadata 1.4.0 snapshot.
- 16 objectives are added, one per new entity, each written so it does not
  repeat an existing objective:
  - The constants objective covers `1 << iota` and exact untyped arithmetic,
    not the `iota` numbering already in the declarations objective.
  - The testing objective covers table-driven tests and Example functions,
    not the basic `TestXxx` function already in the go test objective.
  - The modules objective covers `go.mod`, `go get`, and `go mod tidy`, not
    the `go mod init` already in the go command objective.
- 33 new prerequisites, each with a justification:
  - Interface satisfaction now requires method sets, from the knowledge model's
    technical dependency.
  - The other 32 are authored learning order.
- Learning paths:
  - The complete path holds all 72 objectives.
  - The core path gains the 7 language and tooling objectives. As before, it
    leaves out every standard-library package except `fmt` and `errors`.
  - The abstraction path gains method sets and `io`, with the error-handling
    objectives `io` requires.
  - The concurrency path gains `sync`.
  - The packages path gains modules.
- Validation: no errors against its snapshot, and 72 of 72 entities are
  covered. The project approval record names its content digest (ADR 0024).

## Taxonomy go-go1-27-competencies 1.1.0

1.1.0 ships as a new file beside 1.0.0 (Q-071). 1.0.0 is unchanged and still
maps curriculum 0.1.0. 1.1.0 maps curriculum 0.3.0:

- The 18 competencies of 1.0.0 keep their IDs.
- Seven of them map the new objectives that belong to their concept:
  - declarations and scope: constants, conversions, and zero values;
  - arrays, slices, and maps: built-in functions and `maps`;
  - interfaces: method sets;
  - generics: `cmp`;
  - concurrency: `sync`;
  - testing: the `testing` package;
  - toolchain: modules.
- Renames:
  - "Declarations, basic types, constants, and conversions", which also adds
    the reasoning dimension because the zero-value objective asks for a design
    judgment;
  - "The go command, modules, gofmt, and go vet".
- Three new competencies:
  - "Strings, runes, and text", with prerequisites control flow and error
    handling;
  - "Files, readers, and writers", with prerequisites interfaces and error
    handling;
  - "Times and durations", with prerequisite formatted output.
- Every 0.3.0 objective is mapped exactly once, and its dimension is one that
  its competency declares.

The bundled taxonomy store now keeps one file per version and lists every
version. Commands use the latest version unless `ID@VERSION` is given. Profiles
created from 1.0.0 keep it, because there is still no profile migration.

## Known limits

- No assessment covers the new objectives yet. The 20 shipped assessments
  still cite only existing competencies and objectives.
- Individual package members and signatures are not modeled (the `apis`
  area).
- Go 1.19–1.22, 1.24, and 1.25 are still not modeled. When `maps`, `cmp`,
  `clear`, `min`, and `max` arrived is stated in notes, not as version states.
