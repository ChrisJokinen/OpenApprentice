# Review: PHP curricula 0.2.0 and competency taxonomy 1.1.0

Status: pending maintainer review. Package `php-content` 0.6.0, layer 4b of
WORK-025 (FEATURE-050).

These replace the unapproved curricula 0.1.0 and taxonomy 1.0.0
([review](php-curricula-0.1.0.md)), which the package no longer ships. Both
curricula were regenerated from the 0.6.0 knowledge model, which adds the
language basics ([review](php-knowledge-basics-0.6.0.md)), with
`generate_curriculum`, then authored as before: levels, prerequisites,
learning paths, and outcomes. These are AI-drafted teaching judgments
(Claude Code, 2026-12-23, revised 2026-12-24), not language facts, and each
file says so.

## What changed from 0.1.0 and 1.0.0

- **Objectives.** All 152 objective ids of 0.1.0 are kept, at the same
  levels. 14 beginner objectives are added, one per new entity:
  `syntax-basic`, `feature-variables`, `feature-constants`, `feature-output`, `syntax-arithmetic-operators`, `syntax-assignment-operators`, `syntax-string-operators`, `syntax-comparison-logical-operators`, `syntax-ternary`, `feature-if-else`, `feature-switch`, `feature-loops`, `feature-function-declarations`, `feature-class-declarations`.
- **Prerequisites.** 36 are added, listed here; none of 0.1.0 is dropped.
  The full list is under Prerequisites below.

| Objective | Requires | Justification |
| --- | --- | --- |
| `feature-variables` | `syntax-basic` | Variables are used in statements written inside PHP tags. |
| `feature-constants` | `feature-variables` | Constants are explained against variables: no $, no variable scope, and no reassignment. |
| `feature-output` | `syntax-basic` | echo and print are statements inside PHP tags, and `<?=` is a short tag for echo. |
| `syntax-arithmetic-operators` | `type-scalar` | Arithmetic operates on int and float values. |
| `syntax-string-operators` | `type-scalar` | Concatenation joins string values. |
| `syntax-assignment-operators` | `syntax-arithmetic-operators` | Combined assignment such as += and *= applies an arithmetic operator. |
| `syntax-assignment-operators` | `syntax-string-operators` | .= is the concatenating assignment operator. |
| `syntax-comparison-logical-operators` | `type-scalar` | Comparison and logical operators produce and combine bool values. |
| `syntax-ternary` | `syntax-comparison-logical-operators` | A ternary chooses between two values on a condition, usually a comparison. |
| `feature-if-else` | `syntax-comparison-logical-operators` | An if condition is usually a comparison or a logical expression. |
| `feature-if-else` | `semantic-type-juggling` | if converts its condition to bool with the rules for converting to boolean. |
| `feature-loops` | `type-array` | foreach iterates over the keys and values of an array. |
| `feature-loops` | `feature-if-else` | A loop repeats while a condition holds, and break and continue usually sit inside an if. |
| `feature-function-declarations` | `feature-variables` | Parameters are local variables that receive the arguments, by value unless declared with &. |
| `feature-function-declarations` | `feature-if-else` | A function body is built from the statements and control structures that come before it, and return often sits inside an if. |
| `feature-function-declarations` | `feature-loops` | A function body often loops over its input, so loops come before declaring functions. |
| `feature-class-declarations` | `feature-function-declarations` | Methods are functions declared inside a class. |
| `semantic-variable-scope` | `feature-function-declarations` | Variable scope is mostly about what a function body can see. |
| `semantic-equality-identity` | `syntax-comparison-logical-operators` | == and === are read with the other comparison operators. |
| `feature-switch` | `feature-if-else` | A switch is equivalent to a series of if and elseif statements on one value. |
| `feature-switch` | `semantic-equality-identity` | switch compares each case loosely, with ==. |
| `syntax-null-coalescing` | `syntax-ternary` | ?? is read against ?:, which falls back on any falsy value, not only on null. |
| `feature-match` | `feature-switch` | match is the strict alternative to switch: it compares with ===, returns a value, and does not fall through. |
| `feature-string-interpolation` | `feature-variables` | Double-quoted strings interpolate variables, so variables come first. |
| `feature-default-variadic-parameters` | `feature-function-declarations` | Default and variadic parameters extend a function's parameter list. |
| `feature-include-require` | `syntax-basic` | An included file is parsed from its own PHP tags, and omitting its closing tag keeps whitespace out of the output. |
| `tool-php-cli` | `syntax-basic` | The CLI runs a PHP file, so the tags and statements of a file come first. |
| `type-object` | `feature-class-declarations` | An object is an instance of a class, created with new. |
| `type-void` | `feature-function-declarations` | void is a return type declared on a function. |
| `feature-strict-types` | `feature-function-declarations` | strict_types changes how scalar arguments and return values are checked against a function's declared types. |
| `feature-references` | `feature-variables` | A reference makes a second variable name an alias for the same value, so variables come first. |
| `semantic-foreach-by-reference` | `feature-loops` | foreach by reference changes how the foreach loop variable is bound. |
| `feature-named-arguments` | `feature-function-declarations` | Named arguments pass values by parameter name, so declaring parameters comes first. |
| `feature-closures` | `feature-function-declarations` | A closure is a function without a name, written as an expression. |
| `semantic-visibility` | `feature-class-declarations` | Visibility applies to the properties, methods, and constants a class declares. |
| `feature-constructor-promotion` | `feature-class-declarations` | Promotion declares properties from the parameters of a class's `__construct()`. |

- **Paths.** The same ten paths. The basics open the all and beginner paths,
  the functions path adds `feature-function-declarations`, and the
  object-oriented path adds `feature-class-declarations`.
- **Upgrade curriculum.** 5 objectives are added, the new entities with a
  change record from PHP 8.1 to 8.5: `feature-constants`, `syntax-arithmetic-operators`, `syntax-assignment-operators`, `feature-switch`, `feature-class-declarations`.
- **Competencies.** `php-language-basics` and `php-control-flow` are added, for 26
  in all. `feature-match` moves from `php-comparison` to `php-control-flow`;
  `feature-function-declarations` joins `php-functions-and-closures` and
  `feature-class-declarations` joins `php-classes-and-objects`, whose
  descriptions now name them. Prerequisites change so that each objective's
  prerequisite stays in its own competency or in one its competency requires:

| Competency | 1.0.0 prerequisites | 1.1.0 prerequisites |
| --- | --- | --- |
| `php-language-basics` | new | `php-scalars-and-juggling` |
| `php-control-flow` | new | `php-language-basics`, `php-comparison`, `php-arrays` |
| `php-first-scripts` | none | `php-language-basics` |
| `php-comparison` | `php-scalars-and-juggling` | `php-scalars-and-juggling`, `php-language-basics` |
| `php-functions-and-closures` | `php-arrays` | `php-arrays`, `php-control-flow` |
| `php-type-declarations` | `php-scalars-and-juggling` | `php-scalars-and-juggling`, `php-functions-and-closures` |
| `php-references-and-memory` | `php-arrays` | `php-arrays`, `php-control-flow` |

- **Description.** The learn-from-scratch curriculum no longer says that the
  knowledge model lacks the basics.

## What the package holds

- `php-8-5-curriculum` 0.2.0, learn from scratch, PHP 8.5: 166 objectives
  (53 beginner, 75 intermediate, 33 advanced, 5 professional), 177 prerequisites, and
  10 paths.
- `php-8-0-to-8-5-upgrade-curriculum` 0.2.0, version upgrade from PHP 8.0:
  78 objectives (17 beginner, 39 intermediate, 19 advanced, 3 professional), 53 prerequisites,
  and 6 paths.
- `php-8-5-competencies` 1.1.0: 26 competencies mapping every
  objective of the learn-from-scratch curriculum once.
- The knowledge snapshot both curricula cite, a copy of `knowledge/php.json`;
  the 0.1.0 snapshot is removed.
- Both curricula and the taxonomy are drafts; there is no approval record.

## How it is checked

- `tests/unit/test_php_curricula.py` checks that the package validates, that
  both curricula validate against the knowledge model with no errors, that the
  snapshot is the shipped model, that every entity has an objective and all
  four levels are used, that the upgrade objectives are the generator's
  selection, that every prerequisite is authored with a justification and
  evidence from the objectives it joins and matches the objectives'
  prerequisite lists, that no prerequisite is at a higher level than its
  dependent, that the upgrade curriculum reuses the levels and prerequisites,
  that the level and release paths hold exactly the objectives they should,
  that the taxonomy maps every objective, separates language from software
  engineering, and has known, acyclic prerequisites, that the provenance marks
  the judgments, and that an installed package lists both curricula.
- `tests/unit/test_php_basics.py` checks that every 0.1.0 objective id is kept,
  that each basic is a beginner objective, that the all and beginner paths
  start with `syntax-basic`, the direct prerequisites on the basics, and that
  the 0.1.0 curricula, the 1.0.0 taxonomy, and the old snapshot are gone.
- The curriculum validator also checks prerequisite cycles, that every path
  includes the prerequisites of its objectives, and that every objective is on
  a path.

## Levels

