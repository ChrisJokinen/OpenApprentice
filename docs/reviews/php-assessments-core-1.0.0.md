# Review: PHP core assessments 1.0.0

Status: pending maintainer review. Package `php-content` 0.7.0, layer 5a of
WORK-025 (FEATURE-051).

Twelve practical assessment definitions, one for each core competency of
`php-8-5-competencies` 1.1.0, from scalars to errors and exceptions. They were
drafted with AI assistance (Claude Code) in the format of the approved Go
definitions, with PHPUnit in place of `go test`. They ship as
`review_required` (Q-023); approval changes each to `draft` and names the
reviewer in `provenance`. The other 14 competencies follow in layer 5b.

## What every definition shares

- Version 1.0.0, PHP 8.5, CC-BY-4.0, attributed to OpenApprentice contributors.
- Curriculum objectives exactly the ones its competency maps to in the taxonomy, all present in `php-8-5-curriculum` 0.2.0.
- Dimensions implementation, troubleshooting, understanding, and independence, all declared by the competency; no proficiency level.
- Three tasks, each A0 or A1: implement (source and the PHPUnit result), debug (a debugging observation), and explain (a learner explanation, kept as separate evidence).
- One required verification, `phpunit`, which the PHP adapter runs in the sandbox. Pass criteria: the four rubric criteria (implementation, test-cases, diagnosis, explanation), the passing verification, and independent assistance; no human review.
- The first instructions, the same in every definition except for the autoload section, shown here as it is for the first definition:

  - Set up a Composer project: a `composer.json` with `"require-dev": {"phpunit/phpunit": "^13"}` and the autoload section `"autoload": {"files": ["src/money.php"]}`, then run `composer install`, which writes `composer.lock`. Keep `composer.lock`: the sandbox installs exactly what it lists.
  - Add a `phpunit.xml` with `bootstrap="vendor/autoload.php"` and one test suite for the `tests` directory.
  - Start every PHP file with `<?php` and `declare(strict_types=1);`, and put your functions and classes in the namespace `Practice` by starting their files with `namespace Practice;`. Scripts in `bin/` need no namespace.

- The constraints:

  - Use only PHP 8.5, its bundled extensions, and PHPUnit.
  - Work independently (A0) or with reference material such as the PHP manual and the PHPUnit documentation (A1). Do not use AI tools or another person's help for the code, the debugging, or the explanation.
  - Record any other help honestly. It is not a failure, but the attempt then does not count as an independent demonstration.

- The first limitations:

  - No hidden test suite ships with the catalog: PHPUnit runs the learner's own tests, so whether they cover the required cases is judged by reading them.
  - `apprentice assessment verification run` runs the required PHPUnit in the container sandbox: it installs composer.lock with network, with no scripts or plugins, then runs PHPUnit with no network. PHPStan and Psalm are not run.
  - One passing attempt is one independent demonstration. Competent (level 4) needs two on different tasks at least seven days apart, plus an explanation (Q-003). This assessment sets no proficiency level.
  - Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.

Classes and objects and type declarations add one more limitation:

- Throwing and catching exceptions are taught in php-errors-and-exceptions, after this competency, so the instructions name the exception to throw and the tests only expect it.

## Summary

| Assessment | Difficulty | Minutes | Objectives |
| --- | --- | --- | --- |
| `php-scalars-and-juggling-practical` | beginner | 45 | 6 |
| `php-language-basics-practical` | beginner | 45 | 9 |
| `php-comparison-practical` | beginner | 45 | 4 |
| `php-first-scripts-practical` | beginner | 60 | 6 |
| `php-arrays-practical` | beginner | 60 | 12 |
| `php-control-flow-practical` | beginner | 45 | 4 |
| `php-strings-practical` | beginner | 60 | 15 |
| `php-functions-and-closures-practical` | intermediate | 75 | 15 |
| `php-type-declarations-practical` | intermediate | 60 | 6 |
| `php-classes-and-objects-practical` | intermediate | 75 | 12 |
| `php-inheritance-and-contracts-practical` | intermediate | 90 | 11 |
| `php-errors-and-exceptions-practical` | intermediate | 75 | 5 |

## Scalars and juggling: splitting a bill

`php-scalars-and-juggling-practical` for `php-scalars-and-juggling`. Split a bill in integer cents, detect integer overflow, round half to even, explain how PHP converts between scalar types, and fix a cents conversion that loses a cent.

Objectives: `objective-type-scalar`, `objective-type-null`, `objective-semantic-type-juggling`, `objective-semantic-integer-float-limits`, `objective-api-intdiv`, `objective-api-round`.

Instructions after the shared setup:

- In `src/money.php`, write `function shareCents(int $totalCents, int $people): int`, each person's whole share, using intdiv.
- Write `function leftoverCents(int $totalCents, int $people): int`, the cents left over after the shares, using the `%` operator.
- Write `function overflows(int $a, int $b): bool`. It returns true when `$a + $b` does not fit in an int, which PHP shows by making the sum a float.
- Write `function roundHalfEven(float $value): int`. It rounds to the nearest integer, and a value exactly halfway goes to the even neighbour: use round with PHP_ROUND_HALF_EVEN, then cast to int.
- Write PHPUnit tests in `tests/` that include at least these cases: shareCents(1000, 3) is 333; leftoverCents(1000, 3) is 1; overflows(PHP_INT_MAX, 1) is true and overflows(1, 2) is false; roundHalfEven of 2.5, 3.5, and -2.5 is 2, 4, and -2. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `toCents('0.29')` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function toCents(string $amount): int
{
    return (int) ((float) $amount * 100);
}
```

Explanation task:

- In 100 to 250 words: What are PHP's four scalar types, and what is null? Why is `0.29 * 100` not exactly 29, and what does `(int)` do to a float? What happens to an int sum that passes PHP_INT_MAX? What does `declare(strict_types=1)` change when you pass a string such as '5' to an int parameter? How does round with PHP_ROUND_HALF_EVEN differ from round's default?

Rubric, every criterion required:

- **implementation** (implementation): Correct integer and float arithmetic.
  - shareCents uses intdiv and leftoverCents uses `%`.
  - overflows detects the float result of an overflowing int sum.
  - roundHalfEven returns 2, 4, and -2 for 2.5, 3.5, and -2.5.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the lost cent.
  - Records a prediction, then the actual result: 28.
  - Explains the cause: 0.29 has no exact binary floating-point form, so `0.29 * 100` is 28.999999999999996, and an `(int)` cast truncates it toward zero.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - Names bool, int, float, and string as the scalar types, and null as the type of the single value null.
  - Explains that 0.29 is stored as the nearest binary float, so the product is just below 29, and `(int)` truncates toward zero.
  - States that an int result past PHP_INT_MAX becomes a float.
  - States that under strict_types a string passed to an int parameter is a TypeError, while without it a numeric string is converted.
  - States that round by default rounds halves away from zero (2.5 to 3, -2.5 to -3), while PHP_ROUND_HALF_EVEN rounds them to the even neighbour.

Limitation for this definition:

- The tasks do not exercise conversion of leading-numeric strings such as '12abc', settype, or the bcmath and gmp extensions.

## Language basics: a receipt line

`php-language-basics-practical` for `php-language-basics`. Compute and print a receipt line with variables, a constant, and arithmetic, string, comparison, logical, and ternary operators, explain their precedence, and fix an average that adds before it divides.

Objectives: `objective-syntax-basic`, `objective-feature-variables`, `objective-feature-constants`, `objective-feature-output`, `objective-syntax-arithmetic-operators`, `objective-syntax-assignment-operators`, `objective-syntax-string-operators`, `objective-syntax-comparison-logical-operators`, `objective-syntax-ternary`.

Instructions after the shared setup:

- In `src/receipt.php`, declare `const TAX_PERCENT = 8;` in the namespace.
- Write `function lineTotal(int $quantity, int $unitCents): int`.
- Write `function receiptLine(string $item, int $quantity, int $unitCents): string`. Build the string in a variable with `.=`: receiptLine('Tea', 3, 250) is 'Tea x3 = 750'.
- Write `function discountPercent(int $quantity, bool $member): int` with the ternary operator: 10 when the quantity is at least 10 and the buyer is a member, 5 when only one of those is true, otherwise 0. Put parentheses around a nested ternary.
- Write `function printLine(string $line): void`, which echoes the line followed by PHP_EOL.
- Write `function withTax(int $cents): int`, the cents plus `intdiv($cents * TAX_PERCENT, 100)`.
- Write PHPUnit tests in `tests/` that include at least these cases: lineTotal(3, 250) is 750; receiptLine('Tea', 3, 250); discountPercent for quantities 9 and 10, each with member true and false; printLine('ok') checked with `$this->expectOutputString`; withTax(1000) is 1080. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `average(2, 4)` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function average(int $a, int $b): float
{
    return $a + $b / 2;
}
```

Explanation task:

- In 100 to 250 words: Which of `+`, `/`, `.`, `&&`, `||`, and `?:` bind tighter than which, and how did that shape discountPercent and average? What is the difference between `=`, `==`, and `===`? Why does PHP use `.` rather than `+` to join strings? Why is `$a ? $b : $c ? $d : $e` a fatal error since PHP 8.0? How do echo and print differ? How does `const` differ from define?

Rubric, every criterion required:

- **implementation** (implementation): Correct operators and output.
  - TAX_PERCENT is a namespaced constant and withTax(1000) is 1080.
  - receiptLine builds its result with `.=`.
  - discountPercent uses a ternary with parentheses and is right for all four combinations.
  - printLine is tested with expectOutputString.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the precedence bug.
  - Records a prediction, then the actual result: 4.0.
  - Explains the cause: `/` binds tighter than `+`, so the expression is `$a + ($b / 2)`.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that `*` and `/` bind tighter than `+` and `-`, that since PHP 8.0 `+` and `-` bind tighter than `.` (so `'Total: ' . 1 + 2` is 'Total: 3'), and that `&&` binds tighter than `||`.
  - Distinguishes assignment, loose comparison, and strict comparison.
  - States that `.` concatenates strings, while `+` adds numbers (and, for two arrays, forms their union) and never concatenates.
  - States that an unparenthesized nested ternary such as `$a ? $b : $c ? $d : $e` was deprecated in PHP 7.4 and is a fatal error since PHP 8.0, while nesting in the middle operand and chaining only `?:` remain allowed.
  - States that echo takes several arguments and returns nothing, while print takes one and returns 1.
  - States that `const` is declared at compile time in the current namespace, while define is a function call that can run conditionally.

Limitation for this definition:

- The tasks do not exercise references (`=&`), the `@` and backtick operators, or bitwise operators.

## Comparison: matching codes and settings

`php-comparison-practical` for `php-comparison`. Compare codes strictly, sort with the spaceship operator, fall back with null coalescing, recognise numeric strings, explain loose and strict comparison, and fix a loose code check.

Objectives: `objective-semantic-equality-identity`, `objective-syntax-spaceship`, `objective-syntax-null-coalescing`, `objective-semantic-numeric-strings`.

Instructions after the shared setup:

- In `src/compare.php`, write `function sameCode(string $a, string $b): bool`, true only when the two codes are the same string.
- Write `function byLengthThenAlpha(string $a, string $b): int` for words made of only letters. It compares by length with `<=>`, then alphabetically when the lengths are equal, combining the two with `?:`.
- Write `function settingOr(?string $value, string $default): string` with `??`.
- Write `function isNumberText(string $text): bool` with is_numeric.
- Write PHPUnit tests in `tests/` that include at least these cases: sameCode('abc', 'abc') is true and sameCode('10', '010') is false; byLengthThenAlpha('b', 'a') is 1 and byLengthThenAlpha('a', 'bb') is -1; settingOr(null, 'x') is 'x' and settingOr('', 'x') is ''; isNumberText is true for ' 12', '12 ', and '1e3' and false for '0x1A', '', and '12abc'. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `sameCode('1e1', '10')`, written with `==`, returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function sameCode(string $a, string $b): bool
{
    return $a == $b;
}
```

Explanation task:

- In 100 to 250 words: When does `==` compare as numbers, and when as strings? What changed in PHP 8.0 when a number is compared with a non-numeric string, such as `0 == 'abc'`? Which strings are numeric, and what changed for trailing whitespace in PHP 8.0? What can `<=>` return, and why must byLengthThenAlpha's words be letters only (what is `'1e1' <=> '010'`)? Why does settingOr keep an empty string, and what would `?:` do instead?

Rubric, every criterion required:

- **implementation** (implementation): Correct comparisons.
  - sameCode uses `===`, so numeric-looking strings are not compared as numbers.
  - byLengthThenAlpha combines two `<=>` results with `?:`.
  - settingOr uses `??` and keeps ''.
  - isNumberText is right for all six listed strings.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the loose comparison.
  - Records a prediction, then the actual result: true.
  - Explains the cause: `==` compares two numeric strings as numbers, and '1e1' and '10' are both 10.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that `==` compares two numbers, two numeric strings, or a number and a numeric string as numbers, and two non-numeric strings as strings, while if either operand is a bool, both sides are converted to bool (so `false == '0'` is true).
  - States that since PHP 8.0 a number compared with a non-numeric string is compared as strings, so `0 == 'abc'` is false.
  - States that leading and, since PHP 8.0, trailing whitespace is allowed in a numeric string.
  - States that `<=>` returns -1, 0, or 1, follows the same rules as `==`, and so gives 0 for `'1e1' <=> '010'`, which are both 10 as numbers.
  - States that `??` falls back only on null or an unset value, while `?:` falls back on any falsy value such as ''.

Limitation for this definition:

- The tasks do not exercise comparing arrays and objects, strcmp, or locale-aware collation.

## First scripts: a greeting command

`php-first-scripts-practical` for `php-first-scripts`. Render text with heredoc and nowdoc, read and write files, write a command-line script with arguments and an exit status, explain how PHP resolves included paths, and fix a script that only works from one directory.

Objectives: `objective-tool-php-cli`, `objective-feature-include-require`, `objective-feature-string-interpolation`, `objective-syntax-heredoc-nowdoc`, `objective-api-file-get-contents`, `objective-api-file-put-contents`.

Instructions after the shared setup:

- In `src/template.php`, write `function renderGreeting(string $name, int $count): string` with a heredoc. renderGreeting('Ada', 3) is "Hello, Ada!\nYou have 3 new messages." with no final newline.
- Write `function rawTemplate(): string` with a nowdoc. It returns the text `Hello, {$name}!` unchanged.
- Write `function saveReport(string $path, string $text): int` with file_put_contents. It returns the number of bytes written, or -1 if writing fails.
- Write `function readReport(string $path): string` with file_get_contents. It returns '' if reading fails.
- Write `bin/greet.php`. It requires `__DIR__ . '/../vendor/autoload.php'`. Given exactly two arguments, a name and a count, it prints renderGreeting of the name and the count cast to int, then PHP_EOL, and exits with status 0. Otherwise it writes 'usage: greet.php NAME COUNT' to STDERR and exits with status 1.
- Write PHPUnit tests in `tests/` that include at least these cases: renderGreeting('Ada', 3); rawTemplate(); a saveReport then readReport round trip on a file in sys_get_temp_dir(); bin/greet.php run with `exec(PHP_BINARY . ' ' . escapeshellarg($script) . ' Ada 3', $output, $status)`, checking the two output lines and status 0, and run with no arguments and `2>/dev/null`, checking status 1 and no standard output. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `php bin/hello.php`, run from the project root, does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

require '../src/template.php';

echo \Practice\renderGreeting('Ada', 3), PHP_EOL;
```

with `src/template.php` holding renderGreeting.

Explanation task:

- In 100 to 250 words: How does PHP resolve a required path that starts with `./` or `../`, and how does it resolve a bare name such as 'template.php'? What does `__DIR__` hold? How do require and include differ when the file is missing? Which escape sequences and variables does a double-quoted string or heredoc interpret, and why does a nowdoc not? What do `$argv` and `$argc` hold? How does a script set its exit status, and why does greet.php write the usage line to STDERR?

Rubric, every criterion required:

- **implementation** (implementation): A working script and file handling.
  - renderGreeting uses a heredoc and rawTemplate a nowdoc.
  - saveReport and readReport handle a false return from file_put_contents and file_get_contents.
  - bin/greet.php requires the autoloader through `__DIR__`, prints the greeting with status 0, and writes the usage line to STDERR with status 1.
  - The tests run the script with exec and PHP_BINARY.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the relative include path.
  - Records a prediction, then the actual result: a warning that `require(../src/template.php)` failed to open the stream, then the fatal error "Uncaught Error: Failed opening required '../src/template.php'"; run from bin/, it prints the greeting.
  - Explains the cause: a path that starts with `../` is resolved against the current working directory, not the directory of the script, and include_path is not searched.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that a path starting with `./` or `../` is resolved against the current working directory and skips include_path, while a bare name is searched in include_path, then in the calling script's directory and the current working directory.
  - States that `__DIR__` is the directory of the file it appears in.
  - States that a failed require throws an Error, which ends the script as a fatal error when nothing catches it, while a failed include only emits a warning and the script continues.
  - States that double-quoted strings and heredocs interpolate variables and escape sequences, while single-quoted strings and nowdocs interpolate no variables, single quotes recognise only `\'` and `\\`, and nowdocs no escapes at all.
  - States that `$argv[0]` is the script name and `$argc` counts it, and that exit with an int sets the status.

Limitation for this definition:

- The tasks do not exercise include_path, the built-in web server (`php -S`), getopt, or stream wrappers.

## Arrays: indexing records

`php-arrays-practical` for `php-arrays`. Index records by id, take the first and last items, merge defaults, tell a null value from a missing key, recognise lists, explain array key coercion, and fix a search that loses position 0.

