# Review: PHP relationships and examples, php-content 0.2.0

- Reviewer: ChrisJokinen (maintainer)
- Date: pending
- Method: in the WORK-025 layer 2 pull request (FEATURE-046): the 44
  relationships, then the 65 examples in four batches.
- Outcome: **pending maintainer review**.

The relationships and examples were drafted with AI assistance. Each
relationship paraphrases a php.net page fetched and read on 2026-12-22. The
examples were written for OpenApprentice and are licensed CC-BY-4.0,
attributed to OpenApprentice contributors. Nothing is copied from the PHP
Manual. Every printed output below comes from a run on PHP 8.5.14, not from
memory.

## What was added

- 44 relationships in `knowledge/php.json`, each a documented
  technical dependency, alternative, or contrast with its explanation and
  the php.net page it rests on.
- One example for each of the 65 entities, for PHP 8.5. Where the manual
  documents a trap for the entity, the example shows the ordinary use and
  then the trap, and its purpose names it.
- The evidence record `php-examples-8514`, of type `behavioral_verification`,
  for the run on PHP 8.5.14, and two php.net evidence records for pages first
  cited here: enumeration methods and enumeration traits.
- Package and metadata version 0.2.0. New completeness statuses:
  - concepts and relationships: `partially_represented`;
  - behavioral verification: `partially_represented`;
  - examples: `verified_for_selected_scope`.

No entity or change record changed, and no assertion status changed: an
example verifies what it shows, not the entity's complete semantics.

## How the examples are checked

Each example is a complete PHP file ending in an `// Output:` comment that
states exactly what it prints. `plugins/php/tests/test_php_example_runs.py`
writes every example to its own file and runs all of them in one sandbox run
with the php CLI in the pinned PHP 8.5.14 image, with `display_errors` on and
`error_reporting` at -1. An example passes only if it exits 0 and its output
equals the stated output. Two rules make the comparison readable:

- A diagnostic is compared without its `in <file> on line <n>` suffix, and
  the blank line PHP prints before a diagnostic is ignored.
- Trailing whitespace and trailing blank lines are ignored.

A warning or deprecation that an example does not state fails it. Examples
use no network, current time, or randomness, and a test checks that.
Examples run with `declare(strict_types=1)` except the four about coercion:
type juggling, numeric strings, equality, and array key coercion.

The sandbox test runs in CI's sandbox job. During drafting, the same check ran
through Docker in the same pinned image: 65 of 65 passed.

## Relationships

Versions are the snapshots in which both entities are known (neither state is
`unknown` or `removed`). No learning-sequence relationship is added; that is
layer 4.

| Source | Type | Target | Versions | Evidence | Explanation |
| --- | --- | --- | --- | --- | --- |
| `type-nullable` | alternative_to | `type-union` | 8.0 to 8.5 | `php-manual-type-declarations` | ?T and T\|null are identical: a nullable type is the short form of a union with null. |
| `type-nullable` | uses | `type-null` | 8.0 to 8.5 | `php-manual-type-declarations` | Marking a type nullable with ? lets it accept null as well as the base type. |
| `type-dnf` | uses | `type-union` | 8.2 to 8.5 | `php-manual-type-declarations` | DNF types, added in PHP 8.2, are what make it possible to combine intersection types with union types. |
| `type-dnf` | uses | `type-intersection` | 8.2 to 8.5 | `php-manual-type-declarations` | DNF types, added in PHP 8.2, are what make it possible to combine intersection types with union types. |
| `feature-strict-types` | related_to | `semantic-type-juggling` | 8.0 to 8.5 | `php-manual-type-declarations` | By default PHP coerces a value of the wrong type to a declared scalar type where it can; strict mode, enabled per file, accepts only an exact match, except that an int is accepted for float, and otherwise throws TypeError. |
| `feature-arrow-functions` | uses | `feature-closures` | 8.0 to 8.5 | `php-manual-arrow-functions` | Arrow functions are a more concise syntax for anonymous functions; both are implemented with the Closure class. |
| `feature-arrow-functions` | uses | `semantic-variable-scope` | 8.0 to 8.5 | `php-manual-arrow-functions`, `php-manual-variable-scope` | An arrow function captures each parent-scope variable it uses by value, automatically, roughly as if each were listed in use; it cannot change the outer variable. |
| `feature-closures` | uses | `semantic-variable-scope` | 8.0 to 8.5 | `php-manual-anonymous-functions` | An anonymous function sees parent-scope variables only through use: by value, fixed when the function is defined, or by reference with &. |
| `syntax-first-class-callable` | uses | `feature-closures` | 8.1 to 8.5 | `php-manual-first-class-callable` | f(...) creates a Closure object from a callable, with the same semantics as Closure::fromCallable(), so it respects the scope where it is created. |
| `semantic-closure-binding` | uses | `feature-closures` | 8.0 to 8.5 | `php-manual-anonymous-functions`, `php-manual-closure-bind` | A closure declared in a class is bound to the current object automatically; a static anonymous function is not, and no object can be bound to it later. |
| `syntax-pipe-operator` | uses | `syntax-first-class-callable` | 8.5 | `php-manual-functional-operators` | The right side of \|> is a callable taking one parameter, such as a Closure or a first-class callable like strlen(...). |
| `syntax-pipe-operator` | related_to | `feature-arrow-functions` | 8.5 | `php-manual-functional-operators` | An arrow function on the right side of \|> must be wrapped in parentheses; otherwise it is a fatal error. |
| `feature-enums` | uses | `feature-interfaces` | 8.1 to 8.5 | `php-manual-enum-methods` | Enums may implement interfaces, and a type check for that interface then accepts the enum's cases. |
| `feature-enums` | uses | `feature-traits` | 8.1 to 8.5 | `php-manual-enum-traits` | Enums may use traits as classes do, but a trait used in an enum must not contain properties. |
| `feature-generators` | implements | `type-iterator-interfaces` | 8.0 to 8.5 | `php-manual-generators-overview` | Calling a generator function returns a Generator object, which implements the Iterator interface; a generator avoids writing an Iterator class by hand. |
| `feature-exceptions` | uses | `type-throwable-hierarchy` | 8.0 to 8.5 | `php-manual-throw` | throw takes a Throwable; user classes cannot implement Throwable directly, so a thrown object is an Error or an Exception, or a subclass of one. |
| `semantic-foreach-by-reference` | uses | `feature-references` | 8.0 to 8.5 | `php-manual-foreach`, `php-manual-references-whatdo` | foreach with &$value assigns each element by reference, and the reference to the last element remains after the loop until it is unset. |
| `semantic-equality-identity` | uses | `semantic-numeric-strings` | 8.0 to 8.5 | `php-manual-comparison` | With == two numeric strings, or a number and a numeric string, are compared numerically; === and !== compare the type too, so no conversion happens. |
| `feature-match` | uses | `semantic-equality-identity` | 8.0 to 8.5 | `php-manual-match` | match compares its subject with each arm by identity (===), unlike switch, which compares loosely (==). |
| `type-array` | uses | `semantic-array-key-coercion` | 8.0 to 8.5 | `php-manual-array` | Array keys are cast: a decimal-integer string such as "8" becomes 8, a float is truncated (since PHP 8.1 a float with a fractional part is deprecated as a key), and a bool becomes 0 or 1. |
| `syntax-destructuring` | uses | `type-array` | 8.0 to 8.5 | `php-manual-array` | [] or list() destructures an array into variables, by position from index 0 or by key. |
| `syntax-spread-unpacking` | uses | `type-array` | 8.0 to 8.5 | `php-manual-array` | An array or Traversable prefixed by ... is expanded in place, with array_merge() semantics: integer keys are renumbered. Since PHP 8.1 arrays with string keys can be unpacked too, and later string keys overwrite earlier ones. |
| `syntax-spread-unpacking` | uses | `feature-named-arguments` | 8.0 to 8.5 | `php-manual-function-arguments` | When an array is unpacked into a call, its string keys are passed as named arguments. |
| `feature-default-variadic-parameters` | related_to | `syntax-spread-unpacking` | 8.0 to 8.5 | `php-manual-function-arguments` | The same ... token declares a variadic parameter, which collects arguments into an array, and unpacks an array or Traversable into a call's arguments. |
| `feature-named-arguments` | related_to | `feature-default-variadic-parameters` | 8.0 to 8.5 | `php-manual-function-arguments` | In a user-defined function, named arguments that match no other parameter are collected by the variadic parameter, with their names as string keys. |
| `syntax-heredoc-nowdoc` | uses | `feature-string-interpolation` | 8.0 to 8.5 | `php-manual-string` | A heredoc expands variables like a double-quoted string; a nowdoc does no interpolation, like a single-quoted string. |
| `semantic-copy-on-write` | related_to | `feature-references` | 8.0 to 8.5 | `php-manual-array`, `php-manual-references-whatdo` | Assigning an array copies its value, while assigning by reference shares it; references to elements inside an array are kept in a by-value copy. |
| `concept-reference-counting-gc` | related_to | `semantic-copy-on-write` | 8.0 to 8.5 | `php-manual-gc-refcounting` | The manual's reference-counting page, written for the PHP 5.3 garbage collector, explains that assigning a variable to another raises the value's reference count instead of copying the container, so PHP copies only when it must. |
| `concept-reference-counting-gc` | related_to | `feature-references` | 8.0 to 8.5 | `php-manual-gc-refcounting` | The manual's reference-counting page, written for the PHP 5.3 garbage collector, describes each value container as recording whether it belongs to a reference set (is_ref) as well as its reference count. |
| `feature-static-variables` | uses | `semantic-variable-scope` | 8.0 to 8.5 | `php-manual-variable-scope` | A static variable exists only in a local function scope but keeps its value when execution leaves that scope. |
| `semantic-variable-scope` | uses | `feature-references` | 8.0 to 8.5 | `php-manual-variable-scope`, `php-manual-references-whatdo` | global $var inside a function creates a reference to the global variable, like $var =& $GLOBALS['var']. |
| `feature-interfaces` | uses | `feature-property-hooks` | 8.4 to 8.5 | `php-manual-interfaces` | Since PHP 8.4 interfaces may declare properties, stating with get and set whether each must be readable, writable, or both. |
| `feature-abstract-final` | related_to | `feature-interfaces` | 8.0 to 8.5 | `php-manual-interfaces` | An abstract class may implement only part of an interface; the classes that extend it must implement the rest. |
| `feature-constructor-promotion` | related_to | `feature-readonly` | 8.1 to 8.5 | `php-manual-constructors` | A constructor parameter is promoted to a property by a visibility modifier or by any other single modifier, such as readonly. |
| `feature-readonly` | uses | `feature-asymmetric-visibility` | 8.4 to 8.5 | `php-manual-properties` | Since PHP 8.4 readonly properties are implicitly protected(set), so a child class may initialize them. |
| `feature-override-attribute` | uses | `feature-attributes` | 8.3 to 8.5 | `php-manual-override` | #[\Override] is an attribute: it marks a method as intended to override a parent class method or implement an interface method. |
| `feature-override-attribute` | uses | `feature-interfaces` | 8.3 to 8.5 | `php-manual-override` | A method marked #[\Override] must have a method of the same name in a parent class or an implemented interface; otherwise compilation fails. |
| `feature-new-in-initializers` | uses | `feature-default-variadic-parameters` | 8.1 to 8.5 | `php-manual-constructors` | Since PHP 8.1 an object created with new may be a parameter's default value. |
| `feature-new-in-initializers` | uses | `feature-static-variables` | 8.1 to 8.5 | `php-manual-constructors` | Since PHP 8.1 an object created with new may initialize a static variable. |
| `feature-new-in-initializers` | uses | `feature-attributes` | 8.1 to 8.5 | `php-manual-constructors` | Since PHP 8.1 an object created with new may be an attribute argument. |
| `feature-fibers` | commonly_confused_with | `feature-generators` | 8.1 to 8.5 | `php-manual-fibers` | Unlike stackless generators, each fiber has its own call stack, so it can suspend inside deeply nested calls, and a function that suspends need not change its return type as a function using yield must. |
| `feature-anonymous-classes` | uses | `feature-interfaces` | 8.0 to 8.5 | `php-manual-anonymous-classes` | An anonymous class can implement interfaces, as a named class can. |
| `feature-anonymous-classes` | uses | `feature-traits` | 8.0 to 8.5 | `php-manual-anonymous-classes` | An anonymous class can use traits, as a named class can. |
| `semantic-clone-and-compare` | uses | `feature-magic-methods` | 8.0 to 8.5 | `php-manual-cloning` | clone makes a shallow copy of the properties, then calls the copy's \_\_clone() method if one is defined. |

