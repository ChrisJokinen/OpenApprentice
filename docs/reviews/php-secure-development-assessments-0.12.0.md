# Review: PHP secure development assessments 1.0.0

Status: pending maintainer review. Package `php-content` 0.12.0, WORK-030
(FEATURE-056).

Two assessments for `php-secure-development`, drafted with AI
assistance (Claude Code): a practical that builds a feature securely,
and a code review that finds, fixes, and reproduces planted
vulnerabilities. Both ship as `review_required`, list all twelve of the
competency's objectives, and use the shared Composer and PHPUnit
setup of the earlier PHP assessments. The knowledge they draw on has
its own [review record](php-security-knowledge-0.12.0.md).

## Practical: accounts, comments, and downloads

Build login with throttling, a comment form, a search, and a file download that resist SQL injection, brute force, session fixation, cross-site request forgery, cross-site scripting, and path traversal, test each with an attack input, and explain the decisions.

- Types: `practical_implementation`, `independent_challenge`; difficulty advanced; 90 minutes.
- Dimensions: `implementation`, `independence`.
- Tasks: `implement`, `explain`, each A0 or A1.
- Evidence: `source` (source_reference); `test-run` (test_result); `explanation` (learner_explanation).
- Rubric, all required: `implementation`, `attack-tests`, `explanation`.
- Verification: `phpunit` in the sandbox. Human review: no.

The learner's tests must include an attack input for each risk the
instructions name: SQL injection (a UNION that supplies a known hash, and
a search for `' OR '1'='1`), brute force (five failures, then a sixth
attempt inside and after the 15-minute window), session fixation,
cross-site request forgery (a wrong token, and an empty token when the
session has none), cross-site scripting (markup in text, a quote in an
attribute, and a `javascript:` URL), and path traversal (`../` and a
null byte).

## Code review: reviewing a vulnerable application

Review a short PHP application for vulnerabilities, report each with its location, attack, risk, and fix, fix the application, and reproduce each attack in a test that fails before the fix and passes after it.

- Types: `code_review`, `debugging`; difficulty advanced; 90 minutes.
- Dimensions: `understanding`, `recognition`, `troubleshooting`.
- Tasks: `findings`, `fix`, `reproduce`, each A0 or A1.
- Evidence: `findings` (code_review_finding); `source` (source_reference); `given-run` (test_result); `test-run` (test_result).
- Rubric, all required: `findings`, `risk`, `fixes`, `reproductions`.
- Verification: `phpunit` in the sandbox. Human review: required.

The project is four files, 169 lines, embedded in the findings task.
Its rubric indicators are generic and name no planted flaw, so the
assessment does not give the answers away. The human review reason
points the reviewer to this record; the assessment's limitations say
that a learner can read it here, in the open repository.

## Answer key

