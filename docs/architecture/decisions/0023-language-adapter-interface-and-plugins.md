# ADR 0023: Language adapter interface, registry, and plugins

## Status

Accepted by the maintainer on 2026-12-08, from the decisions recorded as AI
specification questions Q-013, Q-014, and Q-015, with visibility of loaded
adapters added at acceptance. This decision does not approve building a PHP
adapter or loading of content packages.

Amended by the maintainer on 2026-12-11 (Q-030): contract version 2 adds the
test-execution capability; see [Test execution](#test-execution).

## Context

The architecture requires that core learning logic contain no
language-specific assumptions (`docs/ARCHITECTURE.md` section 2.3, rule
ARCH-003), and the development guide requires that a developer adding a
language must not need to alter Go-specific code. The Section 7 discovery
engine does not meet this. It constructs `GoLanguageAdapter` directly, and Go
is hard-coded in seven modules: the discovery engine, its cache, language
identification, the documentation source registry, environment detection,
`doctor`, and the CLI's `language` commands (AI specification conflict
C-007). Provider names are hard-coded in the same detection code although a
provider registry already exists (conflict C-008, rule ARCH-002).

Above the discovery layer the code is already language-neutral: knowledge,
curriculum, competency, assignment, assessment, and adaptive learning contain
no Go literals, and version comparison follows the explicit version order in
each knowledge model rather than parsing version strings.

PHP was used as the second-language test case for this decision. It differs
from Go in ways a Go-only interface would hide:

| Concern | Go | PHP |
| --- | --- | --- |
| Project markers | `go.mod`, `.go` | `composer.json`, `.php`, often mixed with other web files |
| Declared version | an exact version (`go 1.27`) | a constraint (`"php": "^8.2"`) |
| Toolchains | one `go` executable | several side by side (`php8.2`, `php8.3`), plus `composer` |
| Authoritative documentation | a formal specification | no formal specification; manual, migration guides, RFCs |
| Test runner | built in (`go test`) | external (PHPUnit, Pest) installed through Composer |
| Static checks | built in (`go vet`, `gofmt`) | `php -l` built in; analyzers optional |

The charter (BUSINESS-014) says to prove the architecture with one language
before expanding, so PHP shapes the interface but is not built now.

## Options considered

1. Adapters as subpackages of the core package only.
2. A core registry with built-in adapters, extended by separately installed
   adapter packages discovered through Python entry points.
3. Declarative language descriptors in YAML, with code hooks where needed.

## Decision

Use option 2.

### Adapter contract

A `LanguageAdapter` declares a `language_id`, a `display_name`, and an
integer `contract_version`, and provides:

- identification markers: file extensions and manifest file names;
- toolchain detection, returning every matching toolchain, not only the
  first;
- project inspection, returning installed versions, the project's declared
  version or version **constraint**, toolchain records, introspection
  findings, behavioral verifications, conflicts, and unresolved questions.
  The existing `GoInspection` becomes the language-neutral result type;
- documentation sources with authority, version applicability, and license;
- a declared set of capabilities. Calling an undeclared capability raises a
  typed unsupported-capability error that names the language and capability;
  it never reports partial results as success.

### Test execution

Contract version 2 (Q-030) adds test execution in two steps: prepare
dependencies (network allowed), then run tests offline in the sandbox image
the adapter names for a language version, returning normalized results. An
adapter that declares the capability implements `sandbox_images()`,
`test_execution_plan()`, and `summarize_test_output()`; the registry refuses
the capability from a version 1 adapter or one that lacks the methods.
Version 1 adapters still load. The core sandbox, not the adapter, runs the
plan under ADR 0005 (FEATURE-021, WORK-004).

### Registry

A `LanguageAdapterRegistry` holds the built-in Go adapter and loads adapters
from the `open_apprentice.languages` entry-point group. It refuses a
duplicate `language_id` and an adapter whose `contract_version` it does not
support, with an actionable error. The discovery engine, discovery cache,
language identification, documentation source lookup, environment
detection, `doctor`, and CLI language choices all read the registry. No module
outside an adapter compares a language identifier to a literal.

Adapter packages are code, installed by the user like any Python package, and
are trusted to the same degree. They are never loaded from course or content
packages.

`doctor` and `language list` show every loaded adapter with its language,
distribution name and version, and whether it is built in or third-party. An
adapter that fails to load is reported with the reason and skipped; it never
stops the built-in Go adapter or the rest of the CLI from working.

### Providers

Environment detection and `doctor` read the existing provider registry
instead of a separate provider table, so a provider added through
`ProviderRegistry.register` is detected without further change.

### Content

Knowledge models, curricula, competency taxonomies, and assessments are
content, not adapter code. They ship in content packages separate from
adapters, are treated as untrusted data (SECURITY-009), and are licensed
under CC BY 4.0 where the project owns them (question Q-005). Adapters never
ship content. The bundled Go content stays in the core package until content
package loading is designed under ADR 0006 and work item WORK-013.

## Consequences

- A new language is one adapter package plus one content package. Neither
  changes core code.
- Existing Go behavior must be unchanged; the current test suite is the
  characterization baseline for the refactor.
- An acceptance test with a fake second-language adapter, and a guard test
  that fails on language-identifier literals outside adapters, keep the
  rule enforced in CI.
- The adapter contract becomes a public interface with a version. Changing it
  requires a new contract version and a compatibility decision.
- Loading third-party adapters means running third-party code at discovery
  time; the documentation must say so plainly, and `doctor` shows which
  adapters are loaded so the user can see it.

## Human approval

Given by the maintainer on 2026-12-08; implementation is specified as
FEATURE-016. A real PHP adapter requires the Go proof of concept first
(BUSINESS-014) and its own feature specification.