- **beginner**: a first working script: PHP tags, variables, constants,
  output, operators, control structures, function and class declarations,
  scalars, arrays, strings, comparison, include and require, the php CLI, and
  everyday string, array, and JSON functions.
- **intermediate**: structured applications: classes, interfaces, traits,
  exceptions, namespaces, closures, enums, type declarations, PDO, dates,
  regular expressions, password hashing, Composer, PSR-1, 4, and 12, and PHPUnit.
- **advanced**: deep semantics, modern types, and the wider ecosystem:
  copy-on-write, late static binding, closure binding, generators, fibers,
  attributes, intersection and DNF types, property hooks, asymmetric
  visibility, SPL, the interface PSRs, PHPStan, and Psalm.
- **professional**: runtime, production, and architecture: SAPIs, reference
  counting, OPcache, unserialize safety, and PSR-15 middleware.

## Learn-from-scratch objectives

Prerequisites are listed by objective id without the `objective-` prefix.

### Shared programming concepts

| Objective | Level | Prerequisites |
| --- | --- | --- |
| `concept-bytes-vs-multibyte`: Strings are bytes, not characters | beginner | `type-scalar` |
| `concept-composer-autoload`: Composer autoloader | intermediate | `concept-composer-json`, `concept-psr-4` |
| `concept-composer-json`: composer.json | intermediate | `tool-composer` |
| `concept-composer-lock`: composer.lock | intermediate | `concept-composer-json` |
| `concept-composer-version-constraints`: Composer version constraints | advanced | `concept-composer-json` |
| `concept-psr-1`: PSR-1: Basic Coding Standard | intermediate | `concept-psr-4` |
| `concept-psr-11`: PSR-11: Container interface | advanced | `feature-interfaces` |
| `concept-psr-12`: PSR-12: Extended Coding Style Guide | intermediate | `concept-psr-1` |
| `concept-psr-15`: PSR-15: HTTP Server Request Handlers | professional | `concept-psr-7` |
| `concept-psr-17`: PSR-17: HTTP Factories | advanced | `concept-psr-7` |
| `concept-psr-18`: PSR-18: HTTP Client | advanced | `concept-psr-7` |
| `concept-psr-3`: PSR-3: Logger Interface | advanced | `feature-interfaces` |
| `concept-psr-4`: PSR-4: Autoloader | intermediate | `feature-namespaces` |
| `concept-psr-7`: PSR-7: HTTP message interfaces | advanced | `feature-interfaces` |
| `concept-reference-counting-gc`: Reference counting and cycle collection | professional | `semantic-copy-on-write` |
| `concept-sapi`: SAPIs: how PHP runs | professional | `tool-php-cli` |

### Language mechanics and semantics

| Objective | Level | Prerequisites |
| --- | --- | --- |
| `semantic-array-key-coercion`: Array key coercion | intermediate | `type-array` |
| `semantic-clone-and-compare`: Cloning and comparing objects | intermediate | `semantic-equality-identity`, `feature-magic-methods` |
| `semantic-closure-binding`: Closure binding and static closures | advanced | `feature-closures`, `semantic-visibility` |
| `semantic-copy-on-write`: Value semantics and shared containers | advanced | `feature-references` |
| `semantic-engine-errors-in-8-0`: PHP 8.0 engine error reclassification | advanced | `feature-exceptions` |
| `semantic-equality-identity`: Equality (==) and identity (===) | beginner | `syntax-comparison-logical-operators`, `semantic-type-juggling` |
| `semantic-foreach-by-reference`: foreach by value and by reference | intermediate | `feature-loops`, `feature-references` |
| `semantic-integer-float-limits`: Integer and float limits | intermediate | `type-scalar` |
| `semantic-late-static-binding`: Static members and late static binding | advanced | `semantic-visibility` |
| `semantic-numeric-strings`: Numeric strings and string-to-number comparison | intermediate | `semantic-equality-identity` |
| `semantic-type-juggling`: Type juggling and casts | beginner | `type-scalar` |
| `semantic-variable-scope`: Variable scope, global, and $GLOBALS | beginner | `feature-function-declarations` |
| `semantic-visibility`: Visibility (public, protected, private) | intermediate | `feature-class-declarations`, `type-object` |
| `syntax-arithmetic-operators`: Arithmetic operators | beginner | `type-scalar` |
| `syntax-assignment-operators`: Assignment, combined assignment, and ++/-- | beginner | `syntax-arithmetic-operators`, `syntax-string-operators` |
| `syntax-basic`: PHP tags, statements, and comments | beginner | none |
| `syntax-comparison-logical-operators`: Comparison and logical operators | beginner | `type-scalar` |
| `syntax-destructuring`: Array destructuring ([] and list()) | beginner | `type-array` |
| `syntax-first-class-callable`: First-class callable syntax (f(...)) | intermediate | `feature-closures` |
| `syntax-heredoc-nowdoc`: Heredoc and nowdoc | beginner | `feature-string-interpolation` |
| `syntax-null-coalescing`: Null coalescing (?? and ??=) | beginner | `syntax-ternary`, `type-null` |
| `syntax-nullsafe`: Nullsafe operator (?->) | intermediate | `type-null`, `type-object` |
| `syntax-pipe-operator`: Pipe operator (\|>) | advanced | `feature-arrow-functions`, `syntax-first-class-callable` |
| `syntax-spaceship`: Spaceship operator (<=>) | intermediate | `semantic-equality-identity` |
| `syntax-spread-unpacking`: Spread and argument unpacking (...) | intermediate | `type-array`, `feature-default-variadic-parameters` |
| `syntax-string-operators`: String operators (. and .=) | beginner | `type-scalar` |
| `syntax-ternary`: Ternary operator (? : and ?:) | beginner | `syntax-comparison-logical-operators` |

### Types

| Objective | Level | Prerequisites |
| --- | --- | --- |
| `type-array`: Arrays (ordered maps) | beginner | `type-scalar` |
| `type-dnf`: Disjunctive normal form (DNF) types | advanced | `type-intersection` |
| `type-intersection`: Intersection types | advanced | `type-union`, `feature-interfaces` |
| `type-iterator-interfaces`: Traversable, Iterator, and IteratorAggregate | advanced | `feature-interfaces` |
| `type-mixed`: mixed | intermediate | `type-union` |
| `type-never`: never | advanced | `type-void` |
| `type-null`: null | beginner | none |
| `type-nullable`: Nullable types (?T) | intermediate | `type-null` |
| `type-object`: Objects | intermediate | `feature-class-declarations` |
| `type-scalar`: Scalar types: bool, int, float, string | beginner | none |
| `type-throwable-hierarchy`: Throwable, Error, and Exception | intermediate | `feature-interfaces` |
| `type-union`: Union types | intermediate | `type-nullable` |
| `type-void`: void | intermediate | `type-null`, `feature-function-declarations` |

### Language features

| Objective | Level | Prerequisites |
| --- | --- | --- |
| `feature-abstract-final`: Abstract and final | intermediate | `type-object` |
| `feature-anonymous-classes`: Anonymous classes | advanced | `feature-interfaces` |
| `feature-arrow-functions`: Arrow functions (fn) | intermediate | `feature-closures` |
| `feature-asymmetric-visibility`: Asymmetric property visibility | advanced | `semantic-visibility`, `feature-readonly` |
| `feature-attributes`: Attributes | advanced | `type-object` |
| `feature-class-declarations`: Class declarations: properties, methods, and new | beginner | `feature-function-declarations` |
| `feature-closures`: Anonymous functions (closures) | intermediate | `feature-function-declarations`, `semantic-variable-scope` |
| `feature-constants`: Constants: const, define(), and magic constants | beginner | `feature-variables` |
| `feature-constructor-promotion`: Constructor property promotion | intermediate | `feature-class-declarations`, `semantic-visibility` |
| `feature-default-variadic-parameters`: Default and variadic parameters | beginner | `feature-function-declarations` |
| `feature-enums`: Enumerations (enum) | intermediate | `feature-interfaces` |
| `feature-exceptions`: throw, try, catch, and finally | intermediate | `type-throwable-hierarchy` |
| `feature-fibers`: Fibers | advanced | `feature-generators` |
| `feature-function-declarations`: Function declarations and return | beginner | `feature-variables`, `feature-if-else`, `feature-loops` |
| `feature-generators`: Generators and yield from | advanced | `type-iterator-interfaces` |
| `feature-if-else`: if, elseif, and else | beginner | `syntax-comparison-logical-operators`, `semantic-type-juggling` |
| `feature-include-require`: include and require | beginner | `syntax-basic` |
| `feature-interfaces`: Interfaces | intermediate | `type-object` |
| `feature-loops`: Loops: while, do-while, for, foreach, break, and continue | beginner | `type-array`, `feature-if-else` |
| `feature-magic-methods`: Magic methods | intermediate | `type-object` |
| `feature-match`: match expression | beginner | `semantic-equality-identity`, `feature-switch` |
| `feature-named-arguments`: Named arguments | intermediate | `feature-function-declarations`, `feature-default-variadic-parameters` |
| `feature-namespaces`: Namespaces and use | intermediate | `feature-include-require` |
| `feature-new-in-initializers`: new in initializers | advanced | `feature-default-variadic-parameters`, `feature-attributes` |
| `feature-output`: Output: echo and print | beginner | `syntax-basic` |
| `feature-override-attribute`: #[\Override] | advanced | `feature-interfaces`, `feature-attributes` |
| `feature-property-hooks`: Property hooks | advanced | `semantic-visibility` |
| `feature-readonly`: Readonly properties and classes | intermediate | `semantic-visibility` |
| `feature-references`: References (&) | intermediate | `feature-variables` |
| `feature-static-variables`: Static variables | intermediate | `semantic-variable-scope` |
| `feature-strict-types`: Strict typing (declare(strict_types=1)) | intermediate | `semantic-type-juggling`, `feature-function-declarations` |
| `feature-string-interpolation`: String interpolation | beginner | `feature-variables` |
| `feature-switch`: switch | beginner | `feature-if-else`, `semantic-equality-identity` |
| `feature-traits`: Traits | intermediate | `type-object` |
| `feature-typed-class-constants`: Typed class constants | advanced | `type-union` |
| `feature-variables`: Variables | beginner | `syntax-basic` |

