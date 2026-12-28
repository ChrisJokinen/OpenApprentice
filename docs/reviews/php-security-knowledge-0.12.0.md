# Review: PHP security knowledge, php-content 0.12.0

Status: pending maintainer review. Package `php-content` 0.12.0, WORK-030
(FEATURE-056).

FEATURE-056 adds the security engineering area: twelve knowledge
entities, their objectives in both curricula, and the engineering
competency `php-secure-development` in a new taxonomy version,
`php-8-5-competencies` 1.3.0. Its two assessments have their own
[review record](php-secure-development-assessments-0.12.0.md). The
content was drafted with AI assistance (Claude Code). Knowledge
metadata is 0.12.0; both curricula are 0.4.0.

## Sources

The developer chose the sources on 2026-12-28: the PHP Manual, and the
OWASP Cheat Sheet Series only for topics the manual does not cover.
Nine entities rest on the manual and are `documented`. Three rest on
OWASP and are `inferred`: an OWASP page is a secondary source, so it
cannot make an entity documented (conflict C-014). OWASP text is
CC-BY-SA-4.0; the entities paraphrase it and copy none of it, and the
package's attribution names the series.

## Entities

| Entity | Kind | Assertion | Evidence | Example |
| --- | --- | --- | --- | --- |
| `concept-untrusted-input` | concept | documented | `php-manual-security-variables` | `example-concept-untrusted-input` |
| `concept-sql-injection` | concept | documented | `php-manual-security-sql-injection` | `example-concept-sql-injection` |
| `concept-filesystem-security` | concept | documented | `php-manual-security-filesystem`, `php-manual-security-nullbytes` | `example-concept-filesystem-security` |
| `concept-production-error-reporting` | concept | documented | `php-manual-security-errors` | none |
| `concept-session-security` | concept | documented | `php-manual-session-management`, `php-manual-session-ini`, `php-migration-84-deprecated` | none |
| `api-session-regenerate-id` | api | documented | `php-manual-fn-session-regenerate-id` | `example-api-session-regenerate-id` |
| `concept-file-uploads` | concept | documented | `php-manual-file-upload-post`, `php-manual-file-upload-pitfalls`, `php-migration-81-new-features` | none |
| `api-move-uploaded-file` | api | documented | `php-manual-fn-move-uploaded-file` | `example-api-move-uploaded-file` |
| `concept-keeping-current` | concept | documented | `php-manual-security-current`, `php-supported-versions` | none |
| `concept-csrf` | concept | inferred | `owasp-csrf-prevention`, `php-manual-session-management` | `example-concept-csrf` |
| `concept-authentication-throttling` | concept | inferred | `owasp-authentication` | none |
| `concept-contextual-output-encoding` | concept | inferred | `owasp-xss-prevention`, `php-manual-fn-htmlspecialchars`, `php-manual-fn-rawurlencode` | `example-concept-contextual-output-encoding` |

Every entity is in each snapshot from 8.0 to 8.5; the two change
records below mark a changed state, in 8.1 and in 8.4.

### Entities without an example

An entity gets an example only where a command-line run on PHP 8.5.14
shows the documented behavior. Each example ran in the pinned sandbox
image and printed exactly its expected output.

- `concept-production-error-reporting`: What matters is what a visitor sees in an HTTP response, which a command-line run does not show.
- `concept-session-security`: The cookie settings it recommends take effect only in an HTTP response; a command-line run shows the defaults, recorded in its semantics.
- `concept-file-uploads`: $_FILES is filled only by an HTTP POST upload, which a command-line run cannot make.
- `concept-keeping-current`: Advice to update PHP and follow its supported versions; no script shows it.
- `concept-authentication-throttling`: A design rule from OWASP with no PHP API of its own; the practical assessment exercises it.

## Evidence

| Evidence | Source | License |
| --- | --- | --- |
| `php-manual-security-sql-injection` | <https://www.php.net/manual/en/security.database.sql-injection.php> | CC-BY-3.0 |
| `php-manual-security-variables` | <https://www.php.net/manual/en/security.variables.php> | CC-BY-3.0 |
| `php-manual-security-filesystem` | <https://www.php.net/manual/en/security.filesystem.php> | CC-BY-3.0 |
| `php-manual-security-nullbytes` | <https://www.php.net/manual/en/security.filesystem.nullbytes.php> | CC-BY-3.0 |
| `php-manual-security-errors` | <https://www.php.net/manual/en/security.errors.php> | CC-BY-3.0 |
| `php-manual-security-current` | <https://www.php.net/manual/en/security.current.php> | CC-BY-3.0 |
| `php-manual-session-management` | <https://www.php.net/manual/en/features.session.security.management.php> | CC-BY-3.0 |
| `php-manual-session-ini` | <https://www.php.net/manual/en/session.security.ini.php> | CC-BY-3.0 |
| `php-manual-fn-session-regenerate-id` | <https://www.php.net/manual/en/function.session-regenerate-id.php> | CC-BY-3.0 |
| `php-manual-file-upload-post` | <https://www.php.net/manual/en/features.file-upload.post-method.php> | CC-BY-3.0 |
| `php-manual-file-upload-pitfalls` | <https://www.php.net/manual/en/features.file-upload.common-pitfalls.php> | CC-BY-3.0 |
| `php-manual-fn-move-uploaded-file` | <https://www.php.net/manual/en/function.move-uploaded-file.php> | CC-BY-3.0 |
| `php-manual-fn-rawurlencode` | <https://www.php.net/manual/en/function.rawurlencode.php> | CC-BY-3.0 |
| `php-migration-81-new-features` | <https://www.php.net/manual/en/migration81.new-features.php> | CC-BY-3.0 |
| `owasp-csrf-prevention` | <https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html> | CC-BY-SA-4.0 |
| `owasp-authentication` | <https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html> | CC-BY-SA-4.0 |
| `owasp-xss-prevention` | <https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html> | CC-BY-SA-4.0 |