## Examples

Each example cites `php-examples-8514` and the php.net evidence listed with it.

### Batch 1: types and values

#### `type-scalar`: Scalar types: bool, int, float, string

Show the four scalar types and that a variable's type is the type of the value it currently holds.

```php
<?php
declare(strict_types=1);

foreach ([true, 42, 3.5, 'text'] as $value) {
    echo get_debug_type($value), PHP_EOL;
}

// The variable has no declared type: it takes the type of its value.
$x = 1;
echo get_debug_type($x), PHP_EOL;
$x = 'one';
echo get_debug_type($x), PHP_EOL;
// Output:
// bool
// int
// float
// string
// int
// string
```

Expected behavior: Prints bool, int, float, and string for the four values, then int and string for the same variable after each assignment.

Evidence: `php-manual-types-intro`.

#### `type-null`: null

Show null as the value of an assigned-null, unset, and undefined variable. Trap: reading an undefined variable gives null but warns.

```php
<?php
declare(strict_types=1);

$a = null;
var_dump($a === null);

$b = 1;
unset($b);
var_dump(isset($b));

// Reading an undefined variable gives null, with a warning.
var_dump($undefined);
// Output:
// bool(true)
// bool(false)
// Warning: Undefined variable $undefined
// NULL
```

Expected behavior: Prints true for the null variable and false from isset() after unset(); reading the undefined variable emits the warning "Undefined variable $undefined" and dumps NULL.

Evidence: `php-manual-null`.

#### `type-array`: Arrays (ordered maps)

Show an array as an ordered map with int and string keys and value copying on assignment. Trap: order is insertion order, not key order, and the next integer key follows the largest one.

```php
<?php
declare(strict_types=1);

$map = [3 => 'c', 1 => 'a', 'key' => 'value'];
$map[] = 'next';
foreach ($map as $key => $value) {
    echo $key, ' => ', $value, PHP_EOL;
}

// Assigning an array copies it.
$copy = $map;
$copy[1] = 'changed';
echo $map[1], PHP_EOL;
// Output:
// 3 => c
// 1 => a
// key => value
// 4 => next
// a
```

Expected behavior: Iterates in insertion order (3, 1, key), the appended element gets key 4, and changing the copy leaves the original's element 1 as a.

Evidence: `php-manual-array`.

#### `type-object`: Objects

Show an object created with new, and the stdClass objects produced by casting an array and a scalar to object.

```php
<?php
declare(strict_types=1);

final class Point
{
    public function __construct(public int $x, public int $y)
    {
    }
}

$p = new Point(1, 2);
echo get_class($p), ' ', $p->x, ',', $p->y, PHP_EOL;

$o = (object) ['name' => 'Ada'];
echo get_class($o), ' ', $o->name, PHP_EOL;

$s = (object) 'hello';
echo get_class($s), ' ', $s->scalar, PHP_EOL;
// Output:
// Point 1,2
// stdClass Ada
// stdClass hello
```

Expected behavior: Prints the Point instance's class and coordinates; the cast array becomes a stdClass with a name property, and the cast string a stdClass whose scalar property holds it.

Evidence: `php-manual-object`.

#### `type-mixed`: mixed

Show a mixed parameter accepting values of any type.

```php
<?php
declare(strict_types=1);

function describe(mixed $value): string
{
    return get_debug_type($value);
}

echo describe(1), PHP_EOL;
echo describe(null), PHP_EOL;
echo describe([1, 2]), PHP_EOL;
echo describe(new ArrayObject()), PHP_EOL;
// Output:
// int
// null
// array
// ArrayObject
```

Expected behavior: The same mixed parameter accepts an int, null, an array, and an object, and prints each value's type.

Evidence: `php-manual-type-declarations`.

#### `type-never`: never

Show a never-returning helper used as a guard. Trap: a never function that returns normally throws TypeError.

```php
<?php
declare(strict_types=1);

function fail(string $message): never
{
    throw new RuntimeException($message);
}

function parsePort(string $value): int
{
    if (preg_match('/^\d+$/', $value) !== 1) {
        fail("not a port: $value");
    }
    return (int) $value;
}

echo parsePort('8080'), PHP_EOL;
try {
    parsePort('web');
} catch (RuntimeException $e) {
    echo $e->getMessage(), PHP_EOL;
}

function oops(): never
{
    echo 'returning anyway', PHP_EOL;
}

try {
    oops();
} catch (TypeError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// 8080
// not a port: web
// returning anyway
// oops(): never-returning function must not implicitly return
```

Expected behavior: parsePort accepts 8080 and rejects web through the never-returning fail(); oops(), which falls off its end, throws a TypeError instead of returning.

Evidence: `php-manual-type-declarations`.

#### `type-void`: void

Show a void function: it may use a bare return, and calling it yields null.

```php
<?php
declare(strict_types=1);

function logLine(string $line): void
{
    echo $line, PHP_EOL;
    return; // a bare return is allowed; returning a value is not
}

$result = logLine('saved');
var_dump($result);
// Output:
// saved
// NULL
```

Expected behavior: Prints saved; the value of the call to the void function is null.

Evidence: `php-manual-type-declarations`.

#### `type-nullable`: Nullable types (?T)

Show ?string accepting a string or null, reported as ?string. Trap: nullable does not make the parameter optional.

```php
<?php
declare(strict_types=1);

function greet(?string $name): string
{
    return 'Hello, ' . ($name ?? 'guest');
}

echo greet('Ada'), PHP_EOL;
echo greet(null), PHP_EOL;
echo (new ReflectionFunction('greet'))->getParameters()[0]->getType(), PHP_EOL;

try {
    greet();
} catch (ArgumentCountError $e) {
    echo get_class($e), PHP_EOL;
}
// Output:
// Hello, Ada
// Hello, guest
// ?string
// ArgumentCountError
```

Expected behavior: Greets Ada and, for null, a guest; reflection shows the type ?string; calling without the argument throws ArgumentCountError.

Evidence: `php-manual-type-declarations`.

#### `type-union`: Union types

Show an int|string parameter branching on the type it received, and a float rejected under strict_types.

```php
<?php
declare(strict_types=1);

function formatId(int|string $id): string
{
    return is_int($id) ? sprintf('#%05d', $id) : strtoupper($id);
}

echo formatId(42), PHP_EOL;
echo formatId('ab-1'), PHP_EOL;

try {
    formatId(1.5);
} catch (TypeError $e) {
    echo get_class($e), PHP_EOL;
}
// Output:
// #00042
// AB-1
// TypeError
```

Expected behavior: Formats the int 42 as #00042 and upper-cases the string; with strict_types a float matches neither member and throws TypeError.

Evidence: `php-manual-type-declarations`.

#### `type-intersection`: Intersection types

