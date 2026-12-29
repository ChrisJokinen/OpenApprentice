# Review: PHP debugging assessments 1.0.0

Status: pending maintainer review. Package `php-content` 0.13.0, WORK-030
(FEATURE-057).

Two assessments for `php-debugging`, drafted with AI assistance
(Claude Code): a practical that follows a stack trace to the cause of
a bug, and a code review that finds code hiding its own failures. Both
ship as `review_required`, list all nineteen of the competency's
objectives, and use the shared Composer and PHPUnit setup of the
earlier PHP assessments. Neither needs Xdebug or phpdbg; the
instructions say a learner may use either on their own machine, and
the limitations say the debugger objectives are not exercised. The
knowledge they draw on has its own
[review record](php-debugging-knowledge-0.13.0.md).

## Practical: a failing bank import

Follow a stack trace from where a bug is reported to where it is caused, reproduce it there in a test, fix the cause without breaking the code's other caller, and explain how the trace led to it.

- Types: `debugging`, `independent_challenge`; difficulty intermediate; 75 minutes.
- Dimensions: `troubleshooting`, `independence`.
- Tasks: `reproduce`, `fix`, `explain`, each A0 or A1.
- Evidence: `source` (source_reference); `given-run` (test_result); `test-run` (test_result); `explanation` (learner_explanation).
- Rubric, all required: `reproduction`, `fix`, `explanation`.
- Verification: `phpunit` in the sandbox. Human review: no.

The project is six files, 152 lines: four classes and two
test files, embedded in the reproduce task with a bug report and the
given suite's real PHPUnit run, PHPUnit 13.5.6 on PHP 8.5.14 in the
pinned image. The run's trace names `src/Ledger.php:21`, where a
refund that arrived positive is rejected; the cause is upstream, in
`Amount::toCents()`. The till is the line's other caller, and a given
test checks that it still rejects a positive refund, so a patch at the
line the trace names fails the given suite. Another given test rejects
a refund line without its minus sign, so negating every refund one
frame down, in `BankImport`, fails too. A caller that restores the
sign itself, leaving `Amount::toCents()` wrong, can still pass PHPUnit;
only the fix criterion catches it, and the limitations say so. The
rubric indicators describe the method, not the answer.

## Code review: reviewing code that hides its own failures

Review a short nightly import for code that hides its own failures, report each with its location, what it hides, its cost, and its fix, fix the import, and show in a test that each failure is now visible.

- Types: `code_review`, `debugging`; difficulty advanced; 90 minutes.
- Dimensions: `understanding`, `recognition`, `troubleshooting`.
- Tasks: `findings`, `fix`, `reproduce`, each A0 or A1.
- Evidence: `findings` (code_review_finding); `source` (source_reference); `given-run` (test_result); `test-run` (test_result).
- Rubric, all required: `findings`, `cost`, `fixes`, `reproductions`.
- Verification: `phpunit` in the sandbox. Human review: required.

The project is three files, 150 lines, embedded in the
findings task: a nightly import that cron runs, with production
settings stated in the task. Its rubric indicators are generic and
name no planted failure, so the assessment does not give the answers
away. The human review reason points the reviewer to this record; the
assessment's limitations say that a learner can read it here, in the
open repository.

## Practical answer key

| Item | Location | Cause | Entities | Fix |
| --- | --- | --- | --- | --- |
| 1 | `src/Amount.php:12` | `preg_replace()` removes every character but digits and the point, so `-$12.00` loses its minus sign with the dollar sign and becomes 1200 cents. `src/Ledger.php:21`, the line the trace names, only reports the positive refund; the frame below it, `src/BankImport.php:17`, passed the value `Amount::toCents()` returned. | `concept-reading-stack-traces`, `api-preg-replace` | Keep the sign: `preg_replace('/[^0-9.-]/', '', $text)`. A patch at `src/Ledger.php:21` that negates a positive refund makes `testRefundLine` pass and fails `TillTest::testPositiveRefundIsRejected`; a patch at `src/BankImport.php:17` that negates every refund fails `BankImportTest::testRefundLineWithoutItsSignIsRejected`. |

## Review answer key