### Standard library

| Objective | Level | Prerequisites |
| --- | --- | --- |
| `api-array-column`: array_column | intermediate | `type-array` |
| `api-array-filter`: array_filter | intermediate | `feature-closures` |
| `api-array-find`: array_find | intermediate | `feature-closures` |
| `api-array-first`: array_first | intermediate | `type-array` |
| `api-array-is-list`: array_is_list | intermediate | `type-array` |
| `api-array-key-exists`: array_key_exists | beginner | `type-array` |
| `api-array-last`: array_last | intermediate | `type-array` |
| `api-array-map`: array_map | intermediate | `feature-closures` |
| `api-array-merge`: array_merge | beginner | `type-array` |
| `api-array-reduce`: array_reduce | intermediate | `feature-closures` |
| `api-array-search`: array_search | beginner | `semantic-equality-identity` |
| `api-count`: count | beginner | `type-array` |
| `api-dateinterval`: DateInterval | intermediate | `api-datetimeimmutable` |
| `api-datetime`: DateTime | intermediate | `stdlib-date` |
| `api-datetimeimmutable`: DateTimeImmutable | intermediate | `stdlib-date` |
| `api-explode`: explode | beginner | `type-array` |
| `api-file-get-contents`: file_get_contents | beginner | none |
| `api-file-put-contents`: file_put_contents | beginner | none |
| `api-filter-var`: filter_var | intermediate | `stdlib-filter` |
| `api-hash`: hash | intermediate | `stdlib-hash` |
| `api-hash-equals`: hash_equals | intermediate | `api-hash` |
| `api-htmlspecialchars`: htmlspecialchars | beginner | none |
| `api-implode`: implode | beginner | `type-array` |
| `api-in-array`: in_array | beginner | `semantic-equality-identity` |
| `api-intdiv`: intdiv | beginner | none |
| `api-json-decode`: json_decode | beginner | `stdlib-json` |
| `api-json-encode`: json_encode | beginner | `stdlib-json` |
| `api-json-validate`: json_validate | intermediate | `api-json-decode` |
| `api-jsonserializable`: JsonSerializable | intermediate | `api-json-encode`, `feature-interfaces` |
| `api-logicexception`: LogicException | intermediate | `feature-exceptions` |
| `api-mb-str-pad`: mb_str_pad | intermediate | `stdlib-mbstring` |
| `api-mb-strlen`: mb_strlen | intermediate | `stdlib-mbstring` |
| `api-password-hash`: password_hash | intermediate | none |
| `api-password-verify`: password_verify | intermediate | `api-password-hash` |
| `api-pdo`: PDO | intermediate | `stdlib-pdo` |
| `api-pdostatement`: PDOStatement | intermediate | `api-pdo` |
| `api-preg-match`: preg_match | intermediate | `semantic-equality-identity`, `stdlib-pcre` |
| `api-preg-replace-callback`: preg_replace_callback | intermediate | `feature-closures`, `stdlib-pcre` |
| `api-random-int`: random_int | intermediate | `stdlib-random` |
| `api-random-randomizer`: Random\Randomizer | advanced | `stdlib-random` |
| `api-round`: round | beginner | none |
| `api-runtimeexception`: RuntimeException | intermediate | `feature-exceptions` |
| `api-spl-autoload-register`: spl_autoload_register | advanced | `feature-closures`, `feature-namespaces` |
| `api-splobjectstorage`: SplObjectStorage | advanced | `stdlib-spl` |
| `api-splpriorityqueue`: SplPriorityQueue | advanced | `stdlib-spl` |
| `api-sprintf`: sprintf | beginner | none |
| `api-str-contains`: str_contains | beginner | none |
| `api-str-ends-with`: str_ends_with | beginner | none |
| `api-str-replace`: str_replace | beginner | none |
| `api-str-starts-with`: str_starts_with | beginner | none |
| `api-strpos`: strpos | beginner | `semantic-equality-identity` |
| `api-substr`: substr | beginner | none |
| `api-trim`: trim | beginner | none |
| `api-unserialize`: unserialize | professional | `api-json-decode`, `type-object` |
| `api-uri-rfc3986-uri`: Uri\Rfc3986\Uri | advanced | `stdlib-uri` |
| `api-usort`: usort | intermediate | `syntax-spaceship`, `feature-closures` |
| `stdlib-date`: Date and Time | intermediate | `type-object` |
| `stdlib-filter`: Data Filtering | intermediate | none |
| `stdlib-hash`: HASH Message Digest Framework | intermediate | none |
| `stdlib-json`: JSON | beginner | `type-array` |
| `stdlib-mbstring`: Multibyte String | intermediate | `concept-bytes-vs-multibyte` |
| `stdlib-pcre`: Regular Expressions (Perl-Compatible) | intermediate | none |
| `stdlib-pdo`: PHP Data Objects (PDO) | intermediate | `feature-exceptions` |
| `stdlib-random`: Random | intermediate | none |
| `stdlib-spl`: Standard PHP Library (SPL) | advanced | `type-iterator-interfaces` |
| `stdlib-standard`: Standard functions | beginner | none |
| `stdlib-uri`: URI | advanced | `type-object` |

### Toolchain

| Objective | Level | Prerequisites |
| --- | --- | --- |
| `tool-composer`: Composer | intermediate | `tool-php-cli` |
| `tool-opcache`: OPcache | professional | `tool-php-ini` |
| `tool-php-cli`: php (CLI SAPI) | beginner | `syntax-basic` |
| `tool-php-ini`: php.ini | intermediate | `tool-php-cli` |
| `tool-phpstan`: PHPStan | advanced | `tool-composer` |
| `tool-phpunit`: PHPUnit | intermediate | `tool-composer` |
| `tool-psalm`: Psalm | advanced | `tool-composer` |

## Prerequisites

Each is a `requires` relationship with basis `authored_learning_sequence`. The
evidence is the knowledge relationship's where one joins the two entities,
otherwise the dependent objective's.