Objectives: `objective-type-array`, `objective-semantic-array-key-coercion`, `objective-syntax-destructuring`, `objective-api-count`, `objective-api-in-array`, `objective-api-array-key-exists`, `objective-api-array-merge`, `objective-api-array-search`, `objective-api-array-column`, `objective-api-array-is-list`, `objective-api-array-first`, `objective-api-array-last`.

Instructions after the shared setup:

- In `src/records.php`, write `function indexById(array $rows): array` with array_column, keyed by each row's 'id'.
- Write `function firstAndLast(array $items): ?array` with array_first and array_last. It returns `[first, last]`, or null for an empty array.
- Write `function withDefaults(array $defaults, array $options): array` with array_merge, so an option overrides the default with the same string key.
- Write `function hasSetting(array $settings, string $key): bool` with array_key_exists.
- Write `function isSequence(array $items): bool` with array_is_list.
- Write `function stats(array $items, string $needle): array`, returning `['count' => count($items), 'has' => in_array($needle, $items, true)]`.
- Write PHPUnit tests in `tests/` that include at least these cases: indexById of two rows whose ids are '1' and '2' has the int keys 1 and 2; firstAndLast([]) is null, and `[$first, $last] = firstAndLast(['a', 'b', 'c'])` gives 'a' and 'c'; withDefaults(['debug' => false, 'level' => 2], ['debug' => true]) is ['debug' => true, 'level' => 2]; hasSetting(['debug' => null], 'debug') is true while isset of that key is false; isSequence([1 => 'a']) is false; stats(['1', '2'], '2') is ['count' => 2, 'has' => true] and stats(['1'], '01') has 'has' false. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `position(['a', 'b'], 'a')` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function position(array $list, string $value): ?int
{
    $index = array_search($value, $list, true);

    return $index ? $index : null;
}
```

Explanation task:

- In 100 to 250 words: Which keys does PHP convert, and to what: '1', '01', '1.5', true, and 1.5? How do array_merge and `+` differ for string keys and for integer keys? Why are array_key_exists and isset different for a null value? What makes an array a list? What do array_first and array_last return for an empty array, and since which PHP version do they exist? How does destructuring with `[$a, $b] =` work?

Rubric, every criterion required:

- **implementation** (implementation): Correct array operations.
  - indexById uses array_column with null as the column and 'id' as the index.
  - firstAndLast uses array_first and array_last and returns null for [].
  - hasSetting uses array_key_exists.
  - The tests destructure the result of firstAndLast.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the falsy key.
  - Records a prediction, then the actual result: null.
  - Explains the cause: array_search returns the key 0, which is falsy, so the ternary treats a match at position 0 like no match (false).
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that '1' and true become the int key 1, that a float key such as 1.5 is truncated to 1 (deprecated since PHP 8.1 when it has a fractional part), and that '01' and '1.5' stay strings.
  - States that array_merge renumbers integer keys and lets later string keys win, while `+` keeps the left-hand value for every key present in both.
  - States that isset is false for a null value while array_key_exists is true.
  - States that a list has keys 0, 1, 2, … in order.
  - States that array_first and array_last return null for an empty array and were added in PHP 8.5.

Limitation for this definition:

- The tasks do not exercise sorting, the array functions that take callbacks, or references in foreach.

## Control flow: routing and scanning

`php-control-flow-practical` for `php-control-flow`. Route with match and switch, scan lines with foreach, break, and continue, count steps with while, explain switch fall-through and match, and fix a switch missing a break.

Objectives: `objective-feature-if-else`, `objective-feature-switch`, `objective-feature-match`, `objective-feature-loops`.

Instructions after the shared setup:

- In `src/flow.php`, write `function zone(string $country): string` with match: 'US' is 'domestic', 'CA' and 'MX' are 'north-america', anything else 'international'.
- Write `function dayKind(int $day): string` with switch, grouping cases: 1 to 5 are 'weekday', 6 and 7 'weekend', anything else 'invalid'.
- Write `function countUntilBlank(array $lines): int` with foreach. It counts the lines before the first empty string, skipping lines that start with '#': use continue to skip and break to stop.
- Write `function steps(int $n): int` with while: the number of Collatz steps from n to 1 (halve an even n, otherwise take 3n + 1), and -1 when n is less than 1.
- Write PHPUnit tests in `tests/` that include at least these cases: zone of 'US', 'CA', 'MX', and another country; dayKind of 0, 1, 5, 6, 7, and 8; countUntilBlank of [], of ['a', '# note', 'b', '', 'c'] (2), and of a list whose first line is ''; steps(1) is 0, steps(6) is 8, and steps(0) is -1. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `label(200)` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function label(int $code): string
{
    $label = 'unknown';
    switch ($code) {
        case 200:
            $label = 'ok';
        case 404:
            $label = 'not found';
            break;
    }

    return $label;
}
```

Explanation task:

- In 100 to 250 words: Why does a switch fall through without break, and how does a match differ in comparison, in what it returns, and when no arm matches? When did you use break and when continue, and what does continue do inside a switch? When would you choose while, do-while, for, or foreach? Is `elseif` the same as `else if`?

Rubric, every criterion required:

- **implementation** (implementation): Correct control flow.
  - zone uses match with a combined arm for 'CA' and 'MX'.
  - dayKind groups cases in a switch.
  - countUntilBlank uses continue for comments and break at the first ''.
  - steps uses while and returns 8 for 6.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the switch fall-through.
  - Records a prediction, then the actual result: 'not found'.
  - Explains the cause: case 200 has no break, so execution falls through into case 404 and overwrites the label.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that switch runs from the matching case until a break, comparing loosely with `==`.
  - States that match compares strictly with `===`, is an expression that returns a value, has no fall-through, and throws UnhandledMatchError when no arm matches and there is no default.
  - States that break leaves the loop and continue moves to the next iteration, and that continue inside a switch acts like break (PHP warns about it since 7.3).
  - States that while repeats while its condition holds, do-while runs its body at least once, for suits a counter, and foreach walks an array.
  - States that `elseif` and `else if` behave the same in brace syntax, but only `elseif` works with the colon syntax.

