# Review: PHP standard library and tooling, php-content 0.3.1

- Reviewer: ChrisJokinen (maintainer)
- Date: pending
- Method: in the WORK-025 layer 3a pull request (FEATURE-047): the 14 extensions and
  tools, then the 56 members with their examples in four batches, then the
  24 relationships.
- Outcome: **pending maintainer review**.

Descriptions, states, change records, relationships, and examples were drafted
with AI assistance from php.net pages fetched and read on 2026-12-22, and are
paraphrased, not copied. Signatures were not written by hand: they are what
Reflection reports on PHP 8.5.14. Every printed output below comes from a run
on PHP 8.5.14.

## What was added

- 11 `library_package` entities for bundled extensions and 3 `toolchain`
  entities for the php CLI, php.ini, and OPcache.
- 56 `api` entities: the standard-library members a working developer
  calls most, chosen by judgment. The review is where members are added or
  dropped.
- 69 change records for these entities, 24 relationships, one
  example per member (56), and 95 php.net evidence records.
- Package and metadata version 0.3.1. Standard library, APIs, and toolchains
  are now `partially_represented`; Composer, PSRs, PHPUnit, and static
  analysis are layer 3b.

Layer 1 and 2 content is unchanged.

## Corrections in 0.3.1

0.3.0 merged before its pull request review comments were answered. 0.3.1
corrects the six facts they raised, each checked against the cited php.net
page:

- `json_decode`: PHP 8.0 is a changed state with a behavior change; a depth
  outside the allowed range throws ValueError instead of raising a warning.
- `PDOStatement`: parameters travel separately from the SQL only with native
  prepared statements; PDO emulates them for drivers without native support.
- `SplObjectStorage` implements Iterator, and SeekableIterator only since
  PHP 8.4.
- `DateTimeImmutable`: the PHP 8.5 `#[\NoDiscard]` warning on `modify()` is
  recorded as a behavior change, not a modification.
- `usort` example: it sorts in place and returns true, not the sorted array.
- `intdiv` example: `/` gives a float only when the division is not exact;
  `6 / 2` is the int 3.

## How it is checked

- **Signatures.** `plugins/php/tests/test_php_signature_runs.py` renders every
  member with Reflection in the pinned PHP 8.5.14 image and compares the result
  with the recorded signature. A member the image lacks fails.
- **Examples.** The layer 2 check, `plugins/php/tests/test_php_example_runs.py`,
  runs every example and compares its output with its `// Output:` comment.
  Examples use no network, current time, or unseeded randomness. The
  `random_int` example calls it but prints nothing that depends on the value.
- Both sandbox tests run in CI's sandbox job. During drafting, the same checks
  ran through Docker in the same pinned image: 56 of 56 signatures and
  56 of 56 new examples passed.

### Signature notation

A signature is what Reflection reports, which sometimes differs from the
manual's synopsis:

- A function is `name(parameters): return type`; a class is its declaration
  line, with interfaces in the order Reflection lists them, inherited ones
  included (`PDOStatement implements IteratorAggregate, Traversable`).
- A default is the constant name when Reflection reports one
  (`COUNT_NORMAL`), or else the value: `null`, `[]`, a number, or a quoted
  string. So `htmlspecialchars` shows `int $flags = 11`, where the manual writes
  `ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML401`, and a string with control
  characters is double-quoted with escapes, as in `trim`.
- A parameter the engine leaves untyped has no type, as in
  `array_key_exists($key, array $array)` and `&$count` in `str_replace`; the
  manual documents types for these.
- `implode` shows its real internal form, `implode(array|string $separator,
  ?array $array = null)`, which accepts the one-argument call.

### Version states

- A member added after 8.0 is `unknown` before it, with the note "Not available
  before PHP 8.x, which introduced it.", and `introduced` in its first release,
  with an `added` change record.
- A release with a recorded change is `changed`, with the change in the note
  and a change record. A partial deprecation, such as a null key for
  `array_key_exists`, is `changed` with a `deprecated` change record, as in
  layer 1.
- Changes come from each member's changelog and the migration guides. Layer
  1's rule that change records cite only migration guides is kept for its own
  entities; here a change may cite the member's own page, because many library
  changes appear only there. Changes in PHP 8.6, which the living manual
  already lists, are left out.

## Extensions and tools

| Entity | Name | Description | States | Evidence |
| --- | --- | --- | --- | --- |
| `stdlib-standard` | Standard functions | The functions built into every PHP build for strings, arrays, math, variable handling, files, and password hashing; the manual documents them in its Strings, Arrays, and related chapters. | available | `php-manual-book-strings`, `php-manual-book-array` |
| `stdlib-json` | JSON | Encodes PHP values as JSON and decodes JSON text, using a parser written for PHP; it implements a superset of the original JSON specification. | 8.0 changed | `php-manual-book-json`, `php-manual-json-installation`, `php-migration-80-other` |
| `stdlib-date` | Date and Time | DateTimeImmutable and the related classes represent dates, times, time zones, and intervals, created from a date/time string or the current time, with methods to modify and format them. | 8.3 changed | `php-manual-book-datetime`, `php-migration-83-incompatible` |
| `stdlib-pcre` | Regular Expressions (Perl-Compatible) | Regular expression pattern matching with Perl-compatible syntax and semantics, based on the PCRE2 library. | available | `php-manual-book-pcre` |
| `stdlib-spl` | Standard PHP Library (SPL) | Interfaces and classes for common problems: data structures, generic exceptions, iterators, object-oriented file handling, and autoloading. | available | `php-manual-book-spl` |
| `stdlib-pdo` | PHP Data Objects (PDO) | A consistent interface for accessing databases; each database needs its own PDO driver, such as pdo_sqlite, and PDO itself performs no database functions. | 8.4 changed | `php-manual-book-pdo`, `php-migration-84-new` |
| `stdlib-random` | Random | Random number generators and functions related to randomness, organised in one extension, with engines and the Random\Randomizer class. | 8.0 unknown; 8.1 unknown; 8.2 introduced | `php-manual-book-random`, `php-migration-82-new` |
| `stdlib-mbstring` | Multibyte String | Functions for multibyte character encodings such as UTF-8, where one character may need several bytes. It is a non-default extension: bundled but not enabled by default, so a build enables it with --enable-mbstring. | 8.0 changed | `php-manual-book-mbstring`, `php-manual-mbstring-installation`, `php-migration-80-incompatible` |
| `stdlib-filter` | Data Filtering | Filters that validate or sanitize data from unknown sources, such as user input from an HTML form. | available | `php-manual-book-filter` |
| `stdlib-hash` | HASH Message Digest Framework | Direct or incremental hashing of messages with many algorithms, including HMAC and key derivation with HKDF and PBKDF2. | available | `php-manual-book-hash` |
| `stdlib-uri` | URI | Parsing and handling of URIs following RFC 3986 and the WHATWG URL Standard. | 8.0 unknown; 8.1 unknown; 8.2 unknown; 8.3 unknown; 8.4 unknown; 8.5 introduced | `php-manual-book-uri`, `php-migration-85-new-classes` |
| `tool-php-cli` | php (CLI SAPI) | The command-line server API for running PHP scripts and shell applications. Unlike the CGI SAPI it writes no headers, does not change to the script's directory, and prints plain-text errors; it also offers an interactive shell and a built-in web server. | available | `php-manual-features-commandline`, `php-manual-cli-differences` |
| `tool-php-ini` | php.ini | The primary configuration file, read when PHP starts: once for a server module, on every invocation for CGI and CLI. PHP searches the PHPRC environment variable, the working directory (not for CLI), the binary's directory, and the compiled-in path. | available | `php-manual-configuration-file` |
| `tool-opcache` | OPcache | Stores precompiled script bytecode in shared memory so PHP does not load and parse scripts on each request; opcache.enable and opcache.enable_cli control whether it is active. | 8.5 changed | `php-manual-book-opcache`, `php-manual-opcache-installation`, `php-migration-85-incompatible` |

- `stdlib-json` 8.0: The JSON extension can no longer be disabled; it is part of every PHP build, like the date extension.
- `stdlib-date` 8.3: Date errors are reported with Date-specific exceptions and errors (the DateError and DateException hierarchies) instead of warnings and generic exceptions.
- `stdlib-pdo` 8.4: Driver-specific subclasses such as Pdo\Sqlite are added, created with PDO::connect() or directly.
- `stdlib-mbstring` 8.0: The mbstring.func_overload directive, which replaced string functions with multibyte ones, is removed.
- `tool-opcache` 8.5: OPcache is always built into the PHP binary and always loaded; loading it with zend_extension emits a warning, and opcache.enable and opcache.enable_cli still decide whether it is active.

## Members

Each example cites `php-examples-8514` and the php.net evidence listed with it.

### Batch 1: strings

#### `api-str-contains`: str_contains

Reports whether a string contains a substring, case-sensitively; checking for the empty string always returns true.

```text
str_contains(string $haystack, string $needle): bool
```

States:

- 8.0 introduced

Example: Show str_contains finding a substring case-sensitively. Trap: every string contains the empty string, so an empty needle returns true.

```php
<?php
declare(strict_types=1);

var_dump(str_contains('apprentice', 'rent'));
var_dump(str_contains('apprentice', 'Rent'));
var_dump(str_contains('apprentice', ''));
// Output:
// bool(true)
// bool(false)
// bool(true)
```

Expected behavior: Finds rent, does not find Rent because the check is case-sensitive, and returns true for the empty needle.

Evidence: `php-manual-fn-str-contains`, `php-migration-80-new`.

#### `api-str-starts-with`: str_starts_with

Reports whether a string begins with a substring, case-sensitively; every string starts with the empty string.

```text
str_starts_with(string $haystack, string $needle): bool
```

States:

- 8.0 introduced

Example: Show str_starts_with checking a prefix case-sensitively. Trap: an empty prefix always matches.

```php
<?php
declare(strict_types=1);

var_dump(str_starts_with('index.php', 'index'));
var_dump(str_starts_with('Index.php', 'index'));
var_dump(str_starts_with('index.php', ''));
// Output:
// bool(true)
// bool(false)
// bool(true)
```

Expected behavior: Matches the index prefix, not Index with a capital I, and matches the empty prefix.

Evidence: `php-manual-fn-str-starts-with`, `php-migration-80-new`.

