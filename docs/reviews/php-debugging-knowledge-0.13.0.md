# Review: PHP debugging knowledge, php-content 0.13.0

Status: pending maintainer review. Package `php-content` 0.13.0, WORK-030
(FEATURE-057).

FEATURE-057 adds the debugging engineering area: nineteen knowledge
entities, their objectives in both curricula, and the engineering
competency `php-debugging` in a new taxonomy version,
`php-8-5-competencies` 1.4.0. Its two assessments have their own
[review record](php-debugging-assessments-0.13.0.md). The content was
drafted with AI assistance (Claude Code). Knowledge metadata is
0.13.0; both curricula are 0.5.0.

## Corrections in 0.13.1

0.13.0 merged before its pull request review comments were answered.
0.13.1 (FEATURE-058) corrects the one fact they raised, observed in the
pinned PHP 8.5.14 image:

- `print_r`: without its second argument it prints and returns true, so
  under `declare(strict_types=1)` the call `error_log(print_r($value))`
  prints the value and then throws TypeError, because `error_log()` takes
  a string; only without strict types does it log 1. Concatenating first,
  `error_log('row ' . print_r($value))`, logs `row 1` in both modes. The
  `api-print-r` semantics, the `example-api-print-r` purpose, and the
  `objective-api-print-r` outcome now say so. The example code is
  unchanged.
- Knowledge metadata is 0.13.1; both curricula are 0.5.1 and
  `php-8-5-competencies` is 1.4.1, replacing 0.5.0 and 1.4.0 because a
  curriculum's content never changes under the same version (Q-084).
  Nothing else in them changed. Review plant 8 of
  `php-debugging-review` concatenates before logging, so its answer key
  is right and unchanged.

## Sources

The developer chose the sources on 2026-12-28: the PHP Manual, and
the Xdebug documentation at xdebug.org. Fourteen entities rest on the
manual. Five rest on xdebug.org, which states "Copyright 2002-2026 by
Derick Rethans. All rights reserved." and gives no license, so its
evidence records have license null, the package's attribution names
the copyright holder, and the entities paraphrase it, copying no text
and no example. Every Xdebug fact a command-line run can show is also
our own observation of Xdebug 3.5.3, recorded as
`toolchain_observation` evidence; those four entities are `observed`.
Step debugging, which no offline run can show, is `documented` from
xdebug.org alone.

## Entities

| Entity | Kind | Assertion | Basis | Evidence | Example |
| --- | --- | --- | --- | --- | --- |
| `api-debug-backtrace` | api | documented | PHP Manual | `php-manual-fn-debug-backtrace`, `php-manual-fn-debug-print-backtrace`, `php-migration-80-incompatible` | `example-api-debug-backtrace` |
| `semantic-exception-chaining` | semantic | documented | PHP Manual | `php-manual-class-exception`, `php-manual-exception-getprevious` | `example-semantic-exception-chaining` |
| `concept-reading-stack-traces` | concept | documented | PHP Manual | `php-manual-class-exception`, `php-manual-exception-gettraceasstring` | `example-concept-reading-stack-traces` |
| `api-var-dump` | api | documented | PHP Manual | `php-manual-fn-var-dump` | `example-api-var-dump` |
| `api-var-export` | api | documented | PHP Manual | `php-manual-fn-var-export`, `php-migration-82-incompatible` | `example-api-var-export` |
| `api-print-r` | api | documented | PHP Manual | `php-manual-fn-print-r` | `example-api-print-r` |
| `api-error-log` | api | documented | PHP Manual | `php-manual-fn-error-log`, `php-manual-error-configuration` | `example-api-error-log` |
| `api-assert` | api | documented | PHP Manual | `php-manual-fn-assert`, `php-migration-80-incompatible`, `php-migration-83-deprecated` | `example-api-assert` |
| `api-register-shutdown-function` | api | documented | PHP Manual | `php-manual-fn-register-shutdown-function` | `example-api-register-shutdown-function` |
| `api-error-get-last` | api | documented | PHP Manual | `php-manual-fn-error-get-last` | `example-api-error-get-last` |
| `api-set-exception-handler` | api | documented | PHP Manual | `php-manual-fn-set-exception-handler`, `php-migration-85-new-functions` | `example-api-set-exception-handler` |
| `syntax-error-control-operator` | syntax | documented | PHP Manual | `php-manual-errorcontrol-operator`, `php-migration-80-incompatible` | `example-syntax-error-control-operator` |
| `semantic-error-reporting-levels` | semantic | documented | PHP Manual | `php-manual-errorfunc-constants`, `php-manual-fn-error-reporting`, `php-manual-error-configuration`, `php-manual-fn-set-error-handler`, `php-migration-80-incompatible`, `php-migration-84-deprecated` | `example-semantic-error-reporting-levels` |
| `tool-phpdbg` | toolchain | documented | PHP Manual; observed in the pinned image | `php-manual-book-phpdbg`, `php-image-phpdbg-8514` | none |
| `tool-xdebug` | toolchain | observed | observed in the Xdebug image; xdebug.org | `xdebug-docs-compat`, `xdebug-docs-install`, `xdebug-docs-upgrade-guide`, `xdebug-image-353` | none |
| `concept-xdebug-modes` | concept | observed | observed in the Xdebug image; xdebug.org | `xdebug-docs-compat`, `xdebug-docs-all-settings`, `xdebug-image-353` | `example-concept-xdebug-modes` |
| `concept-xdebug-develop-mode` | concept | observed | observed in the Xdebug image; xdebug.org | `xdebug-docs-compat`, `xdebug-docs-develop`, `xdebug-image-353` | `example-concept-xdebug-develop-mode` |
| `api-xdebug-info` | api | observed | observed in the Xdebug image; xdebug.org | `xdebug-docs-compat`, `xdebug-docs-all-functions`, `xdebug-image-353` | `example-api-xdebug-info` |
| `concept-xdebug-step-debugging` | concept | documented | xdebug.org only | `xdebug-docs-compat`, `xdebug-docs-step-debug`, `xdebug-docs-all-settings` | none |

