# Language Knowledge Model

## Status and boundary

The Language Knowledge Model (LKM) is the canonical, provider-independent
representation of reusable language facts. It consumes evidence from the
[Language Intelligence Engine](LANGUAGE_INTELLIGENCE.md); it does not replace
discovery and does not implement curriculum, lessons, assignments, assessment,
student profiles, or learning analytics.

The implementation provides typed Python contracts, a JSON Schema 2020-12
interchange document, a file-backed store interface, validation, version-aware
queries, completeness reporting, and proposal-only reconciliation. Schema
version is `1`. Unsupported schema versions are rejected; there is no automatic
migration.

```mermaid
flowchart LR
    D[Section 7 DiscoveryResult] --> R[Reconciliation proposal]
    O[Official documentation] --> E[Evidence records]
    E --> K[Canonical versioned knowledge model]
    R --> H[Human review]
    H -->|explicitly accepted evidence| K
    K --> Q[Typed KnowledgeStore API]
    Q --> C[Future consumers]
```

Discovery cache documents remain separate and unchanged. Reconciliation
retains discovery provenance and candidate claims in a local proposal; it does
not silently promote findings, overwrite verified assertions, or mutate the
packaged Go model. `append_approved_evidence` is an explicit typed API for
adding reviewed provenance to an in-memory model. The current CLI does not
provide an approval or publication workflow.

## Architecture and serialization

The model is stored as JSON under `src/open_apprentice/knowledge/`; the
packaged Go model is `go.json`. Its contract is
`schemas/language-knowledge.schema.json`. Python data classes and string
enums in `open_apprentice.knowledge.models` are the typed application
representation. `KnowledgeStore` is the consumer boundary;
`JsonKnowledgeStore` loads packaged models, validates imports, and exports
validated JSON.

Each model contains:

| Model section | Meaning |
| --- | --- |
| `language` | Stable ID, identity, paradigms, typing/execution model, specification status, sources, implementations, metadata version, and version scheme |
| `versions` | Language release identifiers and support metadata, independent of compiler/runtime patch versions |
| `entities` | Features, syntax, semantics, types, library packages/APIs, toolchains, and concepts |
| `relationships` | Version-scoped graph edges with relationship basis and evidence |
| `evidence` | Source, observation, verification, retrieval, license, and provenance data |
| `changes` | Language or API changes between identified language versions |
| `examples` | Attributed and version-scoped examples with verification status |
| `conflicts` | Competing claims and whether they have been resolved |
| `scope` | Declared areas, completeness states, and limitations |

Entity identifiers are stable within a language model. Shared programming
concepts use reusable concept IDs; language-specific features map to concepts
through relationships instead of assuming similarly named constructs have
equivalent semantics.

The JSON Schema permits additive unknown fields. The typed model preserves
unknown top-level fields in `extensions` during a load/save round trip.
Consumers should treat schema version as a compatibility boundary and should
not assume arbitrary future fields have known meaning.

## Entities and version applicability

`KnowledgeEntity.kind` identifies a feature, syntax construct, semantic rule,
type, standard-library package, API, toolchain, or shared concept. Optional
typed fields carry syntax, grammar references, semantics, signatures, package
references, type references, replacement IDs, and tool roles. Standard
library packages are distinct from language constructs; third-party package
inventory is not implied.

Each entity has an `assertion_status`: documented, observed, behaviorally
verified, inferred, AI interpretation, unverified, or conflicting. Each
version-state entry records an exact known language version and a state:
introduced, available, changed, deprecated, removed, experimental,
implementation-specific, absent, or unknown. Boundaries are never filled by
numeric guessing or cross-version inheritance.

`absent` records that a source shows the entity does not exist in that
version: the version's specification, source tree, or API files do not have
it, or a release note names a later version that adds it. An absent state
must cite that evidence and may appear only in versions before the entity
exists; once an entity has been removed, a later version records `removed`.
`unknown` means no source settles the question. Curricula and assignments
treat an absent entity as unavailable in that version, as they treat
`removed` and `unknown`, but they do not report it as unknown coverage.

Go identifiers such as `go1.27` are language versions. A compiler observation
such as `1.27.3` is retained as `toolchain_version`, not mistaken for a
language-version ID. The core model does not prescribe semantic-version
comparison; a model declares its own version scheme and ordered snapshots.
Queries for a version absent from a model raise an actionable error. For a
known version, entities with no recorded state return `unknown`.

## Types, libraries, tools, and concepts

Type entities may describe primitive, composite, user-defined, interface,
generic, constraint, conversion, or inference concepts. `type_refs` must
resolve to type entities. API entities may reference a standard-library
package; package references must resolve to `library_package` entities.
Signatures are represented as source-level text and references, not parsed
into a language-specific type checker in this release.

