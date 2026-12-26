# Review: PHP remaining assessments 1.0.0

Status: pending maintainer review. Package `php-content` 0.8.0, layer 5b of
WORK-025 (FEATURE-052).

Fourteen practical assessment definitions, one for each competency of
`php-8-5-competencies` 1.1.0 that layer 5a left, from references and memory
to testing and static analysis, so every competency now has one. They were
drafted with AI assistance (Claude Code) in the layer 5a format
([review record](php-assessments-core-1.0.0.md)), with every rule from its
final review and pull request review. They ship as `review_required`
(Q-023); approval changes each to `draft` and names the reviewer in
`provenance`.

## What every definition shares

- Version 1.0.0, PHP 8.5, CC-BY-4.0, attributed to OpenApprentice contributors.
- Curriculum objectives exactly the ones its competency maps to in the taxonomy, all present in `php-8-5-curriculum` 0.2.0.
- Dimensions implementation, troubleshooting, understanding, and independence, all declared by the competency; no proficiency level.
- Three tasks, each A0 or A1: implement (source and the PHPUnit result), debug (a debugging observation), and explain (a learner explanation, kept as separate evidence).
- One required verification, `phpunit`, which the PHP adapter runs in the sandbox. Pass criteria: the four rubric criteria (implementation, test-cases, diagnosis, explanation), the passing verification, and independent assistance; no human review.
- The first instructions, the same in every definition except for the autoload section and except for Composer and testing, which write their own setup, shown here as it is for the first definition:

  - Set up a Composer project: a `composer.json` with `"require-dev": {"phpunit/phpunit": "^13"}` and the autoload section `"autoload": {"files": ["src/refs.php"]}`, then run `composer install`, which writes `composer.lock`. Keep `composer.lock`: the sandbox installs exactly what it lists.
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

Each definition then states which setup it gives because its prerequisites do not teach it, computed from the taxonomy: the full layer 5a note when none of Composer, PHPUnit, and namespaces is a prerequisite, a shorter one when some are, and none for testing and static analysis. Definitions whose instructions name an exception that no prerequisite teaches say so. Definitions that have the learner write or use classes without php-classes-and-objects among their prerequisites (namespaces, coding standards, Composer, and testing) say so too; conflict C-013 asks whether the taxonomy should add that prerequisite. Coding standards and testing add that phpcs.txt and phpstan.txt are judged by reading.

Optional verifications for PHP_CodeSniffer, PHPStan, and Psalm were left out: FEATURE-052 allows them, but no command can record such a result (`assessment verification run` runs only PHPUnit, and `verification add` reads only `go test` output), so the instructions ask for the tool's output in the project instead.

## Summary

| Assessment | Difficulty | Minutes | Objectives |
| --- | --- | --- | --- |
| `php-references-and-memory-practical` | advanced | 75 | 4 |
| `php-namespaces-and-autoloading-practical` | intermediate | 60 | 2 |
| `php-runtime-and-configuration-practical` | intermediate | 60 | 3 |
| `php-regular-expressions-practical` | intermediate | 60 | 3 |
| `php-security-primitives-practical` | intermediate | 75 | 11 |
| `php-iteration-and-fibers-practical` | advanced | 90 | 3 |
| `php-json-and-serialization-practical` | intermediate | 60 | 6 |
| `php-dates-and-times-practical` | intermediate | 60 | 4 |
| `php-databases-with-pdo-practical` | intermediate | 75 | 3 |
| `php-spl-and-uris-practical` | advanced | 75 | 5 |
| `php-interoperability-interfaces-practical` | advanced | 90 | 6 |
| `php-coding-standards-practical` | intermediate | 60 | 3 |
| `php-composer-practical` | intermediate | 75 | 5 |
| `php-testing-and-static-analysis-practical` | advanced | 90 | 3 |

## References and memory: adjusting prices in place

`php-references-and-memory-practical` for `php-references-and-memory`. Change arrays through references, return a reference, show copy-on-write and a collected cycle, explain references and memory, and fix a by-reference foreach that corrupts the next loop.

Objectives: `objective-feature-references`, `objective-semantic-foreach-by-reference`, `objective-semantic-copy-on-write`, `objective-concept-reference-counting-gc`.

Instructions after the shared setup:

- In `src/refs.php`, write `function addTax(array &$prices, int $percent): void`. It changes the caller's array: use a by-reference foreach to add `intdiv($price * $percent, 100)` to each price.
- Write `function swap(mixed &$a, mixed &$b): void`, which exchanges the two variables' values.
- Write `function withItem(array $list, string $item): array`, which returns the list with the item added and leaves the caller's array unchanged.
- Write `function &counterSlot(array &$counters, string $key): int`. It creates `$counters[$key]` with the value 0 when it is missing and returns a reference to that element, so `$slot = &counterSlot($counters, 'a'); $slot++;` changes `$counters['a']`.
- Write `function makeCycle(): void`, which builds an array that holds a reference to itself (`$list = ['x']; $list[] = &$list;`) and returns, and `function collectCycles(): int`, which calls gc_collect_cycles() once to clear earlier garbage, then calls makeCycle(), then returns what a second gc_collect_cycles() call returns.
- Write PHPUnit tests in `tests/` that include at least these cases: after `$prices = [100, 250]; addTax($prices, 10);` the prices are [110, 275]; after swap of 1 and 'two' the values are 'two' and 1; withItem(['a'], 'b') is ['a', 'b'] while the original is still ['a']; two increments through counterSlot's reference make `$counters['a']` 2; collectCycles() is 1. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `normalize([' a', 'b ', ' c '])` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function normalize(array $names): array
{
    foreach ($names as &$name) {
        $name = trim($name);
    }
    $result = [];
    foreach ($names as $name) {
        $result[] = $name;
    }

    return $result;
}
```

Explanation task:

- In 100 to 250 words: What is a PHP reference, and how does it differ from an object handle? Why does withItem not change the caller's array, and when does PHP actually copy it? Why should you unset the variable after a by-reference foreach? How does PHP free memory by reference counting, and why does a cycle need gc_collect_cycles? What must both the function and the caller write for a return by reference to work?

Rubric, every criterion required:

- **implementation** (implementation): Correct references and value semantics.
  - addTax uses a by-reference foreach and changes the caller's array.
  - withItem leaves the caller's array unchanged.
  - counterSlot returns by reference and creates the missing element.
  - collectCycles returns 1.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the leftover reference.
  - Records a prediction, then the actual result: ['a', 'b', 'b'].
  - Explains the cause: after the first loop `$name` is still a reference to the last element, so each pass of the second loop assigns the current value into that element, and the last pass reads the 'b' just written there.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that a reference makes two names refer to the same value, not a pointer to memory, while an object variable holds a handle, so assigning or passing an object shares the object without `&`.
  - Explains copy-on-write: passing or assigning an array shares it until one side writes, and only then is it copied.
  - Explains that the loop variable stays a reference to the last element after a by-reference foreach, so unset removes the name and leaves the array intact.
  - States that a value is freed when its reference count drops to zero, and that a value referring to itself, directly or through others, never reaches zero, so the cycle collector finds it, automatically when its root buffer fills or when gc_collect_cycles is called.
  - States that a return by reference needs `&` before the function name and `=&` in the caller's assignment; without `=&` the caller gets a copy.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- The tasks do not exercise references to object properties, WeakReference and WeakMap, or memory_get_usage.

## Namespaces and autoloading: a legacy library

`php-namespaces-and-autoloading-practical` for `php-namespaces-and-autoloading`. Write an autoloader with spl_autoload_register, import classes, functions, and constants with use, explain how PHP resolves names and finds class files, and fix a class that autoloads on one machine but not another.

Objectives: `objective-feature-namespaces`, `objective-api-spl-autoload-register`.

Instructions after the shared setup:

- In `src/autoload.php`, write `function registerLegacyAutoloader(string $directory): void`. It calls spl_autoload_register with a closure that, for a class name starting with `Legacy\`, requires `$directory/<the rest of the name, with each \ replaced by />.php` when that file exists, and ignores every other name.
- In `lib/Money/Formatter.php`, outside `src/`, declare `namespace Legacy\Money;` and `final class Formatter` with `public static function cents(int $cents): string`, which formats 1234 as '12.34'.
- In `src/Text/functions.php`, declare `namespace Practice\Text;`, the constant `const SUFFIX = '!';`, and `function shout(string $text): string`, which returns the text in capitals followed by SUFFIX, calling the global strtoupper without a leading backslash.
- In the tests, import the formatter with `use Legacy\Money\Formatter as Fmt;`, shout with `use function`, and SUFFIX with `use const`.
- Write PHPUnit tests in `tests/` that include at least these cases: after `registerLegacyAutoloader(__DIR__ . '/../lib')`, `Fmt::cents(1234)` is '12.34'; `class_exists('Other\Missing')` is false; shout('hi') is 'HI!'; SUFFIX is '!'. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `new \Practice\Http\Client()` does on Linux. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

With PSR-4 autoloading of `Practice\` from `src/`, this class is saved as `src/Http/client.php`:

```php
<?php
declare(strict_types=1);