| Objective | Requires | Justification | Evidence |
| --- | --- | --- | --- |
| `feature-variables` | `syntax-basic` | Variables are used in statements written inside PHP tags. | `php-manual-variables-basics`, `php-migration-80-incompatible` |
| `feature-constants` | `feature-variables` | Constants are explained against variables: no $, no variable scope, and no reassignment. | `php-manual-constants-syntax` |
| `feature-output` | `syntax-basic` | echo and print are statements inside PHP tags, and `<?=` is a short tag for echo. | `php-manual-php-tags`, `php-manual-echo` |
| `syntax-arithmetic-operators` | `type-scalar` | Arithmetic operates on int and float values. | `php-manual-arithmetic`, `php-manual-division-by-zero-error`, `php-migration-80-incompatible`, `php-migration-81-deprecated`, `php-migration-84-deprecated` |
| `syntax-string-operators` | `type-scalar` | Concatenation joins string values. | `php-manual-precedence`, `php-manual-string-operators`, `php-migration-80-incompatible` |
| `syntax-assignment-operators` | `syntax-arithmetic-operators` | Combined assignment such as += and *= applies an arithmetic operator. | `php-manual-assignment` |
| `syntax-assignment-operators` | `syntax-string-operators` | .= is the concatenating assignment operator. | `php-manual-assignment`, `php-manual-string-operators` |
| `syntax-comparison-logical-operators` | `type-scalar` | Comparison and logical operators produce and combine bool values. | `php-manual-comparison`, `php-manual-logical`, `php-manual-precedence`, `php-migration-80-incompatible` |
| `syntax-ternary` | `syntax-comparison-logical-operators` | A ternary chooses between two values on a condition, usually a comparison. | `php-manual-comparison`, `php-manual-precedence`, `php-migration-80-incompatible` |
| `type-array` | `type-scalar` | Array keys and most array values are scalars, so the scalar types come first. | `php-manual-array`, `php-migration-80-incompatible`, `php-migration-81-deprecated`, `php-migration-81-new`, `php-migration-83-incompatible`, `php-migration-85-deprecated` |
| `semantic-type-juggling` | `type-scalar` | Juggling converts between the scalar types, so those types come first. | `php-manual-bitwise`, `php-manual-type-juggling`, `php-migration-80-incompatible`, `php-migration-81-deprecated`, `php-migration-85-deprecated`, `php-migration-85-incompatible` |
| `feature-if-else` | `syntax-comparison-logical-operators` | An if condition is usually a comparison or a logical expression. | `php-manual-alternative-syntax`, `php-manual-else`, `php-manual-elseif`, `php-manual-if` |
| `feature-if-else` | `semantic-type-juggling` | if converts its condition to bool with the rules for converting to boolean. | `php-manual-if` |
| `feature-loops` | `type-array` | foreach iterates over the keys and values of an array. | `php-manual-break`, `php-manual-continue`, `php-manual-do-while`, `php-manual-for`, `php-manual-foreach`, `php-manual-while` |
| `feature-loops` | `feature-if-else` | A loop repeats while a condition holds, and break and continue usually sit inside an if. | `php-manual-break`, `php-manual-continue`, `php-manual-do-while`, `php-manual-for`, `php-manual-foreach`, `php-manual-while` |
| `feature-function-declarations` | `feature-variables` | Parameters are local variables that receive the arguments, by value unless declared with &. | `php-manual-function-arguments`, `php-manual-returning-values`, `php-manual-type-declarations`, `php-manual-user-defined-functions` |
| `feature-function-declarations` | `feature-if-else` | A function body is built from the statements and control structures that come before it, and return often sits inside an if. | `php-manual-function-arguments`, `php-manual-returning-values`, `php-manual-type-declarations`, `php-manual-user-defined-functions` |
| `feature-function-declarations` | `feature-loops` | A function body often loops over its input, so loops come before declaring functions. | `php-manual-function-arguments`, `php-manual-returning-values`, `php-manual-type-declarations`, `php-manual-user-defined-functions` |
| `feature-class-declarations` | `feature-function-declarations` | Methods are functions declared inside a class. | `php-manual-classes-basics` |
| `semantic-variable-scope` | `feature-function-declarations` | Variable scope is mostly about what a function body can see. | `php-manual-variable-scope`, `php-migration-80-incompatible`, `php-migration-81-incompatible` |
| `semantic-equality-identity` | `syntax-comparison-logical-operators` | == and === are read with the other comparison operators. | `php-manual-comparison` |
| `semantic-equality-identity` | `semantic-type-juggling` | Loose comparison juggles its operands, so juggling comes before == and ===. | `php-manual-comparison`, `php-migration-80-incompatible`, `php-migration-84-incompatible`, `php-migration-85-incompatible` |
| `feature-switch` | `feature-if-else` | A switch is equivalent to a series of if and elseif statements on one value. | `php-manual-switch` |
| `feature-switch` | `semantic-equality-identity` | switch compares each case loosely, with ==. | `php-manual-switch`, `php-manual-comparison` |
| `syntax-null-coalescing` | `syntax-ternary` | ?? is read against ?:, which falls back on any falsy value, not only on null. | `php-manual-comparison` |
| `syntax-null-coalescing` | `type-null` | ?? tests for null or an undefined value. | `php-manual-assignment`, `php-manual-comparison` |
| `feature-match` | `semantic-equality-identity` | match compares with ===, so identity comes first. | `php-manual-match` |
| `feature-match` | `feature-switch` | match is the strict alternative to switch: it compares with ===, returns a value, and does not fall through. | `php-manual-match` |
| `syntax-destructuring` | `type-array` | Destructuring takes values out of an array. | `php-manual-array` |
| `feature-string-interpolation` | `feature-variables` | Double-quoted strings interpolate variables, so variables come first. | `php-manual-string`, `php-migration-82-deprecated` |
| `syntax-heredoc-nowdoc` | `feature-string-interpolation` | Heredoc interpolates like a double-quoted string; nowdoc does not. | `php-manual-string` |
| `concept-bytes-vs-multibyte` | `type-scalar` | A PHP string is a scalar type, a sequence of bytes. | `php-manual-string` |
| `feature-default-variadic-parameters` | `feature-function-declarations` | Default and variadic parameters extend a function's parameter list. | `php-manual-user-defined-functions` |
| `feature-include-require` | `syntax-basic` | An included file is parsed from its own PHP tags, and omitting its closing tag keeps whitespace out of the output. | `php-manual-include`, `php-manual-require` |
| `stdlib-json` | `type-array` | JSON objects and arrays decode to PHP arrays or objects. | `php-manual-book-json`, `php-manual-json-installation`, `php-migration-80-other` |
| `tool-php-cli` | `syntax-basic` | The CLI runs a PHP file, so the tags and statements of a file come first. | `php-manual-cli-differences`, `php-manual-features-commandline` |
| `api-strpos` | `semantic-equality-identity` | strpos can return 0, which == false, so its result is compared with ===. | `php-manual-fn-strpos` |
| `api-explode` | `type-array` | explode returns an array of strings. | `php-manual-fn-explode` |
| `api-implode` | `type-array` | implode joins the elements of an array. | `php-manual-fn-implode`, `php-migration-80-incompatible` |
| `api-array-search` | `semantic-equality-identity` | array_search compares loosely unless strict is true, and can return 0. | `php-manual-fn-array-search` |
| `api-in-array` | `semantic-equality-identity` | in_array compares loosely unless strict is true. | `php-manual-fn-in-array` |
| `api-array-key-exists` | `type-array` | array_key_exists tests for a key in an array. | `php-manual-fn-array-key-exists`, `php-migration-85-deprecated` |
| `api-array-merge` | `type-array` | array_merge merges arrays, renumbering integer keys. | `php-manual-fn-array-merge` |
| `api-count` | `type-array` | count counts the elements of an array. | `php-manual-fn-count`, `php-migration-80-incompatible` |
| `api-json-encode` | `stdlib-json` | json_encode is part of the JSON extension. | `php-manual-fn-json-encode` |
| `api-json-decode` | `stdlib-json` | json_decode is part of the JSON extension. | `php-manual-fn-json-decode` |
| `type-object` | `feature-class-declarations` | An object is an instance of a class, created with new. | `php-manual-object`, `php-migration-80-new`, `php-migration-82-deprecated` |
| `type-void` | `type-null` | Calling a void function gives null, so null comes first. | `php-manual-type-declarations`, `php-migration-81-deprecated` |
| `type-void` | `feature-function-declarations` | void is a return type declared on a function. | `php-manual-returning-values`, `php-manual-type-declarations` |
| `type-nullable` | `type-null` | ?T allows null in addition to T, so null comes first. | `php-manual-type-declarations` |
| `type-union` | `type-nullable` | ?T is a short form of the union T\|null, the simplest union to start from. | `php-manual-type-declarations` |
| `type-mixed` | `type-union` | mixed accepts every value, the widest type declaration, read after unions. | `php-manual-type-declarations`, `php-migration-80-new` |
| `feature-strict-types` | `semantic-type-juggling` | Strict typing turns off the coercion that type juggling performs on scalar arguments. | `php-manual-type-declarations` |
| `feature-strict-types` | `feature-function-declarations` | strict_types changes how scalar arguments and return values are checked against a function's declared types. | `php-manual-type-declarations` |
| `semantic-numeric-strings` | `semantic-equality-identity` | Numeric strings change how == compares a string and a number, which builds on == and ===. | `php-manual-comparison` |
| `semantic-integer-float-limits` | `type-scalar` | The limits are those of the int and float scalar types. | `php-manual-float`, `php-manual-integer`, `php-migration-81-deprecated`, `php-migration-81-new`, `php-migration-85-incompatible` |
| `feature-references` | `feature-variables` | A reference makes a second variable name an alias for the same value, so variables come first. | `php-manual-variables-basics` |
| `feature-static-variables` | `semantic-variable-scope` | A static variable is a local variable that keeps its value, a scope rule. | `php-manual-variable-scope` |
| `syntax-spaceship` | `semantic-equality-identity` | <=> compares with the same rules as ==, <, and >. | `php-manual-comparison` |
| `syntax-nullsafe` | `type-null` | ?-> stops at null. | `php-manual-classes-basics`, `php-migration-80-new` |
| `syntax-nullsafe` | `type-object` | ?-> accesses a property or method of an object. | `php-manual-classes-basics`, `php-migration-80-new` |
| `syntax-spread-unpacking` | `type-array` | Spread unpacks an array or Traversable into elements or arguments. | `php-manual-array` |
| `syntax-spread-unpacking` | `feature-default-variadic-parameters` | Unpacking arguments pairs with variadic parameters, which collect them. | `php-manual-function-arguments` |
| `semantic-foreach-by-reference` | `feature-loops` | foreach by reference changes how the foreach loop variable is bound. | `php-manual-foreach` |
| `semantic-foreach-by-reference` | `feature-references` | foreach by reference binds the loop variable as a reference. | `php-manual-foreach`, `php-manual-references-whatdo` |
| `semantic-array-key-coercion` | `type-array` | Key coercion is how arrays convert the keys they are given. | `php-manual-array` |
| `feature-named-arguments` | `feature-function-declarations` | Named arguments pass values by parameter name, so declaring parameters comes first. | `php-manual-function-arguments`, `php-manual-interfaces`, `php-migration-80-incompatible`, `php-migration-80-new`, `php-migration-81-new` |
| `feature-named-arguments` | `feature-default-variadic-parameters` | Named arguments are most useful for skipping parameters that have defaults. | `php-manual-function-arguments` |
| `feature-closures` | `feature-function-declarations` | A closure is a function without a name, written as an expression. | `php-manual-anonymous-functions` |
| `feature-closures` | `semantic-variable-scope` | A closure imports variables from the parent scope with use. | `php-manual-anonymous-functions` |
| `feature-arrow-functions` | `feature-closures` | An arrow function is a short closure that captures by value automatically. | `php-manual-arrow-functions` |
| `syntax-first-class-callable` | `feature-closures` | f(...) creates a Closure from a callable. | `php-manual-first-class-callable` |
| `semantic-visibility` | `feature-class-declarations` | Visibility applies to the properties, methods, and constants a class declares. | `php-manual-visibility` |
| `semantic-visibility` | `type-object` | Visibility controls access to an object's members. | `php-manual-visibility` |
| `feature-constructor-promotion` | `feature-class-declarations` | Promotion declares properties from the parameters of a class's `__construct()`. | `php-manual-constructors` |
| `feature-constructor-promotion` | `semantic-visibility` | A promoted parameter declares a property with its visibility. | `php-manual-constructors`, `php-migration-80-new`, `php-migration-85-new` |
| `feature-readonly` | `semantic-visibility` | A readonly property is a declared property with a visibility. | `php-manual-cloning`, `php-manual-properties`, `php-migration-81-new`, `php-migration-82-new`, `php-migration-83-new`, `php-migration-84-incompatible`, `php-migration-85-new` |
| `feature-abstract-final` | `type-object` | abstract and final constrain how classes are extended. | `php-manual-abstract`, `php-manual-final`, `php-migration-80-incompatible`, `php-migration-81-new` |
| `feature-interfaces` | `type-object` | An interface is a contract that classes implement. | `php-manual-interfaces`, `php-migration-80-new`, `php-migration-81-new` |
| `feature-traits` | `type-object` | A trait adds methods and properties to classes. | `php-manual-traits`, `php-migration-80-incompatible`, `php-migration-80-new`, `php-migration-81-deprecated`, `php-migration-82-new`, `php-migration-83-incompatible`, `php-migration-83-new`, `php-migration-85-incompatible` |
| `feature-enums` | `feature-interfaces` | An enum can implement interfaces, and cases are objects of the enum type. | `php-manual-enum-backed`, `php-manual-enum-basics`, `php-manual-enum-listing`, `php-migration-81-new`, `php-migration-82-new` |
| `feature-magic-methods` | `type-object` | Magic methods are methods the engine calls on objects. | `php-manual-magic-methods`, `php-migration-80-incompatible`, `php-migration-80-new`, `php-migration-85-deprecated` |
| `semantic-clone-and-compare` | `semantic-equality-identity` | Objects are compared with == and ===, with object-specific rules. | `php-manual-cloning`, `php-manual-object-comparison`, `php-migration-85-new` |
| `semantic-clone-and-compare` | `feature-magic-methods` | Cloning runs __clone, a magic method. | `php-manual-cloning` |
| `type-throwable-hierarchy` | `feature-interfaces` | Throwable is an interface that Error and Exception implement. | `php-manual-throw`, `php-manual-throwable-errors`, `php-migration-80-new` |
| `feature-exceptions` | `type-throwable-hierarchy` | catch matches a Throwable type. | `php-manual-throw` |
| `feature-namespaces` | `feature-include-require` | Namespaces organize code that files include or autoload. | `php-manual-namespaces-fallback`, `php-manual-namespaces-importing`, `php-manual-namespaces-rationale`, `php-manual-namespaces-rules`, `php-migration-80-incompatible`, `php-migration-84-new` |
| `stdlib-date` | `type-object` | The date extension's main API is its DateTime classes, which are objects. | `php-manual-book-datetime`, `php-migration-83-incompatible` |
| `stdlib-pdo` | `feature-exceptions` | PDO reports errors by throwing PDOException by default. | `php-manual-book-pdo`, `php-migration-84-new` |
| `stdlib-mbstring` | `concept-bytes-vs-multibyte` | mbstring exists because strings are bytes. | `php-manual-book-mbstring`, `php-manual-mbstring-installation`, `php-migration-80-incompatible` |
| `tool-php-ini` | `tool-php-cli` | php --ini shows which php.ini the CLI loads. | `php-manual-configuration-file` |
| `api-array-map` | `feature-closures` | array_map takes a callback, usually a closure. | `php-manual-fn-array-map` |
| `api-array-filter` | `feature-closures` | array_filter takes a callback, usually a closure. | `php-manual-fn-array-filter` |
| `api-array-reduce` | `feature-closures` | array_reduce takes a callback, usually a closure. | `php-manual-fn-array-reduce` |
| `api-usort` | `syntax-spaceship` | A usort comparison callback is usually written with <=>. | `php-manual-fn-usort` |
| `api-usort` | `feature-closures` | usort takes a comparison callback. | `php-manual-fn-usort` |
| `api-array-column` | `type-array` | array_column reads one column from an array of rows. | `php-manual-fn-array-column` |
| `api-array-is-list` | `type-array` | array_is_list tests whether an array's keys are 0 to n-1 in order. | `php-manual-fn-array-is-list`, `php-migration-81-new-functions` |
| `api-array-find` | `feature-closures` | array_find takes a callback, usually a closure. | `php-manual-fn-array-find`, `php-migration-84-new-functions` |
| `api-array-first` | `type-array` | array_first reads the first value of an array. | `php-manual-fn-array-first`, `php-migration-85-new-functions` |
| `api-array-last` | `type-array` | array_last reads the last value of an array. | `php-manual-fn-array-last`, `php-migration-85-new-functions` |
| `api-password-verify` | `api-password-hash` | password_verify checks a password against a password_hash result. | `php-manual-fn-password-verify` |
| `api-json-validate` | `api-json-decode` | json_validate checks what json_decode would accept, without decoding. | `php-manual-fn-json-validate` |
| `api-jsonserializable` | `api-json-encode` | json_encode calls jsonSerialize. | `php-manual-class-jsonserializable` |
| `api-jsonserializable` | `feature-interfaces` | JsonSerializable is an interface. | `php-manual-class-jsonserializable` |
| `api-datetimeimmutable` | `stdlib-date` | DateTimeImmutable is part of the date extension. | `php-manual-class-datetimeimmutable`, `php-manual-datetimeimmutable-modify`, `php-migration-83-incompatible` |
| `api-datetime` | `stdlib-date` | DateTime is part of the date extension. | `php-manual-class-datetime`, `php-manual-datetime-modify`, `php-migration-83-incompatible` |
| `api-dateinterval` | `api-datetimeimmutable` | A DateInterval is the difference between, or added to, date objects. | `php-manual-class-dateinterval` |
| `api-preg-match` | `semantic-equality-identity` | preg_match returns 1, 0, or false; 0 == false, so its result is compared with ===. | `php-manual-fn-preg-match` |
| `api-preg-match` | `stdlib-pcre` | preg_match uses PCRE patterns. | `php-manual-fn-preg-match` |
| `api-preg-replace-callback` | `feature-closures` | preg_replace_callback takes a callback. | `php-manual-fn-preg-replace-callback` |
| `api-preg-replace-callback` | `stdlib-pcre` | preg_replace_callback uses PCRE patterns. | `php-manual-fn-preg-replace-callback` |
| `api-logicexception` | `feature-exceptions` | LogicException is thrown and caught as an exception. | `php-manual-class-badfunctioncallexception`, `php-manual-class-invalidargumentexception`, `php-manual-class-logicexception`, `php-manual-class-outofrangeexception` |
| `api-runtimeexception` | `feature-exceptions` | RuntimeException is thrown and caught as an exception. | `php-manual-class-outofboundsexception`, `php-manual-class-outofrangeexception`, `php-manual-class-runtimeexception`, `php-manual-class-unexpectedvalueexception` |
| `api-pdo` | `stdlib-pdo` | The PDO class is the PDO extension's connection. | `php-manual-class-pdo`, `php-manual-pdo-error-handling`, `php-migration-80-incompatible`, `php-migration-85-deprecated` |
| `api-pdostatement` | `api-pdo` | A PDOStatement comes from PDO::prepare or PDO::query. | `php-manual-pdo-prepare` |
| `api-random-int` | `stdlib-random` | random_int is part of the Random extension. | `php-manual-fn-random-int`, `php-migration-82-other` |
| `api-mb-strlen` | `stdlib-mbstring` | mb_strlen is part of mbstring. | `php-manual-fn-mb-strlen`, `php-migration-83-incompatible` |
| `api-mb-str-pad` | `stdlib-mbstring` | mb_str_pad is part of mbstring. | `php-manual-fn-mb-str-pad`, `php-migration-83-new-functions` |
| `api-filter-var` | `stdlib-filter` | filter_var is part of the filter extension. | `php-manual-fn-filter-var`, `php-migration-85-new` |
| `api-hash` | `stdlib-hash` | hash is part of the hash extension. | `php-manual-fn-hash`, `php-migration-81-new` |
| `api-hash-equals` | `api-hash` | hash_equals compares hashes, such as those hash returns. | `php-manual-fn-hash-equals`, `php-manual-numeric-strings` |
| `tool-composer` | `tool-php-cli` | Composer is run from the command line with the php CLI. | `composer-doc-intro`, `php-image-composer-2114` |
| `tool-phpunit` | `tool-composer` | PHPUnit is usually installed per project with Composer. | `phpunit-doc-supported-versions` |
| `concept-composer-json` | `tool-composer` | composer.json is Composer's manifest. | `composer-doc-basic-usage`, `composer-doc-schema` |
| `concept-composer-lock` | `concept-composer-json` | composer update resolves composer.json into composer.lock. | `composer-doc-basic-usage` |
| `concept-psr-4` | `feature-namespaces` | PSR-4 maps namespaces to directories. | `php-fig-psr-4` |
| `concept-composer-autoload` | `concept-composer-json` | The autoload key in composer.json configures the autoloader. | `composer-doc-basic-usage`, `composer-doc-schema` |
| `concept-composer-autoload` | `concept-psr-4` | Composer's psr-4 rules implement PSR-4. | `composer-doc-basic-usage` |
| `concept-psr-1` | `concept-psr-4` | PSR-1 requires classes to follow an autoloading PSR. | `php-fig-psr-1` |
| `concept-psr-12` | `concept-psr-1` | PSR-12 requires PSR-1. | `php-fig-psr-12` |
| `type-never` | `type-void` | never is stricter than void: the function does not return at all. | `php-manual-type-declarations`, `php-migration-81-new` |
| `type-intersection` | `type-union` | Intersection types are read alongside union types, as the other compound type. | `php-manual-type-declarations`, `php-migration-81-new`, `php-migration-82-new` |
| `type-intersection` | `feature-interfaces` | An intersection type combines class and interface types. | `php-manual-type-declarations`, `php-migration-81-new`, `php-migration-82-new` |
| `type-dnf` | `type-intersection` | A DNF type is a union of intersection types. | `php-manual-type-declarations` |
| `feature-typed-class-constants` | `type-union` | A class constant can declare a type, unions included; every type is allowed except void, never, and callable. | `php-manual-class-constants`, `php-manual-type-declarations`, `php-migration-83-new` |
| `semantic-copy-on-write` | `feature-references` | Value semantics are understood against references, which share a value instead of copying it. | `php-manual-array`, `php-manual-references-whatdo` |
| `syntax-pipe-operator` | `feature-arrow-functions` | Pipe stages that need more than one argument are written as arrow functions. | `php-manual-functional-operators` |
| `syntax-pipe-operator` | `syntax-first-class-callable` | The pipe operator passes a value to a callable, often written with f(...). | `php-manual-functional-operators` |
| `semantic-closure-binding` | `feature-closures` | Binding changes a closure's $this and class scope. | `php-manual-anonymous-functions`, `php-manual-closure-bind` |
| `semantic-closure-binding` | `semantic-visibility` | A bound closure can reach the private and protected members of its new scope. | `php-manual-anonymous-functions`, `php-manual-closure-bind`, `php-migration-80-incompatible`, `php-migration-85-deprecated` |
| `feature-asymmetric-visibility` | `semantic-visibility` | Asymmetric visibility gives a property separate read and write visibility. | `php-manual-visibility`, `php-migration-84-new`, `php-migration-85-new` |
| `feature-asymmetric-visibility` | `feature-readonly` | A readonly property is implicitly protected(set), the case asymmetric visibility generalizes. | `php-manual-properties` |
| `feature-property-hooks` | `semantic-visibility` | Hooks are declared on properties, which have visibility. | `php-manual-abstract`, `php-manual-interfaces`, `php-manual-property-hooks`, `php-migration-84-new` |
| `semantic-late-static-binding` | `semantic-visibility` | Static members are class members with visibility; late static binding resolves which class they come from. | `php-manual-late-static-binding`, `php-manual-static`, `php-migration-80-incompatible`, `php-migration-80-new`, `php-migration-81-deprecated` |
| `feature-anonymous-classes` | `feature-interfaces` | An anonymous class is usually written to implement an interface. | `php-manual-anonymous-classes` |
| `semantic-engine-errors-in-8-0` | `feature-exceptions` | The reclassification turned warnings into thrown Error exceptions. | `php-manual-diagnostic-errors`, `php-migration-80-incompatible`, `php-migration-84-deprecated`, `php-migration-84-incompatible`, `php-migration-85-new` |
| `type-iterator-interfaces` | `feature-interfaces` | Traversable, Iterator, and IteratorAggregate are interfaces. | `php-manual-iteratoraggregate`, `php-manual-traversable` |
| `feature-generators` | `type-iterator-interfaces` | A generator implements Iterator. | `php-manual-generators-overview` |
| `feature-fibers` | `feature-generators` | Fibers and generators are often confused; generators come first. | `php-manual-fibers` |
| `feature-attributes` | `type-object` | An attribute is declared as a class and read through Reflection. | `php-manual-attributes-overview`, `php-migration-80-incompatible`, `php-migration-80-new`, `php-migration-82-deprecated`, `php-migration-82-new`, `php-migration-83-new`, `php-migration-84-new`, `php-migration-85-incompatible`, `php-migration-85-new` |
| `feature-new-in-initializers` | `feature-default-variadic-parameters` | new in initializers is mostly used in parameter defaults. | `php-manual-constructors` |
| `feature-new-in-initializers` | `feature-attributes` | new expressions are also allowed in attribute arguments. | `php-manual-constructors` |
| `feature-override-attribute` | `feature-interfaces` | #[\Override] checks that a method overrides a parent or interface method. | `php-manual-override` |
| `feature-override-attribute` | `feature-attributes` | #[\Override] is an attribute. | `php-manual-override` |
| `stdlib-spl` | `type-iterator-interfaces` | SPL data structures implement the iterator interfaces. | `php-manual-book-spl` |
| `stdlib-uri` | `type-object` | URIs are parsed into immutable objects. | `php-manual-book-uri`, `php-migration-85-new-classes` |
| `api-splobjectstorage` | `stdlib-spl` | SplObjectStorage is an SPL data structure. | `php-manual-class-splobjectstorage`, `php-migration-84-new-functions`, `php-migration-84-other`, `php-migration-85-deprecated` |
| `api-splpriorityqueue` | `stdlib-spl` | SplPriorityQueue is an SPL data structure. | `php-manual-class-splpriorityqueue`, `php-migration-84-other` |
| `api-spl-autoload-register` | `feature-closures` | An autoloader is usually registered as a closure. | `php-manual-fn-class-exists`, `php-manual-fn-spl-autoload-register`, `php-migration-80-incompatible` |
| `api-spl-autoload-register` | `feature-namespaces` | An autoloader maps namespaced class names to files. | `php-manual-fn-class-exists`, `php-manual-fn-spl-autoload-register`, `php-migration-80-incompatible` |
| `api-random-randomizer` | `stdlib-random` | Random\Randomizer is part of the Random extension. | `php-manual-class-random-randomizer`, `php-manual-random-randomizer-construct`, `php-migration-82-new`, `php-migration-83-new-functions` |
| `api-uri-rfc3986-uri` | `stdlib-uri` | Uri\Rfc3986\Uri is part of the URI extension. | `php-manual-class-uri-rfc3986-uri`, `php-manual-uri-rfc3986-uri-parse`, `php-migration-85-new-classes` |
| `tool-phpstan` | `tool-composer` | PHPStan is installed with Composer. | `phpstan-doc-getting-started` |
| `tool-psalm` | `tool-composer` | The latest Psalm requires Composer. | `psalm-doc-installation` |
| `concept-composer-version-constraints` | `concept-composer-json` | Constraints are written in composer.json's require. | `composer-doc-basic-usage` |
| `concept-psr-3` | `feature-interfaces` | PSR-3 is an interface, LoggerInterface. | `php-fig-psr-3` |
| `concept-psr-7` | `feature-interfaces` | PSR-7 is a set of interfaces for HTTP messages. | `php-fig-psr-7` |
| `concept-psr-11` | `feature-interfaces` | PSR-11 is an interface, ContainerInterface. | `php-fig-psr-11` |
| `concept-psr-17` | `concept-psr-7` | PSR-17 factories create PSR-7 objects. | `php-fig-psr-17` |
| `concept-psr-18` | `concept-psr-7` | A PSR-18 client sends PSR-7 requests. | `php-fig-psr-18` |
| `concept-sapi` | `tool-php-cli` | The CLI is the SAPI a learner meets first. | `php-manual-features-commandline` |
| `concept-reference-counting-gc` | `semantic-copy-on-write` | The reference count decides when a shared value is copied on write and when it is freed. | `php-manual-gc-refcounting` |
| `tool-opcache` | `tool-php-ini` | OPcache is enabled and tuned in php.ini. | `php-manual-opcache-installation` |
| `api-unserialize` | `api-json-decode` | json_decode is the safer format for untrusted data, so it comes first. | `php-manual-fn-unserialize` |
| `api-unserialize` | `type-object` | unserialize can create objects, the source of its risk. | `php-manual-fn-unserialize`, `php-migration-83-other`, `php-migration-84-deprecated` |
| `concept-psr-15` | `concept-psr-7` | PSR-15 handlers take PSR-7 requests and return PSR-7 responses. | `php-fig-psr-15` |