Library entities identify standard-library packages separately from language
features. The Go seed includes a selected set of package overviews, not every
package, and API entities for the package members its curriculum names, not
every member signature. Toolchain entities describe the role of tools
such as the `go` command, `gofmt`, `go test`, and `go vet`; their behavior is
not asserted to be language semantics.

Relationships use explicit kinds (`requires`, `depends_on`, `extends`,
`implements`, `uses`, `related_to`, `alternative_to`, `introduced_by`,
`replaced_by`, `deprecated_by`, `removed_by`, compatibility, supersession,
and common-confusion links). Their basis distinguishes technical dependency,
conceptual prerequisite, learning sequence, and historical relationship.
Only technical `requires`/`depends_on` edges are cycle-checked. A conceptual
relationship is not automatically a curriculum order.

```mermaid
flowchart LR
    F[Go feature: interfaces] -->|uses, technical| S[Method-set semantics]
    S -->|related_to, conceptual| C[Shared concept: abstraction]
    G[Go feature: goroutines] -->|implements| CC[Shared concept: concurrency]
    CH[Go feature: channels] -->|uses| G
```

These are knowledge relationships, not student prerequisites or a curriculum
graph.

## Evidence and provenance

Evidence uses the existing Section 7 taxonomy without a competing evidence
classification: official specification, official documentation, toolchain
observation, behavioral verification, secondary source, AI inference, and
unknown. Evidence records identify source, URL, publisher, applicable language
version or toolchain version, retrieval/publication details, content hash,
reference location, verification method/result, and license where known.

An official source record is not a license grant. Unknown license terms,
missing timestamps, and unavailable hashes remain gaps. A behaviorally
verified entity requires a passing Section 7 behavioral-verification record.
An AI interpretation may cite only AI-inference evidence; it cannot be
promoted to documented or verified by schema validation.

```mermaid
flowchart TD
    S[Official spec or docs] --> E[Evidence record with source and version]
    T[Toolchain observation] --> E
    B[Generated-fixture verification] --> E
    A[Agent/AI finding] --> AI[AI inference evidence]
    E --> C[Knowledge claim references]
    AI --> P[Candidate proposal only]
    X[Conflicting claims] --> H[Explicit review and resolution]
```

When sources conflict, both claims and evidence references are retained in a
conflict record. The current seed has no unresolved source conflicts.

## Version changes and reconciliation

A `VersionChange` records the affected entity, previous/target version,
change type, technical and compatibility impacts, migration relevance,
evidence, and verification state. It distinguishes language/API changes from
toolchain/runtime implementation changes through separate entity and change
types. Version order is taken from the declared model sequence, not a global
semantic-version parser.

`reconcile_discovery(model, discovery_result)` maps Section 7 evidence into
provenance records, separates toolchain versions from language versions,
deduplicates equivalent evidence, and emits unchanged evidence, candidate
claims, and conflicts. The proposal keeps AI findings classified as
`ai_inference`. No candidate assertion is merged into `entities`.

`apprentice knowledge refresh go` requires a cached Section 7 discovery result
and writes a new proposal under the local `.apprentice/cache/` tree. It does
not retrieve documents, invoke AI, overwrite canonical facts, or write student
records. A repeated proposal path is not overwritten.

## Validation and API

Loading/importing validates schema version, required fields and enumerations,
then verifies:

- unique version, entity, evidence, change, example, and conflict IDs;
- entity/version/evidence and relationship references;
- type and library-package references;
- evidence-type requirements for documented, observed, behaviorally verified,
  inferred, and AI-interpreted claims;
- version-state uniqueness, change language/version references, and ordered
  change boundaries;
- example language/entity/evidence references and attribution or ownership;
- technical dependency cycles, while allowing conceptual cycles.

Validation reports a specific location/reference and does not repair input.
Function and API signatures are stored as descriptions and are not yet
language-parser validated.

Example consumer queries:

```python
from open_apprentice.knowledge.models import EntityKind
from open_apprentice.knowledge.store import JsonKnowledgeStore

knowledge = JsonKnowledgeStore().get("go")
generics = knowledge.feature("feature-generics")
go_118_state = next(
    state for state in generics.versions if state.version_id == "go1.18"
)
go_127_features = knowledge.entities_at("go1.27", kind=EntityKind.FEATURE)
changes = knowledge.changes_between("go1.18", "go1.27")
```

Other query methods retrieve relationships, evidence, examples, entity kinds,
and changes between declared versions. `completeness_report` returns
coverage-area statuses, known counts, unverified claims, conflicts, stale
sources, sources without retrieval dates, and limitations. It intentionally
does not collapse coverage into a percentage.

## CLI

The model inspection commands are independent of student registrations and do
not invoke an AI provider:

```text
apprentice knowledge list
apprentice knowledge show go
apprentice knowledge validate go
apprentice knowledge completeness go
apprentice knowledge versions go
apprentice knowledge features go [--version go1.18]
apprentice knowledge feature go feature-generics [--version go1.18]
apprentice knowledge changes go
apprentice knowledge diff go go1.18 go1.27
apprentice knowledge refresh go
```

`refresh` is the exception to read-only behavior: it writes only a local
reconciliation proposal, and it requires an initialized environment with a
cached discovery result.

## Go model coverage and limitations

The checked-in Go model is based on retrieved official sources: the Go
specification, release notes for Go 1.18, 1.23, 1.26, and 1.27, release
history, the standard-library index, and the `cmd/go` reference. The discovery
engine was also run offline with the installed Go 1.27.3 toolchain; its
generated integer-addition test passed. That smoke test verifies only that
the toolchain compiled and ran that generated test; it does not verify the
modeled language features and is not embedded as a universal fact.

| Area | State | Notes |
| --- | --- | --- |
| Language metadata | Populated, evidence-backed | High-level facts from the Go specification |
| Selected Go 1.18, 1.23, 1.26, 1.27 history | Populated, evidence-backed | Representative snapshots, not every release. Historical states cite each version's specification and source tree; Go 1.19–1.22, 1.24, and 1.25 are not modeled |
| Generics, iterator functions, generic methods, `new` initializer | Populated, evidence-backed | Release boundaries follow official release notes |
| Fundamentals, syntax, semantics, and types | Partially represented | Go 1.27 specification references, traced to the go1.18, go1.23, and go1.26 specifications; an entity absent from a version is `absent`, citing that version's source, with the reason |
| Standard library | Partially represented | Overviews of 17 selected packages |
| APIs | Partially represented | 34 members that curriculum 0.3.0 names, with signatures and version states from the `api/go1.N.txt` files; no complete member inventory |
| Tooling | Populated, evidence-backed | Selected official tool roles and Go modules (`go.mod`); no compiler/implementation matrix |
| Concepts and relationships | Partially represented | Selected concept mappings and 23 technical dependencies the specification states, each scoped to the versions whose specification states it; no learning sequence, and no standard-library or toolchain dependencies |
| Behavioral verification | Partially represented | Each entity's example passes on go1.27.5 (API members have none) (evidence `go-examples-1275`). An example verifies only what it shows, so no entity is marked behaviorally verified. Section 7's arithmetic smoke fixture is intentionally not general semantics evidence |
| Examples | Verified for the selected scope | One example per entity except API members for go1.27, written for OpenApprentice under CC-BY-4.0; none is copied from the Go documentation. Earlier versions have no examples |
| Language and tool changes | Populated for Go 1.26 and 1.27 | Language changes and go command, go test, gofmt, and go vet behavior changes from the release notes; tool changes in 1.18 and 1.23 are not recorded |
| Deprecations/removals | None in the modeled scope | The release notes of the four modeled versions deprecate or remove no modeled entity. Removed tool capabilities (bzr support, go tool doc) are recorded as behavior changes; unmodeled versions were not checked |

The source retrieval interface did not expose exact retrieval timestamps or
content hashes for the web-retrieved pages, so those fields remain `null` and
the completeness report calls out the missing freshness data. The per-version
specification and source-tree records added in metadata 1.2.0 carry a
retrieval time, and the specifications carry a content hash. The Go model
does not claim full language knowledge. The model contains no student data,
curriculum, assessment, or AI-authored canonical claim.

### Examples

Metadata version 1.1.0 adds one example for each entity. Each `code` is a
complete Go file. Most are Example functions whose `// Output:` comment go
test checks. The go command, gofmt, and go vet examples state the output
of running that tool, and a test runs the tool to check it.
`tests/sandbox/test_example_runs.py` runs every example as one module in the
pinned `golang:1.27.5` sandbox image, in the CI sandbox job. The examples
were drafted with AI assistance and reviewed by the maintainer (Q-006); they
are teaching material, and they change no entity's assertion status. The
bundled curricula keep their archived snapshots, which predate the examples,
so `curriculum validate` warns that the knowledge fingerprint
differs from their baseline.

### Version history

Metadata version 1.2.0 fills the go1.18, go1.23, and go1.26 version states.
Each state cites that version's specification, taken from the Go repository
at the release tag (`go-spec-118`, `go-spec-123`, `go-spec-126`), or, for
packages and tools, the documentation in the source tree at that tag
(`go-source-118`, `go-source-123`, `go-source-126`). An entity that is absent
from a version was recorded as `unknown`, with notes that say why; nothing is
inherited from another version. Metadata version 1.6.0 records those 24 rows
as `absent`, each citing the specification, source tree, or API files that do
not have the entity
([review](reviews/go-knowledge-absent-states-1.6.0.md)). `encoding/json/v2` is `experimental` in go1.26, where it
builds only with `GOEXPERIMENT=jsonv2`.