Limitation for this definition:

- The tasks do not exercise `break 2` and other numeric arguments, the alternative colon syntax, or goto.

## Strings: tags, files, and labels

`php-strings-practical` for `php-strings`. Normalise tags, classify file names, split and join text, format prices, pad and count multibyte text, explain bytes versus characters, and fix a shortener that breaks UTF-8.

Objectives: `objective-concept-bytes-vs-multibyte`, `objective-stdlib-standard`, `objective-api-str-contains`, `objective-api-str-starts-with`, `objective-api-str-ends-with`, `objective-api-strpos`, `objective-api-substr`, `objective-api-str-replace`, `objective-api-explode`, `objective-api-implode`, `objective-api-trim`, `objective-api-sprintf`, `objective-stdlib-mbstring`, `objective-api-mb-strlen`, `objective-api-mb-str-pad`.

Instructions after the shared setup:

- In `src/text.php`, write `function normalizeTag(string $tag): string`: trim it, lowercase it with strtolower, and replace spaces with '-' using str_replace.
- Write `function fileKind(string $name): string`: 'hidden' when the name starts with '.', otherwise 'php' when it ends with '.php', otherwise 'other' when it contains a '.', otherwise 'none'. Use str_starts_with, str_ends_with, and str_contains.
- Write `function extensionOf(string $name): string` with strrpos and substr: the text after the last '.', or '' when there is none.
- Write `function firstWord(string $text): string` with strpos and substr: the text before the first space, or the whole text when it has none.
- Write `function joinWords(string $csv): string`: explode on ',', trim each part, and implode with ' '.
- Write `function price(int $cents): string` with sprintf, for cents of 0 or more: price(5) is '0.05'.
- Write `function padLabel(string $label, int $width): string` with mb_str_pad, and `function letters(string $text): int` with mb_strlen.
- Write PHPUnit tests in `tests/` that include at least these cases: normalizeTag('  Hello World ') is 'hello-world'; fileKind of '.env', 'a.php', 'a.txt', and 'README'; extensionOf('archive.tar.gz') is 'gz'; firstWord('hello world') is 'hello' and firstWord('hi') is 'hi'; joinWords(' a, b ,c') is 'a b c'; price(5) is '0.05' and price(1234) is '12.34'; padLabel('café', 6) is 'café' followed by two spaces; letters('café') is 4 while strlen('café') is 5. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `shorten('Ärger', 1)` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function shorten(string $text, int $max): string
{
    return strlen($text) > $max ? substr($text, 0, $max) . '…' : $text;
}
```

Explanation task:

- In 100 to 250 words: Why is strlen('café') 5? Which of the functions you used count bytes and which count characters? What does strtolower do to 'É' since PHP 8.2, and what would you use instead? Why must a strpos result be compared with `=== false`? What does `%02d` mean in sprintf? What did PHP 8.3 add to mbstring that padLabel uses?

Rubric, every criterion required:

- **implementation** (implementation): Correct string handling.
  - fileKind checks in the stated order with str_starts_with, str_ends_with, and str_contains.
  - extensionOf handles a name with no '.' without treating position 0 as missing.
  - padLabel and letters use mb_str_pad and mb_strlen.
  - price(5) is '0.05'.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the split character.
  - Records a prediction, then the actual result: a string that is not valid UTF-8 (mb_check_encoding returns false).
  - Explains the cause: strlen and substr count bytes, and 'Ä' is two bytes in UTF-8, so substr keeps half a character.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that PHP strings are byte sequences and 'é' is two bytes in UTF-8.
  - Names strlen, substr, strpos, and str_pad as byte-based and the mb_ functions as character-based.
  - States that since PHP 8.2 strtolower changes only ASCII letters, and mb_strtolower handles others.
  - States that strpos returns 0 for a match at the start, which is falsy, and false for no match.
  - States that `%02d` pads an integer to at least two digits with zeros, and that mb_str_pad was added in PHP 8.3.

Limitation for this definition:

- The tasks do not exercise regular expressions, iconv, the intl extension, or printf with argument positions.

## Functions and closures: a small pipeline

`php-functions-and-closures-practical` for `php-functions-and-closures`. Write variadic and defaulted functions, call them with named arguments, keep state in closures and static variables, transform arrays with callbacks and the pipe operator, explain capture and scope, and fix a counter that never counts.

Objectives: `objective-feature-function-declarations`, `objective-feature-default-variadic-parameters`, `objective-feature-named-arguments`, `objective-feature-static-variables`, `objective-semantic-variable-scope`, `objective-feature-closures`, `objective-feature-arrow-functions`, `objective-syntax-first-class-callable`, `objective-syntax-pipe-operator`, `objective-api-array-map`, `objective-api-array-filter`, `objective-api-array-reduce`, `objective-api-usort`, `objective-api-array-find`, `objective-syntax-spread-unpacking`.

Instructions after the shared setup:

- In `src/pipeline.php`, write `function total(int ...$amounts): int` and `function numbers(int $start = 0, int $end = 10, int $step = 1): array` with range.
- Write `function counter(): \Closure`. Each call returns a new closure that counts up from 1 each time it is called, independently of other counters.
- Write `function shout(string $text): string` with the pipe operator `|>`: trim(...), then strtoupper(...), then an arrow function, in parentheses, that appends '!'.
- Write `function longWords(array $words, int $min): array` with array_filter and array_values, `function lengths(array $words): array` with array_map and an arrow function, `function sumOf(array $numbers): int` with array_reduce, and `function sortByLength(array $words): array` with usort and `<=>`.
- Write `function firstLong(array $words, int $min): ?string` with array_find, and `function nextTicket(): int`, which returns 1, 2, 3, … on successive calls using a static variable.
- Write PHPUnit tests in `tests/` that include at least these cases: total() is 0 and total(...[1, 2, 3]) is 6; numbers(end: 3) is [0, 1, 2, 3]; one counter returns 1 then 2 while a second counter starts at 1; shout('  hi ') is 'HI!'; lengths(['apple', 'fig']) is [5, 3], sumOf([1, 2, 3]) is 6, and sortByLength(['apple', 'fig', 'kiwi']) is ['fig', 'kiwi', 'apple']; longWords(['apple', 'fig', 'cherry'], 4) is ['apple', 'cherry'] with keys 0 and 1; firstLong(['fig'], 4) is null; two calls to nextTicket return consecutive numbers. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what calling the closure from `makeCounter()` twice returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function makeCounter(): \Closure
{
    $count = 0;

    return function () use ($count): int {
        return ++$count;
    };
}
```