## Learn-from-scratch paths

| Path | Target | Objectives | Description |
| --- | --- | --- | --- |
| `path-php-8-5-all`: All of PHP 8.5 | professional | 166 | Every objective, from first script to production. |
| `path-php-8-5-beginner`: PHP 8.5 to beginner level | beginner | 53 | Every objective at beginner level or below, prerequisites first. |
| `path-php-8-5-intermediate`: PHP 8.5 to intermediate level | intermediate | 128 | Every objective at intermediate level or below, prerequisites first. |
| `path-php-8-5-advanced`: PHP 8.5 to advanced level | advanced | 161 | Every objective at advanced level or below, prerequisites first. |
| `path-php-8-5-professional`: PHP 8.5 to professional level | professional | 166 | Every objective at professional level or below, prerequisites first. |
| `path-php-8-5-object-oriented`: Object-oriented PHP | advanced | 33 | Classes, visibility, interfaces, traits, enums, and modern property features. Includes the objectives they require. |
| `path-php-8-5-types`: Types and comparison | advanced | 25 | PHP's types, type declarations, juggling, and comparison rules. Includes the objectives they require. |
| `path-php-8-5-functions`: Functions and closures | advanced | 22 | Parameters, arguments, closures, callables, and the pipe operator. Includes the objectives they require. |
| `path-php-8-5-errors`: Errors and exceptions | advanced | 17 | The Throwable hierarchy, exceptions, and the PHP 8.0 engine errors. Includes the objectives they require. |
| `path-php-8-5-ecosystem`: Ecosystem and tooling | professional | 32 | Composer, the core PSRs, PHPUnit, PHPStan, and Psalm. Includes the objectives they require. |