namespace Practice\Http;

final class Client
{
    public function get(string $url): string
    {
        return "GET {$url}";
    }
}
```

and a test calls `(new \Practice\Http\Client())->get('/')`. On macOS or Windows, whose default file systems ignore case, run it in a Linux container; `apprentice assessment verification run` runs your tests in one.

Explanation task:

- In 100 to 250 words: How does PHP resolve an unqualified, a qualified, and a fully qualified name inside a namespace, and why could shout call strtoupper without a leading backslash when a class name would need one? What do `use`, `use function`, `use const`, and `as` do, and when do they take effect? How do spl_autoload_register and Composer's PSR-4 autoloader find a class file? Why can a function not be autoloaded, and how does Composer load one?

Rubric, every criterion required:

- **implementation** (implementation): Correct namespaces and autoloading.
  - registerLegacyAutoloader loads only `Legacy\` names and maps the rest of the name to a file path.
  - The tests use `use ... as`, `use function`, and `use const`.
  - shout relies on the global fallback for strtoupper.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the case-sensitive file name.
  - Records a prediction, then the actual result: Error: Class "Practice\Http\Client" not found.
  - Explains the cause: PSR-4 maps the name Practice\Http\Client to exactly `src/Http/Client.php`, and Linux file names are case-sensitive, so `client.php` is not found; on the default macOS and Windows file systems, which ignore case, the same project works.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that an unqualified or qualified name is first matched against the file's imports (for a qualified name, its first segment) and otherwise resolved relative to the current namespace, and that a name starting with `\` is fully qualified.
  - States that for an unqualified function or constant name PHP falls back to the global one when the namespace has none, while class names never fall back.
  - States that use statements are resolved at compile time, apply to the file (or namespace block) they appear in, and `as` gives a local alias.
  - Explains that an autoloader registered with spl_autoload_register is called with the full class name when an unknown class, interface, trait, or enum is used, and that PSR-4 turns the name after the prefix into a path under the prefix's directory.
  - States that autoloading only covers classes, interfaces, traits, and enums, so Composer loads function files listed in the `files` section on every request.

Limitations for this definition:

- Composer and PHPUnit are taught in other competencies (php-composer, php-testing-and-static-analysis), neither of them a prerequisite of this one, so the setup, the test-class shape, and expectException are given in the instructions.
- Classes are taught in php-classes-and-objects, which is not a prerequisite of this one in taxonomy 1.1.0, so the instructions spell out each class's members and modifiers.
- The tasks do not exercise several namespaces in one file, the `namespace\` operator, or the order in which several autoloaders run.

## Runtime and configuration: reading the PHP setup

`php-runtime-and-configuration-practical` for `php-runtime-and-configuration`. Read the SAPI and INI settings, change and restore a setting, detect OPcache from a script, explain how PHP is configured and run, and fix a memory-limit reader that misreads shorthand.

Objectives: `objective-concept-sapi`, `objective-tool-php-ini`, `objective-tool-opcache`.

Instructions after the shared setup:

- Do not assume php.ini defaults: read the values your code depends on with ini_get.
- In `src/runtime.php`, write `function runningUnder(): string`, which returns PHP_SAPI.
- Write `function piWithPrecision(int $digits): string`. It saves the current `precision` setting with ini_get, sets it to `$digits` with ini_set, converts M_PI to a string, restores the saved setting, and returns the string.
- Write `bin/opcache.php`, a script that prints `var_export(opcache_get_status(false) !== false)` followed by PHP_EOL, so it prints true only when OPcache is enabled for this PHP process. In a test, run it with exec, PHP_BINARY, and the options `-d opcache.enable=1 -d opcache.enable_cli=1`, then with `-d opcache.enable=1 -d opcache.enable_cli=0`, so the result does not depend on your php.ini.
- Write PHPUnit tests in `tests/` that include at least these cases: runningUnder() is 'cli'; piWithPrecision(5) is '3.1416', and ini_get('precision') afterwards equals its value before the call; bin/opcache.php prints true with opcache.enable_cli=1 and false with opcache.enable_cli=0. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `memoryLimitBytes()` returns when the memory limit is 1G (for example under `php -d memory_limit=1G`). Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function memoryLimitBytes(): int
{
    return (int) ini_get('memory_limit') * 1024 * 1024;
}
```

Explanation task:

- In 100 to 250 words: What is a SAPI, and which one runs your tests, PHP-FPM, and a web server module? How do you find which php.ini PHP loaded? Why does `ini_set('upload_max_filesize', '20M')` return false, and where can that setting be changed? What does OPcache cache, and why is it off in the CLI by default? What do php.ini-development and php.ini-production change?

Rubric, every criterion required:

- **implementation** (implementation): Correct use of the runtime settings.
  - runningUnder returns PHP_SAPI.
  - piWithPrecision restores the saved setting.
  - The OPcache test runs bin/opcache.php with both values of opcache.enable_cli.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the shorthand misread.
  - Records a prediction, then the actual result: 1048576.
  - Explains the cause: ini_get returns the setting as the string '1G', the `(int)` cast reads only its leading digits, 1, and the shorthand suffix is lost; the fix is ini_parse_quantity, which also returns -1 for an unlimited setting.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - Explains that a SAPI is the interface between PHP and what runs it, naming cli for the command line and tests, fpm-fcgi for PHP-FPM, and apache2handler for the Apache module.
  - Names `php --ini` or php_ini_loaded_file as ways to find the loaded php.ini, and that each SAPI can load a different one.
  - States that upload_max_filesize is PHP_INI_PERDIR, so ini_set at run time fails and returns false, and it can be set only in php.ini, .user.ini, server configuration such as .htaccess, or with `-d`.
  - States that OPcache keeps compiled scripts in shared memory so later requests skip compilation, and that opcache.enable_cli is 0 by default because a CLI process compiles once and exits.
  - States that php.ini-production turns display_errors off, so errors reach only the log, while php.ini-development displays them, and that the files differ in other settings such as zend.assertions.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- The tasks do not exercise PHP-FPM pools, OPcache preloading, the JIT, or opcache_reset.

## Regular expressions: versions and prices

`php-regular-expressions-practical` for `php-regular-expressions`. Match with named groups, replace with a callback, split Unicode words, strip tags lazily, explain how PCRE patterns behave, and fix a slug check that lets a newline through.

Objectives: `objective-stdlib-pcre`, `objective-api-preg-match`, `objective-api-preg-replace-callback`.

Instructions after the shared setup:

- In `src/patterns.php`, write `function parseVersion(string $text): ?array` with preg_match and the named groups major, minor, and patch. It returns `['major' => int, 'minor' => int, 'patch' => int]`, with patch 0 when the text has only two parts, and null when the text is not a version.
- Write `function doublePrices(string $text): string` with preg_replace_callback, doubling the whole number after each `$`.
- Write `function words(string $text): array`, the runs of letters in the text, with preg_match_all, `\p{L}`, and the `u` modifier.
- Write `function stripTags(string $html): string`, which removes everything from each `<` to the nearest `>` with preg_replace and a lazy quantifier.
- Write PHPUnit tests in `tests/` that include at least these cases: parseVersion('8.5.1') is ['major' => 8, 'minor' => 5, 'patch' => 1]; parseVersion('8.5') has patch 0; parseVersion('v8') is null; doublePrices('tea $3, cake $12') is 'tea $6, cake $24'; words('Café au lait') is ['Café', 'au', 'lait']; stripTags('a&lt;b>c&lt;d>e') is 'ace'. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `isSlug("hello\n")` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function isSlug(string $text): bool
{
    return preg_match('/^[a-z0-9-]+$/', $text) === 1;
}
```

Explanation task:

- In 100 to 250 words: What do preg_match's return values 1, 0, and false each mean? How do greedy and lazy quantifiers differ, and what would stripTags return with `.+` instead of `.+?`? What does the `u` modifier change? How do `$` and `\z` differ? Why must you pass user input through preg_quote before putting it in a pattern?

Rubric, every criterion required:

- **implementation** (implementation): Correct patterns.
  - parseVersion uses named groups and rejects 'v8'.
  - doublePrices uses preg_replace_callback.
  - words uses the `u` modifier and keeps 'Café' whole.
  - stripTags uses a lazy quantifier.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the end anchor.
  - Records a prediction, then the actual result: true.
  - Explains the cause: `$` matches at the very end and also just before a final newline, so the trailing newline passes; `\z`, or the D modifier, anchors at the true end.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that preg_match returns 1 for a match, 0 for none, and false on an error such as an invalid pattern, which also raises a warning, so the result must be compared strictly.
  - Explains that a greedy quantifier takes as much as it can and backtracks, so `<.+>` on 'a&lt;b>c&lt;d>e' matches from the first `<` to the last `>` and leaves 'ae', while a lazy one stops at the first `>`.
  - States that the `u` modifier treats the pattern and subject as UTF-8, so `\p{L}` and `.` work on characters rather than bytes, and invalid UTF-8 makes the match fail.
  - States that `$` also matches before a final newline unless the D modifier is set, while `\z` matches only at the end.
  - Explains that preg_quote escapes characters that have meaning in a pattern, including the delimiter when it is passed, so input matches literally.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- The tasks do not exercise preg_split, lookbehind, recursive patterns, or pcre.backtrack_limit.

## Security primitives: passwords, tokens, and input

`php-security-primitives-practical` for `php-security-primitives`. Escape output, hash and verify passwords, sign and verify messages, make tokens and random numbers, validate input, explain each primitive's purpose, and fix a digest comparison that two different inputs pass.

Objectives: `objective-api-htmlspecialchars`, `objective-api-password-hash`, `objective-api-password-verify`, `objective-stdlib-hash`, `objective-api-hash`, `objective-api-hash-equals`, `objective-stdlib-random`, `objective-api-random-int`, `objective-api-random-randomizer`, `objective-stdlib-filter`, `objective-api-filter-var`.

Instructions after the shared setup:

- In `src/security.php`, write `function escape(string $text): string` with htmlspecialchars and its default flags.
- Write `function hashPassword(string $password): string` with password_hash and PASSWORD_DEFAULT, and `function checkPassword(string $password, string $hash): bool` with password_verify.
- Write `function digest(string $text): string`, the SHA-256 digest in hexadecimal, with hash.
- Write `function sign(string $message, string $key): string` with hash_hmac and sha256, and `function verify(string $message, string $key, string $signature): bool`, which compares with hash_equals.
- Write `function token(int $bytes): string`, bin2hex of random_bytes, and `function rollDie(): int` with random_int.
- Write `function shuffled(int $seed): array`, which shuffles [1, 2, 3, 4, 5] with `(new \Random\Randomizer(new \Random\Engine\Mt19937($seed)))->shuffleArray(...)`.
- Write `function validAge(string $input): ?int` with filter_var, FILTER_VALIDATE_INT, the range 0 to 150, and FILTER_NULL_ON_FAILURE.
- Write PHPUnit tests in `tests/` that include at least these cases: escape("&lt;a href='x'>&amp;") is '&amp;lt;a href=&amp;#039;x&amp;#039;&amp;gt;&amp;amp;'; checkPassword is true for the hashed password and false for another, and two hashes of one password differ; digest('abc') is 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'; verify is true for the signed message and false for a changed one; token(16) has 32 characters; rollDie() is between 1 and 6; shuffled(7) is [3, 4, 2, 5, 1] every time; validAge of '42', ' 42 ', '12abc', and '200' is 42, 42, null, and null. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `sameDigest('240610708', 'QNKCDZO')` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function sameDigest(string $a, string $b): bool
{
    return md5($a) == md5($b);
}
```

Explanation task:

- In 100 to 250 words: Why do you escape at output, and why does the context (HTML text, an attribute, a URL, JavaScript) matter? Why do two password_hash calls give different results, and why should the column hold 255 characters? How do a plain hash, an HMAC, and a password hash differ in purpose? Why compare signatures with hash_equals? When is a seeded Mt19937 right and when must you use random_int or the default Randomizer? What does filter_var return on failure with and without FILTER_NULL_ON_FAILURE?

Rubric, every criterion required:

- **implementation** (implementation): Correct use of the security functions.
  - checkPassword uses password_verify, not a comparison of hashes.
  - verify compares with hash_equals.
  - token and rollDie use the secure random functions, and only shuffled is seeded.
  - validAge rejects '12abc' and '200'.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the magic-hash comparison.
  - Records a prediction, then the actual result: true.
  - Explains the cause: both MD5 digests are '0e' followed only by digits, so they are numeric strings, and `==` compares them as the number 0; compare digests with hash_equals, which is strict and takes the same time wherever the strings differ.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that escaping belongs at output for the context the text goes into, and that htmlspecialchars covers HTML text and quoted attributes but not URLs or JavaScript.
  - Explains that password_hash adds a random salt stored in the hash, that PASSWORD_DEFAULT is bcrypt today but can change, so the column should hold 255 characters, and that bcrypt uses only the first 72 bytes.
  - Distinguishes a fast hash for integrity, an HMAC that needs a secret key to produce, and a deliberately slow password hash.
  - States that hash_equals compares in time that does not depend on where the strings differ, so it leaks nothing about the known string's contents, though strings of different length return false at once and may reveal its length, and that `==` on digests can treat '0e…' strings as numbers.
  - States that Mt19937 with a seed is reproducible and not secure, so it suits tests and simulations, while random_int, random_bytes, and the Randomizer's default Secure engine are for tokens and secrets.
  - States that filter_var returns false on failure, or null with FILTER_NULL_ON_FAILURE, and that FILTER_VALIDATE_INT trims surrounding whitespace.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- The tasks do not exercise sodium, encryption with openssl, CSRF protection, or password_needs_rehash.

## Iteration and fibers: lazy ranges and a scheduler

`php-iteration-and-fibers-practical` for `php-iteration-and-fibers`. Build an IteratorAggregate with a generator, chunk an iterable lazily, send values into a generator, run tasks in fibers, explain iterators, generators, and fibers, and fix a summary that reuses a generator.

Objectives: `objective-type-iterator-interfaces`, `objective-feature-generators`, `objective-feature-fibers`.

Instructions after the shared setup:

- Put each class in its own file under `src/`, named after the class, such as `src/Range.php`. Put the functions in `src/functions.php`.
- Write `final class Range implements \IteratorAggregate` with the constructor parameters `int $start`, `int $end`, and `int $step = 1`. Its `getIterator(): \Generator` yields from start up to and including end, in steps.
- Write `function chunks(iterable $items, int $size): \Generator`, which yields arrays of up to `$size` items without reading more items than the next chunk needs.
- Write `function accumulator(): \Generator`. It yields the running total, starting at 0, of the values sent to it with send.
- Write `final class Scheduler` with `add(string $name, int $steps): void` and `run(): array`. Each task runs in a `\Fiber`; on each step it appends its name and step number to a log, such as 'A1', and calls `\Fiber::suspend()`. run starts or resumes each unfinished fiber in turn until all have finished and returns the log.
- Write PHPUnit tests in `tests/` that include at least these cases: iterator_to_array(new Range(1, 7, 3)) is [1, 4, 7]; chunks([1, 2, 3, 4, 5], 2) yields [1, 2], [3, 4], and [5]; for one accumulator, current() is 0, send(5) is 5, and send(3) is 8; tasks A and B with 2 steps each log ['A1', 'B1', 'A2', 'B2']. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `summary(6)` does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function numbers(int $max): \Generator
{
    for ($i = 1; $i <= $max; $i++) {
        yield $i;
    }
}