#### `api-str-ends-with`: str_ends_with

Reports whether a string ends with a substring, case-sensitively; every string ends with the empty string.

```text
str_ends_with(string $haystack, string $needle): bool
```

States:

- 8.0 introduced

Example: Show str_ends_with checking a file suffix. Trap: an empty suffix always matches, so a check with an empty configured suffix accepts every name.

```php
<?php
declare(strict_types=1);

$suffix = '';
var_dump(str_ends_with('report.csv', '.csv'));
var_dump(str_ends_with('report.CSV', '.csv'));
var_dump(str_ends_with('report.csv', $suffix));
// Output:
// bool(true)
// bool(false)
// bool(true)
```

Expected behavior: Matches .csv, not .CSV, and matches the empty suffix.

Evidence: `php-manual-fn-str-ends-with`, `php-migration-80-new`.

#### `api-strpos`: strpos

Returns the byte position of the first occurrence of a substring, counting from 0, or false when it is not found; because 0 is falsy, the result must be compared with ===.

```text
strpos(string $haystack, string $needle, int $offset = 0): int|false
```

States:

- 8.0 changed: The needle may be an empty string, and an int needle is no longer treated as a character code.

Example: Show strpos returning a position. Trap: a match at position 0 is falsy, so a loose check reports it as not found; compare with !== false.

```php
<?php
declare(strict_types=1);

$position = strpos('php.ini', 'php');
var_dump($position);
if (!$position) {
    echo 'loose check: not found', PHP_EOL;
}
if ($position !== false) {
    echo 'strict check: found at ', $position, PHP_EOL;
}
var_dump(strpos('php.ini', 'xml'));
// Output:
// int(0)
// loose check: not found
// strict check: found at 0
// bool(false)
```

Expected behavior: The match is at 0; the loose check wrongly says not found, the strict check finds it, and a missing needle returns false.

Evidence: `php-manual-fn-strpos`.

#### `api-substr`: substr

Returns part of a string by byte offset and length; negative values count from the end, and an offset past the end gives an empty string.

```text
substr(string $string, int $offset, ?int $length = null): string
```

States:

- 8.0 changed: Returns an empty string where it returned false, and a null length means to the end of the string.

Example: Show substr with positive and negative offsets. Note: offsets count bytes, so cutting a multibyte UTF-8 character leaves a partial byte sequence.

```php
<?php
declare(strict_types=1);

echo substr('apprentice', 0, 3), PHP_EOL;
echo substr('apprentice', -4), PHP_EOL;
var_dump(substr('abc', 5));
echo bin2hex(substr('é', 0, 1)), PHP_EOL;
// Output:
// app
// tice
// string(0) ""
// c3
```

Expected behavior: Prints app and tice, an empty string for an offset past the end, and the single byte c3 of the two-byte é.

Evidence: `php-manual-fn-substr`.

#### `api-str-replace`: str_replace

Replaces every occurrence of a search string, or of each string in an array, with a replacement, and can report the number of replacements; it is case-sensitive.

```text
str_replace(array|string $search, array|string $replace, array|string $subject, &$count = null): array|string
```

States:

- available in every snapshot, with no recorded change

Example: Show str_replace with a count. Trap: with arrays, replacements run in order on the result, so a later search can replace text an earlier replacement produced.

```php
<?php
declare(strict_types=1);

echo str_replace('ll', 'LL', 'good golly miss molly', $count), PHP_EOL;
echo $count, PHP_EOL;
echo str_replace(['a', 'b'], ['b', 'c'], 'ab'), PHP_EOL;
// Output:
// good goLLy miss moLLy
// 2
// cc
```

Expected behavior: Replaces both ll and counts 2; then a becomes b and every b becomes c, so ab becomes cc.

Evidence: `php-manual-fn-str-replace`.

#### `api-explode`: explode

Splits a string on a separator string into an array; a limit caps the number of pieces, and an empty separator throws ValueError.

```text
explode(string $separator, string $string, int $limit = PHP_INT_MAX): array
```

States:

- 8.0 changed: An empty separator throws ValueError; before, explode() returned false.

Example: Show explode splitting a list, keeping empty pieces. Note: splitting an empty string gives one empty element, not an empty array; an empty separator throws.

```php
<?php
declare(strict_types=1);

print_r(explode(',', 'a,b,,c'));
var_dump(count(explode(',', '')));
try {
    explode('', 'abc');
} catch (ValueError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// Array
// (
//     [0] => a
//     [1] => b
//     [2] =>
//     [3] => c
// )
// int(1)
// explode(): Argument #1 ($separator) must not be empty
```

Expected behavior: Keeps the empty piece between the two commas, returns one element for an empty string, and throws ValueError for an empty separator.

Evidence: `php-manual-fn-explode`.

#### `api-implode`: implode

Joins array elements into a string with a separator between them; the separator may be omitted, and since PHP 8.0 it must come first.

```text
implode(array|string $separator, ?array $array = null): string
```

States:

- 8.0 changed: Passing the separator after the array, deprecated in 7.4, is no longer supported.

Example: Show implode joining values with and without a separator. Trap: the legacy order with the array first throws TypeError since PHP 8.0.

```php
<?php
declare(strict_types=1);

echo implode(', ', ['red', 'green', 'blue']), PHP_EOL;
echo implode(['a', 'b', 'c']), PHP_EOL;
try {
    echo implode(['a', 'b'], ', ');
} catch (TypeError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// red, green, blue
// abc
// implode(): Argument #1 ($separator) must be of type string, array given
```

Expected behavior: Joins with a comma and a space, joins with nothing when the separator is omitted, and throws TypeError for the array-first order.

Evidence: `php-manual-fn-implode`, `php-migration-80-incompatible`.

#### `api-trim`: trim

Strips whitespace, or a given list of characters, from both ends of a string; the list is a set of single characters, and .. gives a range.

```text
trim(string $string, string $characters = " \n\r\t\v\x00"): string
```

States:

- available in every snapshot, with no recorded change

Example: Show trim removing whitespace and chosen characters. Trap: the second argument is a set of characters, not a substring, so trimming '.php' also strips p and h from the start.

```php
<?php
declare(strict_types=1);

var_dump(trim("  hello\n"));
echo trim('xxhixx', 'x'), PHP_EOL;
echo trim('photo.php', '.php'), PHP_EOL;
// Output:
// string(5) "hello"
// hi
// oto
```

Expected behavior: Removes the spaces and newline, the x characters, and every p, h, and dot at both ends of photo.php, leaving oto.

Evidence: `php-manual-fn-trim`.

#### `api-sprintf`: sprintf

Returns a string formatted from a format with conversion specifications such as %s, %d, and %.2f, with optional argument numbers, flags, width, and precision.

```text
sprintf(string $format, mixed ...$values): string
```

States:

- 8.0 changed: No longer returns false: too few arguments throw ArgumentCountError, and an invalid width or precision throws ValueError, where warnings were emitted.
- 8.5 changed: A conversion that gives no precision is treated as precision 0 instead of resetting the precision.

Example: Show sprintf padding, precision, and argument numbers. Trap: too few arguments throw ArgumentCountError since PHP 8.0.

```php
<?php
declare(strict_types=1);

echo sprintf('[%06.2f] [%-5s] [%03d]', 3.14159, 'php', 7), PHP_EOL;
echo sprintf('%2$s %1$s', 'world', 'hello'), PHP_EOL;
try {
    sprintf('%s and %s', 'one');
} catch (ArgumentCountError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// [003.14] [php  ] [007]
// hello world
// 3 arguments are required, 2 given
```

Expected behavior: Pads and rounds the float, left-justifies the string, zero-pads the integer, swaps the arguments by number, and throws ArgumentCountError for a missing argument.

Evidence: `php-manual-fn-sprintf`.

#### `api-htmlspecialchars`: htmlspecialchars

Converts &, <, >, and by default both quote characters to HTML entities so text can be placed in HTML; with double_encode false, existing entities are left alone.

```text
htmlspecialchars(string $string, int $flags = 11, ?string $encoding = null, bool $double_encode = true): string
```

States:

- 8.1 changed: The default flags changed from ENT_COMPAT to ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML401, so a single quote becomes &#039; and malformed UTF-8 is replaced rather than giving an empty string.

Example: Show htmlspecialchars escaping markup, including single quotes by default since PHP 8.1. Trap: escaping already-escaped text encodes the & again unless double_encode is false.

```php
<?php
declare(strict_types=1);

echo htmlspecialchars("<a href='x'>Tom & Jerry</a>"), PHP_EOL;
echo htmlspecialchars('&amp;'), PHP_EOL;
echo htmlspecialchars('&amp;', double_encode: false), PHP_EOL;
// Output:
// &lt;a href=&#039;x&#039;&gt;Tom &amp; Jerry&lt;/a&gt;
// &amp;amp;
// &amp;
```

Expected behavior: Escapes the tags, quotes, and ampersand; escapes &amp; a second time by default; and leaves it with double_encode false.

Evidence: `php-manual-fn-htmlspecialchars`, `php-migration-81-incompatible`.

### Batch 2: arrays

#### `api-array-map`: array_map

Returns an array of the callback applied to each element; with one array the keys are kept, with several the result has sequential keys, and a null callback zips the arrays.

```text
array_map(?callable $callback, array $array, array ...$arrays): array
```

States:

- 8.0 changed: A callback that expects a parameter by reference now gets an E_WARNING.

Example: Show array_map over one array and over two. Trap: keys are kept only when exactly one array is passed; a null callback zips arrays into pairs.

```php
<?php
declare(strict_types=1);

echo json_encode(array_map(fn (int $n): int => $n * 2, ['a' => 1, 'b' => 2])), PHP_EOL;
echo json_encode(array_map(fn (int $a, int $b): int => $a + $b, ['x' => 1, 'y' => 2], [10, 20])), PHP_EOL;
echo json_encode(array_map(null, [1, 2], ['one', 'two'])), PHP_EOL;
// Output:
// {"a":2,"b":4}
// [11,22]
// [[1,"one"],[2,"two"]]
```

Expected behavior: Keeps the keys a and b for one array, numbers the result for two arrays, and pairs the elements when the callback is null.

Evidence: `php-manual-fn-array-map`.

#### `api-array-filter`: array_filter