Show a Countable&Traversable parameter that accepts an ArrayObject and rejects a generator, which is Traversable but not Countable.

```php
<?php
declare(strict_types=1);

function summarize(Countable&Traversable $items): string
{
    $parts = [];
    foreach ($items as $item) {
        $parts[] = $item;
    }
    return count($items) . ': ' . implode(',', $parts);
}

function numbers(): Generator
{
    yield 1;
}

echo summarize(new ArrayObject([1, 2, 3])), PHP_EOL;

try {
    summarize(numbers());
} catch (TypeError $e) {
    echo get_class($e), PHP_EOL;
}
// Output:
// 3: 1,2,3
// TypeError
```

Expected behavior: An ArrayObject satisfies both members and is counted and iterated; a Generator satisfies only Traversable, so the call throws TypeError.

Evidence: `php-manual-type-declarations`.

#### `type-dnf`: Disjunctive normal form (DNF) types

Show a DNF type, (HasId&HasName)|string|null, accepting an object that implements both interfaces, a string, or null.

```php
<?php
declare(strict_types=1);

interface HasId
{
    public function id(): int;
}

interface HasName
{
    public function name(): string;
}

final class User implements HasId, HasName
{
    public function id(): int
    {
        return 7;
    }

    public function name(): string
    {
        return 'ada';
    }
}

function label((HasId&HasName)|string|null $subject): string
{
    if ($subject === null) {
        return 'nobody';
    }
    if (is_string($subject)) {
        return $subject;
    }
    return $subject->id() . ':' . $subject->name();
}

echo label(new User()), PHP_EOL;
echo label('guest'), PHP_EOL;
echo label(null), PHP_EOL;
// Output:
// 7:ada
// guest
// nobody
```

Expected behavior: Labels the User through both interfaces, returns the string as it is, and handles null.

Evidence: `php-manual-type-declarations`.

#### `semantic-type-juggling`: Type juggling and casts

Show coercion without strict_types: numeric strings in arithmetic and parameters, casts, and union coercion. Traps: the string "0" is false, an (int) cast of a string never throws, and a float with a fraction passed to int is deprecated.

```php
<?php
// No strict_types: scalar values are coerced where possible.

function double(int $n): int
{
    return $n * 2;
}

var_dump(double('21'));
var_dump('5' + 3);
var_dump('1.5' + 1);
var_dump((bool) '0');
var_dump((bool) '0.0');
var_dump((int) '12abc');
var_dump(double(1.5));

try {
    double('abc');
} catch (TypeError $e) {
    echo get_class($e), PHP_EOL;
}

function kind(int|float $n): string
{
    return get_debug_type($n);
}

echo kind('42'), ' ', kind('42.0'), PHP_EOL;
// Output:
// int(42)
// int(8)
// float(2.5)
// bool(false)
// bool(true)
// int(12)
// Deprecated: Implicit conversion from float 1.5 to int loses precision
// int(2)
// TypeError
// int float
```

Expected behavior: The numeric string "21" is accepted for int; "0" casts to false while "0.0" casts to true; the (int) cast takes the leading digits of "12abc" silently; passing 1.5 to an int parameter is deprecated and truncates to 1; a non-numeric string throws TypeError; for int|float, "42" becomes int and "42.0" float.

Evidence: `php-manual-type-juggling`.

#### `feature-strict-types`: Strict typing (declare(strict_types=1))

Show strict_types: an int is still accepted for float, but a numeric string for int throws TypeError, and return values are checked too.

```php
<?php
declare(strict_types=1);

function half(float $n): float
{
    return $n / 2;
}

function double(int $n): int
{
    return $n * 2;
}

function badReturn(): int
{
    return '1';
}

echo half(3), PHP_EOL;

try {
    double('21');
} catch (TypeError $e) {
    echo 'TypeError: a string is not an int here', PHP_EOL;
}

echo double((int) '21'), PHP_EOL;

try {
    badReturn();
} catch (TypeError $e) {
    echo 'TypeError from the return value', PHP_EOL;
}
// Output:
// 1.5
// TypeError: a string is not an int here
// 42
// TypeError from the return value
```

Expected behavior: half(3) accepts the int for a float; double('21') throws TypeError until the string is cast explicitly; returning '1' from an int function throws TypeError.

Evidence: `php-manual-type-declarations`.

#### `semantic-numeric-strings`: Numeric strings and string-to-number comparison

Show numeric-string comparison and arithmetic. Traps: "10" == "1e1" is true, 0 == "a" is false since PHP 8.0, a leading-numeric string warns, and a non-numeric string throws.

```php
<?php
// No strict_types: this example is about string-to-number conversion.

var_dump('10' == '1e1');
var_dump(100 == '1e2');
var_dump('1' == '01');
var_dump(0 == 'a');
var_dump('42 ' == 42);
var_dump(is_numeric('42 '));

var_dump('10 apples' + 5);

try {
    var_dump('apples' + 5);
} catch (TypeError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// bool(true)
// bool(true)
// bool(true)
// bool(false)
// bool(true)
// bool(true)
// Warning: A non-numeric value encountered
// int(15)
// Unsupported operand types: string + int
```

Expected behavior: Numeric strings compare numerically, so "10" equals "1e1" and "1" equals "01"; 0 and "a" compare as strings and differ; trailing whitespace is allowed; the leading-numeric "10 apples" is used as 10 with a warning; the non-numeric "apples" throws TypeError.

Evidence: `php-manual-numeric-strings`.

#### `semantic-integer-float-limits`: Integer and float limits

Show integer overflow to float, inexact decimal fractions, division results, and truncating casts. Trap: 0.1 + 0.2 == 0.3 is false.

```php
<?php
declare(strict_types=1);

var_dump(PHP_INT_MAX);
var_dump(PHP_INT_MAX + 1);
var_dump(0.1 + 0.2 == 0.3);
var_dump(abs((0.1 + 0.2) - 0.3) < PHP_FLOAT_EPSILON);
var_dump(7 / 2);
var_dump(intdiv(7, 2));
var_dump((int) -3.9);
// Output:
// int(9223372036854775807)
// float(9.223372036854776E+18)
// bool(false)
// bool(true)
// float(3.5)
// int(3)
// int(-3)
```

Expected behavior: On a 64-bit build PHP_INT_MAX + 1 overflows to a float; 0.1 + 0.2 is not exactly 0.3 but is within PHP_FLOAT_EPSILON of it; / gives a float, intdiv() an int, and the (int) cast rounds toward zero.

Evidence: `php-manual-integer`, `php-manual-float`.

#### `feature-typed-class-constants`: Typed class constants

Show typed constants on an interface and a class, and reading a constant's declared type through reflection.

```php
<?php
declare(strict_types=1);

interface HasVersion
{
    const string VERSION = '1.0';
}

final class Api implements HasVersion
{
    const int TIMEOUT = 30;
}

echo Api::VERSION, ' ', Api::TIMEOUT, PHP_EOL;
echo (new ReflectionClassConstant(Api::class, 'TIMEOUT'))->getType(), PHP_EOL;
echo (new ReflectionClassConstant(Api::class, 'VERSION'))->getType(), PHP_EOL;
// Output:
// 1.0 30
// int
// string
```

Expected behavior: Reads the interface constant through the class and the class's own constant, and reflection reports their declared types int and string.

Evidence: `php-manual-class-constants`.

### Batch 2: variables, expressions, arrays, and strings

#### `semantic-variable-scope`: Variable scope, global, and $GLOBALS

Show that a function does not see global variables unless it imports them with global or reads $GLOBALS. Trap: an outer variable used inside a function is undefined there.

```php
<?php
declare(strict_types=1);

$count = 10;

function withoutGlobal(): void
{
    var_dump(isset($count));
}

function withGlobal(): void
{
    global $count;
    $count++;
}

function withGlobalsArray(): int
{
    return $GLOBALS['count'] * 2;
}

withoutGlobal();
withGlobal();
echo $count, PHP_EOL;
echo withGlobalsArray(), PHP_EOL;
// Output:
// bool(false)
// 11
// 22
```

Expected behavior: Inside withoutGlobal() $count is not set; global $count binds the global, so incrementing it changes it to 11; $GLOBALS reads it directly.

Evidence: `php-manual-variable-scope`.

#### `feature-references`: References (&)

Show assignment by reference, passing by reference, and that a reference is an alias, not a pointer: unset removes only the name. Trap: references inside an array survive a by-value copy.

```php
<?php
declare(strict_types=1);

$a = 1;
$b = &$a;
$b = 2;
echo $a, PHP_EOL;

function addOne(int &$n): void
{
    $n++;
}

addOne($a);
echo $b, PHP_EOL;

unset($b);
echo $a, PHP_EOL;

$array = [1];
$alias = &$array[0];
$copy = $array;
$copy[0] = 99;
echo $array[0], PHP_EOL;
// Output:
// 2
// 3
// 3
// 99
```

Expected behavior: Writing through $b changes $a; addOne() modifies the caller's variable; unset($b) removes the alias but keeps the value; because element 0 is a reference, writing to the copied array changes the original too.

Evidence: `php-manual-references-whatare`, `php-manual-references-whatdo`.

#### `semantic-copy-on-write`: Value semantics and shared containers

Show value semantics: assigning an array copies it, while assigning an object copies the identifier, so both variables use the same object until it is cloned.

```php
<?php
declare(strict_types=1);

$list = [1, 2];
$other = $list;
$other[] = 3;
echo count($list), ' ', count($other), PHP_EOL;

$object = new ArrayObject([1, 2]);
$same = $object;
$same[] = 3;
echo count($object), PHP_EOL;

$independent = clone $object;
$independent[] = 4;
echo count($object), ' ', count($independent), PHP_EOL;
// Output:
// 2 3
// 3
// 3 4
```

