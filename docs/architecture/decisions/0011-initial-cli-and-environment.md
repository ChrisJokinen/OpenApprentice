# ADR 0011: Initial CLI and local environment

## Status

Accepted for the initial CLI section by the project requester on 2026-12-06.
This decision does not approve provider execution, curriculum distribution,
student assessment, sandboxing, telemetry, or other proposed ADRs.

## Context

The Python package exists but has no user-facing CLI or local environment
implementation. The CLI section requires an installable command, local
configuration and records, environment detection, and extension points while
excluding later learning and provider execution features.

## Options considered

1. Use `argparse` and the existing Python package, with minimal runtime
   dependencies for YAML and JSON Schema.
2. Add Typer or Click and their runtime dependencies.
3. Use a standard-library-only implementation with custom configuration and
   schema validation.

## Decision

- Use Python 3.11+, `argparse`, and both `apprentice` and `open-apprentice`
  console commands.
- Use YAML for human-authored configuration, JSON for session records, and
  packaged JSON Schemas. Reject unsupported schema versions and do not infer
  migrations.
- Store local state in `.apprentice/`, with a sibling default `workspace/`
  configurable to an external path. Keep student data local and initialize
  owner-only files/directories where supported.
- Resume interrupted initialization by creating missing files only; preserve
  existing files and report invalid/conflicting files without replacement.
- Use small typed in-tree interfaces, not dynamic plugin discovery. Revisit
  this boundary and transition to a general extension mechanism when Go
  language integration work begins, as directed by the requester.
- Store each session as an atomic versioned JSON file. A language is required
  to start; a course is optional. Refuse a conflicting active session and
  recover it explicitly with `stop --interrupted`.
- Register local courses from an existing directory containing valid
  `course.yaml`; do not define download, resolution, or curriculum behavior.
- Keep provider selection metadata-only. Known providers may be selected
  while unavailable; their executables are detected read-only. `provider select
  none` clears selection.
- Switching to a course also selects its registered language.
- Add scoped Git ignore rules for local state and an in-environment workspace,
  with confirmation before changing an existing `.gitignore`.
- Support sanitized configuration export, session-record export, and workspace
  changes after initialization under the same path and Git-ignore safeguards.
- Use bounded local logs without personal data, secrets, source code, or
  session payloads.

## Consequences

- Users can initialize and inspect an environment without a provider, course,
  or network connection.
- JSON Schema and YAML support are runtime dependencies; no CLI framework
  dependency is introduced.
- Course registration describes existing local metadata only.
- CLI output and registries do not imply that AI execution, language
  introspection, or learning activities are implemented.
- Cross-platform permission controls remain best-effort where operating
  systems do not expose POSIX permission semantics.

## Human approval

The requester approved this scoped decision in the CLI architecture
walkthrough. Decisions outside this scope retain their existing status.