Returns the elements for which the callback returns true, keeping their keys; without a callback it removes every empty() element, and a mode passes the key or both key and value.

```text
array_filter(array $array, ?callable $callback = null, int $mode = 0): array
```

States:

- 8.0 changed: The callback may be null. A callback that expects a parameter by reference now gets an E_WARNING.

Example: Show array_filter by value and by key. Trap: keys are preserved, so filtering a list leaves gaps; without a callback, '0' and '' are removed as empty.

```php
<?php
declare(strict_types=1);

$kept = array_filter([10, 0, 7, 0, 3]);
echo json_encode($kept), PHP_EOL;
var_dump(array_is_list($kept));
echo json_encode(array_values($kept)), PHP_EOL;
echo json_encode(array_filter(['0', '', 'x', null])), PHP_EOL;
$byKey = array_filter(['a' => 1, 'b' => 2], fn (string $key): bool => $key !== 'b', ARRAY_FILTER_USE_KEY);
echo json_encode($byKey), PHP_EOL;
// Output:
// {"0":10,"2":7,"4":3}
// bool(false)
// [10,7,3]
// {"2":"x"}
// {"a":1}
```

Expected behavior: Keeps keys 0, 2, and 4, so the result is no longer a list until array_values renumbers it; drops '0', '', and null; and filters by key.

Evidence: `php-manual-fn-array-filter`.

#### `api-array-reduce`: array_reduce

Reduces an array to one value by calling the callback with the carry and each element; the carry starts as the initial value, which defaults to null.

```text
array_reduce(array $array, callable $callback, mixed $initial = null): mixed
```

States:

- 8.0 changed: A callback that expects a parameter by reference now gets an E_WARNING.

Example: Show array_reduce summing with an initial value. Trap: without an initial value the carry starts as null, so reducing an empty array returns null.

```php
<?php
declare(strict_types=1);

var_dump(array_reduce([1, 2, 3], fn (int $carry, int $n): int => $carry + $n, 0));
var_dump(array_reduce([], fn (?int $carry, int $n): int => ($carry ?? 0) + $n));
// Output:
// int(6)
// NULL
```

Expected behavior: Sums to 6 from 0, and returns null for an empty array with no initial value.

Evidence: `php-manual-fn-array-reduce`.

#### `api-usort`: usort

Sorts an array in place with a comparison callback that returns an integer less than, equal to, or greater than zero; equal elements keep their order, and the array gets new keys.

```text
usort(array &$array, callable $callback): true
```

States:

- 8.0 changed: Sorting is stable: elements that compare equal keep their original order, where the order was undefined before. A callback that expects a parameter by reference now gets an E_WARNING.
- 8.2 changed: The return type is true; it was bool.

Example: Show usort ordering records with <=>, keeping ties in their original order since PHP 8.0. Trap: usort sorts the array in place and returns true, not the sorted array; the keys are discarded and renumbered from 0.

```php
<?php
declare(strict_types=1);

$people = ['b' => ['Ann', 30], 'a' => ['Bob', 25], 'c' => ['Cy', 30]];
usort($people, fn (array $x, array $y): int => $x[1] <=> $y[1]);
echo json_encode($people), PHP_EOL;
// Output:
// [["Bob",25],["Ann",30],["Cy",30]]
```

Expected behavior: Sorts by age; Ann stays before Cy, who compare equal, and the string keys are gone.

Evidence: `php-manual-fn-usort`.

#### `api-array-search`: array_search

Returns the key of the first element equal to a value, comparing loosely unless strict is true, or false when none matches; because a key can be 0 or '', the result must be compared with ===.

```text
array_search(mixed $needle, array $haystack, bool $strict = false): string|int|false
```

States:

- available in every snapshot, with no recorded change

Example: Show array_search returning a key. Trap: a match at key 0 is falsy, so a loose check reports it as missing; compare with !== false.

```php
<?php
declare(strict_types=1);

$queue = ['alice', 'bob'];
$key = array_search('alice', $queue);
var_dump($key);
echo $key ? 'found' : 'loose check: not found', PHP_EOL;
echo $key !== false ? 'strict check: found' : 'not found', PHP_EOL;
var_dump(array_search('carol', $queue));
// Output:
// int(0)
// loose check: not found
// strict check: found
// bool(false)
```

Expected behavior: Finds alice at key 0, which the loose check treats as not found; a missing value gives false.

Evidence: `php-manual-fn-array-search`.

#### `api-in-array`: in_array

Reports whether an array contains a value, using loose comparison unless strict is true; string comparison is case-sensitive.

```text
in_array(mixed $needle, array $haystack, bool $strict = false): bool
```

States:

- available in every snapshot, with no recorded change

Example: Show in_array with and without strict. Trap: the default loose comparison treats numeric strings as numbers and null as equal to ''.

```php
<?php
declare(strict_types=1);

var_dump(in_array('10', ['1e1']));
var_dump(in_array('10', ['1e1'], true));
var_dump(in_array(null, ['']));
var_dump(in_array(null, [''], true));
// Output:
// bool(true)
// bool(false)
// bool(true)
// bool(false)
```

Expected behavior: Loosely, '10' equals '1e1' and null equals ''; with strict true, neither matches.

Evidence: `php-manual-fn-in-array`.

#### `api-array-key-exists`: array_key_exists

Reports whether an array has a key, even when its value is null, which isset() does not.

```text
array_key_exists($key, array $array): bool
```

States:

- 8.0 changed: The key may be a bool, float, int, null, resource, or string, and passing an object as the array is no longer supported.
- 8.5 changed: Using null as the key is deprecated; use an empty string.

Example: Show array_key_exists against isset. Trap: isset() is false for a key whose value is null; and a null key is deprecated since PHP 8.5.

```php
<?php
declare(strict_types=1);

$row = ['email' => null];
var_dump(isset($row['email']));
var_dump(array_key_exists('email', $row));
var_dump(array_key_exists(null, ['' => 1]));
// Output:
// bool(false)
// bool(true)
// Deprecated: Using null as the key parameter for array_key_exists() is deprecated, use an empty string instead
// bool(true)
```

Expected behavior: isset() reports the null email as unset while array_key_exists finds it; a null key works but emits a deprecation.

Evidence: `php-manual-fn-array-key-exists`, `php-migration-85-deprecated`.

#### `api-array-merge`: array_merge

Merges arrays: a later value replaces an earlier one with the same string key, while values with numeric keys are appended and renumbered from zero.

```text
array_merge(array ...$arrays): array
```

States:

- 8.0 changed: An argument that is not an array throws TypeError; before, an E_WARNING was raised and null returned.

Example: Show array_merge with string and numeric keys. Trap: numeric keys are renumbered and appended, not overwritten; the + union operator keeps the left-hand element for a key instead.

```php
<?php
declare(strict_types=1);

echo json_encode(array_merge(['k' => 'a'], ['k' => 'b'])), PHP_EOL;
echo json_encode(array_merge([5 => 'a'], [5 => 'b'])), PHP_EOL;
echo json_encode([5 => 'a'] + [5 => 'b', 6 => 'c']), PHP_EOL;
// Output:
// {"k":"b"}
// ["a","b"]
// {"5":"a","6":"c"}
```

Expected behavior: The later k wins; both values with key 5 are kept and renumbered 0 and 1; the union keeps key 5 from the left and adds key 6.

Evidence: `php-manual-fn-array-merge`.

#### `api-array-column`: array_column

Returns the values of one column from an array of rows (arrays or objects), optionally indexed by another column; a null column returns the whole rows.

```text
array_column(array $array, string|int|null $column_key, string|int|null $index_key = null): array
```

States:

- 8.0 changed: An object in the index_key column throws TypeError instead of being cast to a string.

Example: Show array_column picking a column, indexing it by another, and returning whole rows by id.

```php
<?php
declare(strict_types=1);

$rows = [['id' => 3, 'name' => 'Ann'], ['id' => 7, 'name' => 'Bob']];
echo json_encode(array_column($rows, 'name')), PHP_EOL;
echo json_encode(array_column($rows, 'name', 'id')), PHP_EOL;
echo json_encode(array_column($rows, null, 'id')), PHP_EOL;
// Output:
// ["Ann","Bob"]
// {"3":"Ann","7":"Bob"}
// {"3":{"id":3,"name":"Ann"},"7":{"id":7,"name":"Bob"}}
```

Expected behavior: Lists the names, maps each id to its name, and maps each id to its whole row.

Evidence: `php-manual-fn-array-column`.

#### `api-array-is-list`: array_is_list

Reports whether an array's keys are the consecutive integers 0 to count - 1 in order.

```text
array_is_list(array $array): bool
```

States:

- 8.0 unknown: Not available before PHP 8.1, which introduced it.
- 8.1 introduced

Example: Show array_is_list on lists and non-lists. Trap: unset() leaves a gap, so the array stops being a list.

```php
<?php
declare(strict_types=1);

var_dump(array_is_list(['a', 'b']));
var_dump(array_is_list([1 => 'a', 0 => 'b']));
$list = ['a', 'b', 'c'];
unset($list[1]);
var_dump(array_is_list($list));
var_dump(array_is_list([]));
// Output:
// bool(true)
// bool(false)
// bool(false)
// bool(true)
```

Expected behavior: A plain list is a list; keys out of order are not; a list with a gap is not; an empty array is.

Evidence: `php-manual-fn-array-is-list`, `php-migration-81-new-functions`.

#### `api-array-find`: array_find

Returns the value of the first element for which the callback, given the value and key, returns true, or null when none does.

```text
array_find(array $array, callable $callback): mixed
```

States:

- 8.0 unknown: Not available before PHP 8.4, which introduced it.
- 8.1 unknown: Not available before PHP 8.4, which introduced it.
- 8.2 unknown: Not available before PHP 8.4, which introduced it.
- 8.3 unknown: Not available before PHP 8.4, which introduced it.
- 8.4 introduced

Example: Show array_find returning the first match. Note: it returns null both when nothing matches and when the matching value is null.

```php
<?php
declare(strict_types=1);

$ages = ['ann' => 17, 'bob' => 21, 'cy' => 30];
var_dump(array_find($ages, fn (int $age): bool => $age >= 18));
var_dump(array_find($ages, fn (int $age): bool => $age > 99));
var_dump(array_find([null], fn (mixed $value): bool => true));
// Output:
// int(21)
// NULL
// NULL
```