| Plant | Location | Attack | Entities | Fix |
| --- | --- | --- | --- | --- |
| 1 | `src/Accounts.php:34` | The email `x' UNION SELECT 1, 'HASH' --`, where HASH is `password_hash('pw', PASSWORD_DEFAULT)`, with the password `pw`, logs in as user 1 without knowing that user's password. | `concept-sql-injection`, `concept-untrusted-input` | Prepare `SELECT id, password_hash FROM users WHERE email = ?` and execute it with `[$email]`. |
| 2 | `src/Comments.php:59` | An author `<script>alert(1)</script>` runs script in every reader's page; a website `https://example.com/" onmouseover="alert(1)` leaves the attribute and adds a handler; a website `javascript:alert(1)` runs script when the link is followed. | `concept-contextual-output-encoding`, `api-htmlspecialchars` | Encode the author and the website with `htmlspecialchars()`, and link the website only when its scheme is http or https. |
| 3 | `src/Accounts.php:39` | Session fixation: an attacker who made the victim use a session ID they know, or who learned the ID before login, holds an authenticated session once the victim logs in, because the ID does not change. | `concept-session-security`, `api-session-regenerate-id` | Call `session_regenerate_id()` after the password is verified and before storing `user_id`, and fail the login if it returns false. Passing true deletes the old session at once, which the manual advises against: a request still using the old ID on an unstable network would lose its session. |
| 4 | `src/Files.php:16` | `download('../../config/bootstrap.php')` reads a file outside the documents directory, and any file the web server's user can read is exposed the same way. | `concept-filesystem-security`, `concept-untrusted-input` | Reject a name holding a null byte, resolve the path with `realpath()`, and serve it only when it is a file whose directory is the documents directory. |
| 5 | `src/Comments.php:34` | A page on another site submits a form to the comment URL; the victim's browser can send their session cookie with it, since PHP sets no SameSite attribute by default, and the comment is posted in their name, because `add` checks no token. | `concept-csrf` | Check the form token in `add` exactly as in `delete`, after fixing that check (plant 6). |
| 6 | `src/Comments.php:47` | `!=` compares two numeric strings as numbers, so the token `0` matches a session token such as `0e` followed by 62 digits; and the comparison's time depends on where the strings differ. | `concept-csrf`, `api-hash-equals`, `syntax-comparison-logical-operators` | Compare with `hash_equals($expected, $given)` after checking that both are strings, and reject the request when the session has no token. |
| 7 | `config/bootstrap.php:7` | Any error, such as the PDOException from a stray quote in plant 1, is shown to the visitor with its message, file, and line, and nothing is logged. | `concept-production-error-reporting` | Set `display_errors` to `0`, `log_errors` to `1`, and `error_log` to a file outside the web root. |
| 8 | `src/Files.php:41` | An uploaded `shell.php` is stored in the web root under its own name and, on a server that runs `.php` files in the web root as usual, runs as PHP when requested; an upload with an existing name overwrites that file, since `move_uploaded_file()` overwrites. | `concept-file-uploads`, `api-move-uploaded-file`, `concept-untrusted-input` | Store uploads outside the web root, such as in `storage/uploads/`, under a generated name such as `bin2hex(random_bytes(16))`, and keep the client's name only as data. |

Also correct findings, not planted, which a reviewer credits:

- `src/Accounts.php` `login()` has no throttle, so a password can be guessed without limit (`concept-authentication-throttling`).
- `src/Accounts.php` `login()` skips `password_verify()` for an unknown email, so the response time tells which emails have accounts (`concept-authentication-throttling`).
- `config/bootstrap.php` leaves the session settings at their defaults (on PHP 8.5 with no php.ini, strict mode, HttpOnly, and Secure are off and SameSite is empty) (`concept-session-security`).

False-positive guard: `src/Comments.php:58`. The ORDER BY interpolates `$sort`, which can only be a value of the `ORDERS` constant: a placeholder cannot stand for it, and an allowed list is the documented approach. Not a finding.

Every plant is taught by the entities named in its row. Plant 6's
reproduction plants a numeric-looking session token; such a token is
improbable from `bin2hex(random_bytes(32))`, but the loose comparison
accepts it, and the timing leak that `hash_equals()` closes cannot be
shown by a test. Plant 8's reproduction checks the target path, because
`move_uploaded_file()` refuses any file not uploaded through HTTP POST.

## How it was checked

Reference solutions ran through the container sandbox, as
`apprentice assessment verification run` does, under PHPUnit 13 on
PHP 8.5.14. The practical's solution passed its tests. The review's
fixed project passed its eight reproduction tests, and the same tests
run against the project as given failed all eight, each on an
assertion. A probe showed that sessions start and change their ID under
PHPUnit, whose output does not count as sent headers, and that
`session_regenerate_id()` fails after an `echo`. No solution is shipped.

## Not reviewed

- Whether 90 minutes suits each assessment.
- Whether a reviewer needs more than this answer key to judge findings
  that describe a valid attack in other words.

## Maintainer decision

Pending. Approval changes each assessment to `draft` and names the
reviewer in `provenance`.
