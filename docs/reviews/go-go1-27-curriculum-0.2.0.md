# Review: go-go1-27-curriculum@0.2.0

- Reviewer: ChrisJokinen (maintainer)
- Date: 2026-12-15
- Method: the 56 objectives were reviewed in six batches, then the
  prerequisites, levels and importance, and learning paths, in the WORK-019
  pull request (Q-006, Q-018, Q-059).
- Content digest: `sha256:dabd3935e4cb52d3a803482180fde550fc77f08fd3b8733f7cb5d2071246d5f9`
- Outcome: **approved**. Five changes were made during the review. The
  approval record is
  `src/open_apprentice/curricula/approvals/go-go1-27-curriculum-0.2.0.json`
  (ADR 0024).

Revision 0.2.0 applies the notes from the
[review of 0.1.0](go-go1-27-curriculum-0.1.0.md). It was drafted with AI
assistance. Revision 0.1.0 and its approval record are unchanged.

## What changed from 0.1.0

- **Same objective IDs.** All 56 objective IDs are kept (Q-058), so competency
  taxonomy 1.0.0 and the shipped assessments apply to 0.2.0 unchanged. The
  0.1.0 review asked for overlapping objectives to be merged. Instead, each
  objective in an overlapping group now has its own outcome. For example:
  - error values (#6) covers the rules for error values;
  - the error interface (#20) covers implementing it, and why a nil pointer
    stored in an `error` is not nil;
  - handling errors (#31) covers wrapping errors with `%w`;
  - `errors` (#46) covers `errors.Is` and `errors.As`;
  - the concept (#3) covers why Go returns errors instead of throwing
    exceptions.
- **Wording.** Each of the 44 objectives with a review note has a new title
  and outcome, without the template wording or jargon ("knowledge entities",
  "its documented behavior"). The 12 objectives approved as they were keep
  their wording.
- **Practical outcomes.** Channels and select (#28), handling errors (#31),
  goroutines (#35), the go command (#53), and go test (#54) ask the learner
  to write or run code. #31 is now `practical_implementation`.
- **Prerequisites.** 62 `requires` relationships each give a justification
  and cite evidence. Every learning path includes the prerequisites of its
  objectives. Three of them correspond to knowledge-model relationships. Two
  knowledge-model dependencies are taught in the other direction and stay
  unresolved:
  - generic functions (#34) come before type parameters (#27);
  - ranging over iterators (#40) comes before the `iter` package (#48).
- **Levels and importance.**

  | Level | Importance | Objectives |
  | --- | --- | --- |
  | intermediate | recommended | type constraints (#19), type parameters (#27), `iter` (#48) |
  | intermediate | optional | generic methods (#33) |
  | advanced | optional | reflection (#41), `reflect` (#51) |
  | beginner | optional | `new` with an initializer (#37), `context`, `encoding/json/v2`, `net/http`, `slices` |
  | beginner | required | all others; `fmt` (#47) and `errors` (#46) are now required |

  No required objective depends on one that is not required.
- **Modules and paths.**
  - Module order: language features, types, language mechanics, toolchain,
    standard library, shared concepts. The shared concepts come last because
    they require the Go features that express them.
  - The core path now includes `fmt` and `errors`.
  - Each specialization path holds every related objective and the
    objectives those require. They previously held two objectives each.
- **License.** CC-BY-4.0, with attribution (ADR 0010).

## Decisions

| Batch | Objectives | Decision |
| --- | --- | --- |
| 1 | Shared programming concepts (#1–5) | approved with a change |
| 2 | Language mechanics (#6–15) | approved as drafted |
| 3 | Types (#16–27) | approved with a change |
| 4 | Language features (#28–36) | approved as drafted |
| 5 | Language features (#37–44) | approved with changes |
| 6 | Standard library and toolchain (#45–56) | approved as drafted |
| — | Prerequisites | approved with a change |
| — | Levels and importance | approved as drafted |
| — | Modules and learning paths | approved as drafted |

## Changes made at approval

- Generic programming (#4) asks the learner to make a decision. Its
  dimension is now `design_and_engineering_judgment`. The review made the
  same change to program organization (#5), but Copilot's review of the pull
  request found that it maps #5 to the `reasoning` competency dimension,
  which `go-program-structure` does not declare, so evidence for #5 was
  rejected and paths containing it could not be completed. The maintainer
  approved keeping #5 as `conceptual_understanding`, its 0.1.0 dimension,
  before merge.
- Basic types (#17) adds that only untyped constants adapt to the type they
  are used with.
- Program structure (#39) says that a package-level name, field, or method
  is exported when it begins with an upper-case letter. The draft said a
  package exports exactly those names, which is too broad.
- Variables and constants (#44) asks the learner to explain that a
  constant's value is fixed at compile time, instead of explaining why.
- Prerequisites:
  - Function declarations (#13) now come before methods and receivers (#32),
    and #32 requires pointer types, because the learner chooses between
    pointer and value receivers.
  - go test, goroutines, and using pointers now require function declarations
    instead of methods.

## Kept as it is

- defer, panic, and recover (#30) stays one beginner objective. The 0.1.0
  review suggested a split, but a split needs a new objective ID (Q-058). The
  objective makes using `defer` the practical part, and explains when not to
  use `panic`.
- The eight standard-library and tool objectives approved as they were in
  0.1.0 keep their wording. Only the levels of `iter` and `reflect` changed.

## Checks

- `curriculum validate` against the archived 0.1.0 knowledge snapshot reports
  no errors and covers all 56 entities. The only warnings are the coverage
  notes inherited from the knowledge model.
- The Go statements in the new outcomes were checked on go1.27.5:
  - `new(42)` compiles;
  - a `break` stops a `maps.Keys` iterator;
  - generic methods compile;
  - a nil `*T` stored in an `error` is not equal to nil;
  - writing to a nil map panics.

## Known limits

- Estimated study times are still absent.
- The generator's templates for locally generated curricula are unchanged,
  so a curriculum generated locally still uses the 0.1.0 wording (WORK-016).