Expected behavior: Finds bob's 21, returns null for no match, and also null for a match whose value is null.

Evidence: `php-manual-fn-array-find`, `php-migration-84-new-functions`.

#### `api-array-first`: array_first

Returns the first value of an array in its order, or null for an empty array, without moving the internal pointer.

```text
array_first(array $array): mixed
```

States:

- 8.0 unknown: Not available before PHP 8.5, which introduced it.
- 8.1 unknown: Not available before PHP 8.5, which introduced it.
- 8.2 unknown: Not available before PHP 8.5, which introduced it.
- 8.3 unknown: Not available before PHP 8.5, which introduced it.
- 8.4 unknown: Not available before PHP 8.5, which introduced it.
- 8.5 introduced

Example: Show array_first. Trap: first means first in order, not the element with key 0.

```php
<?php
declare(strict_types=1);

$array = [1 => 'a', 0 => 'b'];
var_dump(array_first($array));
var_dump($array[0]);
var_dump(array_first([]));
// Output:
// string(1) "a"
// string(1) "b"
// NULL
```

Expected behavior: Returns a, the first element in order, while key 0 holds b; an empty array gives null.

Evidence: `php-manual-fn-array-first`, `php-migration-85-new-functions`.

#### `api-array-last`: array_last

Returns the last value of an array in its order, or null for an empty array, without moving the internal pointer.

```text
array_last(array $array): mixed
```

States:

- 8.0 unknown: Not available before PHP 8.5, which introduced it.
- 8.1 unknown: Not available before PHP 8.5, which introduced it.
- 8.2 unknown: Not available before PHP 8.5, which introduced it.
- 8.3 unknown: Not available before PHP 8.5, which introduced it.
- 8.4 unknown: Not available before PHP 8.5, which introduced it.
- 8.5 introduced

Example: Show array_last reading the last value without moving the internal pointer, as end() would.

```php
<?php
declare(strict_types=1);

$stack = ['x', 'y', 'z'];
var_dump(array_last($stack));
var_dump(current($stack));
var_dump(array_last([]));
// Output:
// string(1) "z"
// string(1) "x"
// NULL
```

Expected behavior: Returns z while the pointer stays on x; an empty array gives null.

Evidence: `php-manual-fn-array-last`, `php-migration-85-new-functions`.

#### `api-count`: count

Counts the elements of an array or a Countable object; COUNT_RECURSIVE also counts nested elements.

```text
count(Countable|array $value, int $mode = COUNT_NORMAL): int
```

States:

- 8.0 changed: A value that is not an array or Countable throws TypeError, and an invalid mode throws ValueError.

Example: Show count normally and recursively. Trap: COUNT_RECURSIVE counts the nested arrays themselves as well as their elements; a non-countable value throws TypeError.

```php
<?php
declare(strict_types=1);

$matrix = [[1, 2], [3]];
var_dump(count($matrix));
var_dump(count($matrix, COUNT_RECURSIVE));
try {
    count('abc');
} catch (TypeError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// int(2)
// int(5)
// count(): Argument #1 ($value) must be of type Countable|array, string given
```

Expected behavior: Counts 2 rows, 5 with both rows and their three values, and throws for a string.

Evidence: `php-manual-fn-count`, `php-migration-80-incompatible`.

### Batch 3: other standard functions, JSON, dates, and regular expressions

#### `api-intdiv`: intdiv

Returns the integer quotient of two integers, truncated toward zero; dividing by 0 throws DivisionByZeroError, and PHP_INT_MIN divided by -1 throws ArithmeticError.

```text
intdiv(int $num1, int $num2): int
```

States:

- available in every snapshot, with no recorded change

Example: Show intdiv truncating toward zero, unlike the / operator, which gives the float 3.5 for 7 / 2 because the division is not exact (6 / 2 divides evenly and gives the int 3). Trap: dividing by zero throws DivisionByZeroError rather than returning a value.

```php
<?php
declare(strict_types=1);

var_dump(7 / 2);
var_dump(intdiv(7, 2));
var_dump(intdiv(-7, 2));
try {
    intdiv(1, 0);
} catch (DivisionByZeroError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// float(3.5)
// int(3)
// int(-3)
// Division by zero
```

Expected behavior: 7 / 2 is the float 3.5; intdiv gives 3 and -3, truncating toward zero, and throws for a zero divisor.

Evidence: `php-manual-fn-intdiv`.

#### `api-round`: round

Rounds a number to a precision, which may be negative, and always returns a float; halves round away from zero by default, and since PHP 8.4 the mode may be a RoundingMode case.

```text
round(int|float $num, int $precision = 0, RoundingMode|int $mode = RoundingMode::HalfAwayFromZero): float
```

States:

- 8.0 changed: An internal object that supports numeric conversion is no longer accepted.
- 8.4 changed: The mode may be a RoundingMode enum case, and four new rounding modes are added. The internal pre-rounding is removed and the maximum precision grows by one digit, so some results differ, and an invalid mode throws ValueError.

Example: Show round at different precisions and modes. Trap: the result is always a float, and halves round away from zero unless another mode, such as banker's rounding, is chosen.

```php
<?php
declare(strict_types=1);

var_dump(round(5));
var_dump(round(2.5), round(-2.5));
var_dump(round(1234.5678, -2));
var_dump(round(2.5, 0, RoundingMode::HalfEven));
// Output:
// float(5)
// float(3)
// float(-3)
// float(1200)
// float(2)
```

Expected behavior: Returns floats throughout; 2.5 and -2.5 round away from zero, precision -2 rounds to hundreds, and HalfEven rounds 2.5 to 2.

Evidence: `php-manual-fn-round`, `php-migration-84-incompatible`.

#### `api-unserialize`: unserialize

Creates a PHP value from serialize() output; the allowed_classes option limits which classes may be instantiated, but the manual warns never to pass untrusted input, whatever the options.

```text
unserialize(string $data, array $options = []): mixed
```

States:

- 8.3 changed: Its notices are promoted to E_WARNING, and input with unconsumed trailing bytes emits a new E_WARNING.
- 8.4 changed: An allowed_classes option that is neither an array of class names nor a bool throws TypeError or ValueError. Unserializing strings written with the uppercase S tag is deprecated.

Example: Show unserialize restoring a value and refusing a class with allowed_classes. Trap: invalid input returns false with a warning, and allowed_classes does not make untrusted input safe; use JSON for untrusted data.

```php
<?php
declare(strict_types=1);

final class Payload
{
    public string $command = 'report';
}

print_r(unserialize(serialize(['a' => 1])));
$restricted = unserialize(serialize(new Payload()), ['allowed_classes' => false]);
echo get_class($restricted), PHP_EOL;
var_dump(unserialize('not serialized'));
// Output:
// Array
// (
//     [a] => 1
// )
// __PHP_Incomplete_Class
// Warning: unserialize(): Error at offset 0 of 14 bytes
// bool(false)
```

Expected behavior: Restores the array, turns the disallowed Payload into \_\_PHP_Incomplete_Class, and returns false with a warning for invalid input.

Evidence: `php-manual-fn-unserialize`, `php-migration-83-other`, `php-migration-84-deprecated`.

#### `api-password-hash`: password_hash

Creates a salted, one-way password hash with a strong algorithm (bcrypt by default); the hash includes the algorithm, cost, and salt. With bcrypt the password is truncated to 72 bytes.

```text
password_hash(string $password, string|int|null $algo, array $options = []): string
```

States:

- 8.0 changed: No longer returns false: an invalid algorithm throws ValueError, and a hashing failure throws Error; the algorithm may be null.
- 8.3 changed: A ValueError from a salt-generation failure carries the Random\RandomException as its previous exception.
- 8.4 changed: The default bcrypt cost rises from 10 to 12.

Example: Show password_hash producing a bcrypt hash with the default cost of 12 since PHP 8.4. Trap: bcrypt uses only the first 72 bytes, so two passwords that differ after byte 72 verify against the same hash.

```php
<?php
declare(strict_types=1);

$hash = password_hash('correct horse', PASSWORD_DEFAULT);
var_dump(str_starts_with($hash, '$2y$'));
var_dump(password_get_info($hash)['options']['cost']);
$long = str_repeat('a', 72);
$truncated = password_hash($long . 'first', PASSWORD_BCRYPT);
var_dump(password_verify($long . 'second', $truncated));
// Output:
// bool(true)
// int(12)
// bool(true)
```

Expected behavior: Produces a $2y$ bcrypt hash with cost 12, and a password that differs only after byte 72 still verifies.

Evidence: `php-manual-fn-password-hash`, `php-migration-83-other`.

#### `api-password-verify`: password_verify

Checks a password against a hash from password_hash(), reading the algorithm, cost, and salt from the hash; the comparison is safe against timing attacks.

```text
password_verify(string $password, string $hash): bool
```

States:

- available in every snapshot, with no recorded change

Example: Show password_verify accepting the right password and rejecting a wrong one. Note: hashing the password again and comparing hashes fails, because every hash has a new random salt.

```php
<?php
declare(strict_types=1);

$stored = '$2y$04$o.9xlfQHTT8gLChlyy.PxOMhztKgT9GqP0X5R9x..59MvpQOnyfhW';
var_dump(password_verify('correct horse', $stored));
var_dump(password_verify('wrong horse', $stored));
var_dump(password_hash('correct horse', PASSWORD_BCRYPT) === $stored);
// Output:
// bool(true)
// bool(false)
// bool(false)
```

Expected behavior: Verifies the right password, rejects the wrong one, and shows that a fresh hash never equals the stored one.

Evidence: `php-manual-fn-password-verify`.

#### `api-file-get-contents`: file_get_contents

Reads a whole file, or part of it from an offset, into a string, and returns false with a warning when the file cannot be read.

```text
file_get_contents(string $filename, bool $use_include_path = false, $context = null, int $offset = 0, ?int $length = null): string|false
```

States:

- 8.0 changed: A negative length throws ValueError instead of a warning and false, and the length may be null.

Example: Show file_get_contents reading a file, and part of it. Trap: a missing file is not an exception; the function warns and returns false, which must be checked.