Explanation task:

- In 150 to 300 words: Why can a function not see a variable from the code that calls it, and what does `global` do? How do `use ($x)` and `use (&$x)` differ, and how do arrow functions capture? What does `strtoupper(...)` create? How does the pipe operator pass values, and why does an arrow function on its right need parentheses? How do named arguments work with defaults, and what is a static variable? Why did longWords need array_values?

Rubric, every criterion required:

- **implementation** (implementation): Correct functions and callbacks.
  - total is variadic and accepts unpacked arguments.
  - counter keeps its count between calls by capturing by reference, and two counters are independent.
  - shout uses `|>` with first-class callables and a parenthesized arrow function.
  - longWords reindexes, and firstLong uses array_find.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the captured copy.
  - Records a prediction, then the actual result: 1, then 1 again.
  - Explains the cause: `use ($count)` copies the value into the closure when it is created, and the copy is reset to 0 on every call.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that functions have their own local scope and `global` imports a global variable by reference.
  - States that `use ($x)` captures the value when the closure is created, `use (&$x)` captures a reference, and arrow functions capture used variables by value automatically.
  - States that `strtoupper(...)` is the first-class callable syntax and creates a Closure.
  - States that `|>` passes the left value as the only argument of the callable on the right, was added in PHP 8.5, and needs parentheses around an arrow function.
  - States that named arguments may skip defaulted parameters, that a static variable keeps its value between calls, and that array_filter keeps the original keys.

Limitation for this definition:

- The tasks do not exercise recursion, generators, callable strings and arrays, or func_get_args.

## Type declarations: parsing ports

`php-type-declarations-practical` for `php-type-declarations`. Declare union, nullable, mixed, void, and never types, check strict typing, explain strict and coercive mode, and fix a return type that rejects an empty input.

Objectives: `objective-type-mixed`, `objective-type-void`, `objective-type-never`, `objective-type-nullable`, `objective-type-union`, `objective-feature-strict-types`.

Instructions after the shared setup:

- In `src/types.php`, write `function invalid(string $message): never`, which throws `\InvalidArgumentException`.
- Write `function parsePort(int|string $value): int`. It accepts an int, or a string of decimal digits, from 1 to 65535, and calls invalid for anything else.
- Write `function findName(array $names, int $id): ?string`, the name with that key or null.
- Write `function describe(mixed $value): string` with get_debug_type, and `function logLine(string $message): void`, which echoes the message and PHP_EOL and returns nothing.
- Write PHPUnit tests in `tests/` that include at least these cases: parsePort(80) and parsePort('443'); parsePort('0') and parsePort('8o') throw `\InvalidArgumentException`; findName with a missing id is null; calling findName with the string '3' as the id throws `\TypeError`, because the test file declares strict_types; describe(1.0) is 'float'; logLine('ok') prints 'ok' and PHP_EOL, checked with `$this->expectOutputString`. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `average([])` does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function average(array $values): float
{
    if ($values === []) {
        return null;
    }

    return array_sum($values) / count($values);
}
```

Explanation task:

- In 150 to 300 words: Whose `declare(strict_types=1)` decides whether a call's scalar arguments are coerced: the caller's file or the callee's? What does coercive mode do with '3' for an int parameter, and with '3 apples'? How does `?string` relate to `string|null`? How do void and never differ? When should you use mixed? Which conversion does strict mode still allow?

Rubric, every criterion required:

- **implementation** (implementation): Correct type declarations.
  - parsePort declares int|string and rejects '0' and '8o'.
  - invalid is declared never and throws.
  - logLine is declared void and returns nothing.
  - A test shows strict_types rejecting a string for an int parameter.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the return type.
  - Records a prediction, then the actual result: throws TypeError: "Practice\average(): Return value must be of type float, null returned".
  - Explains the cause: the return type float does not allow null; it needs to be ?float.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that strict_types applies to calls made from the file that declares it, and to return statements in that file.
  - States that coercive mode converts the numeric string '3' to 3 and rejects '3 apples' with a TypeError.
  - States that `?string` is shorthand for `string|null`.
  - States that void returns no value, while never never returns: it throws or exits.
  - States that strict mode still allows an int where a float is expected.
  - States that mixed accepts any value, including null, and suits a parameter such as describe's whose type truly varies.

Limitation for this definition:

- The tasks do not exercise intersection and DNF types (in php-inheritance-and-contracts), iterable, or self and static return types.

## Classes and objects: money and temperature

`php-classes-and-objects-practical` for `php-classes-and-objects`. Build immutable value objects with promoted readonly properties, validate with a property hook, restrict writes with asymmetric visibility, read through nullsafe chains, explain object identity and readonly, and fix a copy that modifies a readonly property.

Objectives: `objective-feature-class-declarations`, `objective-type-object`, `objective-semantic-visibility`, `objective-feature-constructor-promotion`, `objective-feature-readonly`, `objective-feature-asymmetric-visibility`, `objective-feature-property-hooks`, `objective-feature-magic-methods`, `objective-semantic-clone-and-compare`, `objective-feature-typed-class-constants`, `objective-syntax-nullsafe`, `objective-semantic-closure-binding`.

Instructions after the shared setup:

- Put one class per file in `src/`, named after the class.
- Write `final class Money` with the typed class constant `public const string DEFAULT_CURRENCY = 'USD';` and promoted `public readonly int $cents` and `public readonly string $currency = self::DEFAULT_CURRENCY`; `add(Money $other): Money`, which returns a new Money and throws `\InvalidArgumentException` when the currencies differ; `equals(Money $other): bool`; and `__toString()`, giving 'USD 12.34' for 1234 cents.
- Write `final class Temperature` with a constructor taking the Celsius value, a `public float $celsius` whose set hook throws `\InvalidArgumentException` below -273.15, and a virtual `public float $fahrenheit` with only a get hook.
- Write `final class Counter` with `public private(set) int $count = 0` and `increment(): void`.
- Write `final class Customer` with a promoted `public ?string $email = null`, and `final class Order` with a promoted `public ?Customer $customer = null` and `public static function emailOf(?Order $order): ?string`, using `?->`.
- Write PHPUnit tests in `tests/` that include at least these cases: new Money(5) has the currency 'USD'; adding 150 and 250 USD gives 400; adding USD to EUR throws; two Money objects with the same values are equal by equals and `==` but not `===`; (string) of 1234 USD; setting celsius to -300.0 throws; fahrenheit of 100.0 is 212.0; writing `$counter->count` from a test throws `\Error`; emailOf(null), emailOf of an Order with no customer, and of one with an email. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `(new Money(100, 'USD'))->withCents(200)`, with withCents written as below, does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

final class Money
{
    public function __construct(
        public readonly int $cents,
        public readonly string $currency,
    ) {
    }

    public function withCents(int $cents): self
    {
        $copy = clone $this;
        $copy->cents = $cents;

        return $copy;
    }
}
```

