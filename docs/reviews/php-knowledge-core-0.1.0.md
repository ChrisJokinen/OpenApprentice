# Review: PHP knowledge core, php-content 0.1.0

- Reviewer: ChrisJokinen (maintainer)
- Date: pending
- Method: one batch in the WORK-025 layer 1 pull request (FEATURE-045). It
  covers the 65 entities with their PHP 8.0 to 8.5 states, the 102 change
  records, and the language metadata of `content-packages/php`.
- Outcome: **pending maintainer review**.

The entity descriptions and change records were drafted with AI assistance.
Every fact was paraphrased from a php.net page fetched and read on 2026-12-21,
or, for four pages added after the pull request review, on 2026-12-22.
The model cites 87 evidence records, one per page. A fact that no fetched page
confirmed was left out.

## Sources

- The PHP Manual's language reference: the type, variable, operator,
  control-structure, function, class, enumeration, error-handling, generator,
  fiber, attribute, and namespace chapters.
- Garbage collection, installation, and command-line pages for the execution
  model.
- The migration guides from 7.4 to 8.0 through 8.4 to 8.5: the PHP Core
  sections of each guide's new features, backward incompatible changes, and
  deprecated features pages. The 8.2 incompatible page was read but lists
  only standard-library changes, so it is not cited.
- php.net's supported versions and end-of-life pages for the version records.
- The PHP Manual is copyright the PHP Documentation Group and licensed under
  CC BY 3.0 or later. Every evidence record carries `CC-BY-3.0`. The package
  manifest's attribution names the manual.

## Versions

| Version | Released | Status in the model | php.net status on 2026-12-21 |
| --- | --- | --- | --- |
| 8.0 | not given | end_of_life | end of life on 26 Nov 2023, last release 8.0.30 |
| 8.1 | not given | end_of_life | end of life on 31 Dec 2025, last release 8.1.34 |
| 8.2 | 2022-12-08 | maintenance | security fixes until 31 Dec 2026 |
| 8.3 | 2023-11-23 | maintenance | security fixes until 31 Dec 2027 |
| 8.4 | 2024-11-21 | maintenance | active support until 31 Dec 2026 |
| 8.5 | 2025-11-20 | current | active support until 31 Dec 2027 |

8.5 is current because it is the version the PHP sandbox runs (PHP 8.5.14).
The schema has no "active support" status, so 8.4 is recorded as maintenance.

## How states are assigned

- **available**: the construct exists in that version. Constructs that predate
  PHP 8.0 are available in 8.0, with the note that earlier versions are not
  modeled.
- **introduced**: the migration guide for that version adds the construct.
  Each introduced state has an `added` change record, and the tests check
  both ways.
- **changed**: a migration guide or the manual's version notes record a
  change that touches the entity in that version. The note says what changed.
- **unknown**: the construct does not exist before the version that
  introduced it. The note names that version. The schema has no "absent"
  state; go.json uses unknown the same way.

The PHP Manual is one living document, not a copy per version. A state for an
older version therefore rests on the manual's version notes and the migration
guides.

## Differences from the design

- **PHP 8.6** was released on 19 Nov 2026, after the design was written. The
  model keeps the approved 8.0 to 8.5 range and says in its scope notes that
  8.6 is not modeled. Some manual pages already describe 8.6 additions, such
  as `?` placeholders with the pipe operator and `#[\Override]` on class
  constants. They are not recorded.
- **Zend Engine.** The design said the language metadata would name it. No
  fetched page does, so the metadata uses the manual introduction's wording:
  scripts run by the PHP interpreter as a server module, through CGI, or from
  the command line.
- **Request lifecycle.** The design listed it as an entity. No fetched page
  documents it, so it was left out. The end-of-request cleanup of reference
  cycles is noted in `concept-reference-counting-gc`.
- **Copy-on-write.** The manual does not use the term. The entity
  `semantic-copy-on-write` is named "Value semantics and shared containers",
  and it says what the manual says: PHP shares a value's container until it
  needs to copy it.
- **Moved and missing pages.** The manual's error pages moved, and the
  entities cite `language.error-handling.*`, `control-structures.try-catch`,
  `finally`, and `throw`. The mbstring introduction returned 404. The
  bytes-versus-characters entity cites the strings page, whose "Details of
  the String Type" section covers encodings and the `mb_*` functions.
- **Error reclassification.** `semantic-engine-errors-in-8-0` records the
  PHP 8.0 reclassification of engine diagnostics as a change in 8.0. It is
  not treated as a construct introduced in 8.0.