## Change records

- `change-php84-session-security-deprecated` (PHP 8.4, deprecated): Changing session.use_only_cookies, session.use_trans_sid, session.trans_sid_tags, session.trans_sid_hosts, or session.referer_check is deprecated.
- `change-php81-file-uploads-modified` (PHP 8.1, modified): File uploads gain a full_path key with the full path the browser sent.

## Relationships

- `concept-sql-injection` uses `api-pdostatement` (documented)
- `concept-untrusted-input` related_to `feature-strict-types` (documented)
- `concept-production-error-reporting` related_to `semantic-error-display-settings` (documented)
- `api-session-regenerate-id` related_to `concept-session-security` (documented)
- `api-move-uploaded-file` related_to `concept-file-uploads` (documented)
- `concept-csrf` related_to `concept-session-security` (documented)
- `concept-contextual-output-encoding` uses `api-htmlspecialchars` (inferred)

## Objectives

One objective per entity in `php-8-5-curriculum` 0.4.0, from
foundation to professional, where the learner designs a login
throttle that cannot be turned against other users. The assessments
ask the learner to secure an unfamiliar feature and explain the
decisions. Every 0.3.0 objective id is kept.

| Objective | Level | Dimension | Prerequisites |
| --- | --- | --- | --- |
| `objective-concept-untrusted-input` | foundation | conceptual_understanding | none |
| `objective-concept-keeping-current` | foundation | toolchain_and_development_workflow | none |
| `objective-concept-production-error-reporting` | beginner | toolchain_and_development_workflow | none |
| `objective-concept-sql-injection` | intermediate | troubleshooting_and_debugging | `objective-concept-untrusted-input`, `objective-api-pdostatement` |
| `objective-concept-filesystem-security` | intermediate | practical_implementation | `objective-concept-untrusted-input` |
| `objective-concept-contextual-output-encoding` | intermediate | practical_implementation | `objective-concept-untrusted-input`, `objective-api-htmlspecialchars` |
| `objective-concept-session-security` | intermediate | practical_implementation | none |
| `objective-api-session-regenerate-id` | intermediate | practical_implementation | `objective-concept-session-security` |
| `objective-concept-file-uploads` | intermediate | practical_implementation | `objective-concept-filesystem-security` |
| `objective-api-move-uploaded-file` | intermediate | practical_implementation | `objective-concept-file-uploads` |
| `objective-concept-csrf` | advanced | practical_implementation | `objective-api-hash-equals`, `objective-concept-session-security` |
| `objective-concept-authentication-throttling` | professional | design_and_engineering_judgment | `objective-api-password-verify`, `objective-concept-session-security` |

New learning paths: `path-php-8-5-foundation`, `path-php-8-5-security`. The two
foundation objectives, untrusted input and keeping PHP current, now come
first in `path-php-8-5-all` and `path-php-8-5-beginner`, before
`objective-syntax-basic`: a beginner meets them before PHP tags.

The upgrade curriculum 0.4.0 adds `objective-concept-file-uploads`, `objective-concept-session-security`: the entities with
a change between PHP 8.0 and 8.5.

## Taxonomy

`php-8-5-competencies` 1.3.0 adds `php-secure-development`: scope
engineering, category software_engineering, engineering area security,
dimensions `understanding`, `recognition`, `implementation`, `troubleshooting`, `independence`, `retention`, criticality
high, prerequisites `php-security-primitives`, `php-databases-with-pdo`.
Each new objective maps to it, and every objective still maps exactly
once. `apprentice content validate` now reports design,
implementation, debugging, operations, and problem_solving as the
uncovered areas.

## Curriculum generator change

Conflict C-014, resolved by the developer on 2026-12-28 (option 1):
curriculum generation and validation now accept an `inferred` entity
when at least one of its evidence items is a `secondary_source`, for any
secondary source, not only OWASP. An inferred entity that cites only
official documentation, and an AI interpretation, still get no
objective. The rule is in
[the curriculum specification](../CURRICULUM_SPECIFICATION.md).

## Facts checked while drafting

- The current manual describes PHP 8.6: `session.use_strict_mode` is on
  by default only from 8.6.0. On PHP 8.5.14 with no php.ini, strict mode,
  `cookie_httponly`, and `cookie_secure` are off, `cookie_samesite` is
  empty, `display_errors` is 1 on the command line, and `log_errors` is 0.
- A path with a null byte makes `file_get_contents()`, `fopen()`, and
  `unlink()` throw ValueError, while `file_exists()` and `is_file()`
  return false.
- `session_regenerate_id()` returns false once output has been sent,
  even on the command line.
- The manual's filesystem page names `basename()`; `realpath()` appears
  there only in a user note, and `open_basedir` is not on the page.
- The manual covers CSRF only in part (sessions do not protect against
  it; SameSite cookies since 7.3), so the token pattern comes from OWASP.
  OWASP names no PHP function for JavaScript or CSS contexts.

## Not reviewed

- Whether each objective's level and prerequisites suit learners.
- Whether `inferred` content should be marked in a learner's view.

## Maintainer decision

Pending. Approval changes the taxonomy and curricula status and names
the reviewer in their provenance.