Explanation task:

- In 150 to 300 words: When can a readonly property be written, what does clone copy, and how can a copy get a different value? How do `==` and `===` compare objects? What do property hooks replace, and what makes a property virtual? How does `public private(set)` differ from readonly? How does `?->` differ from `??`, and what does it skip?

Rubric, every criterion required:

- **implementation** (implementation): Correct classes and objects.
  - Money is immutable: add returns a new object.
  - Temperature validates in a set hook and fahrenheit is virtual.
  - Counter's count can be read but not written from outside.
  - emailOf uses `?->` and handles every null case.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the readonly write.
  - Records a prediction, then the actual result: throws Error: "Cannot modify readonly property Practice\Money::$cents".
  - Explains the cause: a readonly property can be initialized only once, and a clone copies it already initialized, so assigning it again throws; the copy needs a new object, PHP 8.5's clone with (`clone($this, ['cents' => $cents])`), or reinitialization inside `__clone` (PHP 8.3).
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that a readonly property is initialized once, from the class's scope (since PHP 8.4 readonly implies protected(set), so a subclass may initialize it too), that clone is shallow and copies it initialized, and that a copy with another value needs a new object, clone with (PHP 8.5), or reinitialization in `__clone` (PHP 8.3).
  - States that `==` compares class and property values, while `===` is true only for the same instance.
  - States that hooks (PHP 8.4) run code on get or set without separate getter and setter methods, and that a property whose hooks never use the backing value is virtual and has no storage.
  - States that asymmetric visibility (PHP 8.4) lets a property be read publicly and written only privately, and can be written more than once, unlike readonly.
  - States that `?->` stops the chain and yields null when the left side is null, and does not suppress missing properties as `??` does.

Limitation for this definition:

- The tasks do not exercise magic methods other than `__toString`, static properties, or closures bound to objects.

## Inheritance and contracts: shapes and units

`php-inheritance-and-contracts-practical` for `php-inheritance-and-contracts`. Model shapes with an interface, an abstract class, a trait, final classes, and #[\Override], build them with a late-static-binding factory, convert units with a backed enum, explain self versus static, and fix a factory that returns the parent class.

Objectives: `objective-feature-abstract-final`, `objective-feature-interfaces`, `objective-feature-traits`, `objective-semantic-late-static-binding`, `objective-feature-anonymous-classes`, `objective-feature-enums`, `objective-feature-attributes`, `objective-feature-override-attribute`, `objective-type-intersection`, `objective-type-dnf`, `objective-feature-new-in-initializers`.

Instructions after the shared setup:

- Put one class, interface, trait, or enum per file in `src/`, named after it, and functions in `src/functions.php`.
- Write `interface Shape` with `area(): float` and `name(): string`, and `trait Labels` with `label(): string`, the uppercase name().
- Write `abstract class BaseShape implements Shape, \Stringable` that uses Labels, with `__toString()` giving sprintf('%s %.2f', name(), area()), and `public static function create(float ...$sides): static` returning `new static(...$sides)`.
- Write `final class Circle` (radius) and `final class Rectangle` (width, height) extending BaseShape, with names 'circle' and 'rectangle'. Mark every method that overrides or implements one with `#[\Override]`.
- Write `enum Unit: string` with `case Cm = 'cm'` and `case M = 'm'`, and `toMetres(float $value): float`. In `src/functions.php`, write `function totalArea(Shape ...$shapes): float`.
- Write PHPUnit tests in `tests/` that include at least these cases: Circle::create(1.0) is a Circle; (string) Rectangle::create(2, 3) is 'rectangle 6.00'; the label of a circle is 'CIRCLE'; Unit::from('m') is Unit::M and Unit::tryFrom('km') is null; Unit::Cm->toMetres(150) is 1.5; totalArea of two rectangles, and of none. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `User::create()` does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

class Model
{
    public static function create(): static
    {
        return new self();
    }
}

class User extends Model
{
}
```

With PSR-4 autoloading, put it in your project one class per file.

Explanation task:

- In 150 to 300 words: When would you choose an interface, an abstract class, or a trait? How do `self` and `static` differ inside a method, and what is late static binding? What does `#[\Override]` check, and when? How do backed and pure enums differ, and from and tryFrom? What does final prevent?

Rubric, every criterion required:

- **implementation** (implementation): Correct contracts and inheritance.
  - BaseShape implements Shape and Stringable and uses Labels.
  - create returns `new static`, so Circle::create gives a Circle.
  - Every overriding or implementing method carries `#[\Override]`.
  - Unit is a string-backed enum with a method.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses self versus static.
  - Records a prediction, then the actual result: throws TypeError: "Practice\Model::create(): Return value must be of type Practice\User, Practice\Model returned".
  - Explains the cause: `new self()` always creates the class where the method is written, while the static return type means the class it was called on.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that an interface declares public methods and constants (and, since PHP 8.4, properties with hooks) without implementation, an abstract class may hold state and partial implementation for a single parent chain, and a trait copies its methods, properties, and constants into each class that uses it.
  - States that `self` names the class where the code is written, while `static` names the class used at run time (late static binding).
  - States that `#[\Override]` (PHP 8.3) makes PHP report an error when the class is declared if no parent class or interface has that method.
  - States that a backed enum's cases have int or string values, and from throws ValueError for an unknown value while tryFrom returns null.
  - States that a final class cannot be extended and a final method cannot be overridden.

Limitation for this definition:

- The tasks do not exercise anonymous classes, attributes other than Override, intersection and DNF types, or `new` in initializers.

## Errors and exceptions: an account

`php-errors-and-exceptions-practical` for `php-errors-and-exceptions`. Throw and catch domain exceptions, keep state consistent on failure, catch engine errors through Throwable with finally, explain the throwable hierarchy, and fix a catch that misses a DivisionByZeroError.

Objectives: `objective-type-throwable-hierarchy`, `objective-feature-exceptions`, `objective-semantic-engine-errors-in-8-0`, `objective-api-logicexception`, `objective-api-runtimeexception`.

Instructions after the shared setup:

- Put one class per file in `src/`, and functions in `src/functions.php`.
- Write `final class InsufficientFunds extends \RuntimeException`.
- Write `final class Account` constructed with a balance in cents, with `balance(): int`; `deposit(int $cents): void` and `withdraw(int $cents): void`, which throw `\InvalidArgumentException` for 0 or less; withdraw throws InsufficientFunds with the message 'balance 500, requested 700' when the balance is too low; and `transfer(Account $to, int $cents): void`, which leaves both balances unchanged when it fails.
- In `src/functions.php`, write `function attempt(callable $work): array`. It starts an empty log and calls work in a try block, then appends 'ok'; if work throws any Throwable, it appends the class name instead; in both cases a finally block appends 'done'. It returns the log.
- Write PHPUnit tests in `tests/` that include at least these cases: withdraw(0) throws `\InvalidArgumentException`; withdrawing 700 from 500 throws InsufficientFunds, which is a `\RuntimeException`, with that message; a failed transfer leaves both balances unchanged; attempt(fn () => intdiv(1, 0)) is ['DivisionByZeroError', 'done']; attempt(fn () => 1) is ['ok', 'done']. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `safeDivide(1, 0)` does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function safeDivide(int $a, int $b): ?int
{
    try {
        return intdiv($a, $b);
    } catch (\Exception $e) {
        return null;
    }
}
```

Explanation task:

- In 150 to 300 words: What is Throwable, and how do Error and Exception differ? Which former warnings throw Error exceptions since PHP 8.0, such as assigning a property on null, and what do internal functions throw for an invalid argument? When should a class extend LogicException, and when RuntimeException? When does a finally block run, including after return? How do you rethrow with the original exception attached?

Rubric, every criterion required:

- **implementation** (implementation): Correct exception handling.
  - InsufficientFunds extends RuntimeException and carries the stated message.
  - withdraw rejects amounts of 0 or less with InvalidArgumentException.
  - transfer checks before it changes either balance.
  - attempt catches Throwable and appends 'done' in finally.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the missed Error.
  - Records a prediction, then the actual result: throws DivisionByZeroError: "Division by zero" instead of returning null.
  - Explains the cause: DivisionByZeroError extends ArithmeticError and Error, not Exception, so `catch (\Exception)` does not catch it.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that Throwable is the interface for everything that can be thrown, and that Error is for engine failures while Exception is for application failures.
  - States that since PHP 8.0 several former warnings throw Error exceptions, such as assigning a property on null, and that internal functions throw TypeError or ValueError for an invalid argument.
  - States that LogicException signals a bug in the calling code and RuntimeException a failure only detectable at run time.
  - States that finally runs whether the try block returns, throws, or completes.
  - States that the previous exception is passed as the third constructor argument and read with getPrevious.

Limitation for this definition:

- The tasks do not exercise set_error_handler and warnings, ErrorException, or exit inside finally.

## How it was checked

- A reference solution for each definition, written to its instructions, was run by the PHP adapter's PHPUnit plan in the container sandbox, as `apprentice assessment verification run` does: composer.lock installed with network and no scripts or plugins, then PHPUnit 13.5.5 on PHP 8.5.14 with no network. All 12 passed. A deliberately wrong solution failed, so the run can fail. The solutions are not in the repository.
- Each debugging snippet was run on PHP 8.5.14 and gave the result its diagnosis criterion states: the printed value or exception matched exactly, and for first scripts the output contained the stated fatal error line. The first-scripts snippet was run from the project root, where it fails, and from `bin/`, where it works.
- `tests/unit/test_php_assessments.py` checks that the package validates with the twelve; that each definition validates against a profile built from the taxonomy, maps exactly its competency's objectives, publishes once approved, and starts on PHP 8.5; the license, lifecycle, independence, and verification rules; that every required evidence requirement is cited and recordable; the shared setup; that no task description repeats; the corrections from the final review; and that each names what it does not exercise.

## Not reviewed

- No learner has taken these assessments.
- Taxonomy 1.1.0 is itself pending review, and `student profile init --taxonomy php-8-5-competencies` refuses it until it is approved, so a learner cannot yet start these assessments. The test builds the profile that approval would give.
- Whether an explanation meets its indicators is judged by a reviewer; nothing checks it automatically.
- The early definitions give function signatures, the Composer setup, and the test-class shape, because functions, classes, Composer, and PHPUnit are taught later. Whether that is enough scaffolding for a beginner is a judgement for the maintainer.
- PHPStan and Psalm are not run, and the sandbox runs only PHPUnit.

## Maintainer decision

Pending. For each definition: approve as drafted, approve with changes, or
hold for layer 5b.