## Upgrade curriculum

The objectives are the generator's selection: the entities with a change
record from PHP 8.1 to 8.5. Levels and prerequisites are the learn-from-scratch
curriculum's, kept where both objectives are in the upgrade curriculum.

| Path | Target | Objectives |
| --- | --- | --- |
| `path-php-8-0-to-8-5-all`: PHP 8.0 to 8.5 | professional | 78 |
| `path-php-8-0-to-8-1`: What changed in PHP 8.1 | advanced | 30 |
| `path-php-8-0-to-8-2`: What changed in PHP 8.2 | advanced | 22 |
| `path-php-8-0-to-8-3`: What changed in PHP 8.3 | professional | 29 |
| `path-php-8-0-to-8-4`: What changed in PHP 8.4 | professional | 27 |
| `path-php-8-0-to-8-5`: What changed in PHP 8.5 | professional | 41 |

| Objective | Level | Release paths |
| --- | --- | --- |
| `feature-constants` | beginner | 8.5 |
| `syntax-arithmetic-operators` | beginner | 8.1, 8.3, 8.4, 8.5 |
| `syntax-assignment-operators` | beginner | 8.3, 8.5 |
| `feature-switch` | beginner | 8.5 |
| `feature-class-declarations` | beginner | 8.1, 8.2, 8.3, 8.4, 8.5 |
| `type-null` | beginner | 8.1, 8.2, 8.3, 8.4 |
| `type-array` | beginner | 8.1, 8.3, 8.5 |
| `type-object` | intermediate | 8.1, 8.2, 8.3, 8.4, 8.5 |
| `type-never` | advanced | 8.1 |
| `type-void` | intermediate | 8.1 |
| `type-nullable` | intermediate | 8.1, 8.2, 8.3, 8.4 |
| `type-union` | intermediate | 8.1, 8.2, 8.3 |
| `type-intersection` | advanced | 8.1, 8.2 |
| `type-dnf` | advanced | 8.2 |
| `semantic-type-juggling` | beginner | 8.1, 8.4, 8.5 |
| `semantic-integer-float-limits` | intermediate | 8.1, 8.5 |
| `feature-typed-class-constants` | advanced | 8.3 |
| `semantic-variable-scope` | beginner | 8.1, 8.2, 8.3, 8.4, 8.5 |
| `feature-static-variables` | intermediate | 8.1, 8.3 |
| `semantic-equality-identity` | beginner | 8.4, 8.5 |
| `syntax-pipe-operator` | advanced | 8.5 |
| `syntax-spread-unpacking` | intermediate | 8.1 |
| `syntax-destructuring` | beginner | 8.5 |
| `semantic-array-key-coercion` | intermediate | 8.3, 8.5 |
| `feature-string-interpolation` | beginner | 8.2 |
| `feature-named-arguments` | intermediate | 8.1 |
| `feature-default-variadic-parameters` | beginner | 8.1, 8.4 |
| `feature-closures` | intermediate | 8.1, 8.2, 8.3, 8.4, 8.5 |
| `syntax-first-class-callable` | intermediate | 8.1, 8.5 |
| `semantic-closure-binding` | advanced | 8.5 |
| `feature-constructor-promotion` | intermediate | 8.5 |
| `feature-asymmetric-visibility` | advanced | 8.4, 8.5 |
| `feature-property-hooks` | advanced | 8.4 |
| `feature-readonly` | intermediate | 8.1, 8.2, 8.3, 8.4, 8.5 |
| `feature-abstract-final` | intermediate | 8.1 |
| `feature-interfaces` | intermediate | 8.1, 8.2, 8.3, 8.5 |
| `feature-traits` | intermediate | 8.1, 8.2, 8.3, 8.5 |
| `feature-enums` | intermediate | 8.1, 8.2 |
| `feature-magic-methods` | intermediate | 8.5 |
| `semantic-clone-and-compare` | intermediate | 8.5 |
| `feature-new-in-initializers` | advanced | 8.1 |
| `feature-override-attribute` | advanced | 8.3, 8.5 |
| `feature-anonymous-classes` | advanced | 8.3 |
| `semantic-engine-errors-in-8-0` | advanced | 8.4, 8.5 |
| `feature-fibers` | advanced | 8.1 |
| `feature-attributes` | advanced | 8.1, 8.2, 8.3, 8.4, 8.5 |
| `feature-namespaces` | intermediate | 8.4 |
| `concept-sapi` | professional | 8.5 |
| `stdlib-date` | intermediate | 8.2, 8.3, 8.4, 8.5 |
| `stdlib-pdo` | intermediate | 8.4, 8.5 |
| `stdlib-random` | intermediate | 8.2, 8.3 |
| `stdlib-uri` | advanced | 8.5 |
| `tool-opcache` | professional | 8.5 |
| `api-sprintf` | beginner | 8.5 |
| `api-htmlspecialchars` | beginner | 8.1 |
| `api-usort` | intermediate | 8.2 |
| `api-array-key-exists` | beginner | 8.5 |
| `api-array-is-list` | intermediate | 8.1 |
| `api-array-find` | intermediate | 8.4 |
| `api-array-first` | intermediate | 8.5 |
| `api-array-last` | intermediate | 8.5 |
| `api-round` | beginner | 8.4 |
| `api-unserialize` | professional | 8.3, 8.4 |
| `api-password-hash` | intermediate | 8.3, 8.4 |
| `api-json-validate` | intermediate | 8.3 |
| `api-datetimeimmutable` | intermediate | 8.2, 8.3, 8.4, 8.5 |
| `api-datetime` | intermediate | 8.3, 8.4 |
| `api-dateinterval` | intermediate | 8.2 |
| `api-splobjectstorage` | advanced | 8.4, 8.5 |
| `api-splpriorityqueue` | advanced | 8.4 |
| `api-pdo` | intermediate | 8.4, 8.5 |
| `api-random-randomizer` | advanced | 8.2, 8.3 |
| `api-random-int` | intermediate | 8.2 |
| `api-mb-strlen` | intermediate | 8.3 |
| `api-mb-str-pad` | intermediate | 8.3 |
| `api-filter-var` | intermediate | 8.5 |
| `api-hash` | intermediate | 8.1 |
| `api-uri-rfc3986-uri` | advanced | 8.5 |