| Plant | Location | What it hides and costs | Entities | Fix |
| --- | --- | --- | --- | --- |
| 1 | `src/Importer.php:41` | The rethrow drops the `JsonException`: `getPrevious()` is null, so the log and the trace say only that the line is not valid JSON, not what the parser found or where. | `semantic-exception-chaining` | Pass the caught exception as the previous exception: `throw new \RuntimeException("line $number is not valid JSON", 0, $exception)`. |
| 2 | `src/Importer.php:26` | `@` hides the warning when the export is missing or unreadable, and `$lines ?: []` turns the `false` into no lines, so the import reports 0 payments and logs `import finished`: a night's payments are missing and nothing says so. | `syntax-error-control-operator` | Remove the `@`, and throw when `file()` returns `false`. |
| 3 | `src/Rates.php:22` | Catching `Throwable` returns null, with nothing logged, both for rates that are not valid JSON and for every other error, such as the `TypeError` raised when a rate is not numeric, like `"abc"`, or the JSON is not an object, like `5`; the import keeps yesterday's rates and no one learns why. | `api-error-log`, `type-throwable-hierarchy` | Catch only `\JsonException`, log its message with `error_log()` before returning null, and let every other error propagate. |
| 4 | `src/Bootstrap.php:38` | The shutdown function never reads `error_get_last()`, so after a fatal error, such as running out of memory or time, the last line the import logs is `import finished`, and a check that looks for that line reports the run as a success. | `api-error-get-last`, `api-register-shutdown-function` | In the shutdown function, read `error_get_last()`; when its type is a fatal one, such as `E_ERROR`, log the error as the import's outcome instead of `import finished`. |
| 5 | `src/Bootstrap.php:30` | The exception handler prints a generic message, logs nothing, and exits with 0, so an uncaught exception leaves no message, trace, or cause in the log, and whatever checks the import's exit status sees a success. | `api-set-exception-handler` | Log the exception's string form, which holds its message, its trace, and its previous exceptions, keep the generic message for the terminal, and exit with a non-zero status such as 1. |
| 6 | `src/Bootstrap.php:12` | The error level drops warnings and deprecations, so an undefined array key, a failed read, or a feature deprecated before an upgrade is never logged. | `semantic-error-reporting-levels` | Report `E_ALL`, and keep warnings out of the output with the display and logging settings rather than the error level. |
| 7 | `src/Importer.php:43` | `assert()` is the only check of the cents, and production runs with `zend.assertions` set to -1, where assertions are not compiled, so a negative amount is imported as a payment. | `api-assert` | Check the value with an `if` and throw `\InvalidArgumentException`, which runs whatever the assertion setting. |
| 8 | `src/Importer.php:69` | `print_r()` without its second argument prints the row to the output and returns `true`, so the log holds `importing line 1 1` and the row goes to the import's output instead of the log. | `api-print-r`, `api-error-log` | Pass `true` as the second argument, `print_r($context, true)`, so it returns the text. |

Also correct findings, not planted, which a reviewer credits:

- `src/Importer.php` `importLine()` treats a missing `currency` as USD, so a line that lost its currency is imported unconverted.

False-positive guard: `src/Importer.php:60`. The narrow catch logs the database's message and rethrows with the `PDOException` as the previous exception, so the failure stays visible and keeps its cause. Not a finding.

Every row is taught by the entities named in it. Findings 4 to 6 end
or configure the process, so their reference tests run a short script
in a new PHP process with production logging (`log_errors=1`,
`display_errors=0`) and read its exit status and error log; the
instructions describe that approach. With `log_errors` on, PHP logs a
fatal error itself, so finding 4 is that the log then ends with
`import finished`.

## How it was checked

Reference solutions ran through the container sandbox, as
`apprentice assessment verification run` does, under PHPUnit 13 on
PHP 8.5.14:

- Practical, given project: only `BankImportTest::testRefundLine`
  failed, with `DomainException: a refund must be negative, got 1200`
  at `src/Ledger.php:21`, called from `src/BankImport.php:17`.
- Practical, given project with the reference test
  `AmountTest::testRefundAmountKeepsItsSign`: the reference test failed
  on an assertion (`1200` is not identical to `-1200`).
- Practical, fixed project with the reference test: every test passed.

Symptom patch (`src/Ledger.php:21` changed to negate a positive refund instead of rejecting it): `testRefundLine` passed, and the given suite failed `TillTest::testPositiveRefundIsRejected`.

Symptom patch (`src/BankImport.php:17` changed to negate every refund before recording it): `testRefundLine` passed, and the given suite failed `BankImportTest::testRefundLineWithoutItsSignIsRejected`.

- Review, given project with the reference tests: exactly the eight
  reproduction tests failed, each on an assertion, and the three tests
  of behaviour that works passed.
- Review, fixed project: every test passed.

No solution is shipped.

## Not reviewed

- Whether 75 and 90 minutes suit the assessments.
- Whether a reviewer needs more than this answer key to judge findings
  that describe a hidden failure in other words.
- Whether the practical's explanation, judged by reading with no human
  review, is enough evidence that the learner followed the trace.

## Maintainer decision

Pending. Approval changes each assessment to `draft` and names the
reviewer in `provenance`.