```php
<?php
declare(strict_types=1);

$path = sys_get_temp_dir() . '/oa-read.txt';
file_put_contents($path, "first line\nsecond line\n");
echo file_get_contents($path);
var_dump(file_get_contents($path, offset: 6, length: 4));
var_dump(file_get_contents(sys_get_temp_dir() . '/oa-missing.txt'));
// Output:
// first line
// second line
// string(4) "line"
// Warning: file_get_contents(/tmp/oa-missing.txt): Failed to open stream: No such file or directory
// bool(false)
```

Expected behavior: Reads both lines, then four bytes from offset 6, and warns and returns false for a missing file.

Evidence: `php-manual-fn-file-get-contents`.

#### `api-file-put-contents`: file_put_contents

Writes a string, array, or stream to a file, creating it if needed, and returns the number of bytes written or false; it overwrites the file unless FILE_APPEND is set.

```text
file_put_contents(string $filename, mixed $data, int $flags = 0, $context = null): int|false
```

States:

- available in every snapshot, with no recorded change

Example: Show file_put_contents returning the bytes written. Trap: each call overwrites the file unless FILE_APPEND is passed.

```php
<?php
declare(strict_types=1);

$path = sys_get_temp_dir() . '/oa-write.txt';
var_dump(file_put_contents($path, "one\n"));
file_put_contents($path, "two\n");
echo file_get_contents($path);
file_put_contents($path, "three\n", FILE_APPEND | LOCK_EX);
echo file_get_contents($path);
// Output:
// int(4)
// two
// two
// three
```

Expected behavior: Writes 4 bytes; the second write replaces one with two, and the appending write adds three.

Evidence: `php-manual-fn-file-put-contents`.

#### `api-json-encode`: json_encode

Returns the JSON representation of a value, or false on failure unless JSON_THROW_ON_ERROR is set; flags control escaping and formatting.

```text
json_encode(mixed $value, int $flags = 0, int $depth = 512): string|false
```

States:

- available in every snapshot, with no recorded change

Example: Show json_encode with and without JSON_UNESCAPED_UNICODE. Trap: invalid UTF-8 makes it return false silently; JSON_THROW_ON_ERROR throws JsonException instead.

```php
<?php
declare(strict_types=1);

echo json_encode(['name' => 'Zoë', 'tags' => []]), PHP_EOL;
echo json_encode(['name' => 'Zoë'], JSON_UNESCAPED_UNICODE), PHP_EOL;
echo json_encode([]), ' ', json_encode(new stdClass()), PHP_EOL;
var_dump(json_encode("\xB1\x31"));
try {
    json_encode("\xB1\x31", JSON_THROW_ON_ERROR);
} catch (JsonException $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// {"name":"Zo\u00eb","tags":[]}
// {"name":"Zoë"}
// [] {}
// bool(false)
// Malformed UTF-8 characters, possibly incorrectly encoded
```

Expected behavior: Escapes ë by default, keeps it with JSON_UNESCAPED_UNICODE, encodes an empty array as [] and an empty object as {}, returns false for invalid UTF-8, and throws with JSON_THROW_ON_ERROR.

Evidence: `php-manual-fn-json-encode`.

#### `api-json-decode`: json_decode

Decodes a JSON string into PHP values, objects as stdClass unless associative is true; it returns null when the JSON cannot be decoded, the same as for the JSON null.

```text
json_decode(string $json, ?bool $associative = null, int $depth = 512, int $flags = 0): mixed
```

States:

- 8.0 changed: A depth outside the allowed range throws ValueError, where it raised an E_WARNING before.

Example: Show json_decode to an object and to an array. Trap: invalid JSON returns null, the same as the JSON text null; use JSON_THROW_ON_ERROR or json_last_error_msg().

```php
<?php
declare(strict_types=1);

var_dump(json_decode('{"a":1}')->a);
var_dump(json_decode('{"a":1}', true)['a']);
var_dump(json_decode('{bad}'));
echo json_last_error_msg(), PHP_EOL;
var_dump(json_decode('null'));
try {
    json_decode('{bad}', flags: JSON_THROW_ON_ERROR);
} catch (JsonException $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// int(1)
// int(1)
// NULL
// Syntax error
// NULL
// Syntax error
```

Expected behavior: Reads a from an object and from an array; invalid JSON and the JSON null both give null, and JSON_THROW_ON_ERROR turns the error into an exception.

Evidence: `php-manual-fn-json-decode`.

#### `api-json-validate`: json_validate

Reports whether a string is syntactically valid JSON within a depth, using less memory than json_decode() because it builds no value.

```text
json_validate(string $json, int $depth = 512, int $flags = 0): bool
```

States:

- 8.0 unknown: Not available before PHP 8.3, which introduced it.
- 8.1 unknown: Not available before PHP 8.3, which introduced it.
- 8.2 unknown: Not available before PHP 8.3, which introduced it.
- 8.3 introduced

Example: Show json_validate accepting and rejecting text. Trap: the depth limit applies, so valid but deeply nested JSON is rejected with a small depth.

```php
<?php
declare(strict_types=1);

var_dump(json_validate('{"a":[1,2]}'));
var_dump(json_validate('{a:1}'));
var_dump(json_validate('[[1]]', 1));
echo json_last_error_msg(), PHP_EOL;
// Output:
// bool(true)
// bool(false)
// bool(false)
// Maximum stack depth exceeded
```

Expected behavior: Accepts valid JSON, rejects unquoted keys, and rejects nesting deeper than the given depth.

Evidence: `php-manual-fn-json-validate`, `php-migration-83-new-functions`.

#### `api-jsonserializable`: JsonSerializable

An interface whose jsonSerialize() method returns the data json_encode() encodes for the object, letting a class choose its JSON representation.

```text
interface JsonSerializable
```

States:

- available in every snapshot, with no recorded change

Example: Show JsonSerializable choosing an object's JSON. Without it, json_encode() writes only public properties.

```php
<?php
declare(strict_types=1);

final class Money implements JsonSerializable
{
    public function __construct(private int $cents, private string $currency)
    {
    }

    public function jsonSerialize(): array
    {
        return ['amount' => $this->cents / 100, 'currency' => $this->currency];
    }
}

final class Hidden
{
    public function __construct(private int $cents)
    {
    }
}

echo json_encode(new Money(1250, 'EUR')), PHP_EOL;
echo json_encode(new Hidden(1250)), PHP_EOL;
// Output:
// {"amount":12.5,"currency":"EUR"}
// {}
```

Expected behavior: Money encodes the array its jsonSerialize() returns; Hidden, with only a private property, encodes as an empty object.

Evidence: `php-manual-class-jsonserializable`.

#### `api-datetimeimmutable`: DateTimeImmutable

An immutable date and time: modify(), add(), sub(), and setters return a new object and leave the original unchanged.

```text
class DateTimeImmutable implements DateTimeInterface
```

States:

- 8.3 changed: modify() throws DateMalformedStringException for an invalid modifier, where it returned false with a warning.
- 8.4 changed: The class constants are typed, and modify() has a tentative return type without false.
- 8.5 changed: modify() is marked #[\NoDiscard], so calling it without using the result emits a warning.

Example: Show DateTimeImmutable returning new objects. Trap: modify() does not change the object, so a call whose result is dropped does nothing, and since PHP 8.5 it warns; an invalid modifier throws since PHP 8.3.

```php
<?php
declare(strict_types=1);

$start = new DateTimeImmutable('2026-01-31 09:00', new DateTimeZone('UTC'));
$next = $start->modify('+1 day');
echo $start->format('Y-m-d'), ' ', $next->format('Y-m-d'), PHP_EOL;
echo $start->modify('+1 month')->format('Y-m-d'), PHP_EOL;
$start->modify('+1 year');
echo $start->format('Y-m-d'), PHP_EOL;
try {
    $invalid = $start->modify('next blursday');
} catch (DateMalformedStringException $e) {
    echo get_class($e), PHP_EOL;
}
// Output:
// 2026-01-31 2026-02-01
// 2026-03-03
// Warning: The return value of method DateTimeImmutable::modify() should either be used or intentionally ignored by casting it as (void), as DateTimeImmutable::modify() does not modify the object itself
// 2026-01-31
// DateMalformedStringException
```

Expected behavior: The start stays 31 January while the copy is 1 February; adding a month to 31 January overflows to 3 March; a dropped modify() result warns and leaves the date unchanged; an invalid modifier throws.

Evidence: `php-manual-class-datetimeimmutable`, `php-manual-datetimeimmutable-modify`, `php-migration-83-incompatible`.

#### `api-datetime`: DateTime

A mutable date and time: modify(), add(), sub(), and setters change the object itself and return it; otherwise it behaves like DateTimeImmutable.

```text
class DateTime implements DateTimeInterface
```

States:

- 8.3 changed: modify() throws DateMalformedStringException for an invalid modifier, where it returned false with a warning.
- 8.4 changed: The class constants are typed, and modify() has a tentative return type without false.

Example: Show DateTime changing in place. Trap: modify() returns the same object, so a variable meant to keep the start date changes too.

```php
<?php
declare(strict_types=1);

$start = new DateTime('2026-01-31 09:00', new DateTimeZone('UTC'));
$end = $start->modify('+1 day');
echo $start->format('Y-m-d'), ' ', $end->format('Y-m-d'), PHP_EOL;
var_dump($start === $end);
// Output:
// 2026-02-01 2026-02-01
// bool(true)
```

Expected behavior: Both variables show 1 February, because they are the same object.

Evidence: `php-manual-class-datetime`, `php-manual-datetime-modify`, `php-migration-83-incompatible`.

#### `api-dateinterval`: DateInterval

An amount of time in years, months, days, hours, minutes, seconds, and microseconds, as returned by diff() or built from an ISO 8601 duration; format() prints its parts.

```text
class DateInterval
```

States:

- 8.2 changed: Only the y to f, invert, and days properties are visible, and from_string and date_string are added for intervals made with createFromDateString().

Example: Show DateInterval from diff() and from an ISO 8601 duration. Trap: %d is the days part of the interval, not the total; %a gives the total number of days.

```php
<?php
declare(strict_types=1);

$utc = new DateTimeZone('UTC');
$interval = (new DateTimeImmutable('2026-01-01', $utc))->diff(new DateTimeImmutable('2026-03-15', $utc));
echo $interval->format('%m months %d days, %a days in total'), PHP_EOL;
$week = new DateInterval('P1W');
echo (new DateTimeImmutable('2026-01-01', $utc))->add($week)->format('Y-m-d'), PHP_EOL;
// Output:
// 2 months 14 days, 73 days in total
// 2026-01-08
```