Expected behavior: Appending to the copied array leaves the original with 2 elements; appending through the second object variable changes the one shared object; a clone is independent.

Evidence: `php-manual-array`, `php-manual-object-references`.

#### `feature-static-variables`: Static variables

Show a static variable keeping its value between calls while staying local to the function.

```php
<?php
declare(strict_types=1);

function nextId(): int
{
    static $id = 0;
    return ++$id;
}

echo nextId(), nextId(), nextId(), PHP_EOL;
var_dump(isset($id));
// Output:
// 123
// bool(false)
```

Expected behavior: Each call increments the same static $id, giving 1, 2, 3; outside the function no $id exists.

Evidence: `php-manual-variable-scope`.

#### `semantic-equality-identity`: Equality (==) and identity (===)

Compare == and ===. Traps: "1e1" == "10", null == false, and arrays with the same pairs in a different order are == but not ===.

```php
<?php
// No strict_types: this example is about loose comparison.

var_dump(1 == '1');
var_dump(1 === '1');
var_dump('1e1' == '10');
var_dump(null == false);
var_dump(null === false);
var_dump(['a' => 1, 'b' => 2] == ['b' => 2, 'a' => 1]);
var_dump(['a' => 1, 'b' => 2] === ['b' => 2, 'a' => 1]);
// Output:
// bool(true)
// bool(false)
// bool(true)
// bool(true)
// bool(false)
// bool(true)
// bool(false)
```

Expected behavior: == converts types before comparing, so 1 equals '1', '1e1' equals '10', and null equals false; === also compares types, and for arrays the order of the pairs.

Evidence: `php-manual-comparison`.

#### `syntax-spaceship`: Spaceship operator (<=>)

Use <=> as a sort comparator, including comparing arrays element by element for a two-key sort.

```php
<?php
declare(strict_types=1);

var_dump(1 <=> 2, 2 <=> 2, 3 <=> 2);

$people = [['Lee', 30], ['Ada', 36], ['Bo', 30]];
usort($people, fn(array $a, array $b): int => [$a[1], $a[0]] <=> [$b[1], $b[0]]);
foreach ($people as [$name, $age]) {
    echo "$name $age", PHP_EOL;
}
// Output:
// int(-1)
// int(0)
// int(1)
// Bo 30
// Lee 30
// Ada 36
```

Expected behavior: <=> returns -1, 0, or 1; comparing [age, name] arrays sorts by age, then by name.

Evidence: `php-manual-comparison`.

#### `syntax-null-coalescing`: Null coalescing (?? and ??=)

Show ?? giving a default for a missing key without a warning, and ??= assigning only when the value is null or unset. Trap: ?? keeps falsy values such as 0 and '', unlike ?:.

```php
<?php
declare(strict_types=1);

$query = ['page' => '0'];

echo $query['sort'] ?? 'name', PHP_EOL;
echo $query['page'] ?? '1', PHP_EOL;
echo $query['page'] ?: '1', PHP_EOL;

$config = ['retries' => null];
$config['retries'] ??= 3;
$config['timeout'] ??= 30;
echo $config['retries'], ' ', $config['timeout'], PHP_EOL;
// Output:
// name
// 0
// 1
// 3 30
```

Expected behavior: The missing sort key falls back to name with no warning; ?? keeps the existing '0' while ?: replaces it because '0' is falsy; ??= fills the null and the missing keys.

Evidence: `php-manual-comparison`, `php-manual-assignment`.

#### `syntax-nullsafe`: Nullsafe operator (?->)

Show ?-> returning null for a null object and skipping the rest of the chain. Trap: without it, reading a property of null only warns, while calling a method on null throws Error.

```php
<?php
declare(strict_types=1);

final class Address
{
    public function __construct(public string $city)
    {
    }

    public function label(): string
    {
        return strtoupper($this->city);
    }
}

final class Customer
{
    public function __construct(public ?Address $address)
    {
    }
}

$known = new Customer(new Address('Oslo'));
$unknown = new Customer(null);

var_dump($known->address?->label());
var_dump($unknown->address?->label());

var_dump($unknown->address->city);

try {
    $unknown->address->label();
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// string(4) "OSLO"
// NULL
// Warning: Attempt to read property "city" on null
// NULL
// Call to a member function label() on null
```

Expected behavior: ?-> calls label() when there is an address and gives null when there is none; with plain ->, reading a property of null warns and gives null, and calling a method on null throws Error.

Evidence: `php-manual-classes-basics`.

#### `feature-match`: match expression

Show match returning a value, sharing an arm, and match (true) for ranges. Traps: comparison is ===, so the string '1' does not match 1, and an unmatched value throws.

```php
<?php
declare(strict_types=1);

function httpClass(int $status): string
{
    return match (true) {
        $status >= 500 => 'server error',
        $status >= 400 => 'client error',
        $status >= 200 && $status < 300 => 'success',
        default => 'other',
    };
}

echo httpClass(404), PHP_EOL;
echo httpClass(204), PHP_EOL;

$day = 'sat';
echo match ($day) {
    'sat', 'sun' => 'weekend',
    default => 'weekday',
}, PHP_EOL;

try {
    echo match ('1') {
        1 => 'one',
    };
} catch (UnhandledMatchError $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// client error
// success
// weekend
// Unhandled match case '1'
```

Expected behavior: match (true) picks the first true condition; 'sat' and 'sun' share an arm; the string '1' is not identical to the int 1, and with no default the match throws UnhandledMatchError.

Evidence: `php-manual-match`.

#### `syntax-pipe-operator`: Pipe operator (\|>)

Chain calls left to right with |>, using first-class callables and a parenthesized arrow function.

```php
<?php
declare(strict_types=1);

$slug = '  Hello World  '
    |> trim(...)
    |> strtolower(...)
    |> (fn(string $s): string => str_replace(' ', '-', $s));

echo $slug, PHP_EOL;
echo 'abc' |> strlen(...), PHP_EOL;
// Output:
// hello-world
// 3
```

Expected behavior: Each step receives the previous result: the string is trimmed, lower-cased, and its space replaced, giving hello-world; 'abc' |> strlen(...) is 3.

Evidence: `php-manual-functional-operators`.

#### `syntax-spread-unpacking`: Spread and argument unpacking (...)

Show ... spreading arrays into an array literal and into a call. Trap: with string keys, later keys overwrite earlier ones and the keys become named arguments.

```php
<?php
declare(strict_types=1);

$base = [1, 2];
$more = [0, ...$base, 3];
echo implode(',', $more), PHP_EOL;

$defaults = ['color' => 'red', 'size' => 'M'];
$chosen = ['size' => 'L'];
$merged = [...$defaults, ...$chosen];
echo $merged['color'], ' ', $merged['size'], PHP_EOL;

function box(int $width, int $height): string
{
    return "{$width}x{$height}";
}

echo box(...[3, 4]), PHP_EOL;
echo box(...['height' => 2, 'width' => 5]), PHP_EOL;
// Output:
// 0,1,2,3
// red L
// 3x4
// 5x2
```

Expected behavior: Integer-keyed arrays are expanded in place; the later 'size' key overwrites the default; a list unpacks into positional arguments and a string-keyed array into named arguments.

Evidence: `php-manual-array`, `php-manual-function-arguments`.

#### `syntax-destructuring`: Array destructuring ([] and list())

Show destructuring by position, by key, with a skipped element, in foreach, and swapping two variables.

```php
<?php
declare(strict_types=1);

[$first, , $third] = ['a', 'b', 'c'];
echo $first, $third, PHP_EOL;

['id' => $id, 'name' => $name] = ['name' => 'Ada', 'id' => 7];
echo "$id $name", PHP_EOL;

foreach ([[1, 'one'], [2, 'two']] as [$number, $word]) {
    echo "$number=$word", PHP_EOL;
}

$x = 1;
$y = 2;
[$x, $y] = [$y, $x];
echo $x, $y, PHP_EOL;
// Output:
// ac
// 7 Ada
// 1=one
// 2=two
// 21
```

Expected behavior: Positions 0 and 2 are taken and position 1 skipped; keys are matched by name, in any order; each pair is unpacked in foreach; the swap exchanges the values.

Evidence: `php-manual-array`, `php-manual-foreach`.

#### `semantic-foreach-by-reference`: foreach by value and by reference

Show modifying an array with foreach by reference. Trap: without unset(), the loop variable still references the last element, and a later by-value loop overwrites it.

```php
<?php
declare(strict_types=1);

$numbers = [1, 2, 3];
foreach ($numbers as &$n) {
    $n *= 10;
}
echo implode(',', $numbers), PHP_EOL;

// $n still references $numbers[2].
foreach ($numbers as $n) {
}
echo implode(',', $numbers), PHP_EOL;

$fixed = [1, 2, 3];
foreach ($fixed as &$m) {
    $m *= 10;
}
unset($m);
foreach ($fixed as $m) {
}
echo implode(',', $fixed), PHP_EOL;
// Output:
// 10,20,30
// 10,20,20
// 10,20,30
```

Expected behavior: The by-reference loop multiplies each element; the next by-value loop writes each element into $n, which is still the last element, so it ends as 20; after unset($m) the same loops leave the array intact.

Evidence: `php-manual-foreach`.

#### `semantic-array-key-coercion`: Array key coercion

Show how keys are cast. Traps: "8" and 8 are the same key but "08" is not, true is key 1, a float key is truncated (deprecated when it has a fraction), and null as a key is deprecated in PHP 8.5.