## Competencies

| Competency | Category | Criticality | Prerequisites | Objectives |
| --- | --- | --- | --- | --- |
| `php-language-basics`: PHP language basics | programming_language | high | `php-scalars-and-juggling` | `syntax-basic`, `feature-variables`, `feature-constants`, `feature-output`, `syntax-arithmetic-operators`, `syntax-assignment-operators`, `syntax-string-operators`, `syntax-comparison-logical-operators`, `syntax-ternary` |
| `php-control-flow`: Control flow | programming_language | high | `php-language-basics`, `php-comparison`, `php-arrays` | `feature-if-else`, `feature-switch`, `feature-match`, `feature-loops` |
| `php-first-scripts`: First PHP scripts | programming_language | high | `php-language-basics` | `tool-php-cli`, `feature-include-require`, `feature-string-interpolation`, `syntax-heredoc-nowdoc`, `api-file-get-contents`, `api-file-put-contents` |
| `php-scalars-and-juggling`: Scalar values and type juggling | programming_language | high | none | `type-scalar`, `type-null`, `semantic-type-juggling`, `semantic-integer-float-limits`, `api-intdiv`, `api-round` |
| `php-comparison`: Comparison and null handling | programming_language | high | `php-scalars-and-juggling`, `php-language-basics` | `semantic-equality-identity`, `syntax-spaceship`, `syntax-null-coalescing`, `semantic-numeric-strings` |
| `php-strings`: Working with strings | programming_language | high | `php-arrays` | `concept-bytes-vs-multibyte`, `stdlib-standard`, `api-str-contains`, `api-str-starts-with`, `api-str-ends-with`, `api-strpos`, `api-substr`, `api-str-replace`, `api-explode`, `api-implode`, `api-trim`, `api-sprintf`, `stdlib-mbstring`, `api-mb-strlen`, `api-mb-str-pad` |
| `php-arrays`: Working with arrays | programming_language | high | `php-comparison` | `type-array`, `semantic-array-key-coercion`, `syntax-destructuring`, `api-count`, `api-in-array`, `api-array-key-exists`, `api-array-merge`, `api-array-search`, `api-array-column`, `api-array-is-list`, `api-array-first`, `api-array-last` |
| `php-functions-and-closures`: Functions and closures | programming_language | high | `php-arrays`, `php-control-flow` | `feature-function-declarations`, `feature-default-variadic-parameters`, `feature-named-arguments`, `feature-static-variables`, `semantic-variable-scope`, `feature-closures`, `feature-arrow-functions`, `syntax-first-class-callable`, `syntax-pipe-operator`, `api-array-map`, `api-array-filter`, `api-array-reduce`, `api-usort`, `api-array-find`, `syntax-spread-unpacking` |
| `php-type-declarations`: Type declarations | programming_language | high | `php-scalars-and-juggling`, `php-functions-and-closures` | `type-mixed`, `type-void`, `type-never`, `type-nullable`, `type-union`, `feature-strict-types` |
| `php-classes-and-objects`: Classes and objects | programming_language | high | `php-type-declarations`, `php-functions-and-closures` | `feature-class-declarations`, `type-object`, `semantic-visibility`, `feature-constructor-promotion`, `feature-readonly`, `feature-asymmetric-visibility`, `feature-property-hooks`, `feature-magic-methods`, `semantic-clone-and-compare`, `feature-typed-class-constants`, `syntax-nullsafe`, `semantic-closure-binding` |
| `php-inheritance-and-contracts`: Inheritance, contracts, enums, and attributes | programming_language | high | `php-classes-and-objects` | `feature-abstract-final`, `feature-interfaces`, `feature-traits`, `semantic-late-static-binding`, `feature-anonymous-classes`, `feature-enums`, `feature-attributes`, `feature-override-attribute`, `type-intersection`, `type-dnf`, `feature-new-in-initializers` |
| `php-errors-and-exceptions`: Errors and exceptions | programming_language | high | `php-inheritance-and-contracts` | `type-throwable-hierarchy`, `feature-exceptions`, `semantic-engine-errors-in-8-0`, `api-logicexception`, `api-runtimeexception` |
| `php-iteration-and-fibers`: Iterators, generators, and fibers | programming_language | medium | `php-inheritance-and-contracts` | `type-iterator-interfaces`, `feature-generators`, `feature-fibers` |
| `php-references-and-memory`: References and memory | programming_language | medium | `php-arrays`, `php-control-flow` | `feature-references`, `semantic-foreach-by-reference`, `semantic-copy-on-write`, `concept-reference-counting-gc` |
| `php-namespaces-and-autoloading`: Namespaces and autoloading | programming_language | high | `php-first-scripts`, `php-functions-and-closures` | `feature-namespaces`, `api-spl-autoload-register` |
| `php-coding-standards`: PHP-FIG coding and autoloading standards | programming_language | medium | `php-namespaces-and-autoloading` | `concept-psr-1`, `concept-psr-4`, `concept-psr-12` |
| `php-interoperability-interfaces`: PHP-FIG interoperability interfaces | programming_language | medium | `php-inheritance-and-contracts` | `concept-psr-3`, `concept-psr-7`, `concept-psr-11`, `concept-psr-15`, `concept-psr-17`, `concept-psr-18` |
| `php-json-and-serialization`: JSON and serialization | programming_language | high | `php-arrays`, `php-inheritance-and-contracts` | `stdlib-json`, `api-json-encode`, `api-json-decode`, `api-json-validate`, `api-jsonserializable`, `api-unserialize` |
| `php-dates-and-times`: Dates and times | programming_language | medium | `php-classes-and-objects` | `stdlib-date`, `api-datetimeimmutable`, `api-datetime`, `api-dateinterval` |
| `php-regular-expressions`: Regular expressions | programming_language | medium | `php-strings`, `php-functions-and-closures` | `stdlib-pcre`, `api-preg-match`, `api-preg-replace-callback` |
| `php-databases-with-pdo`: Databases with PDO | programming_language | high | `php-errors-and-exceptions` | `stdlib-pdo`, `api-pdo`, `api-pdostatement` |
| `php-security-primitives`: Security primitives | programming_language | high | `php-strings` | `api-htmlspecialchars`, `api-password-hash`, `api-password-verify`, `stdlib-hash`, `api-hash`, `api-hash-equals`, `stdlib-random`, `api-random-int`, `api-random-randomizer`, `stdlib-filter`, `api-filter-var` |
| `php-spl-and-uris`: SPL data structures and URIs | programming_language | low | `php-iteration-and-fibers` | `stdlib-spl`, `api-splobjectstorage`, `api-splpriorityqueue`, `stdlib-uri`, `api-uri-rfc3986-uri` |
| `php-runtime-and-configuration`: Runtime and configuration | programming_language | medium | `php-first-scripts` | `concept-sapi`, `tool-php-ini`, `tool-opcache` |
| `php-composer`: Dependency management with Composer | software_engineering | high | `php-coding-standards` | `tool-composer`, `concept-composer-json`, `concept-composer-lock`, `concept-composer-version-constraints`, `concept-composer-autoload` |
| `php-testing-and-static-analysis`: Testing and static analysis | software_engineering | high | `php-composer` | `tool-phpunit`, `tool-phpstan`, `tool-psalm` |

