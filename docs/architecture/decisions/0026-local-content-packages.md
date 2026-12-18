# ADR 0026: Local content packages

## Status

Accepted by the maintainer on 2026-12-17 for work item WORK-013, from the
decisions recorded as AI specification questions Q-075 to Q-078. Accepting
it does not approve the content of any package. Amended by the maintainer the
same day (Q-079, conflict C-011): packages install under `content/`, not
`courses/`, which keeps the course registry. Amended again by the maintainer
the same day (Q-080, Q-081): `content remove` removes a package that nothing
uses, and `content manifest` writes a package's file list. Amended a third
time on 2026-12-18 (Q-082, Q-083): `content upgrade` replaces an installed
package with a higher version of the same package.

## Context

ADR 0006 makes language content independently distributable, and ADR 0023
keeps it out of adapter code. Q-015 decided that the stores load installed
content packages alongside the bundled Go content, which is untrusted data
(SECURITY-009) and licensed CC BY 4.0 where the project owns it (ADR 0010).
ADR 0009 puts content packages in Git repositories and leaves their format
to WORK-013. ADR 0024 leaves the approval of installed curricula to the same
work.

The bundled Go content lives in the core package, in one folder per type:

- `knowledge/`
- `curricula/`, with `snapshots/` and `approvals/`
- `taxonomies/`
- `assessments/`

Each store reads its folder with `importlib.resources`. Most callers create
the stores without an environment. The environment's `courses/` folder holds
the course registry, which records external course directories for session
selection and loads no content.

## Decision

### Package format

A content package is a directory that mirrors the bundled layout. At its
root, `content-package.json` is validated by
`content-package.schema.json`. The manifest records:

- `package_id` and `version`;
- `name` and `description`;
- `license` (required) and `attribution`;
- `compatibility`, the lowest OpenApprentice version the package needs;
- `files`, every content file with its relative path and sha256 digest.

A package holds only JSON content. Nothing in it is executed.

### Validation

`apprentice content validate PATH` checks a package without installing it.
A package is refused when any of these is true:

- the manifest is invalid;
- a file is missing, unlisted, a symbolic link, or outside the package;
- a file is over the size limit;
- a digest differs from the manifest;
- a file fails the schema for its type.

The checks are deterministic, and the command reports every problem it
finds.

### Installation

`apprentice content install PATH` runs the same checks (Q-075). It also
refuses a package that collides (Q-077):

- the same type, ID, and version as bundled content or as another installed
  package;
- a knowledge model for a language that already has one;
- the same `package_id` and `version` as an installed package.

The tool then copies the package atomically to
`<environment>/content/<package_id>/<version>/`. The course registry in
`courses/` is unchanged; registering a course and installing a content
package are separate actions. It makes no network calls:
fetching a package from Git is the user's own clone. `apprentice content
list` shows the installed packages.

### Loading

The knowledge, curriculum, taxonomy, and assessment stores take an optional
environment. Without one, they behave exactly as before. With one, they add
the content of each installed package to the bundled content.

A store checks the installed packages' digests and schemas again when it
first reads them, because installed files can change after installation. It
keeps that result for its lifetime, which for the CLI is one command, so a
change made while a command runs is seen by the next command. A package that fails is reported with
the reason and skipped. It never stops the bundled content or other packages
from loading, as ADR 0023 does for adapters that fail to load. Each loaded
item records its source: bundled, or `package_id@version`.

### Approval of installed curricula

A package may include approval records under `curricula/approvals/`, in the
ADR 0024 format (Q-076). A record counts only when its content digest
matches the curriculum. It is shown as the package's approval, naming the
package and the reviewer, and never as a project approval. A curriculum with
no matching record follows the local review lifecycle of ADR 0015.

## Consequences

- A second language needs an adapter package and a content package, and
  neither changes core code (ADR 0023).
- Content cannot shadow or change bundled content, so a reference to an ID
  and version always means the same content, and an approved curriculum's
  digest never changes underneath a learner.
- A package's approval record is a statement by the package's authors. It
  is reviewed outside the project and is not an authenticated signature.
- `content remove` refuses while a learner's records or another installed
  package use the package (Q-080). It finds uses by scanning the record
  files, except copies of package content, for the package's curricula and
  languages (Q-081). Deleting a
  package's folder by hand still skips that check.
- `content upgrade` replaces an installed package with a higher version of
  the same package_id (Q-083). It refuses when the new version drops a
  curriculum revision or language that records use, or when another
  installed package would fail (Q-082), and when a kept revision that
  records use has changed content, because approved content is never
  edited in place (Q-084). It never changes records.
  `content install` still refuses every collision (Q-077).
- Out of scope (Q-078; removal added by Q-080, upgrade by Q-083):
  - downloading packages;
  - Markdown lessons;
  - moving the bundled Go content into a package;
  - signatures;
  - downgrades, migrating records to new revisions, and keeping pieces of
    the old version on upgrade.

## Human approval

Given by the maintainer on 2026-12-17. The design choices were made by the
maintainer the same day (Q-075 to Q-078).