- **Changes on one entity.** Some changes touch two entities, for example
  the negative next-key rule, which affects arrays and array key coercion.
  Each such change is recorded once, on the more specific entity. The
  broader entity's state note still mentions it.
- **No change record without a guide.** A change that appears only in the
  manual's version notes is shown as a state, without a change record,
  because change records must cite a migration guide. Examples are interface
  properties and final properties in 8.4, and `self` and `parent` in
  intersection types in 8.5.

- **Reference counting.** The manual's reference-counting pages document
  the PHP 5.3 garbage collector. The final review pointed out that since
  PHP 7 simple scalars are no longer reference counted; only strings, arrays,
  and objects are. No fetched page says so, so the two entities cite the
  manual and name its PHP 5.3 origin rather than state the modern detail.
  Please confirm the wording.
- **Unrecorded guide items.** Two language items from fetched guides have no
  change record: dynamic class constant fetch, `C::{$name}`, in 8.3, and
  `new` without parentheses in a member chain in 8.4. The scope notes say so.

## Entities

### Types and values

| Entity | Name | 8.0 | 8.1 | 8.2 | 8.3 | 8.4 | 8.5 | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `type-scalar` | Scalar types: bool, int, float, string | available | available | available | available | available | available | `php-manual-types-intro`, `php-manual-type-declarations` |
| `type-null` | null | changed | available | changed | available | available | available | `php-manual-null`, `php-manual-type-declarations`, `php-migration-80-incompatible`, `php-migration-82-new` |
| `type-array` | Arrays (ordered maps) | changed | changed | available | changed | available | changed | `php-manual-array`, `php-migration-80-incompatible`, `php-migration-81-new`, `php-migration-81-deprecated`, `php-migration-83-incompatible`, `php-migration-85-deprecated` |
| `type-object` | Objects | changed | available | changed | available | available | available | `php-manual-object`, `php-migration-80-new`, `php-migration-82-deprecated` |
| `type-mixed` | mixed | introduced | available | available | available | available | available | `php-manual-type-declarations`, `php-migration-80-new` |
| `type-never` | never | unknown | introduced | available | available | available | available | `php-manual-type-declarations`, `php-migration-81-new` |
| `type-void` | void | available | changed | available | available | available | available | `php-manual-type-declarations`, `php-migration-81-deprecated` |
| `type-nullable` | Nullable types (?T) | changed | available | available | available | changed | available | `php-manual-type-declarations`, `php-migration-80-incompatible`, `php-migration-84-deprecated` |
| `type-union` | Union types | introduced | available | changed | available | available | available | `php-manual-type-declarations`, `php-migration-80-new`, `php-migration-82-new` |
| `type-intersection` | Intersection types | unknown | introduced | changed | available | available | changed | `php-manual-type-declarations`, `php-migration-81-new`, `php-migration-82-new` |
| `type-dnf` | Disjunctive normal form (DNF) types | unknown | unknown | introduced | available | available | available | `php-manual-type-declarations`, `php-migration-82-new` |
| `semantic-type-juggling` | Type juggling and casts | changed | changed | available | available | available | changed | `php-manual-type-juggling`, `php-migration-80-incompatible`, `php-migration-81-deprecated`, `php-migration-85-deprecated`, `php-migration-85-incompatible`, `php-manual-bitwise` |
| `feature-strict-types` | Strict typing (declare(strict_types=1)) | available | available | available | available | available | available | `php-manual-type-declarations` |
| `semantic-numeric-strings` | Numeric strings and string-to-number comparison | changed | available | available | available | available | available | `php-manual-numeric-strings`, `php-migration-80-incompatible` |
| `semantic-integer-float-limits` | Integer and float limits | available | changed | available | available | available | changed | `php-manual-integer`, `php-manual-float`, `php-migration-81-new`, `php-migration-81-deprecated`, `php-migration-85-incompatible` |
| `feature-typed-class-constants` | Typed class constants | unknown | unknown | unknown | introduced | available | available | `php-manual-type-declarations`, `php-manual-class-constants`, `php-migration-83-new` |

### Variables, expressions, arrays, and strings

