# Review: Go knowledge model examples (metadata version 1.1.0)

- Reviewer: ChrisJokinen (maintainer)
- Date: 2026-12-15
- Method: the 56 examples were reviewed in six batches in the WORK-016 pull
  request (Q-006, FEATURE-030).
- Outcome: **approved**. All six batches were approved as drafted.

The examples were drafted with AI assistance and written for OpenApprentice.
They are licensed CC-BY-4.0 and attributed to OpenApprentice contributors
(Q-061). Nothing is copied from the Go documentation.

## What was added

- One example for each of the 56 entities in `knowledge/go.json`, for go1.27.
  Each example cites the official source that its entity cites.
- The evidence record `go-examples-1275`, of type `behavioral_verification`,
  for the run on go1.27.5. Each example cites it too.
- Metadata version 1.1.0.
- New completeness statuses:
  - examples: `verified_for_selected_scope`;
  - behavioral verification: `partially_represented`.

No entity changed. No assertion status changed, because an example verifies
only what it shows, not the entity's complete semantics.

## Decisions

| Batch | Examples | Decision |
| --- | --- | --- |
| 1 | Language features (#1–9) | approved as drafted |
| 2 | Language features (#10–17) | approved as drafted |
| 3 | Syntax and semantics (#18–27) | approved as drafted |
| 4 | Types (#28–39) | approved as drafted |
| 5 | Standard library (#40–47) | approved as drafted |
| 6 | Toolchain and concepts (#48–56) | approved as drafted |

## Checks

- Every example ran as one module on go1.27.5:
  - Example functions must print exactly their `// Output:` comment.
  - The go, gofmt, and go vet examples run their tool and check the text
    that their expected behavior states.
- On the host toolchain, all 54 packages passed (57 tests). `go vet ./...`
  and `gofmt -l` reported nothing. Changing one `// Output:` line made its
  package fail.
- The same module passed in the pinned `golang:1.27.5` image, selected by
  digest, with the network off, the module mounted read-only, and a non-root
  user.
- In CI, `tests/sandbox/test_example_runs.py` repeats this check in the
  sandbox job with Docker and Podman.

## Known limits

- Examples cover go1.27 only.
- Examples are short demonstrations, not complete coverage of an entity.
- The bundled curricula keep their archived knowledge snapshots, which
  predate the examples. `curriculum validate` therefore reports that the
  knowledge fingerprint differs from their baseline.
