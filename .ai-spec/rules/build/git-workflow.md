# Git workflow for specification records

Status: authoritative for this repository's workflow. It adds to the
[git conventions in the development guide](../../../docs/DEVELOPMENT.md#git-review-and-releases);
where they overlap, the development guide wins.

## A feature's specification travels with the feature

When a change implements a feature or a fix, its `.ai-spec` records are
committed on the same branch, in the same pull request, as the source and
tests. A reviewer sees the specification and the code together, so they
cannot drift apart.

Bundle together:

- source changes and tests;
- `features/FEATURE-###.yaml`;
- new or changed rules authored from the feature's answered questions;
- the feature's `traceability/matrix.yaml` row;
- `questions/`, `evidence/`, and `execution/` updates for the work.

## Exception: framework upkeep

Work on the specification framework itself, such as this directory's
bootstrap, is legitimately an `.ai-spec`-only change.

## Traceability status vocabulary

A traceability row moves down this list and never skips a step:

| Status | Meaning |
| --- | --- |
| `planned` | Specification written; no code yet. |
| `partial` | Some of the feature's scope is built. |
| `implemented` | Built, tests passed in a real run, not yet merged. |
| `delivered` | Merged to `main` after the verification gate. Terminal. |

## Branches and commits

Branch names follow the development guide: `feature/<topic>`, `fix/<topic>`,
`docs/<topic>`, or `chore/<topic>`. An assistant creates a branch, commits,
or pushes only when the developer asks.
