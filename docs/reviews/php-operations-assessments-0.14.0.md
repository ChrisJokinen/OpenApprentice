# Review: PHP operations assessments 1.0.0

Status: pending maintainer review. Package `php-content` 0.14.0, WORK-030
(FEATURE-059).

Two assessments for `php-operations`, drafted with AI assistance
(Claude Code): a practical that builds a production readiness check,
and a review of a PHP-FPM pool file, a php.ini, and a deploy script.
Both ship as `review_required`, list all nineteen of the competency's
objectives, and use the shared Composer and PHPUnit setup of the
earlier PHP assessments. The sandbox runs PHPUnit under the CLI with
no PHP-FPM, and the limitations say which objectives are therefore not
exercised. The knowledge they draw on has its own
[review record](php-operations-knowledge-0.14.0.md).

## Practical: a production readiness check

Implement a class that checks PHP's settings and extensions against production's requirements and reports each failure, test a case the given tests miss, and explain why the check takes its values as arguments.

- Types: `practical_implementation`, `independent_challenge`; difficulty intermediate; 75 minutes.
- Dimensions: `implementation`, `independence`.
- Tasks: `implement`, `test`, `explain`, each A0 or A1.
- Evidence: `source` (source_reference); `given-run` (test_result); `test-run` (test_result); `explanation` (learner_explanation).
- Rubric, all required: `implementation`, `own-test`, `explanation`.
- Verification: `phpunit` in the sandbox. Human review: no.

The given project is `src/ReadinessCheck.php`, a stub whose
`failures()` throws, and `tests/ReadinessCheckTest.php`, one test per
requirement R1 to R6. The class takes the settings and the loaded
extensions as arguments, with `ini_get()` and
`get_loaded_extensions()` only as defaults, so every requirement can
be failed by a test in the sandbox; the explanation asks why, and why
a check run with `php` can report other settings than PHP-FPM uses.

## Code review: a pool, a php.ini, and a deploy script

Review a PHP-FPM pool file, a php.ini, and a deploy script for settings and commands that are wrong for production, report each with its location, its consequence, and its fix, fix the files, and show each fix with a test that reads them.

- Types: `code_review`, `debugging`; difficulty advanced; 90 minutes.
- Dimensions: `understanding`, `recognition`, `troubleshooting`.
- Tasks: `findings`, `fix`, `reproduce`, each A0 or A1.
- Evidence: `findings` (code_review_finding); `source` (source_reference); `given-run` (test_result); `test-run` (test_result).
- Rubric, all required: `findings`, `consequence`, `fixes`, `reproductions`.
- Verification: `phpunit` in the sandbox. Human review: required.

The files are `www.conf`, `php.ini`, and `deploy.sh`, 82
lines, embedded in the findings task with line numbers, and with the
server's setup stated in the task. Its rubric indicators are generic
and name no planted problem. The human review reason points the
reviewer to this record; the assessment's limitations say that a
learner can read it here, in the open repository.

## Review answer key

| Plant | Location | Consequence | Entities | Fix |
| --- | --- | --- | --- | --- |
| 1 | `www.conf:14` | `pm.start_servers` is 20, above `pm.max_spare_servers` (6) and `pm.max_children` (10), so PHP-FPM refuses the pool and the site does not start: `php-fpm -t` reports `pm.start_servers(20) must not be less than pm.min_spare_servers(2) and not greater than pm.max_spare_servers(6)` and exits 78 (observed in the FPM test image). | `concept-fpm-process-manager` | Start between the spare-server limits, such as `pm.start_servers = 4`, and test the pool file with `php-fpm -t` before deploying it. |
| 2 | `www.conf:28` | The pool turns `display_errors` on for every request, overriding php.ini's `Off`, and a `php_admin_flag` cannot be overridden with `ini_set()`: error messages, with file paths, are printed into the pages visitors see. | `tool-php-fpm`, `semantic-error-display-settings` | Set `php_admin_flag[display_errors] = off`, or remove the line and keep php.ini's `display_errors = Off`; errors still go to the pool's error log. |
| 3 | `deploy.sh:19` | With `opcache.validate_timestamps = 0` (`php.ini:32`), PHP-FPM never checks whether a cached script changed, so after the checkout the site keeps running the old release's code. The deploy's `opcache_reset()` runs in the `php` command's own process, whose cache is not PHP-FPM's (and is off, since `opcache.enable_cli` is 0), so it clears nothing the site uses (observed in the FPM test image). | `concept-opcache-production-settings`, `api-opcache-invalidate` | Restart PHP-FPM after the checkout, here with `service php-fpm restart`, so its cache starts empty; turning `validate_timestamps` back on is also a fix, at the cost of checking timestamps. |
| 4 | `php.ini:18` | `post_max_size` (8M) is smaller than `upload_max_filesize` (20M, `php.ini:19`), so a photo over about 8 MB makes the request's POST data too large: `$_POST` and `$_FILES` are empty, and the upload form sees no fields at all rather than an upload error. | `semantic-request-size-limits` | Make `post_max_size` larger than `upload_max_filesize`, such as `24M`. |
| 5 | `php.ini:9` | A bare number is bytes: `memory_limit = 256` is 256 bytes, which PHP refuses at startup with the warning `Failed to set memory limit to 256 bytes`, keeping the default, 128M (observed in the FPM test image). The limit meant to be 256M is 128M, so requests that need more stop with an `Allowed memory size` fatal error. | `semantic-memory-limit` | Write the unit: `memory_limit = 256M`. |
| 6 | `php.ini:23` | `zend.assertions = 1` compiles and runs every `assert()` in production, where php.ini-production sets -1: the checks cost time on every request, and a failing one throws `AssertionError` into a visitor's request. | `concept-php-ini-production-files`, `api-assert` | Set `zend.assertions = -1`, as php.ini-production does. |
| 7 | `deploy.sh:12` | The install has no `--no-dev`, so the `require-dev` packages, such as PHPUnit, and the `autoload-dev` test code are installed on the production server and can be loaded there. | `concept-composer-production-install` | Add `--no-dev` to the install, or set `COMPOSER_NO_DEV=1` in the deploy's environment. |
| 8 | `deploy.sh:15` | `--ignore-platform-reqs` installs even when the server lacks the PHP version or an extension the shop requires, such as `ext-intl`, and Composer 2.11.4 then leaves the ignored requirement out of the generated platform check, so the site loads and fails only when code first calls the missing extension. | `concept-composer-platform-check` | Remove the option, so `composer install` stops, with exit status 2, on a server that lacks a requirement; `composer check-platform-reqs` checks a server the same way. |