function summary(int $max): string
{
    $numbers = numbers($max);
    $count = iterator_count($numbers);
    $sum = array_sum(iterator_to_array($numbers));

    return "{$count} numbers, sum {$sum}";
}
```

Explanation task:

- In 100 to 250 words: How do Traversable, Iterator, and IteratorAggregate relate, and why does Range implement IteratorAggregate rather than Iterator? What makes a generator lazy, and what does that save? What do send and yield from do? Why can a generator not be rewound once it has passed its first yield? How does a fiber differ from a generator, and why are fibers not threads?

Rubric, every criterion required:

- **implementation** (implementation): Correct iterators, generators, and fibers.
  - Range's getIterator is a generator.
  - chunks yields lazily and keeps the short last chunk.
  - accumulator returns 5 and then 8 from send.
  - Scheduler alternates the fibers and logs ['A1', 'B1', 'A2', 'B2'].
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the reused generator.
  - Records a prediction, then the actual result: it throws Exception: Cannot traverse an already closed generator.
  - Explains the cause: a generator runs once: iterator_count consumes it to the end, and iterator_to_array then needs to rewind it, which a finished generator cannot do; make a new generator or collect the values once.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that Traversable is the interface foreach recognises, implemented through Iterator (current, key, next, rewind, valid) or IteratorAggregate (getIterator), and that a generator is an Iterator.
  - Explains that a generator runs only when the next value is asked for, so it holds one value at a time rather than a whole array.
  - States that send resumes the generator with a value that becomes the result of the paused yield and returns the next yielded value, and that yield from delegates to another iterable or generator.
  - States that a generator can be rewound only before it has passed its first yield; after that, rewinding it throws.
  - Explains that a fiber can suspend from anywhere in its call stack, while a generator suspends only at a yield in its own body, and that fibers run one at a time in one thread, switching only when they suspend.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- The tasks do not exercise yield from, generator keys, ArrayIterator, or event loops.

## JSON and serialization: a product feed

`php-json-and-serialization-practical` for `php-json-and-serialization`. Encode with explicit flags, serialize an object with JsonSerializable, decode to arrays with errors as exceptions, validate JSON, restore serialized data safely, explain JSON and serialization in PHP, and fix a decoder that treats an object as an array.

Objectives: `objective-stdlib-json`, `objective-api-json-encode`, `objective-api-json-decode`, `objective-api-json-validate`, `objective-api-jsonserializable`, `objective-api-unserialize`.

Instructions after the shared setup:

- Put each class in its own file under `src/`, named after the class, such as `src/Product.php`. Put the functions in `src/functions.php`.
- Write `final class Product implements \JsonSerializable` with a name and a price in cents. It serializes as an object with `name` and `price`, the price as a string with two decimals, such as '12.34'.
- Write `function encode(mixed $value): string` with json_encode and the flags JSON_THROW_ON_ERROR, JSON_UNESCAPED_UNICODE, JSON_UNESCAPED_SLASHES, and JSON_PRESERVE_ZERO_FRACTION.
- Write `function decodeArray(string $json): array` with json_decode, returning JSON objects as PHP arrays and throwing `\JsonException` for invalid JSON.
- Write `function isJson(string $text): bool` with json_validate.
- Write `function restore(string $serialized): mixed` with unserialize and the option `['allowed_classes' => false]`.
- Write PHPUnit tests in `tests/` that include at least these cases: encode(['é' => 1.0, 'url' => 'a/b']) is '{"é":1.0,"url":"a/b"}'; encode(new Product('Tea', 1234)) is '{"name":"Tea","price":"12.34"}'; decodeArray('{"a":{"b":1}}') is ['a' => ['b' => 1]]; decodeArray('{bad') throws `\JsonException`; isJson('{a:1}') is false; restore(serialize([1, 'a'])) is [1, 'a'], and restoring a serialized Product gives a `\__PHP_Incomplete_Class`. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `nameOf('{"name":"Tea"}')` does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function nameOf(string $json): string
{
    return json_decode($json)['name'];
}
```

Explanation task:

- In 100 to 250 words: Which PHP type does each JSON type become, by default and with the associative argument? Why use JSON_THROW_ON_ERROR rather than json_last_error? When is json_validate better than decoding? What do JSON_PRESERVE_ZERO_FRACTION and JSON_UNESCAPED_UNICODE change? Why is unserialize on untrusted input dangerous, and what does allowed_classes change?

Rubric, every criterion required:

- **implementation** (implementation): Correct encoding and decoding.
  - Product implements JsonSerializable.
  - encode uses the four flags.
  - decodeArray decodes to arrays and throws JsonException.
  - restore passes allowed_classes false.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the object-versus-array decode.
  - Records a prediction, then the actual result: it throws Error: Cannot use object of type stdClass as array.
  - Explains the cause: without its second argument set to true, json_decode returns a JSON object as a stdClass object, which does not support `[]` access.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that JSON objects become stdClass objects by default and associative arrays with the associative argument true, JSON arrays become lists, and numbers become int or float.
  - States that without JSON_THROW_ON_ERROR an invalid document makes json_decode return null, which is also the result for the valid document 'null', so json_last_error must be checked, while the flag throws a JsonException.
  - States that json_validate, added in PHP 8.3, checks syntax without building the value, so it uses less memory when only validity matters.
  - States that JSON_PRESERVE_ZERO_FRACTION keeps 1.0 as 1.0 instead of 1, and JSON_UNESCAPED_UNICODE writes characters such as 'é' as UTF-8 instead of \u escapes.
  - Explains that unserialize can create objects of any loaded class and run their magic methods such as `__wakeup`, `__unserialize`, and `__destruct`, so untrusted input can trigger code, and that allowed_classes false turns every object into __PHP_Incomplete_Class.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- Throwing and catching exceptions are taught in php-errors-and-exceptions, which is not a prerequisite of this one, so the instructions name the exception involved and the tests only expect it.
- The tasks do not exercise `__serialize` and `__unserialize`, JSON_BIGINT_AS_STRING, or the depth limit.

## Dates and times: due dates and meetings

`php-dates-and-times-practical` for `php-dates-and-times`. Add intervals, find month ends and ages, convert between time zones, format durations, move a clock forward on purpose, explain dates and times in PHP, and fix a week range that changes its own start.

Objectives: `objective-stdlib-date`, `objective-api-datetimeimmutable`, `objective-api-datetime`, `objective-api-dateinterval`.

Instructions after the shared setup:

- In `src/dates.php`, use `\DateTimeImmutable` with the time zone UTC (`new \DateTimeZone('UTC')`) unless a function takes zones, and return dates as 'Y-m-d'.
- Write `function dueDate(string $start, int $days): string`, which adds a `\DateInterval` of that many days.
- Write `function monthEnd(string $date): string`, the last day of the date's month.
- Write `function age(string $birth, string $today): int`, the whole years between the dates.
- Write `function meetingIn(string $local, string $fromZone, string $toZone): string`. It reads the local time in the first zone and returns it in the second zone as 'Y-m-d H:i'.
- Write `function duration(string $start, string $end): string`, formatted with `'%a days, %h hours'`.
- Write `function advance(\DateTime $clock, string $interval): void`, which moves the given `\DateTime` forward by the interval, such as 'PT90M'.
- Write PHPUnit tests in `tests/` that include at least these cases: dueDate('2026-12-24', 10) is '2027-01-03'; monthEnd('2028-02-10') is '2028-02-29'; age('2000-02-29', '2026-02-28') is 25; meetingIn('2026-07-01 09:00', 'America/New_York', 'Europe/London') is '2026-07-01 14:00'; duration('2026-03-07 12:00', '2026-03-09 18:30') is '2 days, 6 hours'; advance by 'PT90M' moves 2026-01-01 00:00 to 01:30. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `weekRange('2026-12-21')` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function weekRange(string $date): array
{
    $start = new \DateTime($date);
    $end = $start->modify('+6 days');

    return [$start->format('Y-m-d'), $end->format('Y-m-d')];
}
```

Explanation task:

- In 100 to 250 words: How do DateTime and DateTimeImmutable differ, and why does advance take a DateTime? Why did the meeting move by five hours, and what changes in winter? What is 2026-01-31 plus one month, and why? How do a DateInterval's `days` and `d` differ? Why store times in UTC?

Rubric, every criterion required:

- **implementation** (implementation): Correct date arithmetic and time zones.
  - The functions use DateTimeImmutable and DateInterval, and only advance changes a DateTime.
  - monthEnd gives February 29 in 2028.
  - meetingIn converts with setTimezone.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the shared mutable date.
  - Records a prediction, then the actual result: ['2026-12-27', '2026-12-27'].
  - Explains the cause: DateTime::modify changes the object it is called on and returns that same object, so `$start` and `$end` are one object; use DateTimeImmutable, whose modify returns a new object.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that DateTime's modifying methods change the object and return it, while DateTimeImmutable's return a new object, so a DateTime is right only when the caller is meant to see the change.
  - Explains that New York is UTC-4 and London UTC+1 in summer, a five-hour difference, and also five hours in winter (UTC-5 and UTC+0), except for the weeks when one zone has changed to or from summer time and the other has not.
  - States that 2026-01-31 plus one month is 2026-03-03, because PHP adds one to the month, giving February 31, which overflows into March.
  - States that `days` is the total number of days between the dates, while `d` is the day part left after whole years and months.
  - States that storing UTC avoids ambiguous and missing local times at summer-time changes, and that conversion to a zone belongs at display.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- The tasks do not exercise DatePeriod, strtotime, IntlDateFormatter, or microseconds.

## Databases with PDO: a to-do repository

`php-databases-with-pdo-practical` for `php-databases-with-pdo`. Store and query to-do items through PDO, keep a batch all-or-nothing in a transaction, convert fetched rows, explain how PDO reports errors and runs queries, and fix a lookup that breaks on an apostrophe.

Objectives: `objective-stdlib-pdo`, `objective-api-pdo`, `objective-api-pdostatement`.

Instructions after the shared setup:

- Write `final class TodoRepository` in `src/TodoRepository.php`. Its constructor takes a `\PDO`.
- Write `createSchema(): void`, which creates the table `todos` with `id INTEGER PRIMARY KEY`, `title TEXT NOT NULL`, and `done INTEGER NOT NULL DEFAULT 0`.
- Write `add(string $title): int`, which inserts a row and returns its id.
- Write `find(int $id): ?array`, which reads the row from a `\PDOStatement` and returns `['id' => int, 'title' => string, 'done' => bool]`, or null when there is none.
- Write `complete(int $id): bool`, which marks the row done and returns whether a row changed.
- Write `addMany(array $titles): void`, which adds all the titles in one transaction. If any title is '', it throws `\InvalidArgumentException` and adds none of them.
- Write `search(string $term): array`, the titles that contain the term, in id order, using LIKE.
- In the tests, give each test its own database: `new \PDO('sqlite::memory:')`.
- Write PHPUnit tests in `tests/` that include at least these cases: add returns 1 and then 2; find(1) returns a title "O'Brien's list" unchanged with done false; find(99) is null; complete(1) is true and complete(99) is false; addMany(['a', '']) throws `\InvalidArgumentException` and find(1) is still null afterwards; search("O'B") is ["O'Brien's list"]. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `findByTitle($pdo, "O'Brien")` does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function findByTitle(\PDO $pdo, string $title): ?array
{
    $row = $pdo->query("SELECT id, title FROM todos WHERE title = '{$title}'")
        ->fetch(\PDO::FETCH_ASSOC);

    return $row === false ? null : $row;
}
```