Expected behavior: The interval is 2 months and 14 days, 73 days in total; adding P1W moves a week ahead.

Evidence: `php-manual-class-dateinterval`.

#### `api-preg-match`: preg_match

Searches a string for a regular expression and returns 1 for a match, 0 for none, or false on error, filling an array with the match and its groups.

```text
preg_match(string $pattern, string $subject, &$matches = null, int $flags = 0, int $offset = 0): int|false
```

States:

- available in every snapshot, with no recorded change

Example: Show preg_match capturing groups, including a named group. Trap: an error returns false, while no match returns 0; compare with ===.

```php
<?php
declare(strict_types=1);

var_dump(preg_match('/(?<from>\d+)-(\d+)/', 'pages 10-20', $matches));
echo $matches['from'], ' ', $matches[2], PHP_EOL;
var_dump(preg_match('/x/', 'abc'));
var_dump(preg_match('/(/', 'abc'));
// Output:
// int(1)
// 10 20
// int(0)
// Warning: preg_match(): Compilation failed: missing closing parenthesis at offset 1
// bool(false)
```

Expected behavior: Matches and captures 10 and 20, returns 0 for no match, and warns and returns false for an invalid pattern.

Evidence: `php-manual-fn-preg-match`.

#### `api-preg-replace-callback`: preg_replace_callback

Replaces regular expression matches with the string a callback returns for each match, and can report the number of replacements; it returns null on error.

```text
preg_replace_callback(array|string $pattern, callable $callback, array|string $subject, int $limit = -1, &$count = null, int $flags = 0): array|string|null
```

States:

- available in every snapshot, with no recorded change

Example: Show preg_replace_callback computing each replacement from the match.

```php
<?php
declare(strict_types=1);

$text = 'Order 3 apples and 12 pears';
echo preg_replace_callback('/\d+/', fn (array $m): string => (string) ($m[0] * 2), $text, -1, $count), PHP_EOL;
echo $count, PHP_EOL;
// Output:
// Order 6 apples and 24 pears
// 2
```

Expected behavior: Doubles each number and reports 2 replacements.

Evidence: `php-manual-fn-preg-replace-callback`.

### Batch 4: SPL, PDO, random, multibyte strings, filters, hashing, and URIs

#### `api-splobjectstorage`: SplObjectStorage

A map from objects to data, or a set of objects, keyed by object identity, used through array access (offsetSet, offsetExists, offsetUnset); PHP 8.5 deprecates the older attach(), detach(), and contains().

```text
class SplObjectStorage implements Countable, SeekableIterator, Traversable, Iterator, Serializable, ArrayAccess
```

States:

- 8.4 changed: It implements SeekableIterator, adding seek().
- 8.5 changed: attach(), detach(), and contains() are deprecated in favour of offsetSet(), offsetUnset(), and offsetExists().

Example: Show SplObjectStorage mapping objects to data by identity: two equal objects are two keys. Trap: attach() is deprecated since PHP 8.5; use array access.

```php
<?php
declare(strict_types=1);

final class Point
{
    public function __construct(public int $x)
    {
    }
}

$seen = new SplObjectStorage();
$a = new Point(1);
$b = new Point(1);
$seen[$a] = 'first';
$seen[$b] = 'second';
var_dump(count($seen), $seen[$a], isset($seen[new Point(1)]));
$seen->attach(new Point(2));
// Output:
// int(2)
// string(5) "first"
// bool(false)
// Deprecated: Method SplObjectStorage::attach() is deprecated since 8.5, use method SplObjectStorage::offsetSet() instead
```

Expected behavior: Two equal points are two entries, a new equal point is not found, and attach() emits a deprecation.

Evidence: `php-manual-class-splobjectstorage`, `php-migration-84-other`, `php-migration-84-new-functions`, `php-migration-85-deprecated`.

#### `api-splpriorityqueue`: SplPriorityQueue

A queue that extracts the element with the highest priority first, implemented as a max-heap.

```text
class SplPriorityQueue implements Iterator, Traversable, Countable
```

States:

- 8.4 changed: insert() and recoverFromCorruption() have a tentative return type of true.

Example: Show SplPriorityQueue extracting by priority rather than insertion order; iterating the queue extracts its elements, so it is empty afterwards.

```php
<?php
declare(strict_types=1);

$jobs = new SplPriorityQueue();
$jobs->insert('backup', 1);
$jobs->insert('page on-call', 10);
$jobs->insert('send report', 5);
echo $jobs->extract(), PHP_EOL;
foreach ($jobs as $job) {
    echo $job, PHP_EOL;
}
var_dump(count($jobs));
// Output:
// page on-call
// send report
// backup
// int(0)
```

Expected behavior: Extracts the priority 10 job first, then iterates the rest by priority, leaving the queue empty.

Evidence: `php-manual-class-splpriorityqueue`, `php-migration-84-other`.

#### `api-spl-autoload-register`: spl_autoload_register

Registers a callback that PHP calls to load a class, interface, trait, or enum the first time it is used and not yet defined; several autoloaders run in order.

```text
spl_autoload_register(?callable $callback = null, bool $throw = true, bool $prepend = false): bool
```

States:

- 8.0 changed: The callback may be null, and \_\_autoload(), the older way to define an autoloader, is removed.

Example: Show an autoloader loading a class from a file on first use only. class_exists() also runs the autoloader unless its second argument is false.

```php
<?php
declare(strict_types=1);

$dir = sys_get_temp_dir();
file_put_contents("$dir/Greeter.php", "<?php\nfinal class Greeter\n{\n    public function hi(): string\n    {\n        return 'hi';\n    }\n}\n");
spl_autoload_register(function (string $class) use ($dir): void {
    echo 'loading ', $class, PHP_EOL;
    $file = "$dir/$class.php";
    if (is_file($file)) {
        require $file;
    }
});
echo (new Greeter())->hi(), PHP_EOL;
echo (new Greeter())->hi(), PHP_EOL;
var_dump(class_exists('Missing'));
var_dump(class_exists('Unknown', false));
// Output:
// loading Greeter
// hi
// hi
// loading Missing
// bool(false)
// bool(false)
```

Expected behavior: Loads Greeter once, runs the autoloader for class_exists('Missing'), and skips it when autoloading is turned off.

Evidence: `php-manual-fn-spl-autoload-register`, `php-manual-fn-class-exists`, `php-migration-80-incompatible`.

#### `api-logicexception`: LogicException

The SPL exception for errors in program logic that the code should fix, such as an invalid argument; subclasses such as BadFunctionCallException, InvalidArgumentException, DomainException, LengthException, and OutOfRangeException extend it.

```text
class LogicException extends Exception implements Throwable, Stringable
```

States:

- available in every snapshot, with no recorded change

Example: Show throwing InvalidArgumentException and catching it as a LogicException.

```php
<?php
declare(strict_types=1);

function ratio(int $part, int $whole): float
{
    if ($whole <= 0) {
        throw new InvalidArgumentException('whole must be positive');
    }
    return $part / $whole;
}

try {
    ratio(1, 0);
} catch (LogicException $e) {
    echo get_class($e), ': ', $e->getMessage(), PHP_EOL;
}
var_dump(new OutOfRangeException() instanceof LogicException);
// Output:
// InvalidArgumentException: whole must be positive
// bool(true)
```

Expected behavior: The InvalidArgumentException is caught as a LogicException, and OutOfRangeException is one too.

Evidence: `php-manual-class-logicexception`, `php-manual-class-invalidargumentexception`, `php-manual-class-outofrangeexception`, `php-manual-class-badfunctioncallexception`.

#### `api-runtimeexception`: RuntimeException

The SPL exception for errors that can only be found at run time, such as an unexpected value or a missing key; OutOfBoundsException, UnexpectedValueException, and others extend it.

```text
class RuntimeException extends Exception implements Throwable, Stringable
```

States:

- available in every snapshot, with no recorded change

Example: Show RuntimeException subclasses. Trap: OutOfBoundsException (an invalid key, found at run time) is a RuntimeException, but OutOfRangeException (an illegal index, a logic error) is not.

```php
<?php
declare(strict_types=1);

function setting(array $settings, string $key): string
{
    return $settings[$key] ?? throw new OutOfBoundsException("no setting $key");
}

try {
    setting(['mode' => 'dev'], 'port');
} catch (RuntimeException $e) {
    echo get_class($e), ': ', $e->getMessage(), PHP_EOL;
}
var_dump(new OutOfRangeException() instanceof RuntimeException);
var_dump(new UnexpectedValueException() instanceof RuntimeException);
// Output:
// OutOfBoundsException: no setting port
// bool(false)
// bool(true)
```

Expected behavior: Catches OutOfBoundsException as a RuntimeException; OutOfRangeException is not one, UnexpectedValueException is.

Evidence: `php-manual-class-runtimeexception`, `php-manual-class-outofboundsexception`, `php-manual-class-outofrangeexception`, `php-manual-class-unexpectedvalueexception`.

#### `api-pdo`: PDO

A database connection through a PDO driver, created from a DSN; it runs queries, prepares statements, and manages transactions, and throws PDOException on errors by default.

```text
class PDO
```

States:

- 8.0 changed: The default error mode changed from silent to exceptions, so a failed query throws PDOException.
- 8.4 changed: The class constants are typed.
- 8.5 changed: Driver-specific constants of PDO, such as PDO::SQLITE_ATTR_OPEN_FLAGS, are deprecated in favour of the constants of the driver subclasses, such as Pdo\Sqlite.

Example: Show a PDO connection to an in-memory SQLite database. Since PHP 8.0 the default error mode is exceptions, so a bad query throws instead of returning false silently.

```php
<?php
declare(strict_types=1);

$pdo = new PDO('sqlite::memory:');
var_dump($pdo->getAttribute(PDO::ATTR_ERRMODE) === PDO::ERRMODE_EXCEPTION);
$pdo->exec('CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)');
var_dump($pdo->exec("INSERT INTO notes (body) VALUES ('one'), ('two')"));
try {
    $pdo->query('SELECT missing FROM notes');
} catch (PDOException $e) {
    echo get_class($e), PHP_EOL;
}
// Output:
// bool(true)
// int(2)
// PDOException
```