Also correct findings, not planted, which a reviewer credits:

- `deploy.sh` checks out the new release in the live directory before `composer install`, so a failing install leaves the new code running with the old `vendor` directory.

False-positive guard: `php.ini:33`. `opcache.revalidate_freq` is ignored while `opcache.validate_timestamps` is disabled (OPcache configuration page), so it has no effect here: a finding that the 60-second interval delays new code is wrong.

Every row is taught by the entities named in it.

## How it was checked

Reference solutions ran through the container sandbox, as
`apprentice assessment verification run` does, under PHPUnit 13 on
PHP 8.5.14.

Practical, given project: every given test failed (`testR1DisplayedErrorsFail`, `testR2ABareNumberIsBytes`, `testR3PostDataMustHoldTheUpload`, `testR4OpcacheMustBeEnabled`, `testR5EachMissingExtensionIsReported`, `testR6AssertionsMustNotBeCompiled`), because the stub throws.

Practical, reference solution with its own edge-case test: passed.

Each fault solution is the reference with one requirement ignored:

Fault run R1: requirement R1 ignored; the given suite failed `testR1DisplayedErrorsFail` only.
Fault run R2: requirement R2 ignored; the given suite failed `testR2ABareNumberIsBytes` only.
Fault run R3: requirement R3 ignored; the given suite failed `testR3PostDataMustHoldTheUpload` only.
Fault run R4: requirement R4 ignored; the given suite failed `testR4OpcacheMustBeEnabled` only.
Fault run R5: requirement R5 ignored; the given suite failed `testR5EachMissingExtensionIsReported` only.
Fault run R6: requirement R6 ignored; the given suite failed `testR6AssertionsMustNotBeCompiled` only.

Review, given files with the reference tests: every plant's test
failed on an assertion (`testPoolStartsWithinItsLimits`, `testPoolDoesNotDisplayErrors`, `testDeployMakesPhpFpmUseTheNewCode`, `testPostDataCanHoldAnUpload`, `testMemoryLimitIsInMegabytes`, `testAssertionsAreNotCompiled`, `testInstallLeavesOutDevelopmentPackages`, `testInstallChecksThePlatform`).

Review, fixed files: passed.

`php-fpm -t` in the FPM test image, with the pool's log and socket
directories created first:

```text
== given
[30-Dec-2026 00:44:35] ALERT: [pool www] pm.start_servers(20) must not be less than pm.min_spare_servers(2) and not greater than pm.max_spare_servers(6)
[30-Dec-2026 00:44:35] ERROR: failed to post process the configuration
[30-Dec-2026 00:44:35] ERROR: FPM initialization failed
exit 78
== fixed
[30-Dec-2026 00:44:35] NOTICE: configuration file /w/fixed.conf test is successful
exit 0
```

No solution is shipped.

## Not reviewed

- Whether 75 and 90 minutes suit the assessments.
- Whether the practical's given-run, which fails every test because
  the stub throws, is worth requiring.
- Whether the also-valid deploy finding, general deployment practice
  the knowledge does not cite, should stay in the key.

## Maintainer decision

Pending. Approval changes each assessment to `draft` and names the
reviewer in `provenance`.