Version states record availability. What changed in a release is a
`VersionChange`: 1.2.0 adds the Go 1.26 and 1.27 language changes (generic
self-reference, struct-literal field selectors, generalized function type
inference) and the go command, go test, gofmt, and go vet behavior changes.
The go1.27 states stay `available`, because curriculum validation treats a
state that differs from the approved one as an error.

### Relationships

Metadata version 1.3.0 adds 22 technical dependencies, such as slice → array
and select → channel types. Each one names the specification section that
states it. It applies only to the versions in which both entities are known
and that version's specification contains the statement, and it cites that
specification. None is a learning sequence: the curriculum generator lists
them as unresolved relationships for review and derives no prerequisites from
them. Learning order stays in curricula (Q-067).

### Entities added in 1.4.0

Metadata version 1.4.0 adds 16 entities (Q-070), for 72 in all:

- Language fundamentals: constant expressions and `iota`; strings, bytes, and
  runes; built-in functions; conversions; zero values; method sets.
- Packages: `strings`, `strconv`, `io`, `os`, `sync`, `time`, `testing`,
  `maps`, and `cmp`.
- Tooling: Go modules and `go.mod`.

Version states:

- Fundamentals cite each version's specification.
- Packages and `go.mod` cite each tag's source tree. For go1.27, they cite the
  package index or the go command reference.
- `maps` and `cmp` are absent in go1.18, because they arrived in Go 1.21,
  which is not modeled.

Examples:

- Each new entity has a verified example.
- The `go.mod` example is a `go.mod` file that `go list -m` reads.

One relationship links interface satisfaction to method sets. Curriculum 0.3.0
and competency taxonomy 1.1.0 cover the new entities
([review](reviews/go-knowledge-entities-1.4.0.md)).

### Entities added in 1.5.0

Metadata version 1.5.0 adds 34 API entities (FEATURE-041), for 106 in all:
the standard-library members that curriculum 0.3.0's objectives name, such
as `strings.Builder`, `fmt.Errorf`, `errors.Is`, `io.Reader`, `sync.WaitGroup`,
`slices.SortFunc`, `maps.Keys`, `iter.Seq`, and `cmp.Compare` (Q-088). Each
names its package entity.

Signatures and versions come from the Go source tree's `api/go1.N.txt`
files at each modeled tag (Q-089), cited as `go-api-118`, `go-api-123`,
`go-api-126`, and `go-api-127`:

- The signature is the member's declaration line, without the `pkg <path>,`
  prefix and the issue number. The api tool's notation is kept: type
  parameters are `$0`, `$1`, `any` is `interface{}`, an interface lists only
  its method names, and a type set such as `cmp.Ordered`'s is not shown.
- A member is `introduced` in the version whose own file adds it,
  `available` in later versions (a note names an unmodeled adding release,
  such as go1.21), and `absent` where no file at the tag lists it, citing
  that tag's api files, with a note naming the release that adds it.
- `tests/unit/fixtures/go-api-1.5.0.txt` keeps the exact lines used, with
  each file's SHA-256, and the tests check every signature and state
  against it.

Each description was checked against the member's doc comment in the Go
source tree at tag `go1.27.0`, cited as `go-doc-127` alongside the api
evidence. API entities have no examples (Q-091) and no curriculum objectives
(Q-090).
Approved curricula still validate against their saved snapshots; `curriculum
validate` checks the current model, so it lists the API entities as missing
coverage and reports the bundled curriculum as `incomplete`
([review](reviews/go-knowledge-apis-1.5.0.md)).

## Adding another language

1. Add a JSON document under `src/open_apprentice/knowledge/` using the
   language's stable ID and this schema; add a focused source-backed scope.
2. Preserve the language's original release identifiers and define its
   version-scheme semantics. Do not assume SemVer or compare versions
   numerically without an explicit language-specific rule.
3. Add evidence records using Section 7's source taxonomy and leave unknown
   provenance fields unset instead of fabricating them.
4. Model features, syntax, semantics, types, libraries, APIs, tools, concepts,
   and relationships as distinct entity kinds where appropriate.
5. Add explicit version states and changes only where sources support them;
   record `absent`, with its evidence, where a source shows the entity does
   not exist yet, and `unknown` where no source settles it.
6. Declare completeness area statuses and limitations. Do not claim the
   language is complete because the file validates.
7. Add deterministic tests for language identity, references, version
   queries, relationships, and evidence. Do not require network or live AI
   access in CI.
8. Add the JSON asset to package data if the package configuration does not
   already include `knowledge/*.json`.
