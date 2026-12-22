# Content packages

A content package adds language content to OpenApprentice without a framework
release. It can add knowledge models, curricula, competency taxonomies, and
assessments (ADR 0026, FEATURE-036, FEATURE-037, FEATURE-038). Package content
is untrusted data (SECURITY-009): only JSON is read, nothing in a package is
executed, and every check runs again in every command that reads the package.

## Layout

A package is a directory that mirrors the bundled content folders:

```text
my-package/
├── content-package.json
├── knowledge/<language_id>.json
├── curricula/<curriculum_id>-<version>.json
├── curricula/snapshots/<fingerprint>.json
├── curricula/approvals/<curriculum_id>-<version>.json
├── taxonomies/<taxonomy_id>-<version>.json
└── assessments/<assessment_id>-<version>.json
```

The repository's PHP content, [`content-packages/php`](../content-packages/php/content-package.json),
is a package in this layout, and CI validates it.

Every folder is optional, but a package must contain at least one file. Each
file uses the same format as its bundled counterpart, and its name must match
the identity it declares.

## Manifest

`content-package.json` is validated by `content-package.schema.json`:

| Field | Required | Meaning |
| --- | --- | --- |
| `schema_version` | yes | `1` |
| `package_id` | yes | Lowercase identifier, such as `php-content` |
| `version` | yes | `MAJOR.MINOR.PATCH` |
| `name` | yes | Display name |
| `description` | no | One paragraph |
| `license` | yes | The content license, such as `CC-BY-4.0` |
| `attribution` | no | Attribution statements |
| `requires_open_apprentice` | yes | The lowest OpenApprentice version the package works with |
| `files` | yes | Every content file, as `{"path": ..., "sha256": ...}` |

The `sha256` value is the lowercase hex digest of the file's exact bytes.

## Checks

`apprentice content validate PATH` checks a package without installing it. It
needs no environment and reports every problem it finds. A package is refused
when any of these is true:

- the manifest is missing, invalid, or over 16 MiB, or it requires a newer
  OpenApprentice;
- a listed file is missing, outside the package, not in the layout above,
  over 16 MiB, or a symbolic link;
- a file in the package is not listed in the manifest;
- a file's digest differs from the manifest;
- a file fails the schema for its kind, or its name does not match its
  identity;
- a packaged curriculum's status is not `draft` or `generated`;
- a curriculum's knowledge snapshot is neither in the package nor bundled;
- an approval record names no curriculum in the package, or its content
  digest does not match that curriculum;
- a taxonomy names a curriculum that is not available, or does not map it
  correctly;
- the package adds content that is already bundled or already installed
  (Q-077): the same curriculum, taxonomy, or assessment ID and version, or a
  knowledge model for a language that already has one.

## Writing the manifest

Write `content-package.json` with every field except the file list, then run:

```sh
apprentice content manifest ./my-package
```

It replaces `files` with every content file in the package, sorted by path,
with its digest. The other fields keep their values and order. Hidden paths,
such as `.git/`, are ignored. A symbolic link, a file outside the layout, a
file over 16 MiB, or a folder that cannot be read is refused, and nothing is
written. The command then runs
the same checks as `content validate` and reports what is still wrong. Run
it again after every change to a content file.

## Installing and listing

```sh
apprentice content validate ./my-package
apprentice content install ./my-package
apprentice content upgrade ./my-package-v2
apprentice content list
apprentice content remove my-package@1.0.0
```

`content install` runs the same checks against the bundled and installed
content. It then copies the package to
`.apprentice/content/<package_id>/<version>/`, and refuses a package that is
already installed. Getting a package from Git is your own clone: the command
reads only the local directory and makes no network calls (Q-075). Hidden paths in the package, such as `.git/`, are not checked or copied.

`content remove` takes the label `content list` shows. It refuses while
anything still uses the package, lists each use, and removes nothing (Q-080).
A use is either of these (Q-081):

- a record in your environment that names one of the package's curricula
  and its version, such as a learning plan, an assignment, or the review
  history of that curriculum, or that names a language the package adds a
  knowledge model for;
- another installed package that fails its checks without this one.

Imported assessments and applied taxonomies are copies, so they do not stop
a removal. A record folder that cannot be read stops it, because it might
hold a use. A package that already fails its checks is removed without this
search, because nothing can be using its content. Deleting a package's
folder by hand skips these checks and can leave your records referring to
content that is gone.

