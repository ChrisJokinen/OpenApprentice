# Review: PHP content revision 0.9.0

Status: pending maintainer review. Package `php-content` 0.9.0 (FEATURE-053,
WORK-025): knowledge model 0.9.0, curricula 0.3.0, competency taxonomy
1.2.0, and 14 assessment definitions at 1.1.0.

The developer reviewed taxonomy 1.1.0 competency by competency on
2026-12-24 and took 26 decisions, plus one carried from the PR #63 Copilot
re-review. This record lists every change each decision produced. The
content was drafted with AI assistance (Claude Code, 2026-12-26). Each new
fact cites its source (the PHP manual, a PSR, or the Composer docs), and behaviour the
manual leaves out was observed on PHP 8.5.14 in the pinned container image
and is labelled as a note in its example.

It revises content still pending review in earlier records: the curricula
and taxonomy ([review](php-curricula-0.2.0.md)), the language basics
([review](php-knowledge-basics-0.6.0.md)), and the assessments
([core](php-assessments-core-1.0.0.md), [rest](php-assessments-rest-1.0.0.md)).

## Summary

- **Entities.** 13 added and 29 changed. No entity was removed.
- **Examples.** 12 added, one per new entity except `concept-psr-20`, which is an interface with no behaviour to run, and 6 rewritten.
- **Change records.** 8 added and 1 corrected.
- **Evidence.** 30 sources added.
- **Taxonomy 1.2.0.** One edge flipped, nine prerequisites added, and two descriptions changed; no competency added or removed.
- **Curricula 0.3.0.** 13 objectives added to php-8-5-curriculum, one per new entity. The upgrade curriculum gains five: `objective-api-datetimezone`, `objective-api-ini-get`, `objective-semantic-bool-conversion`, `objective-semantic-error-display-settings`, `objective-stdlib-pcre`. No objective id was removed.
- **Assessments.** 14 definitions changed and are replaced by 1.1.0; 12 keep 1.0.0 byte for byte.

## New entities

| Entity | Mapped to |
| --- | --- |
| `api-datetimezone` | `php-dates-and-times` |
| `api-ini-get` | `php-runtime-and-configuration` |
| `api-parse-url` | `php-spl-and-uris` |
| `api-preg-match-all` | `php-regular-expressions` |
| `api-preg-quote` | `php-regular-expressions` |
| `api-preg-replace` | `php-regular-expressions` |
| `api-preg-split` | `php-regular-expressions` |
| `api-set-error-handler` | `php-errors-and-exceptions` |
| `concept-psr-20` | `php-interoperability-interfaces` |
| `semantic-array-comparison` | `php-arrays` |
| `semantic-bool-conversion` | `php-scalars-and-juggling` |
| `semantic-error-display-settings` | `php-runtime-and-configuration` |
| `semantic-typed-properties` | `php-classes-and-objects` |

## Changed entities

`api-datetimeimmutable`, `api-filter-var`, `api-hash-equals`, `api-htmlspecialchars`, `api-json-decode`, `api-json-encode`, `api-password-hash`, `api-pdo`, `api-pdostatement`, `api-preg-match`, `api-splpriorityqueue`, `api-uri-rfc3986-uri`, `concept-composer-json`, `concept-composer-lock`, `concept-reference-counting-gc`, `feature-closures`, `feature-exceptions`, `feature-generators`, `feature-loops`, `feature-namespaces`, `feature-traits`, `semantic-array-key-coercion`, `semantic-clone-and-compare`, `semantic-closure-binding`, `semantic-copy-on-write`, `semantic-numeric-strings`, `stdlib-pcre`, `stdlib-standard`, `tool-php-ini`.

## Decisions

### 1. php-scalars-and-juggling

- Edge flipped: `php-language-basics` no longer requires `php-scalars-and-juggling`; `php-scalars-and-juggling` requires `php-language-basics`, and basics is the only root.
- Curriculum: `objective-type-scalar` now requires `objective-feature-variables`, and `objective-semantic-type-juggling` requires the arithmetic and the comparison and logical operator objectives; the three operator objectives no longer require `objective-type-scalar`, which the flipped edge would contradict.

### 2. php-language-basics

- Description appends "; how comparisons convert values of different types is covered in php-comparison."

### 3. php-comparison

