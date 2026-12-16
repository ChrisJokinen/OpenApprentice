# Review: Go knowledge model relationships (metadata version 1.3.0)

- Reviewer: ChrisJokinen (maintainer)
- Date: 2026-12-16
- Method: the 22 relationships were reviewed as one batch in the WORK-016
  pull request (Q-006, FEATURE-033).
- Outcome: **approved** as drafted.

The explanations were drafted with AI assistance from the Go specification.

## What was added

- 22 technical-dependency relationships, all `documented`, for example:
  - slice → array;
  - the error interface → interface types;
  - select → channel types;
  - methods → function declarations;
  - program structure → package and import declarations.

  The full list is in `knowledge/go.json`; each explanation names its
  specification section.
- Each relationship is scoped to the versions whose specification states it,
  and it cites the specification of each of those versions (`go-spec-118`,
  `go-spec-123`, `go-spec-126`, `go-spec-127`) (Q-068). Most hold in all four
  versions:
  - generic methods → type parameters holds only in go1.27;
  - range over functions → function types holds from go1.23;
  - the `new` initializer → pointer types holds from go1.26.
- Metadata version 1.3.0, and new notes for the concepts-and-relationships
  scope area.

No relationship uses the `learning_sequence` basis (Q-067). A technical
dependency is not a curriculum prerequisite: generated curricula list it as an
unresolved relationship for review, and their learning order does not change.

## Checks

- For every relationship and version, both entities have a known state, and
  the cited specification section contains the stated text.
- The model's technical-dependency cycle check passes.
- The bundled curricula 0.1.0 and 0.2.0 validate against the new model without
  errors.

## Known limits

- Standard-library and toolchain dependencies, such as `iter` → generics, are
  not modeled. They would need package documentation rather than the
  specification.
- The 10 earlier relationships keep their go1.27-only scope.
- Learning order stays in curricula: the 59 prerequisites approved in 0.2.0 are
  not copied into the model.