| Entity | Name | 8.0 | 8.1 | 8.2 | 8.3 | 8.4 | 8.5 | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `semantic-variable-scope` | Variable scope, global, and $GLOBALS | changed | changed | available | available | available | available | `php-manual-variable-scope`, `php-migration-80-incompatible`, `php-migration-81-incompatible` |
| `feature-references` | References (&) | available | available | available | available | available | available | `php-manual-references-whatare`, `php-manual-references-whatdo` |
| `semantic-copy-on-write` | Value semantics and shared containers | available | available | available | available | available | available | `php-manual-assignment`, `php-manual-gc-refcounting`, `php-manual-object-references`, `php-manual-array` |
| `feature-static-variables` | Static variables | available | changed | available | changed | available | available | `php-manual-variable-scope`, `php-migration-81-incompatible`, `php-migration-83-new` |
| `semantic-equality-identity` | Equality (==) and identity (===) | changed | available | available | available | changed | changed | `php-manual-comparison`, `php-migration-80-incompatible`, `php-migration-84-incompatible`, `php-migration-85-incompatible` |
| `syntax-spaceship` | Spaceship operator (<=>) | available | available | available | available | available | available | `php-manual-comparison` |
| `syntax-null-coalescing` | Null coalescing (?? and ??=) | available | available | available | available | available | available | `php-manual-comparison`, `php-manual-assignment` |
| `syntax-nullsafe` | Nullsafe operator (?->) | introduced | available | available | available | available | available | `php-manual-classes-basics`, `php-migration-80-new` |
| `feature-match` | match expression | introduced | available | available | available | available | available | `php-manual-match`, `php-migration-80-new` |
| `syntax-pipe-operator` | Pipe operator (\|>) | unknown | unknown | unknown | unknown | unknown | introduced | `php-manual-functional-operators`, `php-migration-85-new` |
| `syntax-spread-unpacking` | Spread and argument unpacking (...) | changed | changed | available | available | available | available | `php-manual-array`, `php-manual-function-arguments`, `php-migration-81-new` |
| `syntax-destructuring` | Array destructuring ([] and list()) | available | available | available | available | available | changed | `php-manual-array`, `php-manual-foreach`, `php-migration-85-incompatible` |
| `semantic-foreach-by-reference` | foreach by value and by reference | available | available | available | available | available | available | `php-manual-foreach`, `php-manual-references-whatdo` |
| `semantic-array-key-coercion` | Array key coercion | changed | available | available | changed | available | changed | `php-manual-array`, `php-migration-80-incompatible`, `php-migration-83-incompatible`, `php-migration-85-deprecated` |
| `feature-string-interpolation` | String interpolation | available | available | changed | available | available | available | `php-manual-string`, `php-migration-82-deprecated` |
| `syntax-heredoc-nowdoc` | Heredoc and nowdoc | available | available | available | available | available | available | `php-manual-string` |
| `concept-bytes-vs-multibyte` | Strings are bytes, not characters | available | available | available | available | available | available | `php-manual-string` |

### Functions, classes, and objects