- New entity `semantic-bool-conversion`, mapped to php-scalars-and-juggling, with an example and a PHP 8.5 change record.
- `semantic-numeric-strings` reworded: a leading-numeric string warns in arithmetic, and an `(int)` cast takes the prefix silently; its example rewritten to show both.
- Array and object `==`/`===` are carried to decisions 4 and 10.

### 4. php-arrays

- Fact fix `semantic-array-key-coercion`: a float key is truncated toward zero, deprecated since 8.1 when that loses a fractional part, and a null key becoming "" is deprecated in 8.5; the 8.1 version record is now `changed`, with a change record.
- New entity `semantic-array-comparison`, mapped to php-arrays, with an example.
- Assessment: `sameSettings` exercises `==` against `===`.

### 5. php-control-flow

- `feature-loops` semantics: foreach raises a warning and skips the loop for a value that is not an array or object; its example rewritten to show it.

### 6. php-first-scripts

- Edge added: requires `php-arrays`.

### 7. php-strings

- No change. The follow-up on a version state for "not yet introduced" is not part of this revision.

### 8. php-functions-and-closures

- `feature-closures` 8.5 note, and the twin sentence in `change-php85-closures-modified`: static closures (not arrow functions, and without use) and first-class callables in constant expressions; its example rewritten.

### 9. php-type-declarations

- Description now "Declare parameter and return types, ..."; typed properties move to decision 10.

### 10. php-classes-and-objects

- New entity `semantic-typed-properties`, mapped here, with an example.
- `semantic-clone-and-compare` 8.5 note: readonly properties included, from a scope allowed to write them.
- `semantic-closure-binding` 8.5 note: the invalid bindings still raise E_WARNING, whose message says they will be an error in PHP 9.
- Assessment: a `Draft` class with an uninitialized typed property.

### 11. php-inheritance-and-contracts

- `feature-traits` 8.5 note appends that a different property type is still an error.

### 12. php-errors-and-exceptions

- New entity `api-set-error-handler`, mapped here, with an example and a PHP 8.0 change record.
- `feature-exceptions` description gains chaining with `$previous` and `getPrevious()`.
- The fatal-error backtrace note is placed at runtime-and-configuration (decision 26).
- Assessment: `withWarningsAsExceptions` exercises set_error_handler and ErrorException.

### 13. php-iteration-and-fibers

- `feature-generators` semantics: `yield from` keeps keys, so `iterator_to_array()` can overwrite values unless `preserve_keys` is false; `send()` passes a value in as the result of yield.

### 14. php-references-and-memory

- Fact fix `semantic-copy-on-write` and `concept-reference-counting-gc`: the count belongs to the value, scalars and interned strings are not counted, and `debug_zval_dump()` shows the counts; the copy-on-write example rewritten.
- Edge added: requires `php-classes-and-objects`.

### 15. php-namespaces-and-autoloading

- Edge added: requires `php-classes-and-objects`, which resolves C-013. The classes limitation leaves the namespaces, coding-standards, Composer, and testing assessments.
- `feature-namespaces` semantics: `use function` and `use const`.

### 16. php-coding-standards

- No change in the taxonomy; the assessment loses its classes limitation (decision 15).

### 17. php-composer

- `concept-composer-lock`: the lock file has no effect on projects that depend on a library.
- `concept-composer-json`: the example requires `"php": ">=8.5"`.

### 18. php-testing-and-static-analysis

- Edge added: requires `php-errors-and-exceptions`; the assessment loses its exceptions and classes limitations.

### 19. php-interoperability-interfaces

- Edge added: requires `php-testing-and-static-analysis`; the assessment loses its Composer, PHPUnit, and namespaces limitation and its exceptions limitation.
- New entity `concept-psr-20`, mapped here; the evidence adds the PSR-20 text, its meta document, and the psr/clock package.
- Assessment: a `FrozenClock` implementing `Psr\Clock\ClockInterface`.

### 20. php-json-and-serialization

- `api-json-decode`: JSON_THROW_ON_ERROR or json_last_error() tells an error from the JSON null.
- `api-json-encode`: a zero fraction is lost without JSON_PRESERVE_ZERO_FRACTION, and NAN or INF makes encoding fail.
- Edge added: requires `php-errors-and-exceptions`; the assessment loses its exceptions limitation.