The PHP Manual entities are in each snapshot from 8.0 to 8.5. The
Xdebug entities apply to PHP 8.2 to 8.5, the range xdebug.org gives
for Xdebug 3.5; 8.0 and 8.1 are recorded as unknown, with the note
"Xdebug 3.5 supports PHP 8.2 to 8.5; earlier Xdebug releases are not modeled."

### Examples

Each PHP Manual example ran in the pinned sandbox image and printed
exactly its expected output (`plugins/php/tests/test_php_example_runs.py`).
The three Xdebug examples ran in the Xdebug test image, offline, and
printed exactly theirs (`plugins/php/tests/test_php_xdebug_runs.py`).

### Entities without an example

- `tool-phpdbg`: An interactive debugger: a printed-output example cannot show a session. `plugins/php/tests/test_php_phpdbg_runs.py` runs a scripted session in the pinned image instead (evidence `php-image-phpdbg-8514`).
- `tool-xdebug`: An extension that is installed, not called; `test_xdebug_image_reports_version` checks that the test image loads Xdebug 3.5.3.
- `concept-xdebug-step-debugging`: Needs an IDE or another DBGp client listening for Xdebug's connection, which an offline run in the test image does not have.

## Xdebug: what rests on observation

Observed in the Xdebug test image, Xdebug 3.5.3 on PHP 8.5.14, with no
Xdebug setting (evidence `xdebug-image-353`):

- Xdebug loads as a Zend module (`php -m`).
- With no setting, `xdebug.mode` is `develop`, and `ini_set()` cannot change it.
- `xdebug.client_port` is 9003, `xdebug.client_host` is `localhost`, and `xdebug.start_with_request` is `default`.
- The `var_dump()` limits are 3 levels, 128 children, and 512 bytes.
- In develop mode `var_dump()` prefixes its output with the file and line, and a warning prints a Call Stack.
- `XDEBUG_MODE=debug,develop` makes `xdebug_info('mode')` list both modes, while `ini_get('xdebug.mode')` still reports `develop`.
- The Reflection signature `xdebug_info(string $category = null)`.

Paraphrased from xdebug.org alone, with no run behind them:

- Xdebug's feature list (step debugging, development helpers, profiling, code coverage, and tracing) and the full list of modes.
- Loading Xdebug after OPcache when both are used, and that `php -v` shows it is loaded.
- Xdebug 3.5 supports PHP 8.2 to 8.5 (the compatibility page).
- The Xdebug 2 to 3 changes: `xdebug.mode` replacing switches such as `xdebug.remote_enable`, and the port moving from 9000 to 9003.
- Installing from PECL, and PIE named as PECL's replacement.
- `xdebug.mode` cannot be set in `.htaccess` or `.user.ini`.
- Uncaught exceptions are shown with a call stack in develop mode (the run shows a warning's).
- `xdebug_info()` exists from Xdebug 3.1.
- Everything about step debugging: DBGp, Xdebug connecting to the client, the triggers, and `xdebug.start_with_request=yes`.

### The Xdebug pin

`plugins/php/tests/php_xdebug.py` builds the test image from the pinned
sandbox image and installs Xdebug 3.5.3 from
<https://pecl.php.net/get/xdebug-3.5.3.tgz>, refusing a download whose
SHA-256 is not
`f073de91bea046106abf4d6071c963ea71e58571df6ce58948ceca89d121cb2d`.
That checksum was computed on the first download, so the pin rests on
trust on first use: it proves later downloads are the same file, not
that the first was genuine. As a cross-check, all 124 files of the PECL release
are byte-identical to the same paths in the `3.5.3` tag of
<https://github.com/xdebug/xdebug>. The build also installs Alpine's
`$PHPIZE_DEPS` and `linux-headers` with `apk`, which are not pinned, so
the compiler that builds Xdebug can change between runs. The image is
used only by these tests; the grading sandbox is unchanged. A test run
with no network skips the Xdebug tests, which is a missing reading, not
a pass.

## Evidence

| Evidence | Source | License |
| --- | --- | --- |
| `php-migration-82-incompatible` | <https://www.php.net/manual/en/migration82.incompatible.php> | CC-BY-3.0 |
| `php-manual-fn-debug-backtrace` | <https://www.php.net/manual/en/function.debug-backtrace.php> | CC-BY-3.0 |
| `php-manual-fn-debug-print-backtrace` | <https://www.php.net/manual/en/function.debug-print-backtrace.php> | CC-BY-3.0 |
| `php-manual-class-exception` | <https://www.php.net/manual/en/class.exception.php> | CC-BY-3.0 |
| `php-manual-exception-getprevious` | <https://www.php.net/manual/en/exception.getprevious.php> | CC-BY-3.0 |
| `php-manual-exception-gettraceasstring` | <https://www.php.net/manual/en/exception.gettraceasstring.php> | CC-BY-3.0 |
| `php-manual-fn-var-dump` | <https://www.php.net/manual/en/function.var-dump.php> | CC-BY-3.0 |
| `php-manual-fn-var-export` | <https://www.php.net/manual/en/function.var-export.php> | CC-BY-3.0 |
| `php-manual-fn-print-r` | <https://www.php.net/manual/en/function.print-r.php> | CC-BY-3.0 |
| `php-manual-fn-error-log` | <https://www.php.net/manual/en/function.error-log.php> | CC-BY-3.0 |
| `php-manual-fn-assert` | <https://www.php.net/manual/en/function.assert.php> | CC-BY-3.0 |
| `php-manual-fn-register-shutdown-function` | <https://www.php.net/manual/en/function.register-shutdown-function.php> | CC-BY-3.0 |
| `php-manual-fn-error-get-last` | <https://www.php.net/manual/en/function.error-get-last.php> | CC-BY-3.0 |
| `php-manual-fn-set-exception-handler` | <https://www.php.net/manual/en/function.set-exception-handler.php> | CC-BY-3.0 |
| `php-manual-errorcontrol-operator` | <https://www.php.net/manual/en/language.operators.errorcontrol.php> | CC-BY-3.0 |
| `php-manual-errorfunc-constants` | <https://www.php.net/manual/en/errorfunc.constants.php> | CC-BY-3.0 |
| `php-manual-fn-error-reporting` | <https://www.php.net/manual/en/function.error-reporting.php> | CC-BY-3.0 |
| `php-manual-book-phpdbg` | <https://www.php.net/manual/en/book.phpdbg.php> | CC-BY-3.0 |
| `xdebug-docs-all-settings` | <https://xdebug.org/docs/all_settings> | none stated |
| `xdebug-docs-develop` | <https://xdebug.org/docs/develop> | none stated |
| `xdebug-docs-all-functions` | <https://xdebug.org/docs/all_functions> | none stated |
| `xdebug-docs-step-debug` | <https://xdebug.org/docs/step_debug> | none stated |
| `xdebug-docs-install` | <https://xdebug.org/docs/install> | none stated |
| `xdebug-docs-upgrade-guide` | <https://xdebug.org/docs/upgrade_guide> | none stated |
| `xdebug-docs-compat` | <https://xdebug.org/docs/compat> | none stated |
| `xdebug-image-353` | toolchain_observation | CC-BY-4.0 |
| `php-image-phpdbg-8514` | toolchain_observation | CC-BY-4.0 |

## Change records

- `change-php80-debug-backtrace-behavior-changed` (PHP 8.0, behavior_changed): Backtrace frames no longer provide references to the arguments, so they cannot change them.
- `change-php82-var-export-behavior-changed` (PHP 8.2, behavior_changed): Exported class names are fully qualified; the leading backslash used to be omitted.
- `change-php84-print-r-modified` (PHP 8.4, modified): The return type changed from string|bool to string|true.
- `change-php80-error-log-modified` (PHP 8.0, modified): destination and additional_headers are nullable.
- `change-php80-assert-behavior-changed` (PHP 8.0, behavior_changed): A failed assertion throws by default, and a string assertion is no longer evaluated as code.
- `change-php83-assert-deprecated` (PHP 8.3, deprecated): The assert.\* ini settings, assert_options(), and the ASSERT_\* constants are deprecated.
- `change-php84-register-shutdown-function-behavior-changed` (PHP 8.4, behavior_changed): A parameterless exit() inside a shutdown function resets the exit code to 0.
- `change-php85-error-get-last-modified` (PHP 8.5, modified): The returned array includes a trace key when a fatal error backtrace is available.
- `change-php83-set-exception-handler-behavior-changed` (PHP 8.3, behavior_changed): The active exception handler is unset while it runs.
- `change-php80-error-control-operator-behavior-changed` (PHP 8.0, behavior_changed): @ no longer silences fatal errors, and error_reporting() in a handler no longer returns 0 for suppressed errors.
- `change-php80-error-reporting-levels-behavior-changed` (PHP 8.0, behavior_changed): The default error_reporting level is E_ALL; it used to exclude E_NOTICE and E_DEPRECATED.
- `change-php84-error-reporting-levels-deprecated` (PHP 8.4, deprecated): The E_STRICT constant and trigger_error() with E_USER_ERROR are deprecated; E_ALL is 30719.

## Relationships

- `semantic-exception-chaining` related_to `type-throwable-hierarchy` (documented)
- `concept-reading-stack-traces` related_to `semantic-error-display-settings` (documented)
- `api-set-exception-handler` related_to `feature-exceptions` (documented)
- `api-error-get-last` related_to `api-register-shutdown-function` (documented)
- `syntax-error-control-operator` related_to `api-set-error-handler` (documented)
- `syntax-error-control-operator` related_to `api-error-get-last` (documented)
- `semantic-error-reporting-levels` related_to `semantic-error-display-settings` (documented)
- `api-print-r` alternative_to `api-var-dump` (documented)
- `api-var-export` alternative_to `api-var-dump` (documented)
- `concept-xdebug-develop-mode` related_to `api-var-dump` (documented)
- `tool-xdebug` related_to `tool-php-ini` (documented)
- `concept-xdebug-modes` related_to `tool-xdebug` (documented)
- `concept-xdebug-step-debugging` requires `concept-xdebug-modes` (documented)

## Objectives

One objective per entity in `php-8-5-curriculum` 0.5.0, from beginner,
where the learner inspects values and reads a stack trace, to
professional, where the learner diagnoses an unfamiliar production
failure that ends in a fatal error. phpdbg and step debugging are
advanced, the other Xdebug objectives intermediate. Every 0.4.0
objective id is kept.

| Objective | Level | Dimension | Prerequisites |
| --- | --- | --- | --- |
| `objective-api-var-dump` | beginner | troubleshooting_and_debugging | none |
| `objective-api-print-r` | beginner | troubleshooting_and_debugging | `objective-api-var-dump` |
| `objective-concept-reading-stack-traces` | beginner | troubleshooting_and_debugging | `objective-feature-function-declarations` |
| `objective-api-var-export` | intermediate | practical_implementation | `objective-api-var-dump` |
| `objective-semantic-exception-chaining` | intermediate | practical_implementation | `objective-concept-reading-stack-traces` |
| `objective-api-debug-backtrace` | intermediate | troubleshooting_and_debugging | `objective-concept-reading-stack-traces` |
| `objective-api-error-log` | intermediate | practical_implementation | `objective-api-print-r` |
| `objective-semantic-error-reporting-levels` | intermediate | conceptual_understanding | `objective-api-set-error-handler` |
| `objective-syntax-error-control-operator` | intermediate | syntax_and_language_mechanics | `objective-semantic-error-reporting-levels` |
| `objective-api-assert` | intermediate | practical_implementation | `objective-feature-exceptions` |
| `objective-tool-xdebug` | intermediate | toolchain_and_development_workflow | `objective-api-var-dump` |
| `objective-concept-xdebug-modes` | intermediate | toolchain_and_development_workflow | `objective-tool-xdebug` |
| `objective-concept-xdebug-develop-mode` | intermediate | toolchain_and_development_workflow | `objective-concept-xdebug-modes` |
| `objective-api-xdebug-info` | intermediate | toolchain_and_development_workflow | `objective-concept-xdebug-modes` |
| `objective-api-set-exception-handler` | advanced | practical_implementation | `objective-semantic-exception-chaining` |
| `objective-api-register-shutdown-function` | advanced | practical_implementation | `objective-api-set-exception-handler` |
| `objective-tool-phpdbg` | advanced | toolchain_and_development_workflow | `objective-api-debug-backtrace` |
| `objective-concept-xdebug-step-debugging` | advanced | troubleshooting_and_debugging | `objective-concept-xdebug-develop-mode` |
| `objective-api-error-get-last` | professional | troubleshooting_and_debugging | `objective-syntax-error-control-operator`, `objective-api-register-shutdown-function` |

Reading a stack trace is a beginner objective, so it builds on
function declarations, not on exceptions, which are intermediate: a
beginner meets a trace in an uncaught error before learning to throw.
Xdebug's objective builds on `var_dump()`, the helper it changes; the
ini-file entity is outside this competency's prerequisites.

New learning path: `path-php-8-5-debugging`, the
nineteen objectives and their prerequisites.

The upgrade curriculum 0.5.0 adds `objective-api-assert`, `objective-api-error-get-last`, `objective-api-print-r`, `objective-api-register-shutdown-function`, `objective-api-set-exception-handler`, `objective-api-var-export`, `objective-semantic-error-reporting-levels`: the entities
with a change between PHP 8.1 and 8.5. No Xdebug entity has a PHP
change record, so none is in it.

## Taxonomy

`php-8-5-competencies` 1.4.0 adds `php-debugging`: scope engineering,
category software_engineering, engineering area debugging, dimensions
`understanding`, `recognition`, `implementation`, `troubleshooting`, `independence`, `retention`, criticality high,
prerequisites `php-errors-and-exceptions`, `php-testing-and-static-analysis`. Each new
objective maps to it, and every objective still maps exactly once.
`apprentice content validate` now reports design, implementation,
operations, and problem_solving as the uncovered areas.

## Package description

The schema limits a package description to 2000 characters, and the
0.12.0 description had 1893, so the 0.13.0 sentence is short. The next
version cannot add a sentence without shortening the older ones or
raising the limit, which is a schema change for the developer.

## Facts checked while drafting

- On PHP 8.5.14, a time-limit fatal error prints a backtrace and `error_get_last()` has a `trace` key; `fatal_error_backtraces=0` removes both. An out-of-memory fatal error prints a backtrace, missing the user function's frame, but `error_get_last()` has no `trace` key.
- An exception handler that handles an uncaught exception, and returns, leaves the exit status 0.
- Inside a custom error handler called for an error suppressed with `@`, `error_reporting()` returns 4437.
- A custom error handler is called even for a level masked by `error_reporting`; the draft said otherwise, and the set-error-handler page and a probe corrected it.
- `zend.assertions` is 1 in the pinned image, which has no php.ini.
- An exception's string form includes its previous exceptions, each after `Next`.
- `array_map()` calls a closure defined in a strict-types file in coercive mode: a numeric string reaches an `int|float` parameter as a number.
- The manual's `language.exceptions.php` page returned 404 twice; the exception facts cite the Exception class, `getPrevious()`, and `getTraceAsString()` pages instead.
- Reflection on 8.5.14 gives `set_exception_handler(?callable $callback)` with no return type and `xdebug_info(string $category = null)`; the model records Reflection's form, as for every signature.

## Not reviewed

- Whether each objective's level and prerequisites suit learners.
- Whether the Xdebug facts that rest on xdebug.org alone should be
  marked in a learner's view.

## Maintainer decision

Pending. Approval changes the taxonomy and curricula status and names
the reviewer in their provenance.