Expected behavior: The error mode is exceptions, exec() returns the 2 inserted rows, and a query on a missing column throws PDOException.

Evidence: `php-manual-class-pdo`, `php-manual-pdo-error-handling`, `php-migration-80-incompatible`, `php-migration-85-deprecated`.

#### `api-pdostatement`: PDOStatement

A prepared statement and, after execution, its result set; with native prepared statements the bound parameters are sent separately from the SQL, while PDO emulates prepared statements for drivers that do not support them natively; the statement can be iterated row by row.

```text
class PDOStatement implements IteratorAggregate, Traversable
```

States:

- 8.0 changed: It implements IteratorAggregate instead of Traversable.

Example: Show a prepared statement with a bound parameter. Trap: building SQL by string concatenation lets input change the query, while a bound parameter is only ever a value.

```php
<?php
declare(strict_types=1);

$pdo = new PDO('sqlite::memory:');
$pdo->exec('CREATE TABLE users (name TEXT)');
$pdo->exec("INSERT INTO users VALUES ('ann'), ('bob')");
$input = "x' OR '1'='1";
var_dump($pdo->query("SELECT count(*) FROM users WHERE name = '$input'")->fetchColumn());
$statement = $pdo->prepare('SELECT count(*) FROM users WHERE name = ?');
$statement->execute([$input]);
var_dump($statement->fetchColumn());
foreach ($pdo->query('SELECT name FROM users ORDER BY name') as $row) {
    echo $row['name'], PHP_EOL;
}
// Output:
// int(2)
// int(0)
// ann
// bob
```

Expected behavior: The concatenated query matches every row, the prepared one matches none, and the statement is iterated row by row.

Evidence: `php-manual-class-pdostatement`, `php-manual-pdo-prepare`, `php-migration-80-other`.

#### `api-random-randomizer`: Random\Randomizer

Random values from a chosen engine: integers, floats, bytes, shuffles, and picks; with no engine it uses Random\Engine\Secure, and a seeded engine such as Mt19937 gives a reproducible sequence.

```text
final class Random\Randomizer
```

States:

- 8.0 unknown: Not available before PHP 8.2, which introduced it.
- 8.1 unknown: Not available before PHP 8.2, which introduced it.
- 8.2 introduced
- 8.3 changed: getBytesFromString(), nextFloat(), and getFloat() are added.

Example: Show Randomizer with a seeded Mt19937 engine giving the same values on every run, as tests need. Trap: a seeded engine is predictable, so secrets need the default secure engine.

```php
<?php
declare(strict_types=1);

use Random\Engine\Mt19937;
use Random\Randomizer;

$first = new Randomizer(new Mt19937(42));
$second = new Randomizer(new Mt19937(42));
var_dump($first->getInt(1, 100) === $second->getInt(1, 100));
echo implode(',', (new Randomizer(new Mt19937(7)))->shuffleArray([1, 2, 3, 4])), PHP_EOL;
echo get_class((new Randomizer())->engine), PHP_EOL;
// Output:
// bool(true)
// 1,3,2,4
// Random\Engine\Secure
```

Expected behavior: Two randomizers seeded with 42 agree, a seeded shuffle is reproducible, and the default engine is Secure.

Evidence: `php-manual-class-random-randomizer`, `php-manual-random-randomizer-construct`, `php-migration-82-new`, `php-migration-83-new-functions`.

#### `api-random-int`: random_int

Returns a cryptographically secure, uniformly selected integer between a minimum and a maximum, inclusive; a maximum below the minimum throws ValueError.

```text
random_int(int $min, int $max): int
```

States:

- 8.2 changed: It belongs to the new random extension, and a CSPRNG failure throws Random\RandomException instead of a plain Exception.

Example: Show random_int staying within its inclusive bounds, without printing the random value. Trap: a maximum below the minimum throws ValueError.

```php
<?php
declare(strict_types=1);

var_dump(random_int(7, 7));
$roll = random_int(1, 6);
var_dump($roll >= 1 && $roll <= 6);
try {
    random_int(10, 1);
} catch (ValueError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// int(7)
// bool(true)
// random_int(): Argument #1 ($min) must be less than or equal to argument #2 ($max)
```

Expected behavior: Equal bounds give that value, a die roll stays between 1 and 6, and reversed bounds throw.

Evidence: `php-manual-fn-random-int`, `php-migration-82-other`.

#### `api-mb-strlen`: mb_strlen

Returns the number of characters in a string in an encoding, by default the internal encoding (usually UTF-8); strlen() counts bytes instead.

```text
mb_strlen(string $string, ?string $encoding = null): int
```

States:

- 8.0 changed: An invalid encoding throws ValueError instead of a warning and false, and the encoding may be null.
- 8.3 changed: It decodes the string to count characters, so strings with invalid byte sequences may count differently.

Example: Show mb_strlen counting characters. Trap: strlen() counts bytes, so a word with an accented letter is longer by strlen().

```php
<?php
declare(strict_types=1);

$word = 'naïve';
var_dump(strlen($word));
var_dump(mb_strlen($word));
// Output:
// int(6)
// int(5)
```

Expected behavior: strlen() gives 6 bytes, because ï takes two, while mb_strlen() gives 5 characters.

Evidence: `php-manual-fn-mb-strlen`, `php-migration-83-incompatible`.

#### `api-mb-str-pad`: mb_str_pad

Pads a multibyte string to a length in characters with another multibyte string, on the left, right, or both sides.

```text
mb_str_pad(string $string, int $length, string $pad_string = ' ', int $pad_type = STR_PAD_RIGHT, ?string $encoding = null): string
```

States:

- 8.0 unknown: Not available before PHP 8.3, which introduced it.
- 8.1 unknown: Not available before PHP 8.3, which introduced it.
- 8.2 unknown: Not available before PHP 8.3, which introduced it.
- 8.3 introduced

Example: Show mb_str_pad padding to a length in characters. Note: str_pad() counts bytes, so it adds too little padding to a string with multibyte characters.

```php
<?php
declare(strict_types=1);

echo '[', str_pad('é', 4, '*'), ']', PHP_EOL;
echo '[', mb_str_pad('é', 4, '*'), ']', PHP_EOL;
echo '[', mb_str_pad('ok', 6, '·', STR_PAD_BOTH), ']', PHP_EOL;
// Output:
// [é**]
// [é***]
// [··ok··]
```

Expected behavior: str_pad() treats the two-byte é as two and adds two stars; mb_str_pad() adds three; both-side padding uses a multibyte pad string.

Evidence: `php-manual-fn-mb-str-pad`, `php-migration-83-new-functions`.

#### `api-filter-var`: filter_var

Validates or sanitizes one value with a filter such as FILTER_VALIDATE_INT, FILTER_VALIDATE_BOOL, or FILTER_VALIDATE_EMAIL, returning the filtered value, or false on failure (null with FILTER_NULL_ON_FAILURE).

```text
filter_var(mixed $value, int $filter = FILTER_DEFAULT, array|int $options = 0): mixed
```

States:

- 8.5 changed: The FILTER_THROW_ON_FAILURE flag throws Filter\FilterFailedException when validation fails.

Example: Show filter_var validating integers and booleans. Trap: a valid '0' returns int(0), which is falsy, and a failed boolean is false, the same as 'no', unless FILTER_NULL_ON_FAILURE is set.

```php
<?php
declare(strict_types=1);

var_dump(filter_var('42', FILTER_VALIDATE_INT));
var_dump(filter_var('4x2', FILTER_VALIDATE_INT));
var_dump(filter_var('0', FILTER_VALIDATE_INT));
var_dump(filter_var('5', FILTER_VALIDATE_INT, ['options' => ['min_range' => 1, 'max_range' => 3]]));
var_dump(filter_var('yes', FILTER_VALIDATE_BOOL));
var_dump(filter_var('maybe', FILTER_VALIDATE_BOOL));
var_dump(filter_var('maybe', FILTER_VALIDATE_BOOL, FILTER_NULL_ON_FAILURE));
// Output:
// int(42)
// bool(false)
// int(0)
// bool(false)
// bool(true)
// bool(false)
// NULL
```

Expected behavior: Accepts 42 and 0, rejects 4x2 and an out-of-range 5, reads yes as true, and reports maybe as false or, with FILTER_NULL_ON_FAILURE, null.

Evidence: `php-manual-fn-filter-var`, `php-migration-85-new`.

#### `api-hash`: hash

Returns the digest of a string with a named algorithm such as sha256, as lowercase hex or, with binary true, raw bytes; an unknown algorithm throws ValueError.

```text
hash(string $algo, string $data, bool $binary = false, array $options = []): string
```

States:

- 8.0 changed: An unknown algorithm throws ValueError instead of a warning and false.
- 8.1 changed: The options parameter is added, for seeds of some algorithms.

Example: Show hash in hex and binary form. Trap: binary true returns raw bytes, half the length of the hex string; an unknown algorithm throws ValueError.

```php
<?php
declare(strict_types=1);

echo hash('sha256', 'abc'), PHP_EOL;
var_dump(strlen(hash('sha256', 'abc', true)));
try {
    hash('sha999', 'abc');
} catch (ValueError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
// int(32)
// hash(): Argument #1 ($algo) must be a valid hashing algorithm
```

Expected behavior: Prints the 64-character hex SHA-256 of abc, 32 raw bytes in binary form, and throws for an unknown algorithm.

Evidence: `php-manual-fn-hash`, `php-migration-81-new`.

#### `api-hash-equals`: hash_equals

Compares a known string with a user-supplied one in time that does not depend on where they differ, so the comparison leaks nothing to a timing attack; strings of different length return false at once.

```text
hash_equals(string $known_string, string $user_string): bool
```

States:

- available in every snapshot, with no recorded change

Example: Show hash_equals checking a signature. Trap: comparing hex digests with == treats two numeric-looking strings as numbers, so different digests can compare equal; hash_equals compares exact bytes.

```php
<?php
declare(strict_types=1);

$known = hash_hmac('sha256', 'order=42', 'secret');
var_dump(hash_equals($known, hash_hmac('sha256', 'order=42', 'secret')));
var_dump(hash_equals($known, hash_hmac('sha256', 'order=43', 'secret')));
var_dump('0e462097431906509019562988736854' == '0e830400451993494058024219903391');
var_dump(hash_equals('0e462097431906509019562988736854', '0e830400451993494058024219903391'));
// Output:
// bool(true)
// bool(false)
// bool(true)
// bool(false)
```