### 21. php-dates-and-times

- New entity `api-datetimezone`, mapped here, with an example and a PHP 8.3 change record.
- Edge added: requires `php-errors-and-exceptions`.
- `api-datetimeimmutable`: relative formats overflow (31 January plus a month is 3 March, or 2 March in a leap year; 'last day of next month' does not).

### 22. php-regular-expressions

- `api-preg-match`: `$` matches before a final newline, use `\z` or D; false is an error, read with preg_last_error_msg().
- `stdlib-pcre`: the u modifier, and a PHP 8.2 version record and change record for the n modifier.
- New entities `api-preg-quote`, `api-preg-replace`, `api-preg-match-all`, and `api-preg-split`, mapped here, each with an example.
- Assessment: `countLiteral` (preg_quote) and `fields` (preg_split).

### 23. php-databases-with-pdo

- `api-pdostatement`: placeholders bind values only, one per value in IN (...); FETCH_BOTH duplicates columns.
- `api-pdo`: beginTransaction(), commit(), and rollBack() in the catch block.

### 24. php-security-primitives

- `api-htmlspecialchars`: safe for element text and quoted attributes, not for a URL in href, inline JavaScript, or CSS; its example rewritten.
- `api-password-hash`: a bcrypt password with a NUL byte throws ValueError; its example rewritten.
- Edge added: requires `php-errors-and-exceptions`.
- `api-filter-var`: a valid 0 is falsy, so compare with `=== false`.

### 25. php-spl-and-uris

- `api-splpriorityqueue`: equal priorities come out in no particular order.
- `api-uri-rfc3986-uri`: parse() returns null, while the constructor throws Uri\InvalidUriException.
- New entity `api-parse-url`, mapped here, with an example and a PHP 8.0 change record.
- Edge added: requires `php-errors-and-exceptions`.

### 26. php-runtime-and-configuration

- `tool-php-ini`: -c and PHPIniDir, php-SAPI.ini before php.ini, PHP_INI_SCAN_DIR, and `php --ini`; a PHP 8.5 version record for fatal_error_backtraces.
- New entities `semantic-error-display-settings` (with a PHP 8.5 change record) and `api-ini-get` (with a PHP 8.2 change record for ini_parse_quantity), mapped here, each with an example.
- Assessment: the explanation task asks about display_errors and log_errors.

### Carried from PR #63: api-hash-equals

- `api-hash-equals` no longer says it leaks nothing to a timing attack: the time does not depend on the known string's contents, strings of different length return false at once and may reveal its length, and the user-supplied string is passed second.

## Assessments replaced by 1.1.0

Each is regenerated from the generators against taxonomy 1.2.0 and
curriculum 0.3.0, and its 1.0.0 file is removed. The provenance names
this record.

| Competency | What changed |
| --- | --- |
| `php-arrays` | objectives `objective-semantic-array-comparison`; instructions; tasks implement, explain; rubric indicators |
| `php-classes-and-objects` | objectives `objective-semantic-typed-properties`; instructions; tasks implement, explain; rubric indicators |
| `php-coding-standards` | limitations removed or replaced: "Classes are taught in php-classes-and-objects" |
| `php-composer` | limitations removed or replaced: "Classes are taught in php-classes-and-objects" |
| `php-dates-and-times` | objectives `objective-api-datetimezone` |
| `php-errors-and-exceptions` | objectives `objective-api-set-error-handler`; instructions; tasks implement, explain; rubric indicators; limitations removed or replaced: "The tasks do not exercise set_error_handler and warnings, ErrorException, or exit inside finally"; duration 75 to 90 minutes |
| `php-interoperability-interfaces` | objectives `objective-concept-psr-20`; description; instructions; tasks implement, explain; rubric indicators; limitations removed or replaced: "Composer, PHPUnit, and namespaces are taught in other competencies"; "Throwing and catching exceptions are taught in php-errors-and-exceptions" |
| `php-json-and-serialization` | limitations removed or replaced: "Throwing and catching exceptions are taught in php-errors-and-exceptions" |
| `php-namespaces-and-autoloading` | limitations removed or replaced: "Classes are taught in php-classes-and-objects" |
| `php-regular-expressions` | objectives `objective-api-preg-match-all`, `objective-api-preg-quote`, `objective-api-preg-replace`, `objective-api-preg-split`; description; instructions; tasks implement; rubric indicators; limitations removed or replaced: "The tasks do not exercise preg_split, lookbehind, recursive patterns, or pcre.backtrack_limit" |
| `php-runtime-and-configuration` | objectives `objective-api-ini-get`, `objective-semantic-error-display-settings`; tasks explain; rubric indicators |
| `php-scalars-and-juggling` | objectives `objective-semantic-bool-conversion`; instructions; tasks implement, explain; rubric indicators |
| `php-spl-and-uris` | objectives `objective-api-parse-url` |
| `php-testing-and-static-analysis` | limitations removed or replaced: "Classes are taught in php-classes-and-objects"; "Throwing and catching exceptions are taught in php-errors-and-exceptions" |