```php
<?php
// No strict_types: this example is about key conversion.

$a = [];
$a['8'] = 'string eight';
$a[8] = 'int eight';
$a['08'] = 'zero eight';
$a[true] = 'true';
$a[1.7] = 'float';
$a[null] = 'null';
var_dump($a);
// Output:
// Deprecated: Implicit conversion from float 1.7 to int loses precision
// Deprecated: Using null as an array offset is deprecated, use an empty string instead
// array(4) {
//   [8]=>
//   string(9) "int eight"
//   ["08"]=>
//   string(10) "zero eight"
//   [1]=>
//   string(5) "float"
//   [""]=>
//   string(4) "null"
// }
```

Expected behavior: "8" becomes the int key 8 and is overwritten by 8; "08" stays a string; true and 1.7 both become key 1, so the float's value replaces true's, with a deprecation for the lost fraction; null becomes "" with a PHP 8.5 deprecation.

Evidence: `php-manual-array`.

#### `feature-string-interpolation`: String interpolation

Show simple and braced interpolation in double quotes, and that single quotes do not interpolate.

```php
<?php
declare(strict_types=1);

$name = 'Ada';
$user = new stdClass();
$user->role = 'admin';
$order = ['id' => 42];

echo "Hi $name, you are $user->role", PHP_EOL;
echo "Order {$order['id']} for {$name}s", PHP_EOL;
echo 'Hi $name', PHP_EOL;
// Output:
// Hi Ada, you are admin
// Order 42 for Adas
// Hi $name
```

Expected behavior: Double quotes expand $name and $user->role; braces delimit an array element and a name followed by letters; single quotes print the text as written.

Evidence: `php-manual-string`.

#### `syntax-heredoc-nowdoc`: Heredoc and nowdoc

Show a heredoc that interpolates and removes the closing marker's indentation, and a nowdoc that does not interpolate.

```php
<?php
declare(strict_types=1);

$name = 'Ada';

echo <<<TEXT
    Hello, $name.
      Indented one level.
    TEXT;
echo PHP_EOL;

echo <<<'RAW'
    Hello, $name.
    RAW;
echo PHP_EOL;
// Output:
// Hello, Ada.
//   Indented one level.
// Hello, $name.
```

Expected behavior: The heredoc expands $name and drops the four spaces of the closing marker's indentation from each line, keeping the extra two; the nowdoc prints $name literally.

Evidence: `php-manual-string`.

#### `concept-bytes-vs-multibyte`: Strings are bytes, not characters

Show that strlen() and substr() count bytes while mb_strlen() and mb_substr() count characters. Trap: substr() can cut a UTF-8 character in half.

```php
<?php
declare(strict_types=1);

$word = 'café';
echo strlen($word), PHP_EOL;
echo mb_strlen($word, 'UTF-8'), PHP_EOL;
echo bin2hex(substr($word, 0, 4)), PHP_EOL;
echo mb_substr($word, 0, 4, 'UTF-8'), PHP_EOL;

$combined = "e\u{0301}";
echo strlen($combined), ' ', mb_strlen($combined, 'UTF-8'), PHP_EOL;
// Output:
// 5
// 4
// 636166c3
// café
// 3 2
```

Expected behavior: The é takes two bytes, so strlen() is 5 and mb_strlen() 4; substr() to 4 bytes keeps only the first byte of é (c3); mb_substr() keeps whole characters; e plus a combining accent is 3 bytes and 2 code points.

Evidence: `php-manual-string`.

### Batch 3: functions, classes, and objects

#### `feature-named-arguments`: Named arguments

Show named arguments skipping optional parameters and following positional ones. Traps: an unknown name and a parameter given twice throw Error.

```php
<?php
declare(strict_types=1);

function connect(string $host, int $port = 80, bool $tls = false): string
{
    return ($tls ? 'tls' : 'tcp') . "://$host:$port";
}

echo connect('example.test', tls: true), PHP_EOL;
echo connect(port: 8080, host: 'localhost'), PHP_EOL;

try {
    connect('example.test', secure: true);
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}

try {
    connect('example.test', host: 'other.test');
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// tls://example.test:80
// tcp://localhost:8080
// Unknown named parameter $secure
// Named parameter $host overwrites previous argument
```

Expected behavior: tls: true skips the port and keeps its default; named arguments may come in any order; an unknown name and a second value for $host both throw Error.

Evidence: `php-manual-function-arguments`.

#### `feature-default-variadic-parameters`: Default and variadic parameters

Show a default value and a variadic parameter collecting the remaining arguments. Trap: passing null does not use the default.

```php
<?php
declare(strict_types=1);

function tag(string $name, ?string $class = 'box', string ...$children): string
{
    $attribute = $class === null ? '' : " class=\"$class\"";
    return "<$name$attribute>" . implode('', $children) . "</$name>";
}

echo tag('div'), PHP_EOL;
echo tag('div', null), PHP_EOL;
echo tag('ul', 'list', '<li>a</li>', '<li>b</li>'), PHP_EOL;
// Output:
// <div class="box"></div>
// <div></div>
// <ul class="list"><li>a</li><li>b</li></ul>
```

Expected behavior: The omitted $class uses the default box; an explicit null is passed as null, so no class is written; the extra arguments are collected into $children.

Evidence: `php-manual-function-arguments`.

#### `feature-closures`: Anonymous functions (closures)

Show a closure capturing an outer variable with use. Trap: use copies the value when the closure is created, so later changes are not seen unless it is captured by reference.

```php
<?php
declare(strict_types=1);

$rate = 2;
$byValue = function (int $n) use ($rate): int {
    return $n * $rate;
};
$byReference = function (int $n) use (&$rate): int {
    return $n * $rate;
};

$rate = 10;
echo $byValue(3), PHP_EOL;
echo $byReference(3), PHP_EOL;

$counter = 0;
$increment = function () use (&$counter): void {
    $counter++;
};
$increment();
$increment();
echo $counter, PHP_EOL;
echo get_class($byValue), PHP_EOL;
// Output:
// 6
// 30
// 2
// Closure
```

Expected behavior: The by-value closure keeps the rate 2 it captured; the by-reference closure sees the later 10; a by-reference capture lets the closure change $counter; a closure is a Closure object.

Evidence: `php-manual-anonymous-functions`.

#### `feature-arrow-functions`: Arrow functions (fn)

Show arrow functions capturing outer variables automatically. Trap: the capture is by value, so assigning inside the arrow function does not change the outer variable.

```php
<?php
declare(strict_types=1);

$factor = 3;
$triple = fn(int $n): int => $n * $factor;
echo implode(',', array_map($triple, [1, 2, 3])), PHP_EOL;

$total = 0;
$add = fn(int $n): int => $total += $n;
echo $add(5), PHP_EOL;
echo $total, PHP_EOL;

$adder = fn(int $x): Closure => fn(int $y): int => $x + $y;
echo $adder(2)(40), PHP_EOL;
// Output:
// 3,6,9
// 5
// 0
// 42
```

Expected behavior: $factor is captured without use; inside $add the assignment changes only the captured copy, so the outer $total stays 0; a nested arrow function captures $x from the outer one.

Evidence: `php-manual-arrow-functions`.

#### `syntax-first-class-callable`: First-class callable syntax (f(...))

Show f(...) creating a Closure from a function and from a private method. Trap: the closure keeps the scope where it was created, so it can call a private method that a string or array callable could not.

```php
<?php
declare(strict_types=1);

final class Formatter
{
    public function exposed(): Closure
    {
        return $this->shout(...);
    }

    private function shout(string $text): string
    {
        return strtoupper($text) . '!';
    }
}

$length = strlen(...);
echo get_class($length), ' ', $length('four'), PHP_EOL;

$shout = (new Formatter())->exposed();
echo $shout('hi'), PHP_EOL;

var_dump(is_callable([new Formatter(), 'shout']));
// Output:
// Closure 4
// HI!
// bool(false)
```

Expected behavior: strlen(...) is a Closure; the closure created inside the class can call the private shout() from outside; the array callable for the same method is not callable from outside the class.

Evidence: `php-manual-first-class-callable`.

#### `semantic-closure-binding`: Closure binding and static closures

Show Closure::bind() giving a closure a new $this and class scope to read a private property. Trap: binding an object to a static closure fails, with a warning that says it will be an error in PHP 9.

```php
<?php
declare(strict_types=1);

final class Account
{
    private int $balance = 100;
}

$peek = function (): int {
    return $this->balance;
};

$bound = Closure::bind($peek, new Account(), Account::class);
echo $bound(), PHP_EOL;

$static = static fn(): int => 1;
var_dump(Closure::bind($static, new Account()));
// Output:
// 100
// Warning: Cannot bind an instance to a static closure, this will be an error in PHP 9
// NULL
```

Expected behavior: Bound to an Account in Account's scope, the closure reads the private balance; binding an object to a static closure warns that this will be an error in PHP 9 and returns null.

Evidence: `php-manual-closure-bind`, `php-manual-anonymous-functions`.

#### `feature-constructor-promotion`: Constructor property promotion

Show constructor promotion declaring and assigning properties, including a readonly one and a default.

```php
<?php
declare(strict_types=1);

final class Money
{
    public function __construct(
        public readonly int $amount,
        private string $currency = 'EUR',
    ) {
    }

    public function format(): string
    {
        return "$this->amount $this->currency";
    }
}

$price = new Money(25);
echo $price->format(), PHP_EOL;
echo implode(',', array_keys(get_object_vars($price))), PHP_EOL;
// Output:
// 25 EUR
// amount
```

Expected behavior: Both promoted parameters become properties assigned from the arguments, with currency taking its default; from outside the class only the public amount is visible.

Evidence: `php-manual-constructors`.

#### `semantic-visibility`: Visibility (public, protected, private)

Show public, protected, and private access. Trap: visibility is per class, not per object, so an object can read another instance's private property.