| Entity | Name | 8.0 | 8.1 | 8.2 | 8.3 | 8.4 | 8.5 | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `feature-named-arguments` | Named arguments | introduced | changed | available | available | available | available | `php-manual-function-arguments`, `php-manual-interfaces`, `php-migration-80-new`, `php-migration-81-new`, `php-migration-80-incompatible` |
| `feature-default-variadic-parameters` | Default and variadic parameters | changed | changed | available | available | changed | available | `php-manual-function-arguments`, `php-migration-80-new`, `php-migration-80-deprecated`, `php-migration-81-incompatible`, `php-migration-84-deprecated` |
| `feature-closures` | Anonymous functions (closures) | changed | available | available | changed | available | changed | `php-manual-anonymous-functions`, `php-migration-83-new`, `php-migration-85-new` |
| `feature-arrow-functions` | Arrow functions (fn) | available | available | available | available | available | available | `php-manual-arrow-functions` |
| `syntax-first-class-callable` | First-class callable syntax (f(...)) | unknown | introduced | available | available | available | changed | `php-manual-first-class-callable`, `php-migration-81-new`, `php-migration-85-new` |
| `semantic-closure-binding` | Closure binding and static closures | changed | available | available | available | available | changed | `php-manual-closure-bind`, `php-manual-anonymous-functions`, `php-migration-80-incompatible`, `php-migration-85-deprecated` |
| `feature-constructor-promotion` | Constructor property promotion | introduced | available | available | available | available | changed | `php-manual-constructors`, `php-migration-80-new`, `php-migration-85-new` |
| `semantic-visibility` | Visibility (public, protected, private) | available | available | available | available | available | available | `php-manual-visibility` |
| `feature-asymmetric-visibility` | Asymmetric property visibility | unknown | unknown | unknown | unknown | introduced | changed | `php-manual-visibility`, `php-migration-84-new`, `php-migration-85-new` |
| `feature-property-hooks` | Property hooks | unknown | unknown | unknown | unknown | introduced | available | `php-manual-property-hooks`, `php-manual-interfaces`, `php-manual-abstract`, `php-migration-84-new` |
| `feature-readonly` | Readonly properties and classes | unknown | introduced | changed | changed | changed | changed | `php-manual-properties`, `php-migration-81-new`, `php-migration-82-new`, `php-migration-83-new`, `php-migration-84-incompatible`, `php-migration-85-new`, `php-manual-cloning` |
| `semantic-late-static-binding` | Static members and late static binding | changed | changed | available | available | available | available | `php-manual-static`, `php-manual-late-static-binding`, `php-migration-80-incompatible`, `php-migration-80-new`, `php-migration-81-deprecated` |
| `feature-abstract-final` | Abstract and final | changed | changed | available | available | changed | available | `php-manual-abstract`, `php-manual-final`, `php-migration-80-incompatible`, `php-migration-81-new` |
| `feature-interfaces` | Interfaces | changed | changed | available | available | changed | available | `php-manual-interfaces`, `php-migration-80-new`, `php-migration-81-new` |
| `feature-traits` | Traits | changed | changed | changed | changed | available | changed | `php-manual-traits`, `php-migration-80-new`, `php-migration-80-incompatible`, `php-migration-81-deprecated`, `php-migration-82-new`, `php-migration-83-new`, `php-migration-83-incompatible`, `php-migration-85-incompatible` |
| `feature-enums` | Enumerations (enum) | unknown | introduced | changed | available | available | available | `php-manual-enum-basics`, `php-manual-enum-backed`, `php-manual-enum-listing`, `php-migration-81-new`, `php-migration-82-new` |
| `feature-magic-methods` | Magic methods | changed | available | available | available | available | changed | `php-manual-magic-methods`, `php-migration-80-incompatible`, `php-migration-80-new`, `php-migration-85-deprecated` |
| `semantic-clone-and-compare` | Cloning and comparing objects | available | available | available | available | available | changed | `php-manual-cloning`, `php-manual-object-comparison`, `php-migration-85-new` |
| `feature-new-in-initializers` | new in initializers | unknown | introduced | available | available | available | available | `php-manual-constructors`, `php-manual-function-arguments`, `php-migration-81-new` |
| `feature-override-attribute` | #[\Override] | unknown | unknown | unknown | introduced | available | changed | `php-manual-override`, `php-migration-83-new`, `php-migration-85-new` |
| `feature-anonymous-classes` | Anonymous classes | changed | available | available | changed | available | available | `php-manual-anonymous-classes`, `php-migration-80-incompatible`, `php-migration-83-new` |

### Errors, iteration, fibers, attributes, namespaces, and execution

| Entity | Name | 8.0 | 8.1 | 8.2 | 8.3 | 8.4 | 8.5 | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `type-throwable-hierarchy` | Throwable, Error, and Exception | changed | available | available | available | available | available | `php-manual-throwable-errors`, `php-manual-throw`, `php-migration-80-new` |
| `feature-exceptions` | throw, try, catch, and finally | changed | available | available | available | available | available | `php-manual-try-catch`, `php-manual-finally`, `php-manual-throw`, `php-migration-80-new` |
| `semantic-engine-errors-in-8-0` | PHP 8.0 engine error reclassification | changed | available | available | available | changed | changed | `php-migration-80-incompatible`, `php-manual-diagnostic-errors`, `php-migration-84-incompatible`, `php-migration-84-deprecated`, `php-migration-85-new` |
| `feature-generators` | Generators and yield from | available | available | available | available | available | available | `php-manual-generators-overview`, `php-manual-generators-syntax` |
| `type-iterator-interfaces` | Traversable, Iterator, and IteratorAggregate | changed | available | available | available | available | available | `php-manual-traversable`, `php-manual-iteratoraggregate` |
| `feature-fibers` | Fibers | unknown | introduced | available | available | changed | available | `php-manual-fibers`, `php-migration-81-new` |
| `feature-attributes` | Attributes | introduced | available | changed | changed | changed | changed | `php-manual-attributes-overview`, `php-migration-80-new`, `php-migration-80-incompatible`, `php-migration-82-new`, `php-migration-82-deprecated`, `php-migration-83-new`, `php-migration-84-new`, `php-migration-85-new`, `php-migration-85-incompatible` |
| `feature-namespaces` | Namespaces and use | changed | available | available | available | changed | available | `php-manual-namespaces-rationale`, `php-manual-namespaces-fallback`, `php-migration-80-incompatible`, `php-migration-84-new`, `php-manual-namespaces-rules`, `php-manual-namespaces-importing` |
| `feature-include-require` | include and require | available | available | available | available | available | available | `php-manual-include`, `php-manual-require` |
| `concept-sapi` | SAPIs: how PHP runs | available | available | available | available | available | changed | `php-manual-install-general`, `php-manual-cli-differences`, `php-migration-85-deprecated` |
| `concept-reference-counting-gc` | Reference counting and cycle collection | available | available | available | available | available | available | `php-manual-gc-refcounting`, `php-manual-gc-collecting-cycles` |