Expected behavior: The matching signature passes and the tampered one fails; two different 0e digests are equal with == because both read as zero, but not with hash_equals.

Evidence: `php-manual-fn-hash-equals`, `php-manual-numeric-strings`.

#### `api-uri-rfc3986-uri`: Uri\Rfc3986\Uri

An immutable URI parsed and handled according to RFC 3986: its components are read with getters, changed with with-methods that return a new object, and relative references are resolved against it.

```text
final readonly class Uri\Rfc3986\Uri
```

States:

- 8.0 unknown: Not available before PHP 8.5, which introduced it.
- 8.1 unknown: Not available before PHP 8.5, which introduced it.
- 8.2 unknown: Not available before PHP 8.5, which introduced it.
- 8.3 unknown: Not available before PHP 8.5, which introduced it.
- 8.4 unknown: Not available before PHP 8.5, which introduced it.
- 8.5 introduced

Example: Show Uri reading components and resolving a relative reference. Trap: the constructor throws for an invalid URI, while Uri::parse() returns null.

```php
<?php
declare(strict_types=1);

use Uri\Rfc3986\Uri;

$uri = new Uri('ssh://deploy@example.org:2222/srv/app/current?x=1');
echo $uri->getScheme(), ' ', $uri->getUserInfo(), ' ', $uri->getHost(), ' ', $uri->getPort(), PHP_EOL;
echo $uri->resolve('../shared/log')->toString(), PHP_EOL;
echo $uri->withPort(22)->toString(), ' ', $uri->getPort(), PHP_EOL;
var_dump(Uri::parse('a b'));
try {
    new Uri('a b');
} catch (\Uri\InvalidUriException $e) {
    echo get_class($e), PHP_EOL;
}
// Output:
// ssh deploy example.org 2222
// ssh://deploy@example.org:2222/srv/shared/log
// ssh://deploy@example.org:22/srv/app/current?x=1 2222
// NULL
// Uri\InvalidUriException
```

Expected behavior: Reads the components, resolves ../shared/log against the path, returns a new object from withPort() while the original keeps 2222, and rejects an invalid URI with null or an exception.

Evidence: `php-manual-class-uri-rfc3986-uri`, `php-manual-uri-rfc3986-uri-parse`, `php-migration-85-new-classes`.

## Relationships

Each is a documented technical dependency that the cited page states, scoped
to the snapshots in which both entities are known.

| Source | Type | Target | Versions | Evidence | Explanation |
| --- | --- | --- | --- | --- | --- |
| `api-json-encode` | uses | `api-jsonserializable` | 8.0 to 8.5 | `php-manual-class-jsonserializable` | An object implementing JsonSerializable chooses its JSON representation when json_encode() encodes it. |
| `api-datetimeimmutable` | alternative_to | `api-datetime` | 8.0 to 8.5 | `php-manual-class-datetime` | DateTime behaves the same as DateTimeImmutable except that modification methods change the object itself. |
| `api-strpos` | uses | `semantic-equality-identity` | 8.0 to 8.5 | `php-manual-fn-strpos` | strpos() may return 0, which is falsy, or false, so its result must be tested with ===. |
| `api-array-search` | uses | `semantic-equality-identity` | 8.0 to 8.5 | `php-manual-fn-array-search` | array_search() may return a key such as 0 that is falsy, or false, so its result must be tested with ===. |
| `api-preg-match` | uses | `semantic-equality-identity` | 8.0 to 8.5 | `php-manual-fn-preg-match` | preg_match() returns 0 for no match and false on error, so its result must be tested with ===. |
| `api-in-array` | uses | `semantic-equality-identity` | 8.0 to 8.5 | `php-manual-fn-in-array` | in_array() compares with loose comparison unless strict is true. |
| `api-password-verify` | depends_on | `api-password-hash` | 8.0 to 8.5 | `php-manual-fn-password-verify` | password_verify() reads the algorithm, cost, and salt that password_hash() stores in the hash. |
| `api-json-validate` | related_to | `api-json-decode` | 8.3 to 8.5 | `php-manual-fn-json-validate` | If json_validate() returns true, json_decode() decodes the same string with the same depth and flags. |
| `api-json-decode` | alternative_to | `api-unserialize` | 8.0 to 8.5 | `php-manual-fn-unserialize` | The unserialize() page recommends JSON, through json_decode() and json_encode(), for data passed to or from users. |
| `api-mb-strlen` | related_to | `concept-bytes-vs-multibyte` | 8.0 to 8.5 | `php-manual-fn-mb-strlen` | mb_strlen() counts a multibyte character as one. |
| `api-mb-str-pad` | related_to | `concept-bytes-vs-multibyte` | 8.3 to 8.5 | `php-manual-fn-mb-str-pad` | mb_str_pad() pads a multibyte string to a length in characters. |
| `api-usort` | uses | `syntax-spaceship` | 8.0 to 8.5 | `php-manual-fn-usort` | The usort() page shows the spaceship operator as the simplest comparison callback. |
| `api-random-int` | alternative_to | `api-random-randomizer` | 8.2 to 8.5 | `php-manual-fn-random-int` | The random_int() page points to Random\Randomizer::getInt() for a uniformly selected integer. |
| `api-logicexception` | related_to | `type-throwable-hierarchy` | 8.0 to 8.5 | `php-manual-class-logicexception` | LogicException extends Exception. |
| `api-runtimeexception` | related_to | `type-throwable-hierarchy` | 8.0 to 8.5 | `php-manual-class-runtimeexception` | RuntimeException extends Exception. |
| `api-pdostatement` | implements | `type-iterator-interfaces` | 8.0 to 8.5 | `php-manual-class-pdostatement` | PDOStatement implements IteratorAggregate, so a result set can be iterated with foreach. |
| `api-splpriorityqueue` | implements | `type-iterator-interfaces` | 8.0 to 8.5 | `php-manual-class-splpriorityqueue` | SplPriorityQueue implements Iterator and Countable. |
| `api-splobjectstorage` | implements | `type-iterator-interfaces` | 8.0 to 8.5 | `php-manual-class-splobjectstorage` | SplObjectStorage implements Countable and Iterator, and SeekableIterator since PHP 8.4. |
| `api-pdostatement` | depends_on | `api-pdo` | 8.0 to 8.5 | `php-manual-pdo-prepare` | PDO::prepare() creates the PDOStatement that execute() runs. |
| `api-pdo` | uses | `feature-exceptions` | 8.0 to 8.5 | `php-manual-pdo-error-handling` | Since PHP 8.0, PDO's default error mode throws a PDOException on an error. |
| `api-jsonserializable` | related_to | `feature-interfaces` | 8.0 to 8.5 | `php-manual-class-jsonserializable` | JsonSerializable is an interface with one method, jsonSerialize(). |
| `tool-opcache` | related_to | `tool-php-ini` | 8.0 to 8.5 | `php-manual-opcache-installation` | OPcache is configured with php.ini settings such as opcache.memory_consumption and opcache.enable_cli. |
| `tool-php-cli` | related_to | `concept-sapi` | 8.0 to 8.5 | `php-manual-features-commandline` | The CLI is a server API (SAPI) for shell applications, with differences from the other SAPIs. |
| `tool-php-cli` | uses | `tool-php-ini` | 8.0 to 8.5 | `php-manual-configuration-file` | The CLI reads php.ini on every invocation, where a server module reads it once at startup. |

## Calls made while drafting

- **The member list** is a judgment of what a working developer calls, not an
  inventory; methods of the modeled classes are not modeled separately.
  `intl` is left out because the pinned image does not have it.
- **Extensions and tools have no examples**; their members show them.
- **Outputs come from the run.** Drafted error messages for `explode`,
  `implode`, and `array_key_exists`, and the seeded shuffle order, were wrong
  and were corrected to what PHP 8.5.14 printed.
- **`DateTimeImmutable::modify()` and `#[\NoDiscard]`.** The run showed that
  8.5.14 warns when its result is dropped, so the example shows it. The 8.5
  state cites the method page, whose synopsis carries the attribute; the 8.5
  migration guide adds the attribute but does not name this method.
- **The PDO error mode** (exceptions by default since 8.0) is recorded on the
  `PDO` class; the extension records the 8.4 driver subclasses.
- **`random_int`** belongs to the random extension, although it existed in
  the standard functions before 8.2, when the extension was added; its 8.2
  state says so. The extension itself is `unknown` before 8.2.
- **Traps the pages do not state** are labelled "Note:" instead of "Trap:"
  (the final review found five): `substr` and `mb_str_pad` counting bytes,
  `explode` on an empty string, `array_find` returning null for a null value,
  and re-hashing a password with `password_hash`. `SplPriorityQueue`
  iteration emptying the queue and `class_exists()` running the autoloader
  are shown as plain behavior.
- **The `Uri` example** catches `\Uri\InvalidUriException` with a leading
  backslash: after `use Uri\Rfc3986\Uri;`, an unqualified
  `Uri\InvalidUriException` resolves through that import, a namespace trap the
  first draft fell into.
- **Pinned-image details in outputs.** The `file_get_contents` warning prints
  `/tmp`, the image's temporary directory.

## Decisions

| Batch | Items | Decision |
| --- | --- | --- |
| Extensions and tools | 14 entities | pending |
| Batch 1 | Strings (11) | pending |
| Batch 2 | Arrays (14) | pending |
| Batch 3 | Other standard functions, json, dates, and regular expressions (16) | pending |
| Batch 4 | Spl, pdo, random, multibyte strings, filters, hashing, and uris (15) | pending |
| Relationships | 24 relationships | pending |

## Not reviewed

- Behavior on PHP 8.0 to 8.4: only the PHP 8.5.14 image is pinned, so the
  signatures and examples run only on 8.5.14; older states rest on the
  manual's version notes and the migration guides.
- Methods, constants, and ini settings of the modeled extensions beyond what
  the descriptions name.
- Layers 1 and 2, reviewed in [php-knowledge-core-0.1.0.md](php-knowledge-core-0.1.0.md)
  and [php-knowledge-relationships-examples-0.2.0.md](php-knowledge-relationships-examples-0.2.0.md).