```php
<?php
declare(strict_types=1);

class Wallet
{
    public string $owner = 'Ada';
    protected int $limit = 50;
    private int $balance;

    public function __construct(int $balance)
    {
        $this->balance = $balance;
    }

    public function richerThan(Wallet $other): bool
    {
        return $this->balance > $other->balance;
    }
}

final class GoldWallet extends Wallet
{
    public function limit(): int
    {
        return $this->limit * 10;
    }
}

$a = new Wallet(30);
echo $a->owner, PHP_EOL;
var_dump($a->richerThan(new Wallet(20)));
echo (new GoldWallet(5))->limit(), PHP_EOL;

try {
    echo $a->balance;
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// Ada
// bool(true)
// 500
// Cannot access private property Wallet::$balance
```

Expected behavior: The public owner is readable anywhere; richerThan() reads the other Wallet's private balance; the child class uses the protected limit; reading the private balance from outside throws Error.

Evidence: `php-manual-visibility`.

#### `feature-asymmetric-visibility`: Asymmetric property visibility

Show a property that is public to read but private to write.

```php
<?php
declare(strict_types=1);

final class Article
{
    public function __construct(public private(set) string $title)
    {
    }

    public function rename(string $title): void
    {
        $this->title = $title;
    }
}

$article = new Article('Draft');
$article->rename('Final');
echo $article->title, PHP_EOL;

try {
    $article->title = 'Hacked';
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// Final
// Cannot modify private(set) property Article::$title from global scope
```

Expected behavior: Code outside the class can read the title, and the class's own method can change it, but writing it from outside throws Error.

Evidence: `php-manual-visibility`.

#### `feature-property-hooks`: Property hooks

Show a set hook that validates and normalizes a value, and a virtual property computed by a get hook.

```php
<?php
declare(strict_types=1);

final class User
{
    public string $email {
        set(string $value) {
            if (!str_contains($value, '@')) {
                throw new InvalidArgumentException('invalid email');
            }
            $this->email = strtolower($value);
        }
    }

    public string $domain {
        get => substr($this->email, strpos($this->email, '@') + 1);
    }
}

$user = new User();
$user->email = 'Ada@Example.TEST';
echo $user->email, PHP_EOL;
echo $user->domain, PHP_EOL;

try {
    $user->email = 'nobody';
} catch (InvalidArgumentException $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// ada@example.test
// example.test
// invalid email
```

Expected behavior: Assigning the email runs the set hook, which lower-cases it; the virtual domain property has no storage and is computed on read; an invalid address is rejected by the hook.

Evidence: `php-manual-property-hooks`.

#### `feature-readonly`: Readonly properties and classes

Show a readonly property initialized once. Trap: any later write, even from inside the class, throws Error (the exceptions are writes to a fresh copy: reinitializing it in \_\_clone() since PHP 8.3, and clone($obj, ['id' => $id]) since PHP 8.5); an object inside a readonly property can still change.

```php
<?php
declare(strict_types=1);

final class Order
{
    public function __construct(
        public readonly int $id,
        public readonly ArrayObject $lines,
    ) {
    }

    public function renumber(int $id): void
    {
        $this->id = $id;
    }
}

$order = new Order(1, new ArrayObject());

try {
    $order->renumber(2);
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}

$order->lines[] = 'book';
echo $order->id, ' ', count($order->lines), PHP_EOL;
// Output:
// Cannot modify readonly property Order::$id
// 1 1
```

Expected behavior: Changing the initialized id, even inside the class, throws Error; the ArrayObject held by the readonly lines property can still be modified.

Evidence: `php-manual-properties`, `php-manual-cloning`.

#### `semantic-late-static-binding`: Static members and late static binding

Show self:: naming the class where code is written and static:: the class that was called, in a factory method.

```php
<?php
declare(strict_types=1);

class Model
{
    public static function createSelf(): static
    {
        return new self();
    }

    public static function create(): static
    {
        return new static();
    }

    public static function name(): string
    {
        return static::class . ' via ' . self::class;
    }
}

final class Post extends Model
{
}

echo get_class(Post::create()), PHP_EOL;
echo Post::name(), PHP_EOL;

try {
    Post::createSelf();
} catch (TypeError $e) {
    echo get_class($e), PHP_EOL;
}
// Output:
// Post
// Post via Model
// TypeError
```

Expected behavior: new static() in the inherited create() builds a Post; static::class is Post while self::class is Model; new self() builds a Model, which violates the static return type when called on Post, so it throws TypeError.

Evidence: `php-manual-late-static-binding`.

#### `feature-abstract-final`: Abstract and final

Show an abstract class with an abstract method implemented by a final class. Trap: an abstract class cannot be instantiated.

```php
<?php
declare(strict_types=1);

abstract class Shape
{
    abstract public function area(): float;

    final public function describe(): string
    {
        return static::class . ' ' . number_format($this->area(), 2);
    }
}

final class Circle extends Shape
{
    public function __construct(private float $radius)
    {
    }

    public function area(): float
    {
        return M_PI * $this->radius ** 2;
    }
}

echo (new Circle(1.0))->describe(), PHP_EOL;

try {
    new Shape();
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// Circle 3.14
// Cannot instantiate abstract class Shape
```

Expected behavior: Circle implements the abstract area() and inherits the final describe(); new Shape() throws Error because the class is abstract.

Evidence: `php-manual-abstract`.

#### `feature-interfaces`: Interfaces

Show a class implementing two interfaces, an interface constant, and an instanceof check.

```php
<?php
declare(strict_types=1);

interface Identifiable
{
    const PREFIX = 'id-';

    public function id(): string;
}

interface Describable
{
    public function describe(): string;
}

final class Product implements Identifiable, Describable
{
    public function __construct(private int $number)
    {
    }

    public function id(): string
    {
        return self::PREFIX . $this->number;
    }

    public function describe(): string
    {
        return 'Product ' . $this->id();
    }
}

$product = new Product(9);
echo $product->describe(), PHP_EOL;
var_dump($product instanceof Identifiable, $product instanceof Describable);
echo Identifiable::PREFIX, PHP_EOL;
// Output:
// Product id-9
// bool(true)
// bool(true)
// id-
```

Expected behavior: Product implements both interfaces and uses the interface's constant through self::; instanceof is true for each interface.

Evidence: `php-manual-interfaces`.

#### `feature-traits`: Traits

Show traits adding methods to a class, insteadof and as resolving a conflict. Trap: a method defined in the class wins over the trait's.

```php
<?php
declare(strict_types=1);

trait Greets
{
    public function hello(): string
    {
        return 'Hello from Greets';
    }

    public function name(): string
    {
        return 'trait';
    }
}

trait Waves
{
    public function hello(): string
    {
        return 'Hello from Waves';
    }
}

final class Robot
{
    use Greets, Waves {
        Greets::hello insteadof Waves;
        Waves::hello as wave;
    }

    public function name(): string
    {
        return 'class';
    }
}

$robot = new Robot();
echo $robot->hello(), PHP_EOL;
echo $robot->wave(), PHP_EOL;
echo $robot->name(), PHP_EOL;
// Output:
// Hello from Greets
// Hello from Waves
// class
```

Expected behavior: insteadof picks Greets::hello for hello() and as keeps Waves::hello as wave(); the class's own name() overrides the trait's.

Evidence: `php-manual-traits`.

#### `feature-enums`: Enumerations (enum)

Show a backed enum with a method, cases(), from(), and tryFrom(). Traps: cases are singletons compared with ===, and from() throws ValueError for an unknown value.

```php
<?php
declare(strict_types=1);

enum Status: string
{
    case Active = 'active';
    case Banned = 'banned';

    public function label(): string
    {
        return ucfirst($this->value);
    }
}

echo Status::from('active')->label(), PHP_EOL;
var_dump(Status::tryFrom('gone'));
var_dump(Status::from('banned') === Status::Banned);
echo implode(',', array_map(fn(Status $s): string => $s->name, Status::cases())), PHP_EOL;

try {
    Status::from('gone');
} catch (ValueError $e) {
    echo get_class($e), PHP_EOL;
}
// Output:
// Active
// NULL
// bool(true)
// Active,Banned
// ValueError
```

Expected behavior: from() maps a value to its case; tryFrom() gives null for an unknown value while from() throws ValueError; from() returns the same case object, so === is true; cases() lists the cases in order.

Evidence: `php-manual-enum-basics`, `php-manual-enum-backed`.

#### `feature-magic-methods`: Magic methods

Show magic methods PHP calls itself: \_\_get and \_\_set for inaccessible properties, \_\_call for unknown methods, \_\_toString, and \_\_invoke.

```php
<?php
declare(strict_types=1);

final class Bag
{
    private array $data = [];

    public function __get(string $name): mixed
    {
        return $this->data[$name] ?? null;
    }

    public function __set(string $name, mixed $value): void
    {
        $this->data[$name] = $value;
    }

    public function __call(string $method, array $arguments): string
    {
        return $method . '(' . implode(',', $arguments) . ')';
    }

    public function __toString(): string
    {
        return 'Bag with ' . count($this->data) . ' items';
    }

    public function __invoke(string $key): mixed
    {
        return $this->data[$key] ?? 'none';
    }
}

$bag = new Bag();
$bag->color = 'red';
echo $bag->color, PHP_EOL;
echo $bag->paint('wall', 'blue'), PHP_EOL;
echo $bag, PHP_EOL;
echo $bag('color'), PHP_EOL;
var_dump($bag instanceof Stringable);
// Output:
// red
// paint(wall,blue)
// Bag with 1 items
// red
// bool(true)
```

Expected behavior: Writing and reading the undeclared color go through \_\_set and \_\_get; the unknown method goes to \_\_call; echo uses \_\_toString, which also makes the class Stringable; calling the object runs \_\_invoke.