If a package folder under `content/` cannot be read, `content remove` and
`content upgrade` name it with the reason, such as
`toy-content: unreadable: Permission denied`, instead of saying the package
is not installed.

Install, remove, and upgrade work in hidden `content/.install-*` and
`content/.remove-*` folders. If deleting one fails after the change has
been made, the command still succeeds, and the next install, remove, or
upgrade deletes the leftover (FEATURE-040). A leftover that is a link is
removed without following it. During an upgrade the old version waits in a
`content/.previous-*` folder, which is never deleted automatically: if the
command is stopped before it can put the old version back, you can move it
back to `content/<package_id>/<version>/` yourself. A record nested more than 100 levels deep
cannot be read: the search for uses skips it, as it skips any record it
cannot read, and `records check` reports it invalid.

## Upgrading

`content upgrade` replaces an installed package with a higher version of the
same `package_id` (Q-083). `content install` still refuses every collision
(Q-077). The command refuses, and changes nothing, when:

- no version of the package is installed (use `content install`), the
  version is equal ("already installed"), or it is lower ("downgrades are
  not supported");
- several versions of the package are installed;
- the new package fails the install checks, with the old version left out of
  the collision check;
- the new version drops a curriculum revision or a language that your
  records use, such as `adaptive_learning/records.json:
  toy-curriculum@1.0.0 is not in toy-content@2.0.0`. This is the same scan
  as `content remove`: applied taxonomies and imported assessments are
  copies and do not count, only the dropped content is searched, and a
  record folder that cannot be read stops the upgrade in that case. Authors
  keep old revisions in the new version for this reason (Q-082);
- the new version keeps a curriculum revision that your records use but
  changes its content, its starting status, or whether a package approval
  counts for it, such as `adaptive_learning/records.json:
  toy-curriculum@1.0.0 changed in toy-content@2.0.0`. A kept revision your
  records use must be unchanged: approved content is never edited in place,
  so publish a new revision instead (Q-084);
- another installed package would fail without the old version's content,
  or the new version and the installed packages would depend on each other
  so that neither could load first.

Problems with the package itself are reported first; use and dependency
problems are listed, all of them, once it passes. A broken old version, one
that `content list` shows as skipped, is replaced without the records and dependent checks.

The command holds the environment lock. It stages a copy of the new package,
renames the old version away, moves the new one in, and checks it again. If
that fails, the old version is put back, and the new version's folder is
renamed away before it is deleted, so a half-deleted version is never left
beside the old one. Records are never changed. On
success it prints `Upgraded toy-content@1.0.0 to toy-content@2.0.0.`

Downgrades, moving records to new revisions, and keeping pieces of the old
version are not included.

The course registry (`apprentice course`) is separate: registering a course
does not install content, and installing content does not register a course
(Q-079).

## Loading

With an environment, the knowledge, curriculum, taxonomy, and assessment
commands use installed content beside the bundled content:

- `knowledge list` and `knowledge show`;
- `curriculum list`, `curriculum show`, and the review and plan commands;
- `competency taxonomy list`, `competency taxonomy show`, and
  `student profile init --taxonomy`;
- `assessment catalog` and `assessment import --bundled`.

Every command that reads installed content checks every installed package
again, because installed files can change. A store keeps what it read for the
rest of that command, so a package installed or changed meanwhile is seen by
the next command. A package that fails is skipped, and `content list` shows why. Bundled
content and other packages still load. `curriculum show` names each
revision's source: `bundled`, `local`, or the package label. A local revision
with the same curriculum ID and version replaces a bundled or packaged one.

The refresher, version migration, and `curriculum generate --language`
commands still accept only bundled languages.

## Approvals

A package may ship approval records for its own curricula, in the
[project approval format](architecture/decisions/0024-project-approval-of-bundled-curricula.md).
A record counts only when its content digest matches the curriculum, so a
curriculum it approves is `approved` without a local review (Q-076). It is a
statement by the package's authors, reviewed outside this project, and is not
an authenticated signature. `curriculum show` labels it as a package approval
and never as a project approval:

```text
Package approval: approved by Toy Maintainer on 2026-12-17 (toy package review; package toy-content@1.0.0, not a project approval)
```

`curriculum history` includes the package label as `source`. A curriculum
without a record starts as `draft` and follows the local review lifecycle.

## Not included yet

- downloading packages;
- Markdown lessons;
- moving the bundled Go content into a package;
- signatures.
