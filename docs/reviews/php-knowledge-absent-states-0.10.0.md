# Review: PHP absent version states, knowledge 0.10.0

Status: pending maintainer review. Package `php-content` 0.10.0, WORK-031
(FEATURE-054).

Knowledge 0.10.0 adds no fact. Each of the 63 rows below was already
`unknown` with the note "Not available before PHP 8.N, which introduced it."
and a citation of the entity's PHP Manual page. FEATURE-054 adds the
`absent` state for that case, so each row is now `absent`, with its note
unchanged. Each row also cites the source its note names: the migration
guide of the release that added the entity (a `php-migration-8N-new` record), which
that release's row already cited. For an extension such as `stdlib-random`,
the absence is the extension's: functions it now holds, such as
`random_int`, are separate entities that exist in every snapshot.
A script drafted the conversion from the notes, with
AI assistance (Claude Code, 2026-12-26).
`tests/unit/test_php_content_package.py` checks the rows and what stays
unknown.

## Converted rows

| Entity | Absent in | Evidence | Note |
| --- | --- | --- | --- |
| `type-never` | 8.0 | `php-manual-type-declarations`, `php-migration-81-new` | Not available before PHP 8.1, which introduced it. |
| `type-intersection` | 8.0 | `php-manual-type-declarations`, `php-migration-81-new` | Not available before PHP 8.1, which introduced it. |
| `type-dnf` | 8.0 | `php-manual-type-declarations`, `php-migration-82-new` | Not available before PHP 8.2, which introduced it. |
| `type-dnf` | 8.1 | `php-manual-type-declarations`, `php-migration-82-new` | Not available before PHP 8.2, which introduced it. |
| `feature-typed-class-constants` | 8.0 | `php-manual-type-declarations`, `php-manual-class-constants`, `php-migration-83-new` | Not available before PHP 8.3, which introduced it. |
| `feature-typed-class-constants` | 8.1 | `php-manual-type-declarations`, `php-manual-class-constants`, `php-migration-83-new` | Not available before PHP 8.3, which introduced it. |
| `feature-typed-class-constants` | 8.2 | `php-manual-type-declarations`, `php-manual-class-constants`, `php-migration-83-new` | Not available before PHP 8.3, which introduced it. |
| `syntax-pipe-operator` | 8.0 | `php-manual-functional-operators`, `php-migration-85-new` | Not available before PHP 8.5, which introduced it. |
| `syntax-pipe-operator` | 8.1 | `php-manual-functional-operators`, `php-migration-85-new` | Not available before PHP 8.5, which introduced it. |
| `syntax-pipe-operator` | 8.2 | `php-manual-functional-operators`, `php-migration-85-new` | Not available before PHP 8.5, which introduced it. |
| `syntax-pipe-operator` | 8.3 | `php-manual-functional-operators`, `php-migration-85-new` | Not available before PHP 8.5, which introduced it. |
| `syntax-pipe-operator` | 8.4 | `php-manual-functional-operators`, `php-migration-85-new` | Not available before PHP 8.5, which introduced it. |
| `syntax-first-class-callable` | 8.0 | `php-manual-first-class-callable`, `php-migration-81-new` | Not available before PHP 8.1, which introduced it. |
| `feature-asymmetric-visibility` | 8.0 | `php-manual-visibility`, `php-migration-84-new` | Not available before PHP 8.4, which introduced it. |
| `feature-asymmetric-visibility` | 8.1 | `php-manual-visibility`, `php-migration-84-new` | Not available before PHP 8.4, which introduced it. |
| `feature-asymmetric-visibility` | 8.2 | `php-manual-visibility`, `php-migration-84-new` | Not available before PHP 8.4, which introduced it. |
| `feature-asymmetric-visibility` | 8.3 | `php-manual-visibility`, `php-migration-84-new` | Not available before PHP 8.4, which introduced it. |
| `feature-property-hooks` | 8.0 | `php-manual-property-hooks`, `php-manual-interfaces`, `php-manual-abstract`, `php-migration-84-new` | Not available before PHP 8.4, which introduced it. |
| `feature-property-hooks` | 8.1 | `php-manual-property-hooks`, `php-manual-interfaces`, `php-manual-abstract`, `php-migration-84-new` | Not available before PHP 8.4, which introduced it. |
| `feature-property-hooks` | 8.2 | `php-manual-property-hooks`, `php-manual-interfaces`, `php-manual-abstract`, `php-migration-84-new` | Not available before PHP 8.4, which introduced it. |
| `feature-property-hooks` | 8.3 | `php-manual-property-hooks`, `php-manual-interfaces`, `php-manual-abstract`, `php-migration-84-new` | Not available before PHP 8.4, which introduced it. |
| `feature-readonly` | 8.0 | `php-manual-properties`, `php-migration-81-new` | Not available before PHP 8.1, which introduced it. |
| `feature-enums` | 8.0 | `php-manual-enum-basics`, `php-manual-enum-backed`, `php-manual-enum-listing`, `php-migration-81-new` | Not available before PHP 8.1, which introduced it. |
| `feature-new-in-initializers` | 8.0 | `php-manual-constructors`, `php-manual-function-arguments`, `php-migration-81-new` | Not available before PHP 8.1, which introduced it. |
| `feature-override-attribute` | 8.0 | `php-manual-override`, `php-migration-83-new` | Not available before PHP 8.3, which introduced it. |
| `feature-override-attribute` | 8.1 | `php-manual-override`, `php-migration-83-new` | Not available before PHP 8.3, which introduced it. |
| `feature-override-attribute` | 8.2 | `php-manual-override`, `php-migration-83-new` | Not available before PHP 8.3, which introduced it. |
| `feature-fibers` | 8.0 | `php-manual-fibers`, `php-migration-81-new` | Not available before PHP 8.1, which introduced it. |
| `stdlib-random` | 8.0 | `php-manual-book-random`, `php-migration-82-new` | Not available before PHP 8.2, which introduced it. |
| `stdlib-random` | 8.1 | `php-manual-book-random`, `php-migration-82-new` | Not available before PHP 8.2, which introduced it. |
| `stdlib-uri` | 8.0 | `php-manual-book-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `stdlib-uri` | 8.1 | `php-manual-book-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `stdlib-uri` | 8.2 | `php-manual-book-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `stdlib-uri` | 8.3 | `php-manual-book-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `stdlib-uri` | 8.4 | `php-manual-book-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `api-array-is-list` | 8.0 | `php-manual-fn-array-is-list`, `php-migration-81-new-functions` | Not available before PHP 8.1, which introduced it. |
| `api-array-find` | 8.0 | `php-manual-fn-array-find`, `php-migration-84-new-functions` | Not available before PHP 8.4, which introduced it. |
| `api-array-find` | 8.1 | `php-manual-fn-array-find`, `php-migration-84-new-functions` | Not available before PHP 8.4, which introduced it. |
| `api-array-find` | 8.2 | `php-manual-fn-array-find`, `php-migration-84-new-functions` | Not available before PHP 8.4, which introduced it. |
| `api-array-find` | 8.3 | `php-manual-fn-array-find`, `php-migration-84-new-functions` | Not available before PHP 8.4, which introduced it. |
| `api-array-first` | 8.0 | `php-manual-fn-array-first`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-first` | 8.1 | `php-manual-fn-array-first`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-first` | 8.2 | `php-manual-fn-array-first`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-first` | 8.3 | `php-manual-fn-array-first`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-first` | 8.4 | `php-manual-fn-array-first`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-last` | 8.0 | `php-manual-fn-array-last`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-last` | 8.1 | `php-manual-fn-array-last`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-last` | 8.2 | `php-manual-fn-array-last`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-last` | 8.3 | `php-manual-fn-array-last`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-array-last` | 8.4 | `php-manual-fn-array-last`, `php-migration-85-new-functions` | Not available before PHP 8.5, which introduced it. |
| `api-json-validate` | 8.0 | `php-manual-fn-json-validate`, `php-migration-83-new-functions` | Not available before PHP 8.3, which introduced it. |
| `api-json-validate` | 8.1 | `php-manual-fn-json-validate`, `php-migration-83-new-functions` | Not available before PHP 8.3, which introduced it. |
| `api-json-validate` | 8.2 | `php-manual-fn-json-validate`, `php-migration-83-new-functions` | Not available before PHP 8.3, which introduced it. |
| `api-random-randomizer` | 8.0 | `php-manual-class-random-randomizer`, `php-migration-82-new` | Not available before PHP 8.2, which introduced it. |
| `api-random-randomizer` | 8.1 | `php-manual-class-random-randomizer`, `php-migration-82-new` | Not available before PHP 8.2, which introduced it. |
| `api-mb-str-pad` | 8.0 | `php-manual-fn-mb-str-pad`, `php-migration-83-new-functions` | Not available before PHP 8.3, which introduced it. |
| `api-mb-str-pad` | 8.1 | `php-manual-fn-mb-str-pad`, `php-migration-83-new-functions` | Not available before PHP 8.3, which introduced it. |
| `api-mb-str-pad` | 8.2 | `php-manual-fn-mb-str-pad`, `php-migration-83-new-functions` | Not available before PHP 8.3, which introduced it. |
| `api-uri-rfc3986-uri` | 8.0 | `php-manual-class-uri-rfc3986-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `api-uri-rfc3986-uri` | 8.1 | `php-manual-class-uri-rfc3986-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `api-uri-rfc3986-uri` | 8.2 | `php-manual-class-uri-rfc3986-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `api-uri-rfc3986-uri` | 8.3 | `php-manual-class-uri-rfc3986-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |
| `api-uri-rfc3986-uri` | 8.4 | `php-manual-class-uri-rfc3986-uri`, `php-migration-85-new-classes` | Not available before PHP 8.5, which introduced it. |

## What stays unknown

`tool-psalm` in PHP 8.0 and 8.1 stays `unknown`. The Psalm documentation
(`psalm-doc-psalm-7`, `psalm-doc-installation`) says only that Psalm 7 runs on
64-bit PHP 8.2 to 8.6 and that the latest version requires PHP 8.2 or newer.
It does not say whether an older Psalm release supports PHP 8.0 or 8.1, so no
source settles the question.

## Curricula

The draft curricula 0.3.0 keep their knowledge 0.9.0 snapshot.
`tests/unit/test_php_curricula.py` checks that every state at PHP 8.5 is
unchanged and that the model differs from the snapshot only by these rows.
At PHP 8.0, the upgrade curriculum's source version, these rows changed
from one unavailable state to another.
