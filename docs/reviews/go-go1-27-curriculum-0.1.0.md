# Review: go-go1-27-curriculum@0.1.0

- Reviewer: ChrisJokinen (maintainer)
- Date: 2026-12-10
- Method: objective-by-objective review in pull request #21 (Q-006, Q-018, Q-021)
- Content digest: `sha256:75b5f53d9b17aa2d803e49d12720329248936d0cb7cd94d0014986055b347c86`
- Outcome: **approved**. The approval record is `src/open_apprentice/curricula/approvals/go-go1-27-curriculum-0.1.0.json` (ADR 0024).

Every objective was found accurate for Go 1.27 according to the bundled evidence, and none was rejected. Twelve were approved as they are; the other 44 objectives and the learning paths were approved with notes. The notes are the fix list for the next revision. Revision 0.1.0 itself never changes; the fixes go into a new revision (WORK-019).

## Cross-cutting findings

- **Template wording.** Outcomes come from one template per module. Shared concepts and language features use internal jargon ("knowledge entities", "represented in the knowledge model"). Mechanics and types use "its" for plurals and bare names ("Identify Array").
- **No prerequisites.** No objective declares a prerequisite, so learning order is only a module-order recommendation.
- **One level.** Every objective is `beginner`. Generic methods (#33), reflection (#41), type constraints (#19), and panic/recover (#30) belong at intermediate or above, or should be optional.
- **Overlap.** Errors appear five times (#3, #6, #20, #31, #46), generics four times (#4, #19, #27, #34), and interfaces (#9, #22, #36), channels (#8, #18, #28), and packages (#5, #14, #39) three times each. Pointers (#24, #38), structs (#26, #42), control flow (#11, #29), and reflection (#41, #51) appear twice.
- **Practical outcomes.** Objectives classified as practical or application (#28, #31, #35) and the toolchain objectives (#53, #54) ask learners to identify or explain, not to do.
- **Importance.** `fmt` (#47) and `errors` (#46) are optional but used in everyday Go; they should be required.

## Objectives

| # | Objective | Module | Decision | Note for the next revision |
| --- | --- | --- | --- | --- |
| 1 | Abstraction (`objective-concept-abstraction`) | Shared programming concepts | approved, with note | Outcome uses internal jargon "knowledge entities"; reword, e.g. explain abstraction and how Go interfaces express it. |
| 2 | Concurrency (`objective-concept-concurrency`) | Shared programming concepts | approved, with note | Jargon "knowledge entities"; reword, e.g. explain concurrency and how it differs from parallelism. |
| 3 | Error handling (`objective-concept-error-handling`) | Shared programming concepts | approved, with note | Jargon; consolidate with #6, #20, #31, #46. |
| 4 | Generic programming (`objective-concept-generic-programming`) | Shared programming concepts | approved, with note | Jargon; overlaps #19, #27, #33, #34. |
| 5 | Program organization (`objective-concept-packages`) | Shared programming concepts | approved, with note | Jargon; overlaps #14, #39. |
| 6 | Error values (`objective-semantic-error-values`) | Language mechanics and semantics | approved | — |
| 7 | Memory management and garbage collection (`objective-semantic-garbage-collection`) | Language mechanics and semantics | approved, with note | No single documented rule; reword to: explain that Go memory is garbage collected and what the specification does not guarantee. |
| 8 | Goroutine communication (`objective-semantic-goroutine-communication`) | Language mechanics and semantics | approved | — |
| 9 | Interface satisfaction and method sets (`objective-semantic-interface-satisfaction`) | Language mechanics and semantics | approved | — |
| 10 | Declaration scope (`objective-semantic-variable-scope`) | Language mechanics and semantics | approved | — |
| 11 | Control statements (`objective-syntax-control-statements`) | Language mechanics and semantics | approved, with note | Template grammar: "its" for a plural; largely duplicates #29. |
| 12 | Variable, constant, and type declarations (`objective-syntax-declarations`) | Language mechanics and semantics | approved, with note | Template grammar "its"; overlaps #15, #44. |
| 13 | Function declarations and literals (`objective-syntax-function-literal`) | Language mechanics and semantics | approved, with note | Template grammar "its"; overlaps #21, #32. |
| 14 | Package and import declarations (`objective-syntax-package-import`) | Language mechanics and semantics | approved, with note | Template grammar "its"; overlaps #5, #39. |
| 15 | Type declarations (`objective-syntax-type-declarations`) | Language mechanics and semantics | approved, with note | Template grammar "its"; subset of #12; distinguish type definitions from aliases. |
| 16 | Array (`objective-type-array`) | Types | approved, with note | "Identify Array" reads oddly; add that arrays are values copied on assignment, unlike slices. |
| 17 | Basic types (`objective-type-basic`) | Types | approved, with note | Template grammar "its" for plural. |
| 18 | Channel (`objective-type-channel`) | Types | approved, with note | "a channel" wording; cover direction and buffering; overlaps #8, #28. |
| 19 | Type constraint (`objective-type-constraint`) | Types | approved, with note | Level should be intermediate; overlaps #4, #27, #34. |
| 20 | error interface (`objective-type-error-interface`) | Types | approved, with note | "the error interface" wording; merge with #6. |
| 21 | Function type (`objective-type-function`) | Types | approved, with note | "a function type" wording; overlaps #13, #32. |
| 22 | Interface (`objective-type-interface`) | Types | approved, with note | "an interface type" wording; merge #9, #22, #36. |
| 23 | Map (`objective-type-map`) | Types | approved, with note | "a map" wording; add nil-map write panic, unspecified iteration order, comma-ok lookup. |
| 24 | Pointer (`objective-type-pointer`) | Types | approved, with note | "a pointer" wording; merge with #38. |
| 25 | Slice (`objective-type-slice`) | Types | approved, with note | "a slice" wording; add shared backing arrays and append reallocation. |
| 26 | Struct (`objective-type-struct`) | Types | approved, with note | "a struct" wording; merge with #42. |
| 27 | Type parameter (`objective-type-type-parameter`) | Types | approved, with note | "a type parameter" wording; overlaps #19, #34; level likely intermediate. |
| 28 | Channels and select (`objective-feature-channels-select`) | Language features | approved, with note | Drop "represented in the knowledge model" jargon; practical outcome (use select); overlaps #8, #18. |
| 29 | Control flow (`objective-feature-control-flow`) | Language features | approved, with note | Jargon; merge with #11. |
| 30 | defer, panic, and recover (`objective-feature-defer-panic-recover`) | Language features | approved, with note | Jargon; split defer (beginner) from panic/recover (intermediate); say when not to use panic. |
| 31 | Error handling (`objective-feature-error-handling`) | Language features | approved, with note | Jargon; practical outcome (handle and wrap errors); consolidate error objectives. |
| 32 | Functions and methods (`objective-feature-functions-methods`) | Language features | approved, with note | Jargon; cover pointer vs value receivers; overlaps #13, #21. |
| 33 | Generic methods (`objective-feature-generic-methods`) | Language features | approved, with note | Jargon; move to intermediate or optional (new advanced feature). |
| 34 | Type parameters and generics (`objective-feature-generics`) | Language features | approved, with note | Jargon; consolidate generics objectives #4, #19, #27, #34. |
| 35 | Goroutines (`objective-feature-goroutines`) | Language features | approved, with note | Jargon; practical outcome: start goroutines and wait for them (e.g. sync.WaitGroup). |
| 36 | Interfaces (`objective-feature-interfaces`) | Language features | approved, with note | Jargon; merge with #9, #22. |
| 37 | new with an initializer expression (`objective-feature-new-initializer`) | Language features | approved, with note | Jargon; make optional (niche recent addition); plain new/& and composite literals matter more. |
| 38 | Pointers (`objective-feature-pointers`) | Language features | approved, with note | Jargon; absorb #24. |
| 39 | Program structure and packages (`objective-feature-program-structure`) | Language features | approved, with note | Jargon; add package main/func main and exported names; merge #5, #14. |
| 40 | Range over iterator functions (`objective-feature-range-over-functions`) | Language features | approved, with note | Jargon; using iterators is beginner, writing them intermediate; pairs with #48. |
| 41 | Reflection (`objective-feature-reflection`) | Language features | approved, with note | Jargon; move to advanced/optional; merge with #51. |
| 42 | Structs and embedding (`objective-feature-structs-embedding`) | Language features | approved, with note | Jargon; state embedding is composition, not inheritance; absorb #26. |
| 43 | Type assertions and type switches (`objective-feature-type-assertions-switches`) | Language features | approved, with note | Jargon; stress comma-ok form (single-value assertion panics on failure). |
| 44 | Variables and constants (`objective-feature-variables-constants`) | Language features | approved, with note | Jargon; add zero values and := short declarations; overlaps #12. |
| 45 | context (`objective-stdlib-context`) | Standard library | approved | — |
| 46 | errors (`objective-stdlib-errors`) | Standard library | approved, with note | Make required (errors.Is/As and wrapping are everyday Go); fold into error consolidation. |
| 47 | fmt (`objective-stdlib-fmt`) | Standard library | approved, with note | Make required (every beginner program uses fmt). |
| 48 | iter (`objective-stdlib-iter`) | Standard library | approved | — |
| 49 | encoding/json/v2 (`objective-stdlib-json-v2`) | Standard library | approved | — |
| 50 | net/http (`objective-stdlib-net-http`) | Standard library | approved | — |
| 51 | reflect (`objective-stdlib-reflect`) | Standard library | approved | — |
| 52 | slices (`objective-stdlib-slices`) | Standard library | approved | — |
| 53 | go command (`objective-tool-go`) | Toolchain | approved, with note | "the go command" wording; practical outcome (go build/run, go mod init). |
| 54 | go test (`objective-tool-go-test`) | Toolchain | approved, with note | Practical outcome: write a _test.go file and run it. |
| 55 | go vet (`objective-tool-go-vet`) | Toolchain | approved | — |
| 56 | gofmt (`objective-tool-gofmt`) | Toolchain | approved | — |

## Learning paths

Approved with a note: Specialization paths are thin (2 objectives each); include all related objectives, e.g. concurrency: #2, #8, #18, #28, #35, #45.