## Calls made while drafting

- **Ids.** The generator gives both drafts the id `php-8-5-curriculum`, so the
  upgrade curriculum is `php-8-0-to-8-5-upgrade-curriculum`.
- **Required objectives.** Every objective is required in its module and paths;
  the from-scratch curriculum targets the professional level.
- **Release paths** hold the objectives whose entity has a change record for
  that release, plus their prerequisites, so an objective can appear in more
  than one release path.
- **PSRs** are `programming_language` competencies; only Composer, testing, and
  static analysis are `software_engineering`.
- **Outcome wording** is the generator's for the standard-library and API
  objectives and for the feature and semantic objectives that read correctly;
  the type, syntax, tool, and concept outcomes, `feature-match`, and the 14
  basics are rewritten.
- **Basics order.** `feature-function-declarations` requires `feature-if-else`
  and `feature-loops`, so functions and classes follow operators and control
  flow on the paths. `type-scalar` does not require `feature-variables`: with
  that prerequisite, `php-language-basics` and `php-scalars-and-juggling`
  would require each other.
- **Competency count.** FEATURE-049 asked for about 20 to 25; 1.1.0 has 26.
  The operators sit in `php-language-basics` rather than in a competency of
  their own, which would make 27.
- **Path order** puts prerequisites first and never moves back to a lower
  level.
- **Competency boundaries** follow the objective prerequisites: an objective's
  prerequisite is in its own competency or one its competency requires.
- **License.** The curricula and taxonomy are CC-BY-4.0 with the PHP Manual
  attribution, as the package is. Estimated minutes are unset.

## Decisions

| Batch | Items | Decision |
| --- | --- | --- |
| Levels | 166 objectives | pending |
| Prerequisites | 177 relationships | pending |
| Learn-from-scratch paths | 10 paths | pending |
| Upgrade curriculum | 78 objectives, 6 paths | pending |
| Competencies | 26 competencies | pending |

## Not reviewed

- The minors deferred from the FEATURE-049 final review, among them
  `feature-exceptions` coming after interfaces and the levels of version
  constraints and php.ini; this revision leaves them unchanged.
- Teaching quality with real learners: nothing here has been studied by one.
- Study time: estimated minutes are unset.
- Assessments, which are layer 5.
- The knowledge model, reviewed in
  [php-knowledge-core-0.1.0.md](php-knowledge-core-0.1.0.md),
  [php-knowledge-relationships-examples-0.2.0.md](php-knowledge-relationships-examples-0.2.0.md),
  [php-knowledge-stdlib-0.3.0.md](php-knowledge-stdlib-0.3.0.md),
  [php-knowledge-ecosystem-0.4.0.md](php-knowledge-ecosystem-0.4.0.md), and
  [php-knowledge-basics-0.6.0.md](php-knowledge-basics-0.6.0.md).