Explanation task:

- In 100 to 250 words: How does PDO report errors since PHP 8.0, and what were the other error modes? What does a prepared statement with bound parameters do that escaping cannot guarantee, and what is emulated preparation? What does beginTransaction, commit, and rollBack give addMany? Which fetch modes did you use, and why does lastInsertId need a cast? Why does each test get its own sqlite::memory: database?

Rubric, every criterion required:

- **implementation** (implementation): Correct database access.
  - No value is inserted into the SQL text: every value is a bound parameter.
  - find returns an int id and a bool done.
  - addMany rolls back and adds nothing when a title is ''.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the interpolated SQL.
  - Records a prediction, then the actual result: it throws PDOException: SQLSTATE[HY000]: General error: 1 near "Brien": syntax error.
  - Explains the cause: the title is pasted into the SQL, so its apostrophe ends the SQL string and the rest is read as SQL, the same flaw that allows SQL injection; pass the value as a bound parameter of a prepared statement instead.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that since PHP 8.0 the default error mode is PDO::ERRMODE_EXCEPTION, so failures throw PDOException, where earlier the default was silent and ERRMODE_WARNING raised warnings.
  - Explains that with a prepared statement the SQL and the values travel separately, so a value is never parsed as SQL, and that emulated preparation, the default for some drivers such as MySQL, substitutes quoted values on the client instead.
  - States that a transaction makes the inserts take effect together on commit or not at all on rollBack.
  - States that lastInsertId returns a string (or false), so it is cast to int, and that FETCH_ASSOC returns rows as arrays keyed by column name.
  - States that each sqlite::memory: connection has its own empty database that disappears when the connection closes, which keeps tests independent.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- The tasks do not exercise the MySQL and PostgreSQL drivers, persistent connections, FETCH_CLASS, or the driver subclasses such as Pdo\Sqlite added in PHP 8.4.

## SPL and URIs: a task queue and links

`php-spl-and-uris-practical` for `php-spl-and-uris`. Order tasks with SplPriorityQueue, count visits per object with SplObjectStorage, normalize and change URLs with Uri\Rfc3986\Uri, explain these structures and RFC 3986, and fix a URL check that accepts a malformed URL.

Objectives: `objective-stdlib-spl`, `objective-api-splobjectstorage`, `objective-api-splpriorityqueue`, `objective-stdlib-uri`, `objective-api-uri-rfc3986-uri`.

Instructions after the shared setup:

- Put each class in its own file under `src/`, named after the class, such as `src/TaskQueue.php`. Put the functions in `src/functions.php`.
- Write `final class TaskQueue implements \Countable` over a `\SplPriorityQueue`, with `push(string $task, int $priority): void` and `pop(): string`. Higher priorities come out first, and tasks with the same priority come out in the order they were pushed: give each task the priority `[$priority, $serial]` with a serial number that decreases on every push.
- Write `final class Visits` over a `\SplObjectStorage`, with `record(object $visitor): void`, `countFor(object $visitor): int`, and `distinct(): int`. Use the storage as an array, `$storage[$visitor]` and `isset($storage[$visitor])`.
- Write `function normalizeUrl(string $url): ?string`, which parses the URL with `\Uri\Rfc3986\Uri::parse` and returns its toString(), or null when the URL is invalid.
- Write `function withQuery(string $url, string $query): string`, which replaces the URL's query with withQuery.
- Write PHPUnit tests in `tests/` that include at least these cases: pushing a with priority 1, b with 5, c with 5, and d with 1 pops b, c, a, d, and count goes from 4 to 0; after two visits by one object and one by another, countFor of the first is 2, distinct() is 2, and countFor of a new object is 0; normalizeUrl('`HTTPS://Example.COM/a/./b/../c`') is '`https://example.com/a/c`'; normalizeUrl('`http://exa` mple.com') is null; withQuery('`https://example.com/p?a=1`', 'b=2') is '`https://example.com/p?b=2`'. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `isValidUrl('http://exa mple.com/x')` returns. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