Evidence: `php-manual-magic-methods`.

#### `semantic-clone-and-compare`: Cloning and comparing objects

Show == and === on objects and a deep copy with \_\_clone. Trap: clone is shallow, so a nested object is shared unless \_\_clone copies it.

```php
<?php
declare(strict_types=1);

final class Point
{
    public function __construct(public int $x)
    {
    }
}

final class Line
{
    public function __construct(public Point $start)
    {
    }
}

final class DeepLine
{
    public function __construct(public Point $start)
    {
    }

    public function __clone()
    {
        $this->start = clone $this->start;
    }
}

var_dump(new Point(1) == new Point(1));
var_dump(new Point(1) === new Point(1));

$line = new Line(new Point(1));
$copy = clone $line;
$copy->start->x = 5;
echo $line->start->x, PHP_EOL;

$deep = new DeepLine(new Point(1));
$deepCopy = clone $deep;
$deepCopy->start->x = 5;
echo $deep->start->x, PHP_EOL;
// Output:
// bool(true)
// bool(false)
// 5
// 1
```

Expected behavior: Two Points with equal properties are == but not ===; the shallow clone of Line shares its Point, so changing the copy changes the original; DeepLine's \_\_clone copies the Point, so the original stays 1.

Evidence: `php-manual-cloning`, `php-manual-object-comparison`.

#### `feature-new-in-initializers`: new in initializers

Show new used in a parameter default and in a static variable initializer.

```php
<?php
declare(strict_types=1);

final class Clock
{
    public function __construct(public string $zone = 'UTC')
    {
    }
}

function stamp(string $event, Clock $clock = new Clock()): string
{
    return "$event@{$clock->zone}";
}

function sharedClock(): Clock
{
    static $clock = new Clock('Europe/Oslo');
    return $clock;
}

echo stamp('start'), PHP_EOL;
echo stamp('stop', new Clock('Asia/Tokyo')), PHP_EOL;
var_dump(sharedClock() === sharedClock());
// Output:
// start@UTC
// stop@Asia/Tokyo
// bool(true)
```

Expected behavior: The default Clock is created only when the argument is omitted; the static variable is initialized once, so both calls return the same object.

Evidence: `php-manual-constructors`.

#### `feature-override-attribute`: #[\Override]

Show #[\Override] on a method that overrides a parent method; PHP checks at compile time that the parent method exists.

```php
<?php
declare(strict_types=1);

class Base
{
    public function greet(): string
    {
        return 'base';
    }
}

final class Child extends Base
{
    #[\Override]
    public function greet(): string
    {
        return 'child';
    }
}

echo (new Child())->greet(), PHP_EOL;
$attributes = (new ReflectionMethod(Child::class, 'greet'))->getAttributes();
echo $attributes[0]->getName(), PHP_EOL;
// Output:
// child
// Override
```

Expected behavior: The marked method overrides Base::greet(), so the file compiles and runs; reflection shows the Override attribute. Misspelling the method name would be a compile-time error, which a runnable example cannot show.

Evidence: `php-manual-override`.

#### `feature-anonymous-classes`: Anonymous classes

Show an anonymous class taking a constructor argument and implementing an interface.

```php
<?php
declare(strict_types=1);

interface Logger
{
    public function log(string $message): string;
}

function run(Logger $logger): string
{
    return $logger->log('started');
}

$logger = new class('[app]') implements Logger {
    public function __construct(private string $prefix)
    {
    }

    public function log(string $message): string
    {
        return "$this->prefix $message";
    }
};

echo run($logger), PHP_EOL;
var_dump($logger instanceof Logger);
var_dump((new ReflectionClass($logger))->isAnonymous());
// Output:
// [app] started
// bool(true)
// bool(true)
```

Expected behavior: The one-off class receives its prefix through the constructor and satisfies the Logger type; reflection confirms the class is anonymous.

Evidence: `php-manual-anonymous-classes`.

### Batch 4: errors, iteration, fibers, attributes, namespaces, and execution

#### `type-throwable-hierarchy`: Throwable, Error, and Exception

Show Exception and Error as the two branches under Throwable. Trap: catch (Exception) does not catch an Error such as TypeError or DivisionByZeroError.

```php
<?php
declare(strict_types=1);

final class PaymentDeclined extends Exception
{
}

function classify(callable $action): string
{
    try {
        $action();
        return 'nothing thrown';
    } catch (Exception $e) {
        return 'Exception branch: ' . get_class($e);
    } catch (Error $e) {
        return 'Error branch: ' . get_class($e);
    }
}

echo classify(fn() => throw new PaymentDeclined()), PHP_EOL;
echo classify(fn() => intdiv(1, 0)), PHP_EOL;
echo classify(fn() => str_repeat('x', -1)), PHP_EOL;

var_dump(new TypeError() instanceof Exception);
var_dump(new TypeError() instanceof Throwable);
var_dump(new PaymentDeclined() instanceof Throwable);
// Output:
// Exception branch: PaymentDeclined
// Error branch: DivisionByZeroError
// Error branch: ValueError
// bool(false)
// bool(true)
// bool(true)
```

Expected behavior: The user exception lands in catch (Exception); DivisionByZeroError and ValueError skip it and land in catch (Error); TypeError is a Throwable but not an Exception.

Evidence: `php-manual-throwable-errors`.

#### `feature-exceptions`: throw, try, catch, and finally

Show try, a multi-class catch, and finally running on both paths. Trap: a return in finally replaces the result and discards the exception in flight.

```php
<?php
declare(strict_types=1);

function attempt(int $divisor): string
{
    try {
        return 'result ' . intdiv(10, $divisor);
    } catch (DivisionByZeroError | InvalidArgumentException $e) {
        return 'caught ' . get_class($e);
    } finally {
        echo "finally for $divisor", PHP_EOL;
    }
}

echo attempt(2), PHP_EOL;
echo attempt(0), PHP_EOL;

function swallow(): string
{
    try {
        throw new RuntimeException('lost');
    } finally {
        return 'finally wins';
    }
}

echo swallow(), PHP_EOL;
// Output:
// finally for 2
// result 5
// finally for 0
// caught DivisionByZeroError
// finally wins
```

Expected behavior: finally runs before each return value is printed, on the normal and the exception path; the multi-class catch handles DivisionByZeroError; in swallow() the return in finally discards the RuntimeException.

Evidence: `php-manual-try-catch`, `php-manual-finally`.

#### `semantic-engine-errors-in-8-0`: PHP 8.0 engine error reclassification

Show engine diagnostics as PHP 8 reports them: an undefined array key warns, while an undefined constant and writing a property of null throw Error.

```php
<?php
declare(strict_types=1);

$values = [];
echo $values['missing'] ?? 'default', PHP_EOL;
var_dump($values['missing']);

try {
    echo UNDEFINED_LIMIT;
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}

$nothing = null;
try {
    $nothing->name = 'x';
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// default
// Warning: Undefined array key "missing"
// NULL
// Undefined constant "UNDEFINED_LIMIT"
// Attempt to assign property "name" on null
```

Expected behavior: ?? avoids the diagnostic; reading the missing key directly warns and gives null; the undefined constant and the property write on null throw Error, where PHP 7.4 used the name as a string or warned.

Evidence: `php-manual-diagnostic-errors`.

#### `feature-generators`: Generators and yield from

Show a generator producing values lazily, getReturn(), and yield from. Traps: a generator cannot be rewound after it has run, and yield from keeps the inner generator's keys.

```php
<?php
declare(strict_types=1);

function countTo(int $limit): Generator
{
    for ($i = 1; $i <= $limit; $i++) {
        echo "making $i", PHP_EOL;
        yield $i;
    }
    return 'done';
}

$numbers = countTo(2);
foreach ($numbers as $n) {
    echo "got $n", PHP_EOL;
}
echo $numbers->getReturn(), PHP_EOL;

try {
    foreach ($numbers as $n) {
    }
} catch (Exception $e) {
    echo $e->getMessage(), PHP_EOL;
}

function inner(): Generator
{
    yield 1;
    yield 2;
}

function outer(): Generator
{
    yield 0;
    yield from inner();
    yield 3;
}

echo implode(',', iterator_to_array(outer(), false)), PHP_EOL;
echo implode(',', iterator_to_array(outer())), PHP_EOL;
// Output:
// making 1
// got 1
// making 2
// got 2
// done
// Cannot traverse an already closed generator
// 0,1,2,3
// 1,3
```

Expected behavior: Each value is made only when the loop asks for it; getReturn() gives the returned value; iterating the finished generator again throws; yield from delegates to inner(), and because inner()'s keys 0 and 1 repeat outer()'s, keeping keys loses values.

Evidence: `php-manual-generators-overview`, `php-manual-generators-syntax`.

#### `type-iterator-interfaces`: Traversable, Iterator, and IteratorAggregate

Show IteratorAggregate returning a generator so foreach can iterate an object. Trap: without these interfaces foreach iterates the object's visible properties.

```php
<?php
declare(strict_types=1);

final class Playlist implements IteratorAggregate
{
    public function __construct(private array $songs)
    {
    }

    public function getIterator(): Generator
    {
        foreach ($this->songs as $index => $song) {
            yield $index + 1 => $song;
        }
    }
}

foreach (new Playlist(['Intro', 'Outro']) as $number => $song) {
    echo "$number. $song", PHP_EOL;
}
var_dump(new Playlist([]) instanceof Traversable);

final class Settings
{
    public string $theme = 'dark';
    protected string $secret = 'hidden';
    public int $size = 12;
}

foreach (new Settings() as $name => $value) {
    echo "$name=$value", PHP_EOL;
}
// Output:
// 1. Intro
// 2. Outro
// bool(true)
// theme=dark
// size=12
```