## Changes

Each change cites the migration guide page it comes from. Change records
in 8.0 describe the PHP 7.4 behavior they replace. Technical impact,
compatibility impact, and migration relevance are standard wording for each
change type. Four records have their own wording because the standard text
would mislead: the 8.0 attributes addition (#[ no longer starts a comment),
the 8.0 named-arguments addition (`call_user_func_array()` now reads string
keys as parameter names), the 8.4 removal of the E_STRICT level (the constant
is only deprecated), and the 8.5 closure-binding deprecation (those bindings
already failed with E_WARNING).

### PHP 8.0 (32)

| Entity | Type | Change | Evidence |
| --- | --- | --- | --- |
| `type-null` | removed | The (unset) cast is removed. PHP 7.4 still accepted it, deprecated since 7.2; it always produced null. | `php-migration-80-incompatible` |
| `type-object` | modified | $object::class returns an object's class name, as get_class($object) does; in 7.4, ::class worked only on class names. | `php-migration-80-new` |
| `type-mixed` | added | The mixed type is added, and mixed becomes a reserved name. | `php-migration-80-new` |
| `type-nullable` | behavior_changed | A parameter whose default resolves to null only at run time, such as a constant, no longer makes the type implicitly nullable; in 7.4 it did. Declare ?T or use a literal = null. | `php-migration-80-incompatible` |
| `type-union` | added | Union types such as int\|string are added. | `php-migration-80-new` |
| `semantic-type-juggling` | behavior_changed | Arithmetic and bitwise operators on arrays, resources, or objects without operator overloading throw TypeError (array + array still works). | `php-migration-80-incompatible` |
| `semantic-type-juggling` | removed | The (real) cast, deprecated in 7.4, is removed; use (float). | `php-migration-80-incompatible` |
| `semantic-numeric-strings` | behavior_changed | Numeric strings may have trailing whitespace. A leading-numeric string such as "5 apples" raises E_WARNING (7.4: E_NOTICE), and a non-numeric string in arithmetic throws TypeError (7.4: E_WARNING and the value 0). | `php-migration-80-incompatible` |
| `semantic-variable-scope` | behavior_changed | Reading an undefined variable raises E_WARNING instead of the 7.4 E_NOTICE. | `php-migration-80-incompatible` |
| `semantic-equality-identity` | behavior_changed | A number compared loosely with a non-numeric string is compared as strings: 0 == "foo" and 0 == "" were true in 7.4 and are false in 8.0. Comparisons with numeric strings, such as 42 == " 42", are unchanged. | `php-migration-80-incompatible` |
| `syntax-nullsafe` | added | The nullsafe operator ?-> is added. In 7.4 every step of a chain needed its own null check. | `php-migration-80-new` |
| `feature-match` | added | The match expression is added and match becomes a reserved keyword. PHP 7.4 had only switch, which compares loosely and falls through. | `php-migration-80-new` |
| `semantic-array-key-coercion` | behavior_changed | Using an array or object as an array key throws TypeError; PHP 7.4 raised a warning. | `php-migration-80-incompatible` |
| `type-array` | removed | Curly-brace offset access, $array{0}, deprecated in 7.4, is removed; use $array[0]. | `php-migration-80-incompatible` |
| `feature-named-arguments` | added | Named arguments are added. In 7.4 arguments were positional only. | `php-migration-80-new` |
| `feature-default-variadic-parameters` | modified | A parameter list may end with a trailing comma; in 7.4 that was a syntax error in declarations. | `php-migration-80-new` |
| `feature-default-variadic-parameters` | deprecated | A parameter with a default followed by a required parameter is deprecated, because the default can never be used; T $x = null stays allowed. PHP 7.4 accepted it silently. | `php-migration-80-deprecated` |
| `semantic-closure-binding` | behavior_changed | Unbinding $this is no longer allowed for closures from Closure::fromCallable() or ReflectionMethod::getClosure(), or for closures that use $this. | `php-migration-80-incompatible` |
| `feature-constructor-promotion` | added | Constructor property promotion is added. In 7.4 each property was declared and assigned separately. | `php-migration-80-new` |
| `semantic-late-static-binding` | behavior_changed | Calling a non-static method statically throws Error; PHP 7.4 allowed it with a deprecation notice. | `php-migration-80-incompatible` |
| `semantic-late-static-binding` | modified | static can be used as a return type. | `php-migration-80-new` |
| `feature-abstract-final` | behavior_changed | A method signature incompatible with the parent's (an LSP violation) is always a fatal error; 7.4 sometimes only warned. final on a private method other than the constructor warns. | `php-migration-80-incompatible` |
| `feature-interfaces` | modified | The Stringable interface is added and implemented automatically by any class that defines \_\_toString(). | `php-migration-80-new` |
| `feature-traits` | modified | Traits may declare abstract private methods, which the using class must implement. | `php-migration-80-new` |
| `feature-traits` | behavior_changed | Abstract trait method signatures are checked against the implementing method, and an ambiguous method reference in an alias is a fatal error. | `php-migration-80-incompatible` |
| `feature-magic-methods` | behavior_changed | Magic methods that declare types must match the documented signatures, and a method named like its class is no longer a constructor; in 7.4 such a method was a constructor. | `php-migration-80-incompatible` |
| `feature-anonymous-classes` | behavior_changed | The generated name of an anonymous class starts with its first parent or interface, such as ParentClass@anonymous, instead of class@anonymous. | `php-migration-80-incompatible` |
| `type-throwable-hierarchy` | modified | The ValueError class is added. | `php-migration-80-new` |
| `feature-exceptions` | modified | throw is an expression, usable in ??, ternaries, and arrow functions (in 7.4 it was a statement), and catch may omit its variable. | `php-migration-80-new` |
| `semantic-engine-errors-in-8-0` | behavior_changed | Many engine diagnostics become stricter. Several warnings become Error exceptions, among them writing a property of a non-object and using an undefined unqualified constant, which 7.4 treated as a string. Many notices become warnings, error_reporting defaults to E_ALL, and @ no longer silences fatal errors. | `php-migration-80-incompatible` |
| `feature-attributes` | added | Attributes (#[...]) are added. In 7.4, #[ began a comment. | `php-migration-80-new` |
| `feature-namespaces` | behavior_changed | Namespaced names cannot contain whitespace, and reserved keywords may be namespace segments. | `php-migration-80-incompatible` |

### PHP 8.1 (20)

| Entity | Type | Change | Evidence |
| --- | --- | --- | --- |
| `type-array` | deprecated | Creating an array by writing to a variable that holds false (autovivification from false) is deprecated. | `php-migration-81-deprecated` |
| `type-never` | added | The return-only type never is added, and never becomes a reserved name. | `php-migration-81-new` |
| `type-void` | deprecated | Returning by reference from a void function is deprecated. | `php-migration-81-deprecated` |
| `type-intersection` | added | Intersection types such as A&B are added; they cannot yet be combined with union types. | `php-migration-81-new` |
| `semantic-type-juggling` | deprecated | Passing null to a non-nullable scalar parameter of a built-in function is deprecated. | `php-migration-81-deprecated` |
| `semantic-integer-float-limits` | modified | Octal literals accept an explicit 0o or 0O prefix. | `php-migration-81-new` |
| `semantic-integer-float-limits` | deprecated | Implicitly converting a float with a fractional part to int, losing precision, is deprecated. | `php-migration-81-deprecated` |
| `semantic-variable-scope` | behavior_changed | Writing to $GLOBALS as a whole, for example array_pop($GLOBALS), is an error; reading it and writing single elements still work. | `php-migration-81-incompatible` |
| `feature-static-variables` | behavior_changed | An inherited, not overridden, method shares its static variables with the parent's method instead of having its own copy. | `php-migration-81-incompatible` |
| `syntax-spread-unpacking` | modified | Arrays with string keys can be unpacked into arrays; before 8.1 that was a fatal error. | `php-migration-81-new` |
| `feature-named-arguments` | modified | A named argument may follow argument unpacking, as in f(...$args, flag: true). | `php-migration-81-new` |
| `feature-default-variadic-parameters` | behavior_changed | An optional parameter declared before a required one is always treated as required, even when the function is called with named arguments: such a call now throws ArgumentCountError, where 8.0 used the default. | `php-migration-81-incompatible` |
| `syntax-first-class-callable` | added | First-class callable syntax, such as strlen(...), is added; it is equivalent to Closure::fromCallable(). | `php-migration-81-new` |
| `feature-readonly` | added | readonly properties are added, and readonly becomes a keyword. | `php-migration-81-new` |
| `feature-abstract-final` | modified | Class constants can be declared final. | `php-migration-81-new` |
| `feature-interfaces` | modified | Interface constants can be overridden by implementing classes. | `php-migration-81-new` |
| `feature-traits` | deprecated | Calling a static method or reading a static property directly on a trait is deprecated; go through a class that uses it. | `php-migration-81-deprecated` |
| `feature-enums` | added | Enumerations (enum) are added, pure and backed. | `php-migration-81-new` |
| `feature-new-in-initializers` | added | new can be used in parameter defaults, static variable and global constant initializers, and attribute arguments. | `php-migration-81-new` |
| `feature-fibers` | added | Fibers are added. | `php-migration-81-new` |

### PHP 8.2 (10)

| Entity | Type | Change | Evidence |
| --- | --- | --- | --- |
| `type-null` | modified | null can be used as a standalone type. | `php-migration-82-new` |
| `type-object` | deprecated | Creating a dynamic property is deprecated unless the class has #[\AllowDynamicProperties]; stdClass is unaffected. | `php-migration-82-deprecated` |
| `type-union` | modified | false can be used standalone and true is added as a type. | `php-migration-82-new` |
| `type-intersection` | modified | Intersection types can be combined with union types in disjunctive normal form. | `php-migration-82-new` |
| `type-dnf` | added | DNF types, such as (A&B)\|null, are added. | `php-migration-82-new` |
| `feature-string-interpolation` | deprecated | The "${var}" and "${expr}" interpolation forms are deprecated; use "{$var}" and "{${expr}}". | `php-migration-82-deprecated` |
| `feature-readonly` | modified | Classes can be declared readonly. | `php-migration-82-new` |
| `feature-traits` | modified | Traits can define constants. | `php-migration-82-new` |
| `feature-enums` | modified | Enum properties, such as Suit::Hearts->value, can be read in constant expressions. | `php-migration-82-new` |
| `feature-attributes` | modified | The #[\SensitiveParameter] attribute is added to redact arguments in backtraces. | `php-migration-82-new` |

### PHP 8.3 (9)

| Entity | Type | Change | Evidence |
| --- | --- | --- | --- |
| `feature-typed-class-constants` | added | Class, interface, trait, and enum constants can declare a type. | `php-migration-83-new` |
| `feature-static-variables` | modified | Static variable initializers may be arbitrary expressions; before 8.3 they had to be constant expressions. | `php-migration-83-new` |
| `semantic-array-key-coercion` | behavior_changed | After a negative key n, the next implicit key is n+1; before 8.3 it was 0. | `php-migration-83-incompatible` |
| `feature-closures` | modified | Closures created from magic methods accept named arguments. | `php-migration-83-new` |
| `feature-readonly` | modified | Readonly properties can be reinitialized in \_\_clone(), and anonymous classes can be readonly. | `php-migration-83-new` |
| `feature-traits` | modified | A method imported from a trait can be made final: use T { foo as final; }. | `php-migration-83-new` |
| `feature-traits` | behavior_changed | Static properties from a trait are redeclared in each using class instead of being shared with the parent class. | `php-migration-83-incompatible` |
| `feature-override-attribute` | added | The #[\Override] attribute is added for methods. | `php-migration-83-new` |
| `feature-anonymous-classes` | modified | Anonymous classes can be declared readonly. | `php-migration-83-new` |

### PHP 8.4 (10)

| Entity | Type | Change | Evidence |
| --- | --- | --- | --- |
| `type-nullable` | deprecated | An implicitly nullable parameter, T $x = null, is deprecated; write ?T or T\|null. | `php-migration-84-deprecated` |
| `feature-default-variadic-parameters` | deprecated | The exemption 8.0 left for T $x = null followed by a required parameter ends: it is deprecated with the other implicitly nullable parameters; write ?T $x without a default. | `php-migration-84-deprecated` |
| `semantic-equality-identity` | behavior_changed | Recursion while comparing throws an Error exception instead of a fatal E_ERROR. | `php-migration-84-incompatible` |
| `feature-asymmetric-visibility` | added | Asymmetric property visibility, such as public private(set), is added. | `php-migration-84-new` |
| `feature-property-hooks` | added | Property hooks are added. | `php-migration-84-new` |
| `feature-readonly` | behavior_changed | Indirect modification of a readonly property inside \_\_clone(), such as $ref = &$this->prop, is no longer allowed. | `php-migration-84-incompatible` |
| `semantic-engine-errors-in-8-0` | removed | The E_STRICT error level is removed: no diagnostics are raised at that level any more. | `php-migration-84-incompatible` |
| `semantic-engine-errors-in-8-0` | deprecated | The E_STRICT constant is deprecated. | `php-migration-84-deprecated` |
| `feature-attributes` | modified | The #[\Deprecated] attribute is added for functions, methods, and class constants. | `php-migration-84-new` |
| `feature-namespaces` | modified | Leaving a namespace block clears the symbols it has seen, so a later namespace block in the same file can use a symbol even if an earlier block defined a symbol with the same name. | `php-migration-84-new` |

### PHP 8.5 (21)

| Entity | Type | Change | Evidence |
| --- | --- | --- | --- |
| `syntax-pipe-operator` | added | The pipe operator \|> is added. | `php-migration-85-new` |
| `semantic-type-juggling` | deprecated | The non-canonical casts (boolean), (integer), (double), and (binary) are deprecated; use (bool), (int), (float), and (string). | `php-migration-85-deprecated` |
| `semantic-type-juggling` | modified | Casts may be used in constant expressions. | `php-migration-85-new` |
| `semantic-integer-float-limits` | behavior_changed | Casting a float, or a float-like string, that cannot be represented as int emits a warning, and so does casting NAN to another type. | `php-migration-85-incompatible` |
| `semantic-equality-identity` | behavior_changed | Loosely comparing an uncomparable object, such as an enum case, with a bool always uses (bool) on the object. | `php-migration-85-incompatible` |
| `semantic-array-key-coercion` | deprecated | Using null as an array offset, or in array_key_exists(), is deprecated; use an empty string. | `php-migration-85-deprecated` |
| `syntax-destructuring` | behavior_changed | Destructuring a value that is not an array, other than null, emits a warning. | `php-migration-85-incompatible` |
| `feature-closures` | modified | Closures can be used in constant expressions: parameter and property defaults, attribute arguments, and constants. | `php-migration-85-new` |
| `syntax-first-class-callable` | modified | First-class callables can be used in constant expressions. | `php-migration-85-new` |
| `semantic-closure-binding` | deprecated | Closure binding issues that already emit E_WARNING are deprecated: binding an instance to a static closure, binding a method to an object that is not an instance of its class, unbinding $this from a method or from a closure that uses $this, binding a closure to the scope of an internal class, and rebinding the scope of a closure created from a function or method. | `php-migration-85-deprecated` |
| `feature-constructor-promotion` | modified | Promoted properties can be final; final alone promotes a public property. | `php-migration-85-new` |
| `feature-asymmetric-visibility` | modified | Static properties can have asymmetric visibility. | `php-migration-85-new` |
| `feature-readonly` | modified | clone is a function that can set properties, readonly ones included, on the copy. | `php-migration-85-new` |
| `semantic-clone-and-compare` | modified | clone can be called as a function with an array of properties to set on the copy. | `php-migration-85-new` |
| `feature-traits` | behavior_changed | Traits are bound before the parent class. | `php-migration-85-incompatible` |
| `feature-magic-methods` | deprecated | \_\_sleep() and \_\_wakeup() are soft-deprecated in favor of \_\_serialize() and \_\_unserialize(), and returning null from \_\_debugInfo() is deprecated. | `php-migration-85-deprecated` |
| `feature-override-attribute` | modified | #[\Override] can be applied to properties. | `php-migration-85-new` |
| `semantic-engine-errors-in-8-0` | modified | Fatal errors, such as exceeding the maximum execution time, include a backtrace. | `php-migration-85-new` |
| `feature-attributes` | modified | Attributes can be applied to non-class constants; #[\NoDiscard] and #[\DelayedTargetValidation] are added. | `php-migration-85-new` |
| `feature-attributes` | behavior_changed | Applying #[\Attribute] to an abstract class, enum, interface, or trait is a compile-time error. | `php-migration-85-incompatible` |
| `concept-sapi` | deprecated | Deriving $_SERVER['argc'] and $_SERVER['argv'] from the query string in non-CLI SAPIs is deprecated. | `php-migration-85-deprecated` |

## Not reviewed

- No behavior was run against PHP. Every state and change is documented, not
  behaviorally verified. Layer 2 adds runnable examples.
- PHP 7.x is not modeled, and neither is PHP 8.6.
- Changes to the standard library, extensions, and ini settings are left for
  layer 3.
- The entity list is a selection. Topics such as references inside arrays,
  operator precedence, and variance rules appear only in notes, or not at all.

Each entity and change is approved, changed, or rejected in this review.
Until it is approved, the content is part of the package but this record
stays pending.