function isValidUrl(string $url): bool
{
    return parse_url($url) !== false;
}
```

Explanation task:

- In 100 to 250 words: When is an SPL structure better than an array? Why does TaskQueue need the serial number? How does SplObjectStorage tell objects apart, and what did PHP 8.5 deprecate in it? What does RFC 3986 normalization change in a URL, and how does Uri\Rfc3986\Uri differ from Uri\WhatWg\Url? Why do the URI classes' with-methods return a new object? What can parse_url not tell you?

Rubric, every criterion required:

- **implementation** (implementation): Correct SPL structures and URIs.
  - TaskQueue pops b, c, a, d.
  - Visits uses array access, not the deprecated methods.
  - normalizeUrl returns null for an invalid URL.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the unvalidated URL.
  - Records a prediction, then the actual result: true.
  - Explains the cause: parse_url splits a string into parts without checking it against RFC 3986, so it accepts the space in the host; Uri\Rfc3986\Uri::parse returns null for it.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - Explains that an SPL structure fits when it has an operation an array lacks, such as a heap's ordered extraction or object keys.
  - States that SplPriorityQueue gives no defined order for equal priorities, so the decreasing serial breaks ties in push order.
  - States that SplObjectStorage keys by object identity, so two equal-looking objects are separate entries, and that PHP 8.5 deprecated attach, detach, and contains in favour of the ArrayAccess methods.
  - States that RFC 3986 normalization lowercases the scheme and host and removes `.` and `..` path segments, and that Uri\Rfc3986\Uri follows RFC 3986 while Uri\WhatWg\Url follows the WHATWG URL standard browsers use.
  - States that the URI objects are immutable, so a with-method returns a changed copy, and that parse_url only splits and does not validate or normalize.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- The tasks do not exercise SplFixedArray, the SplHeap subclasses, Uri\WhatWg\Url, or ArrayObject.

## Interoperability: a PSR toolkit

`php-interoperability-interfaces-practical` for `php-interoperability-interfaces`. Implement a PSR-3 logger, a PSR-11 container, a PSR-15 handler and middleware, and a PSR-18 client stub against the PSR interfaces, with PSR-7 messages from PSR-17 factories, explain what each PSR standardizes, and fix a function that loses a header.

Objectives: `objective-concept-psr-3`, `objective-concept-psr-7`, `objective-concept-psr-11`, `objective-concept-psr-15`, `objective-concept-psr-17`, `objective-concept-psr-18`.

Instructions after the shared setup:

- Add these packages to `require` in composer.json before running `composer install`: `psr/log` at `^3`, `psr/container` at `^2`, `psr/http-message` at `^2`, `psr/http-factory` at `^1.1`, `psr/http-server-handler` at `^1`, `psr/http-server-middleware` at `^1`, `psr/http-client` at `^1`, and `nyholm/psr7` at `^1.8`. The psr packages hold only interfaces; nyholm/psr7 implements PSR-7 and PSR-17, and the tests create requests and responses with its `\Nyholm\Psr7\Factory\Psr17Factory`.
- Put each class in its own file under `src/`, named after the class, such as `src/MemoryLogger.php`. Put fetchStatus in `src/functions.php`.
- Write `final class MemoryLogger extends \Psr\Log\AbstractLogger`. Its log method stores 'level: message', replacing each `{key}` in the message with the context value for that key, and `lines(): array` returns the stored lines.
- Write `final class Container implements \Psr\Container\ContainerInterface` with `set(string $id, \Closure $factory): void`. get calls the factory with the container the first time and returns the same object every later time; has tells whether an id is set. For an unknown id, get throws your `NotFoundException`, which extends `\RuntimeException` and implements `\Psr\Container\NotFoundExceptionInterface`.
- Write `final class HelloHandler implements \Psr\Http\Server\RequestHandlerInterface`. Its constructor takes a `\Psr\Http\Message\ResponseFactoryInterface` and a `\Psr\Http\Message\StreamFactoryInterface`; it answers 200 with the header `Content-Type: text/plain` and the body 'Hello, &lt;name>', from the query parameter `name`, or 'Hello, world' without one.
- Write `final class TagMiddleware implements \Psr\Http\Server\MiddlewareInterface`. Its constructor takes a `\Psr\Log\LoggerInterface`; it passes the request to the handler, logs at info 'handled {path}' with the request's path as context, and adds the header `X-Handled-By: practice` to the response.
- Write `final class StubClient implements \Psr\Http\Client\ClientInterface`, which returns the response given to its constructor, and `function fetchStatus(\Psr\Http\Client\ClientInterface $client, \Psr\Http\Message\RequestFactoryInterface $factory, string $url): int`, the status of a GET to the URL.
- Write PHPUnit tests in `tests/` that include at least these cases: warning('User {name} signed in', ['name' => 'Ada']) stores 'warning: User Ada signed in'; two gets of one id return the same object, and get of an unknown id throws an exception implementing NotFoundExceptionInterface; HelloHandler answers 'Hello, world' without a name and 'Hello, Ada' with name=Ada, with status 200 and Content-Type text/plain; through TagMiddleware the response has X-Handled-By 'practice' and the logger holds 'info: handled /hello'; fetchStatus with a StubClient holding a 204 response is 204. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `withJson($response)->getHeaderLine('Content-Type')` returns for a response without that header. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```php
<?php
declare(strict_types=1);

namespace Practice;

use Psr\Http\Message\ResponseInterface;

function withJson(ResponseInterface $response): ResponseInterface
{
    $response->withHeader('Content-Type', 'application/json');

    return $response;
}
```

Explanation task:

- In 100 to 250 words: What problem do the PSR interfaces solve, and why are they separate packages from implementations such as nyholm/psr7? Why are PSR-7 messages immutable, and what does that mean for a body stream? What do PSR-17 factories add? How do a PSR-15 handler and a middleware differ? Why does PSR-11 define only get and has? When does a PSR-18 client throw, and what does it do with a 404? How does PSR-3 expect placeholders to be handled?

Rubric, every criterion required:

- **implementation** (implementation): Correct use of the PSR interfaces.
  - Each class implements or extends the named PSR type.
  - Container returns one shared instance per id and throws a NotFoundExceptionInterface.
  - TagMiddleware uses the response the handler returned and the result of withHeader.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the discarded immutable copy.
  - Records a prediction, then the actual result: '' (an empty string).
  - Explains the cause: PSR-7 messages are immutable: withHeader returns a new response with the header and leaves the original unchanged, and the function discards the new one.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - Explains that code typed against the shared interfaces works with any implementation, so a library need not depend on one framework's classes.
  - States that PSR-7 messages are immutable: a with-method returns an instance with the change and leaves the original unchanged, while the body stream itself can still be read and written.
  - States that PSR-17 factories let code create requests, responses, and streams without naming an implementation.
  - States that a PSR-15 handler turns a request into a response, while a middleware receives the request and the next handler, and can act before and after calling it.
  - States that PSR-11 standardizes only fetching entries, get and has, leaving registration to each container, and that get throws a NotFoundExceptionInterface for an unknown id.
  - States that a PSR-18 client throws a ClientExceptionInterface only when it cannot send the request or read a response, so a 404 or 500 is returned as a normal response.
  - States that PSR-3 placeholders are `{key}` names replaced from the context array by the implementor, and that the context key `exception` is reserved for a Throwable.

Limitations for this definition:

- Composer, PHPUnit, and namespaces are taught in other competencies (php-composer, php-testing-and-static-analysis, php-namespaces-and-autoloading), none of them a prerequisite of this one, so the setup, the namespace line, the test-class shape, and expectException are given in the instructions.
- Throwing and catching exceptions are taught in php-errors-and-exceptions, which is not a prerequisite of this one, so the instructions name the exception involved and the tests only expect it.
- The tasks do not exercise PSR-6 and PSR-16 caching, PSR-14 events, or a real HTTP transport.

## Coding standards: tidying a stock class

`php-coding-standards-practical` for `php-coding-standards`. Rewrite a working but untidy class to PSR-1, PSR-4, and PSR-12 without changing its behaviour, check it with PHP_CodeSniffer, explain what each standard covers, and fix a class file that prints when it is autoloaded.

Objectives: `objective-concept-psr-1`, `objective-concept-psr-4`, `objective-concept-psr-12`.

Instructions after the shared setup:

- Add `squizlabs/php_codesniffer` at `^3.13` to `require-dev` next to PHPUnit before running `composer install`.
- This class works but follows no standard. Rewrite it as `Practice\Inventory\StockItem` in `src/Inventory/StockItem.php`, following PSR-1, PSR-4, and PSR-12, with the constant `MAX`, the methods `add(int $amount): bool` and `quantity(): int`, declared visibility, and types, without changing what it does:

  ```php
  <?php namespace practice\inventory; class stock_item{ const max=100; private $Qty=0; function Add($n){ if($n<=0) return false; if($this->Qty+$n>self::max) return false; $this->Qty+=$n; return true; } function get_qty(){return $this->Qty;} }
  ```

- Run `vendor/bin/phpcs --standard=PSR12 src tests`, fix what it reports, and keep its final output, which reports no problems, in `phpcs.txt` in the project.
- Write PHPUnit tests in `tests/` that include at least these cases: add(0) is false; add(60) and then add(40) are true and quantity() is 100; add(1) after that is false; StockItem::MAX is 100. Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what the first `new Sku('A1')` in a test does. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

With PSR-4 autoloading of `Practice\` from `src/`, this is `src/Inventory/Sku.php`:

```php
<?php
declare(strict_types=1);

namespace Practice\Inventory;

echo "loaded\n";