Expected behavior: foreach uses the generator from getIterator(), so the playlist is numbered from 1; Playlist is Traversable; a plain object is iterated over its public properties, skipping the protected one.

Evidence: `php-manual-iteratoraggregate`, `php-manual-traversable`.

#### `feature-fibers`: Fibers

Show a fiber suspending from inside a nested function call and values passing both ways through start(), suspend(), and resume().

```php
<?php
declare(strict_types=1);

function askHost(string $question): string
{
    return Fiber::suspend($question);
}

$fiber = new Fiber(function (string $greeting): string {
    echo "fiber received $greeting", PHP_EOL;
    $answer = askHost('name?');
    echo "fiber received $answer", PHP_EOL;
    return 'finished';
});

$question = $fiber->start('hello');
echo "host received $question", PHP_EOL;
$fiber->resume('Ada');
echo $fiber->getReturn(), PHP_EOL;
var_dump($fiber->isTerminated());
// Output:
// fiber received hello
// host received name?
// fiber received Ada
// finished
// bool(true)
```

Expected behavior: start() passes hello in; Fiber::suspend() inside askHost() pauses the whole fiber and hands name? to the host; resume() sends Ada back as suspend()'s return value; the fiber then returns and terminates.

Evidence: `php-manual-fibers`.

#### `feature-attributes`: Attributes

Show a custom attribute read through Reflection. Trap: a user-defined attribute does nothing and is not validated until it is instantiated, so a wrong target fails only at newInstance().

```php
<?php
declare(strict_types=1);

#[Attribute(Attribute::TARGET_PROPERTY)]
final class Column
{
    public function __construct(public string $name, public bool $nullable = false)
    {
    }
}

#[Column('misplaced')]
final class User
{
    #[Column('user_name')]
    public string $name = '';

    #[Column('email', nullable: true)]
    public ?string $email = null;
}

foreach ((new ReflectionClass(User::class))->getProperties() as $property) {
    foreach ($property->getAttributes(Column::class) as $attribute) {
        $column = $attribute->newInstance();
        echo $property->getName(), ' -> ', $column->name, $column->nullable ? ' (nullable)' : '', PHP_EOL;
    }
}

$onClass = (new ReflectionClass(User::class))->getAttributes()[0];
echo $onClass->getName(), PHP_EOL;
try {
    $onClass->newInstance();
} catch (Error $e) {
    echo $e->getMessage(), PHP_EOL;
}
// Output:
// name -> user_name
// email -> email (nullable)
// Column
// Attribute "Column" cannot target class (allowed targets: property)
```

Expected behavior: Reflection reads each property's Column and newInstance() builds it with its arguments; the Column placed on the class is listed without complaint, and only instantiating it reports the invalid target.

Evidence: `php-manual-attributes-overview`.

#### `feature-namespaces`: Namespaces and use

Show namespaces in braced blocks, use with an alias, and name resolution. Traps: an unqualified function falls back to the global one, but an unqualified class does not.

```php
<?php
declare(strict_types=1);

namespace App\Util {
    function strlen(string $text): int
    {
        return -1;
    }

    final class Clock
    {
    }
}

namespace App {
    use App\Util\Clock;
    use App\Util\Clock as Timer;

    echo Util\strlen('abc'), ' ', \strlen('abc'), ' ', strlen('abcd'), PHP_EOL;
    echo Clock::class, ' ', Timer::class, PHP_EOL;
    echo \ArrayObject::class, PHP_EOL;

    try {
        new ArrayObject();
    } catch (\Error $e) {
        echo $e->getMessage(), PHP_EOL;
    }
}
// Output:
// -1 3 4
// App\Util\Clock App\Util\Clock
// ArrayObject
// Class "App\ArrayObject" not found
```

Expected behavior: Util\strlen is the namespaced function and \strlen the global one; the unqualified strlen() finds no App\strlen and falls back to the global function; both imported names resolve to App\Util\Clock; the unqualified ArrayObject class is looked up only as App\ArrayObject and is not found.

Evidence: `php-manual-namespaces-rules`, `php-manual-namespaces-fallback`, `php-manual-namespaces-importing`.

#### `feature-include-require`: include and require

Show require returning a value and sharing the caller's scope, require_once skipping a loaded file, and missing files. Trap: include of a missing file only warns and returns false, while require throws Error.

```php
<?php
declare(strict_types=1);

$file = sys_get_temp_dir() . '/oa-config.php';
file_put_contents($file, "<?php\n\$loads = (\$loads ?? 0) + 1;\nreturn ['debug' => true];\n");

$config = require $file;
var_dump($config['debug']);
echo $loads, PHP_EOL;

require_once $file;
echo $loads, PHP_EOL;

$missing = sys_get_temp_dir() . '/oa-missing.php';
var_dump(include $missing);

try {
    require $missing;
} catch (Error $e) {
    echo get_class($e), PHP_EOL;
}
unlink($file);
// Output:
// bool(true)
// 1
// 1
// Warning: include(/tmp/oa-missing.php): Failed to open stream: No such file or directory
// Warning: include(): Failed opening '/tmp/oa-missing.php' for inclusion (include_path='.:/usr/local/lib/php')
// bool(false)
// Warning: require(/tmp/oa-missing.php): Failed to open stream: No such file or directory
// Error
```

Expected behavior: The required file returns the array and sets $loads in the including scope; require_once skips the already loaded file; including the missing file warns twice and returns false; requiring it warns and throws Error.

Evidence: `php-manual-include`, `php-manual-require`.

#### `concept-sapi`: SAPIs: how PHP runs

Show what the command-line SAPI reports about itself: its name, no execution time limit, and $argv.

```php
<?php
declare(strict_types=1);

echo PHP_SAPI, PHP_EOL;
echo php_sapi_name(), PHP_EOL;
echo ini_get('max_execution_time'), PHP_EOL;
echo count($argv), PHP_EOL;
// Output:
// cli
// cli
// 0
// 1
```

Expected behavior: Run from the command line, PHP reports the cli SAPI, a max_execution_time of 0 (no limit), and $argv holding the script name.

Evidence: `php-manual-cli-differences`.

#### `concept-reference-counting-gc`: Reference counting and cycle collection

Show an object freed as soon as its last reference goes, and a reference cycle that survives unset() until the cycle collector runs.

```php
<?php
declare(strict_types=1);

final class Node
{
    public ?Node $other = null;

    public function __construct(public string $name)
    {
    }

    public function __destruct()
    {
        echo "freed $this->name", PHP_EOL;
    }
}

$single = new Node('single');
unset($single);
echo 'after unset of single', PHP_EOL;

$a = new Node('a');
$b = new Node('b');
$a->other = $b;
$b->other = $a;
unset($a, $b);
echo 'after unset of the cycle', PHP_EOL;

echo gc_collect_cycles(), ' collected', PHP_EOL;
// Output:
// freed single
// after unset of single
// after unset of the cycle
// freed a
// freed b
// 2 collected
```

Expected behavior: The single node's count drops to zero at unset(), so it is freed at once; the two nodes still point at each other after unset(), so they are freed only when gc_collect_cycles() runs, which reports 2 collected.

Evidence: `php-manual-gc-refcounting`, `php-manual-gc-collecting-cycles`.

## Calls made while drafting

- **One example per entity.** An entity with a trap gets one program that
  shows the ordinary use and then the trap, not two examples.
- **Relationships only where a page says so.** Candidate links that no
  fetched page states were dropped: mixed as a union, never versus void,
  `<=>` following the `==` rules, late static binding, and generators in
  `IteratorAggregate` (only user notes mention them). The readonly example
  names the `__clone()` exception the properties page states for 8.3 and
  the clone-with exception the cloning page states for 8.5; no relationship
  for either was added.
- **Facts that start later than both entities.** A relationship's versions
  are the snapshots where both entities are known, so a fact that starts
  later says so in its explanation (for example "Since PHP 8.1" for
  string-key unpacking).
- **Reference counting.** As in layer 1, the two reference-counting
  relationships name the manual page's PHP 5.3 origin instead of stating
  how PHP 7 and later store values, because no fetched page describes that.
  Please confirm the wording.
- **`#[\Override]` on methods.** The current manual lists properties (8.5)
  and class constants (8.6) too, so the relationship explanations speak of
  methods, which holds for every modeled version from 8.3.
- **Outputs from the run.** Three drafted outputs were wrong and were
  corrected to what PHP 8.5.14 printed: the float shown for
  `PHP_INT_MAX + 1`, a `var_dump` of `true`, and the static-closure binding
  message, which in 8.5 is one warning ending "this will be an error in
  PHP 9". Two examples were rewritten because they did not show what their
  purpose claimed (nullsafe and `concept-sapi`).
- **Pinned-image details in one output.** The include example's warning
  prints the image's include path, `.:/usr/local/lib/php`, and `/tmp` paths.
  It must be updated if the pinned image changes them.

## Decisions

| Batch | Items | Decision |
| --- | --- | --- |
| Relationships | 44 relationships | pending |
| Batch 1 | Types and values (16) | pending |
| Batch 2 | Variables, expressions, arrays, and strings (17) | pending |
| Batch 3 | Functions, classes, and objects (21) | pending |
| Batch 4 | Errors, iteration, fibers, attributes, namespaces, and execution (11) | pending |

## Not reviewed

- Behavior on PHP 8.0 to 8.4: only the PHP 8.5.14 image is pinned, so no
  example runs on an older version.
- The completeness of the relationships: they are the ones fetched pages
  state, not every dependency between the entities.
- Layer 1's entities and change records, reviewed in
  [php-knowledge-core-0.1.0.md](php-knowledge-core-0.1.0.md).