These keep 1.0.0, unchanged: `php-comparison`, `php-control-flow`, `php-databases-with-pdo`, `php-first-scripts`, `php-functions-and-closures`, `php-inheritance-and-contracts`, `php-iteration-and-fibers`, `php-language-basics`, `php-references-and-memory`, `php-security-primitives`, `php-strings`, `php-type-declarations`.

## How it was checked

- Every new and rewritten example ran on PHP 8.5.14 in the pinned image and printed its stated output.
- The 14 reference solutions passed their PHPUnit tests in the container sandbox, and the 26 debugging snippets fail as their tasks state. No solution is shipped.
- The sandbox showed that PHPUnit 13 lowers `error_reporting()` while a test runs, so a handler that respects it lets a warning through. The errors assessment keeps that check and tells the learner to mark the warning test `#[WithoutErrorHandler]`.
- `apprentice content validate` accepts the package, and the unit tests pin each fact fix, edge, description, objective, and version choice.

## Corrections from the final review

The branch's final review found these, each checked on PHP 8.5.14 and pinned by a test:

- `semantic-typed-properties`: a property can have any type except void, never, and callable (it said only callable).
- `semantic-bool-conversion`: an internal object that overloads the conversion, such as a SimpleXML object for an empty element without attributes, is also false.
- `api-datetimezone`: adding days or months follows wall-clock rules, while an interval of hours such as PT24H adds elapsed time.
- `api-datetimeimmutable`: 31 January plus a month is 2 March in a leap year.
- `stdlib-pcre`: with u, an invalid UTF-8 subject makes the match fail with an error (preg_match() returns false), consistent with `api-preg-match`.
- `api-ini-get`: a boolean setting reads back as the text set with ini_set(), such as "On".
- `concept-reference-counting-gc`: the opening clause described PHP 5's per-variable container; it now says each string, array, or object counts the variables and references that share it, which decision 14's added sentence requires.
- The `objective-api-preg-replace` outcome had lost `$0`, `$1`, and `${1}` to interpolation.
- The knowledge model's scope now lists PSR-20 as modeled, the 2026-12-26 retrievals, and packagist.org.

## Rulings

These calls were made where the manual is silent or a rule conflicted:

- `htmlspecialchars` in href, JavaScript, and CSS; the bcrypt NUL-byte ValueError; and static-only closures in constant expressions are backed by examples run in the image, not by manual text.
- The reference-count sentence omits "Since PHP 7", which the manual does not state on that page.
- `set_error_handler`'s signature is recorded as Reflection gives it, without a return type.
- `ini_parse_quantity` is recorded as a PHP 8.2 change on `api-ini-get`.
- Runtime's display_errors is exercised in the explanation only, because its value depends on the php.ini of the machine running the tests.
- An API objective counts as exercised when the debugging task uses it, as `parse_url` does in php-spl-and-uris, where naming it in the instructions would give the defect away.

## Not reviewed

- Decision 7's follow-up: entities still mark the PHP versions before they were introduced as `unknown`, because the version state has no value for "not yet introduced".
- The `{,n}` quantifier's version, the MySQL emulation default, and the PHP version of the bcrypt NUL-byte error, which no source confirmed.
- Sorting functions, `Uri\WhatWg\Url`, and PSR-6, PSR-14, and PSR-16, which the decisions left out of scope.

## Open question

All 26 competencies have all six dimensions and permit A1 assistance. The
review asked whether that is intended; it is not answered here.

## Maintainer decision

Pending maintainer review.