final class Sku
{
    public function __construct(public readonly string $code)
    {
    }
}
```

Explanation task:

- In 100 to 250 words: What does PSR-1 cover, what does PSR-12 add, and how do they relate to PSR-2 and PER Coding Style? Which PSR-4 rules fix the file name and folder of StockItem? Which naming rules did you apply to the class, constant, and methods? Why does PSR-1 forbid mixing declarations and side effects? What is the difference between a checker such as phpcs and a fixer such as phpcbf or PHP CS Fixer?

Rubric, every criterion required:

- **implementation** (implementation): Code that follows the standards.
  - StockItem is in `src/Inventory/StockItem.php` with the namespace `Practice\Inventory`.
  - The class name, the constant, and the methods follow PSR-1's naming rules, and every property and method has declared visibility and a type.
  - phpcs.txt shows no problems for src and tests.
  - PHPUnit passes, and the behaviour matches the original class.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the side effect on autoload.
  - Records a prediction, then the actual result: it prints 'loaded'; later `new Sku` calls print nothing.
  - Explains the cause: the autoloader runs the whole file the first time the class is needed, so the top-level echo runs then; PSR-1 says a file should either declare symbols or cause side effects, not both.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that PSR-1 sets basic rules (PHP tags, UTF-8 without a BOM, side effects, naming) and PSR-12 extends it with layout rules, replacing the deprecated PSR-2, and that PER Coding Style continues PSR-12.
  - States that under PSR-4 the namespace prefix maps to a base directory and the rest of the fully qualified name, including case, maps to subfolders and a file named after the class with `.php`.
  - Names the PSR-1 rules: class names in StudlyCaps, class constants in upper case with underscores, method names in camelCase.
  - Explains that a file with side effects runs them whenever it is loaded, including by an autoloader, at a time the caller does not choose.
  - States that a checker reports violations and a fixer rewrites the code to remove the ones it can.

Limitations for this definition:

- Composer and PHPUnit are taught in other competencies (php-composer, php-testing-and-static-analysis), neither of them a prerequisite of this one, so the setup, the test-class shape, and expectException are given in the instructions.
- Classes are taught in php-classes-and-objects, which is not a prerequisite of this one in taxonomy 1.1.0, so the instructions spell out each class's members and modifiers.
- phpcs.txt is judged by reading: the sandbox does not run PHP_CodeSniffer, and no command records its result as a verification.
- The tasks do not exercise the newer rules of PER Coding Style, automatic fixing, or PSR-12's rules for traits and closures in detail.

## Composer: a units package

`php-composer-practical` for `php-composer`. Write a package's composer.json with dependencies, platform requirement, autoloading, and a script, use a dependency's API, explain how Composer resolves and locks versions, and fix an autoload prefix Composer rejects.

Objectives: `objective-tool-composer`, `objective-concept-composer-json`, `objective-concept-composer-lock`, `objective-concept-composer-version-constraints`, `objective-concept-composer-autoload`.

Instructions, including its own setup:

- Write `composer.json` for a library named `practice/units`, with a `description` and a `license`, such as "MIT", which `composer validate` requires of a package. In `require`, put `"php": "^8.5"` and `composer/semver` at `^3.4`; in `require-dev`, `phpunit/phpunit` at `^13`. Autoload the namespace `Practice\Units` from `src/` with PSR-4 and the file `src/helpers.php` with files autoloading, and autoload the namespace `Practice\Units\Tests` from `tests/` in `autoload-dev`. Add a script named `test` that runs `phpunit`.
- Run `composer install`, which writes composer.lock and vendor/. Keep composer.lock: the sandbox installs exactly what it lists. `composer validate` should report no errors.
- Add a `phpunit.xml` with `bootstrap="vendor/autoload.php"` and one test suite for the `tests` directory.
- Start every PHP file with `<?php` and `declare(strict_types=1);`. Put the class and functions in the namespace `Practice\Units` and the tests in `Practice\Units\Tests`.
- Write `final class Length` in `src/Length.php` with `public static function fromMetres(float $metres): self`, `metres(): float`, and `feet(): float`, the length in feet (metres divided by 0.3048) rounded to 2 decimal places.
- In `src/helpers.php`, write `function metres(float $value): Length` and `function satisfies(string $version, string $constraint): bool`, which returns `\Composer\Semver\Semver::satisfies($version, $constraint)`.
- Write PHPUnit tests in `tests/` that include at least these cases: Length::fromMetres(3.048)->feet() is 10.0; metres(2.0) is a Length whose metres() is 2.0; satisfies is true for ('1.4.0', '^1.2'), false for ('2.0.0', '^1.2'), true for ('1.2.9', '~1.2.3'), false for ('1.3.0', '~1.2.3'), true for ('1.9.0', '~1.2'), true for ('0.3.5', '^0.3'), and false for ('0.4.0', '^0.3'). Each test file starts with `use PHPUnit\Framework\TestCase;` after its namespace line, and each test class extends `TestCase`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`; without either, PHP looks for it in your namespace. A test is a public method whose name starts with `test`, calling assertions such as `self::assertSame($expected, $actual)`. To test that a call throws, call `$this->expectException(SomeException::class)` just before it.
- Check that `composer test` runs the suite.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what `composer validate` and `composer dump-autoload` report for this composer.json. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

```json
{
    "name": "practice/units",
    "description": "Unit conversions.",
    "license": "MIT",
    "autoload": {
        "psr-4": {
            "Practice\\Units": "src/"
        }
    }
}
```

Explanation task:

- In 100 to 250 words: What do composer.json and composer.lock each record, and why does an application commit the lock? How do `composer install` and `composer update` differ? Which versions do `^1.2`, `~1.2.3`, `~1.2`, and `^0.3` allow, and why is `^0.3` narrower than `^1.2`? What does `"php": "^8.5"` in require do? How do require and require-dev differ? How do the psr-4, classmap, and files autoload types differ, and what does `dump-autoload -o` change?

Rubric, every criterion required:

- **implementation** (implementation): A correct Composer package.
  - composer.json has the name, the php and composer/semver requirements, PHPUnit in require-dev, the psr-4, files, and autoload-dev sections, and the test script.
  - composer.lock is committed and `composer validate` reports no errors.
  - satisfies calls Composer\Semver\Semver.
  - PHPUnit passes, also through `composer test`.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the PSR-4 prefix.
  - Records a prediction, then the actual result: validate reports that autoload.psr-4 has an invalid value and should be Practice\Units\\, and dump-autoload fails with 'A non-empty PSR-4 prefix must end with a namespace separator.'.
  - Explains the cause: a PSR-4 prefix must end with `\\` (one backslash, escaped in JSON), so that it matches whole namespace parts and cannot match a name such as Practice\UnitsExtra.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - States that composer.json records the constraints and composer.lock records the exact versions resolved, so committing the lock gives everyone the same versions, while a library's lock is ignored by projects that install the library.
  - States that install installs what the lock lists (resolving and writing one only when none exists) and update resolves the constraints again and rewrites the lock.
  - States that ^1.2 allows >=1.2.0 &lt;2.0.0, ~1.2.3 allows >=1.2.3 &lt;1.3.0, ~1.2 allows >=1.2 &lt;2.0, and ^0.3 allows >=0.3.0 &lt;0.4.0, because before 1.0 a minor version may break compatibility.
  - States that the php entry is a platform requirement: Composer refuses to install when the running PHP does not satisfy it, without installing PHP.
  - States that require-dev packages are for development and tests and are skipped by `composer install --no-dev`.
  - Explains that psr-4 maps namespaces to directories at run time, classmap scans directories for classes, files are always included, and `dump-autoload -o` turns PSR-4 rules into a classmap for speed.

Limitations for this definition:

- PHPUnit is taught in php-testing-and-static-analysis, which is not a prerequisite of this one, so the phpunit.xml, the test-class shape, and expectException are given in the instructions.
- Classes are taught in php-classes-and-objects, which is not a prerequisite of this one in taxonomy 1.1.0, so the instructions spell out each class's members and modifiers.
- The tasks do not exercise publishing on Packagist, custom repositories, plugins, or script events.

## Testing and static analysis: a coupon

`php-testing-and-static-analysis-practical` for `php-testing-and-static-analysis`. Configure PHPUnit strictly, test a given class with a data provider, a stub, and an expected exception, check it with PHPStan at level 8, explain testing and static analysis, and fix a data provider PHPUnit no longer reads.

Objectives: `objective-tool-phpunit`, `objective-tool-phpstan`, `objective-tool-psalm`.

Instructions, including its own setup:

- Set up a Composer project yourself: `phpunit/phpunit` at `^13` and `phpstan/phpstan` at `^2` in `require-dev`, PSR-4 autoloading of the namespace `Practice` from `src/`, and of `Practice\Tests` from `tests/` in `autoload-dev`. Run `composer install` and keep composer.lock: the sandbox installs exactly what it lists.
- Write a `phpunit.xml` with `bootstrap="vendor/autoload.php"`, `failOnWarning="true"`, `failOnRisky="true"`, and one test suite for the `tests` directory.
- Start every PHP file with `<?php` and `declare(strict_types=1);`.
- Add this interface as `src/Clock.php` and this class as `src/Coupon.php`, unchanged:

  ```php
  <?php
  declare(strict_types=1);

  namespace Practice;

  interface Clock
  {
      public function today(): \DateTimeImmutable;
  }
  ```

  ```php
  <?php
  declare(strict_types=1);

  namespace Practice;

  final class Coupon
  {
      public function __construct(private Clock $clock)
      {
      }

      /** @param array<string, array{percent: int, expires: string}> $codes */
      public function apply(int $cents, string $code, array $codes): int
      {
          if (!array_key_exists($code, $codes)) {
              throw new \InvalidArgumentException("Unknown code {$code}.");
          }
          if ($this->clock->today() > new \DateTimeImmutable($codes[$code]['expires'])) {
              return $cents;
          }

          return $cents - intdiv($cents * $codes[$code]['percent'], 100);
      }
  }
  ```

- Write `tests/CouponTest.php` in the namespace `Practice\Tests`, starting with `use PHPUnit\Framework\TestCase;` after the namespace line, with a class that extends `TestCase` and is marked `#[CoversClass(Coupon::class)]`. In a namespaced file, write a global class with a leading backslash, such as `\InvalidArgumentException`, or import it with `use`. Include: a test that takes price, percent, and expected result from a public static provider through the `#[DataProvider]` attribute (both attributes are in `PHPUnit\Framework\Attributes`), with at least these rows: 1000 at 10% is 900, 999 at 10% is 900, 0 at 50% is 0, and 1000 at 100% is 0; tests that use a Clock from `$this->createStub(Clock::class)`, for a code still valid on that day (1000 becomes 900) and for an expired one (1000 stays 1000); and a test that calls `$this->expectException(...)` for an unknown code.
- Run `vendor/bin/phpstan analyse --level 8 src tests`, fix what it reports in your tests until it reports no errors, and keep its output in `phpstan.txt` in the project. You may also run Psalm (`vimeo/psalm`) and keep its output in `psalm.txt`.
- Run `vendor/bin/phpunit`, or `apprentice assessment verification run`, and keep the result.
- Complete the debugging and explanation tasks.

Debugging task:

- Before running it, predict what PHPUnit does with this test. Then run it, record the actual result, explain the cause, fix it, and add the fixed code and a regression test to your project.

`tests/AnnotationTest.php`:

```php
<?php
declare(strict_types=1);

namespace Practice\Tests;

use PHPUnit\Framework\TestCase;

final class AnnotationTest extends TestCase
{
    public static function amounts(): array
    {
        return [[1000, 900], [999, 900]];
    }

    /** @dataProvider amounts */
    public function testApply(int $cents, int $expected): void
    {
        self::assertSame($expected, $cents - intdiv($cents * 10, 100));
    }
}
```

Explanation task:

- In 100 to 250 words: What can tests show that static analysis cannot, and the other way round? How do a stub and a mock differ, and why is a stub enough for Clock? Why must a data provider be public and static? What do failOnWarning and failOnRisky change? What do PHPStan's levels and a baseline do? How do PHPStan and Psalm differ? Why does Coupon need the `@param` array shape?

Rubric, every criterion required:

- **implementation** (implementation): Correct tests and analysis.
  - phpunit.xml sets failOnWarning and failOnRisky.
  - The data provider is a public static method used through `#[DataProvider]`, with at least four rows.
  - Clock is a stub from createStub, and the unknown code is tested with expectException.
  - phpstan.txt shows no errors at level 8.
  - PHPUnit passes.
- **test-cases** (implementation): Tests cover the required cases.
  - Every listed case appears in a test.
  - Each case checks the exact expected value with assertSame, or the expected exception.
- **diagnosis** (troubleshooting): Diagnoses the ignored annotation.
  - Records a prediction, then the actual result: the test errors with ArgumentCountError: Too few arguments to function Practice\Tests\AnnotationTest::testApply(), 0 passed … and exactly 2 expected.
  - Explains the cause: PHPUnit 12 removed support for doc-comment annotations such as @dataProvider (PHPUnit 10 added attributes and PHPUnit 11 deprecated the annotations), so the comment is ignored and the method is called with no arguments; use the `#[DataProvider('amounts')]` attribute.
  - Fixes the code and adds a regression test that fails on the original.
- **explanation** (understanding): Explains the concepts.
  - Explains that tests check behaviour for the inputs they run, while static analysis checks types and calls on every path without running the code, so each finds errors the other misses.
  - States that a stub only returns configured values, while a mock also verifies how it was called, so a stub suits Clock, which only supplies a value.
  - States that PHPUnit calls data providers before it creates the test objects, which is why current PHPUnit versions require them to be public static methods.
  - States that failOnWarning makes the run fail when PHPUnit reports a warning and failOnRisky when a test is risky, such as one with no assertions.
  - States that PHPStan's levels run from 0, the least strict, to 10 in PHPStan 2, and that a baseline records existing errors so only new ones are reported.
  - States that PHPStan and Psalm are both static analysers that read docblock types, and names a difference, such as Psalm's taint analysis or Psalm's levels running from 1, the strictest, to 8.
  - Explains that without the array shape PHPStan knows only `array`, so from level 6 up, level 8 included, it reports the missing iterable value type, while the reads of 'percent' and 'expires' from values of unknown type are reported only at level 10.

Limitations for this definition:

- Classes are taught in php-classes-and-objects, which is not a prerequisite of this one in taxonomy 1.1.0, so the instructions spell out each class's members and modifiers.
- Throwing and catching exceptions are taught in php-errors-and-exceptions, which is not a prerequisite of this one, so the instructions name the exception involved and the tests only expect it.
- phpstan.txt is judged by reading: the sandbox does not run PHPStan or Psalm, and no command records their results as a verification.
- The tasks do not exercise running Psalm (it is optional, so the Psalm objective rests on the explanation), code coverage (the sandbox image has no coverage driver), mutation testing, or Psalm's taint analysis.

## How it was checked

- A reference solution for each definition, written to its instructions, was run by the PHP adapter's PHPUnit plan in the container sandbox, as `apprentice assessment verification run` does: composer.lock installed with network and no scripts or plugins, then PHPUnit 13.5.5 on PHP 8.5.14 with no network. All 14 passed. A deliberately wrong solution failed, so the run can fail. The solutions are not in the repository.
- The same solutions were also run directly in the image: phpcs 3.13.6 with PSR-12 reported no problems for coding standards, PHPStan 2.4.1 at level 8 reported no errors for testing, and `composer validate` and `composer test` succeeded for Composer. Composer resolved psr/log 3.0.2, psr/container 2.0.2, psr/http-message 2.0, psr/http-factory 1.1.0, psr/http-server-handler 1.0.2, psr/http-server-middleware 1.0.2, psr/http-client 1.0.3, nyholm/psr7 1.8.3, and composer/semver 3.6.2. The optional Psalm (vimeo/psalm 7.51.0) installed next to PHPUnit 13 and analysed the testing solution without errors. Without Coupon's array shape, PHPStan reports only the missing iterable value type at levels 6 to 9, and the offset errors at level 10, as the indicator says.
- Each debugging snippet was run on PHP 8.5.14 and gave the result its diagnosis criterion states. Nine ran as plain scripts and matched exactly; namespaces, coding standards, interoperability, Composer, and testing ran as Composer projects in the image, and their output contained the stated error or value.
- `tests/unit/test_php_assessments_rest.py` checks that the package validates with 26 definitions, one per competency; that each of the 14 validates against a profile built from the taxonomy, maps exactly its competency's objectives, publishes once approved, and starts on PHP 8.5; the license, lifecycle, difficulty, independence, and verification rules; that every required evidence requirement is cited and recordable; that the setup and exceptions limitations follow the prerequisites; that no reference appears before its competency; that namespaced tests name classes that resolve; that every objective is exercised or named; that no task repeats across the 26; the Composer and testing setup; and that no implement instruction gives a debugging answer away.

## Not reviewed

- No learner has taken these assessments.
- Taxonomy 1.1.0 is itself pending review, and `student profile init --taxonomy php-8-5-competencies` refuses it until it is approved, so a learner cannot yet start these assessments. The test builds the profile that approval would give.
- Whether an explanation meets its indicators, and whether phpcs.txt and phpstan.txt are genuine, is judged by a reviewer; nothing checks it automatically.
- Interoperability names its packages, because Composer is assessed after it; whether that is the right order is a judgement for the maintainer.
- PHP_CodeSniffer, PHPStan, and Psalm are not run, and the sandbox runs only PHPUnit.

## Maintainer decision

Pending. For each definition: approve as drafted, approve with changes, or
hold.
