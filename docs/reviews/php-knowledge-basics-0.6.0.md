# Review: PHP knowledge basics 0.6.0

Status: pending maintainer review. Package `php-content` 0.6.0, layer 4b of
WORK-025 (FEATURE-050).

The FEATURE-049 final review found that the knowledge model had no entity for
PHP tags, variables, constants, output, operators, control structures, or
function and class declarations, so the learn-from-scratch curriculum could
not take a beginner to a first script. This layer adds them. Every fact
paraphrases a php.net page retrieved on 2026-12-24 and cites it; the
examples were written for OpenApprentice with AI assistance (Claude Code). The
curricula built on them are reviewed in [php-curricula-0.2.0.md](php-curricula-0.2.0.md).

## What was added

- 14 entities, each available in every snapshot from PHP 8.0 to 8.5.
- 27 php.net evidence records for pages first cited here; the others
  were already cited by earlier layers.
- 16 change records from the PHP 8.0 to 8.5 migration guides.
- 25 relationships, each stated by the page it cites.
- 14 examples, one per entity, each run on PHP 8.5.14.
- Knowledge metadata version 0.6.0. The scope notes now name the basics under
  syntax, and the version-history note no longer lists new without
  parentheses (8.4) as unrecorded.

## How it is checked

- `tests/unit/test_php_basics.py` checks that each entity exists, is cited from
  the PHP Manual in every snapshot, has one example in the standard form, and
  is joined by a relationship; that every change record on them cites a
  migration guide; and that the four changes named in the plan are recorded.
- `plugins/php/tests/test_php_example_runs.py` runs every example in the
  pinned PHP 8.5.14 image and compares its output with the `// Output:` lines.
- `tests/unit/test_php_content_package.py` checks the shared rules for every
  entity, change, relationship, and example.

## Entities

| Entity | Kind | Category | Description | Evidence |
| --- | --- | --- | --- | --- |
| `syntax-basic`: PHP tags, statements, and comments | syntax | program_organization | PHP runs the code between the `<?php` opening tag and the `?>` closing tag and passes everything outside the tags through as output; `<?=` is short for `<?php` echo. Each statement ends with a semicolon. Comments are // and # to the end of the line, and `/* */` for a block. | [`php-manual-php-tags`](https://www.php.net/manual/en/language.basic-syntax.phptags.php), [`php-manual-instruction-separation`](https://www.php.net/manual/en/language.basic-syntax.instruction-separation.php), [`php-manual-comments`](https://www.php.net/manual/en/language.basic-syntax.comments.php) |
| `feature-variables`: Variables | feature | declaration | A variable is a dollar sign followed by a case-sensitive name that starts with a letter or underscore. Variables need no declaration. Assignment copies the value; =& assigns by reference instead. | [`php-manual-variables-basics`](https://www.php.net/manual/en/language.variables.basics.php) |
| `feature-constants`: Constants: const, define(), and magic constants | feature | declaration | A constant names a value that cannot be changed or undefined once it is defined. const defines one at compile time, so it must be at the top-level scope, not inside a function, loop, or if; define() defines one at run time and accepts any expression. Constant names are case-sensitive and have no $. | [`php-manual-constants`](https://www.php.net/manual/en/language.constants.php), [`php-manual-constants-syntax`](https://www.php.net/manual/en/language.constants.syntax.php), [`php-manual-magic-constants`](https://www.php.net/manual/en/language.constants.magic.php) |
| `feature-output`: Output: echo and print | feature | program_organization | echo outputs one or more comma-separated expressions and has no return value; print outputs one expression and always returns 1, so it can be used inside an expression. Both are language constructs, not functions, and neither adds a newline or a space. | [`php-manual-echo`](https://www.php.net/manual/en/function.echo.php), [`php-manual-print`](https://www.php.net/manual/en/function.print.php) |
| `syntax-arithmetic-operators`: Arithmetic operators | syntax | expression | +, -, *, /, %, and ** add, subtract, multiply, divide, take the remainder, and raise to a power; unary - negates. | [`php-manual-arithmetic`](https://www.php.net/manual/en/language.operators.arithmetic.php), [`php-manual-division-by-zero-error`](https://www.php.net/manual/en/class.divisionbyzeroerror.php) |
| `syntax-assignment-operators`: Assignment, combined assignment, and ++/-- | syntax | expression | = sets the left operand to the value of the right one, and the assignment's own value is the value assigned. Combined operators such as +=, -=, .=, and ??= apply an operator and assign the result. ++ and -- add or subtract one: the prefix form returns the new value, the postfix form the old one. | [`php-manual-assignment`](https://www.php.net/manual/en/language.operators.assignment.php), [`php-manual-increment`](https://www.php.net/manual/en/language.operators.increment.php) |
| `syntax-string-operators`: String operators (. and .=) | syntax | expression | . joins its left and right operands into one string; .= appends the right operand to the variable on the left. | [`php-manual-string-operators`](https://www.php.net/manual/en/language.operators.string.php), [`php-manual-precedence`](https://www.php.net/manual/en/language.operators.precedence.php) |
| `syntax-comparison-logical-operators`: Comparison and logical operators | syntax | expression | <, >, <=, >=, ==, and != (or <>) compare values after type juggling; === and !== also compare types. &&, \|\|, and, or, xor, and ! combine conditions, and &&, \|\|, and, and or stop as soon as the result is known. | [`php-manual-comparison`](https://www.php.net/manual/en/language.operators.comparison.php), [`php-manual-logical`](https://www.php.net/manual/en/language.operators.logical.php), [`php-manual-precedence`](https://www.php.net/manual/en/language.operators.precedence.php) |
| `syntax-ternary`: Ternary operator (? : and ?:) | syntax | expression | expr1 ? expr2 : expr3 is expr2 when expr1 is true and expr3 otherwise. The short form expr1 ?: expr3 is expr1 when it is truthy and expr3 otherwise, evaluating expr1 once. | [`php-manual-comparison`](https://www.php.net/manual/en/language.operators.comparison.php), [`php-manual-precedence`](https://www.php.net/manual/en/language.operators.precedence.php) |
| `feature-if-else`: if, elseif, and else | feature | control_flow | if runs its statement when its expression converts to true; elseif and else give alternatives, and only the first branch whose condition is true runs. Braces group several statements into one. | [`php-manual-if`](https://www.php.net/manual/en/control-structures.if.php), [`php-manual-elseif`](https://www.php.net/manual/en/control-structures.elseif.php), [`php-manual-else`](https://www.php.net/manual/en/control-structures.else.php), [`php-manual-alternative-syntax`](https://www.php.net/manual/en/control-structures.alternative-syntax.php) |
| `feature-switch`: switch | feature | control_flow | switch evaluates its expression once, compares it loosely (==) with each case in turn, and runs the statements from the first matching case until a break or the end of the switch; default runs when no case matches. | [`php-manual-switch`](https://www.php.net/manual/en/control-structures.switch.php) |
| `feature-loops`: Loops: while, do-while, for, foreach, break, and continue | feature | iteration | while checks its condition before each iteration and do-while after it, so a do-while body runs at least once. for (init; condition; step) runs init once, checks condition before each iteration, and runs step after it. foreach iterates over an array or object, assigning each value, and optionally its key, to a variable. | [`php-manual-while`](https://www.php.net/manual/en/control-structures.while.php), [`php-manual-do-while`](https://www.php.net/manual/en/control-structures.do.while.php), [`php-manual-for`](https://www.php.net/manual/en/control-structures.for.php), [`php-manual-foreach`](https://www.php.net/manual/en/control-structures.foreach.php), [`php-manual-break`](https://www.php.net/manual/en/control-structures.break.php), [`php-manual-continue`](https://www.php.net/manual/en/control-structures.continue.php) |
| `feature-function-declarations`: Function declarations and return | feature | callable | function name(parameters) { body } declares a function. return ends it and passes a value back; a function that does not return a value returns null. Arguments are passed by value unless the parameter is declared by reference with &. | [`php-manual-user-defined-functions`](https://www.php.net/manual/en/functions.user-defined.php), [`php-manual-function-arguments`](https://www.php.net/manual/en/functions.arguments.php), [`php-manual-returning-values`](https://www.php.net/manual/en/functions.returning-values.php), [`php-manual-type-declarations`](https://www.php.net/manual/en/language.types.declarations.php) |
| `feature-class-declarations`: Class declarations: properties, methods, and new | feature | abstraction | class Name { ... } declares a class with properties, constants, and methods. new creates an object and calls its `__construct()` method. Inside a method, $this is the object the method was called on, and -> reads a property or calls a method. | [`php-manual-classes-basics`](https://www.php.net/manual/en/language.oop5.basic.php), [`php-manual-properties`](https://www.php.net/manual/en/language.oop5.properties.php), [`php-manual-constructors`](https://www.php.net/manual/en/language.oop5.decon.php) |

### Semantics and version notes

| Entity | Semantics | Version notes |
| --- | --- | --- |
| `syntax-basic` | A closing tag implies a semicolon and includes the newline right after it. In a file that is only PHP, omit the closing tag so that whitespace after it is not sent as output. A one-line comment ends at `?>`, and `/* */` comments do not nest. | 8.0: #[ no longer starts a comment, because attributes use it. Predates PHP 8.0; earlier versions are not modeled. |
| `feature-variables` | Reading an undefined variable gives null and raises E_WARNING; isset() detects whether a variable is set, and unset() destroys it. Appending to an undefined variable, $list[] = 'x', creates an array without a warning. | 8.0: Reading an undefined variable raises E_WARNING (7.4: E_NOTICE). Predates PHP 8.0; earlier versions are not modeled. |
| `feature-constants` | Using an undefined constant throws Error. Magic constants such as `__LINE__`, `__FILE__`, `__DIR__`, `__FUNCTION__`, `__CLASS__`, and `__METHOD__` are replaced by information about where they are written; they are case-insensitive and are not real constants. | 8.0: Case-insensitive constants are removed, and an undefined unqualified constant throws Error instead of being read as a string. Predates PHP 8.0; earlier versions are not modeled.; 8.5: Redeclaring a constant is deprecated. |
| `feature-output` | Both convert non-string values to strings, even under strict_types. Parentheses around print's argument belong to the expression, not to a call, so print(1 + 2) * 3 prints 9. | none |
| `syntax-arithmetic-operators` | / returns a float unless both operands are int (or numeric strings that juggle to int) and the numerator is a multiple of the divisor; intdiv() divides integers. % converts its operands to int, and its result has the sign of the dividend, so -5 % 3 is -2; since PHP 8.1 a float operand that loses precision in that conversion, such as 5.7, is deprecated. Dividing by zero throws DivisionByZeroError. | 8.0: Arithmetic on an array, resource, or object without overloading throws TypeError; array + array still works. Predates PHP 8.0; earlier versions are not modeled.; 8.1: An implicit float-to-int conversion that loses precision, as in 5.7 % 3, is deprecated.; 8.4: Raising 0 to a negative power is deprecated. |
| `syntax-assignment-operators` | ++ and -- have no effect on bool, and -- has none on null; each raises E_WARNING as of PHP 8.3. -- on an empty or non-numeric string raises E_DEPRECATED as of PHP 8.3. ++ on an alphanumeric string increments it Perl-style, so 'Az' becomes 'Ba', but as of PHP 8.5 incrementing any non-numeric string raises E_DEPRECATED; str_increment() is the replacement. | 8.3: ++ on an empty or non-alphanumeric string and -- on an empty or non-numeric string are deprecated; str_increment() is the replacement.; 8.5: Incrementing any non-numeric string is deprecated. |
| `syntax-string-operators` | Since PHP 8.0, . binds more loosely than + and -, so 'Sum: ' . $a + $b means 'Sum: ' . ($a + $b). | 8.0: Concatenation binds more loosely than +, -, <<, and >>. Predates PHP 8.0; earlier versions are not modeled. |
| `syntax-comparison-logical-operators` | and and or bind more loosely than =, so $f = false or true assigns false; && and \|\| bind more tightly. Comparison operators are non-associative: 1 < 2 > 1 is a syntax error. | 8.0: A number compared loosely with a non-numeric string is compared as strings. Predates PHP 8.0; earlier versions are not modeled. |
| `syntax-ternary` | Since PHP 8.0, chaining ternaries without parentheses, as in $a ? $b : $c ? $d : $e, is an error, and so is mixing ?: with a full ternary, as in $a ?: $b ? $c : $d; write $a ? $b : ($c ? $d : $e). A ternary nested in the middle operand needs no parentheses, and neither do chained short ternaries: 0 ?: 0 ?: 3 gives the first truthy operand, 3. | 8.0: Chained ternaries without parentheses are no longer accepted. Predates PHP 8.0; earlier versions are not modeled. |
| `feature-if-else` | In the alternative syntax, if (...): ... elseif (...): ... else: ... endif;, elseif must be one word: else if is a parse error there. An else belongs to the nearest if. | none |
| `feature-switch` | A case without break falls through into the next one. Inside a switch, continue acts like break and raises a warning; in a switch inside a loop, continue 2 goes to the loop's next iteration. | 8.5: Ending a case with a semicolon instead of a colon is deprecated. |
| `feature-loops` | break n leaves n enclosing loops or switch statements, and continue n goes to the next iteration of the nth enclosing loop; n defaults to 1. foreach issues an error for a value that is not an array or object. | none |
| `feature-function-declarations` | Functions have global scope, their names are case-insensitive for A to Z, and they need not be declared before they are called unless they are declared conditionally. PHP has no function overloading, and a declared function cannot be redeclared. | none |
| `feature-class-declarations` | Creating an undeclared (dynamic) property is deprecated unless the class has #[\AllowDynamicProperties]. Since PHP 8.4, a new expression with an argument list, even an empty (), can be chained without enclosing parentheses: new Counter()->add(2). | 8.2: Creating a dynamic property is deprecated.; 8.4: A new expression with constructor arguments can be chained without enclosing parentheses. |

## Change records

| Entity | Version | Type | Description | Guide |
| --- | --- | --- | --- | --- |
| `syntax-basic` | 8.0 | behavior_changed | #[ is no longer read as the start of a comment, because attributes use that syntax; in 7.4, #[ began a shell-style comment. | [`php-migration-80-incompatible`](https://www.php.net/manual/en/migration80.incompatible.php) |
| `feature-variables` | 8.0 | behavior_changed | Reading an undefined variable raises E_WARNING; PHP 7.4 raised E_NOTICE. | [`php-migration-80-incompatible`](https://www.php.net/manual/en/migration80.incompatible.php) |
| `feature-constants` | 8.0 | removed | Case-insensitive constants are removed: the third argument of define() may no longer be true. | [`php-migration-80-incompatible`](https://www.php.net/manual/en/migration80.incompatible.php) |
| `feature-constants` | 8.0 | behavior_changed | Using an undefined unqualified constant throws Error; PHP 7.4 raised a warning and read the name as a string. | [`php-migration-80-incompatible`](https://www.php.net/manual/en/migration80.incompatible.php) |
| `feature-constants` | 8.5 | deprecated | Redeclaring a constant is deprecated. It already raised a warning, and still does. | [`php-migration-85-deprecated`](https://www.php.net/manual/en/migration85.deprecated.php) |
| `syntax-arithmetic-operators` | 8.0 | behavior_changed | +, -, *, /, **, and % (and the bitwise operators, ++, and --) throw TypeError when an operand is an array, a resource, or an object without operator overloading; array + array still works. | [`php-migration-80-incompatible`](https://www.php.net/manual/en/migration80.incompatible.php) |
| `syntax-arithmetic-operators` | 8.1 | deprecated | An implicit conversion of a float to int that loses precision is deprecated, including in operators that work on ints such as %: 5.7 % 3 emits a deprecation, while 6.0 % 3 does not. | [`php-migration-81-deprecated`](https://www.php.net/manual/en/migration81.deprecated.php) |
| `syntax-arithmetic-operators` | 8.4 | deprecated | Raising 0 to a negative power with ** or pow() is deprecated, because it divides by zero; fpow() gives the IEEE 754 result. | [`php-migration-84-deprecated`](https://www.php.net/manual/en/migration84.deprecated.php) |
| `syntax-assignment-operators` | 8.3 | deprecated | ++ on an empty or non-alphanumeric string and -- on an empty or non-numeric string are deprecated; incrementing other non-numeric strings is soft-deprecated, and str_increment() is the replacement. | [`php-migration-83-deprecated`](https://www.php.net/manual/en/migration83.deprecated.php) |
| `syntax-assignment-operators` | 8.5 | deprecated | Incrementing any non-numeric string is deprecated; use str_increment(). | [`php-migration-85-deprecated`](https://www.php.net/manual/en/migration85.deprecated.php) |
| `syntax-string-operators` | 8.0 | behavior_changed | Concatenation binds more loosely than +, -, <<, and >>: "Sum: " . $a + $b now means "Sum: " . ($a + $b); PHP 7.4 read it as ("Sum: " . $a) + $b. | [`php-migration-80-incompatible`](https://www.php.net/manual/en/migration80.incompatible.php) |
| `syntax-comparison-logical-operators` | 8.0 | behavior_changed | A non-strict comparison of a number with a non-numeric string casts the number to a string and compares strings, so 0 == "not-a-number" is false; comparisons with numeric strings are unchanged. | [`php-migration-80-incompatible`](https://www.php.net/manual/en/migration80.incompatible.php) |
| `syntax-ternary` | 8.0 | removed | A ternary chained into another ternary's last operand without parentheses, such as $a ? $b : $c ? $d : $e, is no longer accepted, nor is a short ternary mixed with a full one, such as $a ?: $b ? $c : $d; PHP 7.4 deprecated them and evaluated them left to right. A ternary nested in the middle operand, $a ? $b ? $c : $d : $e, and a chain of short ternaries, $a ?: $b ?: $c, are still accepted. | [`php-migration-80-incompatible`](https://www.php.net/manual/en/migration80.incompatible.php) |
| `feature-switch` | 8.5 | deprecated | Ending a case with a semicolon instead of a colon is deprecated. | [`php-migration-85-deprecated`](https://www.php.net/manual/en/migration85.deprecated.php) |
| `feature-class-declarations` | 8.2 | deprecated | Creating a dynamic property is deprecated unless the class has #[\AllowDynamicProperties]; stdClass and `__get()`/`__set()` are unaffected. | [`php-migration-82-deprecated`](https://www.php.net/manual/en/migration82.deprecated.php) |
| `feature-class-declarations` | 8.4 | modified | A new expression with constructor arguments can be dereferenced without enclosing parentheses, as in new Counter()->add(2). | [`php-migration-84-new`](https://www.php.net/manual/en/migration84.new-features.php) |

## Relationships

| Source | Type | Target | Explanation | Evidence |
| --- | --- | --- | --- | --- |
| `feature-output` | uses | `syntax-basic` | `<?=` is a shorthand opening tag for `<?php` echo, available even when short_open_tag is disabled. | [`php-manual-php-tags`](https://www.php.net/manual/en/language.basic-syntax.phptags.php), [`php-manual-echo`](https://www.php.net/manual/en/function.echo.php) |
| `feature-variables` | related_to | `feature-include-require` | Relying on the default value of an uninitialized variable is a problem when one file includes another that uses the same variable name. | [`php-manual-variables-basics`](https://www.php.net/manual/en/language.variables.basics.php) |
| `feature-variables` | related_to | `feature-references` | Variables are assigned by value by default; assigning by reference with & makes the new variable an alias for the original. | [`php-manual-variables-basics`](https://www.php.net/manual/en/language.variables.basics.php) |
| `feature-constants` | alternative_to | `feature-variables` | Unlike a variable, a constant has no $, ignores variable scope, and cannot be redefined or undefined. | [`php-manual-constants-syntax`](https://www.php.net/manual/en/language.constants.syntax.php) |
| `feature-typed-class-constants` | related_to | `feature-constants` | The constants page points to class constants, declared with const inside a class. | [`php-manual-constants-syntax`](https://www.php.net/manual/en/language.constants.syntax.php) |
| `syntax-arithmetic-operators` | uses | `semantic-numeric-strings` | / returns an int only when both operands are int, or numeric strings juggled to int, and the division is exact. | [`php-manual-arithmetic`](https://www.php.net/manual/en/language.operators.arithmetic.php) |
| `syntax-assignment-operators` | uses | `syntax-arithmetic-operators` | There are combined assignment operators for all the binary arithmetic operators, such as += and **=. | [`php-manual-assignment`](https://www.php.net/manual/en/language.operators.assignment.php) |
| `syntax-assignment-operators` | uses | `syntax-string-operators` | .= is the concatenating assignment operator: $b .= 'x' is the same as $b = $b . 'x'. | [`php-manual-assignment`](https://www.php.net/manual/en/language.operators.assignment.php), [`php-manual-string-operators`](https://www.php.net/manual/en/language.operators.string.php) |
| `syntax-null-coalescing` | related_to | `syntax-assignment-operators` | ??= assigns the right operand only when the left one is unset or null. | [`php-manual-assignment`](https://www.php.net/manual/en/language.operators.assignment.php) |
| `syntax-string-operators` | related_to | `syntax-arithmetic-operators` | Since PHP 8.0, . has lower precedence than binary + and -. | [`php-manual-precedence`](https://www.php.net/manual/en/language.operators.precedence.php) |
| `syntax-comparison-logical-operators` | uses | `semantic-equality-identity` | == and != compare after type juggling; === and !== also compare types. | [`php-manual-comparison`](https://www.php.net/manual/en/language.operators.comparison.php) |
| `syntax-ternary` | related_to | `syntax-null-coalescing` | ?: falls back when its first operand is falsy; ?? falls back only when it is unset or null. | [`php-manual-comparison`](https://www.php.net/manual/en/language.operators.comparison.php) |
| `feature-if-else` | related_to | `syntax-ternary` | The manual shows an if/else that assigns a default and the ternary expression that does the same. | [`php-manual-comparison`](https://www.php.net/manual/en/language.operators.comparison.php) |
| `feature-if-else` | uses | `semantic-type-juggling` | if converts its expression to bool, using the rules for converting to boolean. | [`php-manual-if`](https://www.php.net/manual/en/control-structures.if.php) |
| `feature-switch` | alternative_to | `feature-if-else` | A switch is equivalent to a series of if and elseif statements comparing the same value loosely. | [`php-manual-switch`](https://www.php.net/manual/en/control-structures.switch.php) |
| `feature-match` | alternative_to | `feature-switch` | match compares strictly, returns a value, does not fall through, and throws when no arm matches; switch compares loosely and falls through. | [`php-manual-match`](https://www.php.net/manual/en/control-structures.match.php) |
| `feature-switch` | uses | `semantic-equality-identity` | switch compares each case with ==, so the loose-comparison rules apply. | [`php-manual-switch`](https://www.php.net/manual/en/control-structures.switch.php), [`php-manual-comparison`](https://www.php.net/manual/en/language.operators.comparison.php) |
| `semantic-foreach-by-reference` | depends_on | `feature-loops` | foreach assigns each element's value to the loop variable; prefixing it with & assigns by reference. | [`php-manual-foreach`](https://www.php.net/manual/en/control-structures.foreach.php) |
| `feature-loops` | uses | `type-iterator-interfaces` | foreach iterates over arrays and objects, and an object can customize its iteration. | [`php-manual-foreach`](https://www.php.net/manual/en/control-structures.foreach.php) |
| `feature-function-declarations` | related_to | `feature-default-variadic-parameters` | Functions support default arguments and a variable number of arguments. | [`php-manual-user-defined-functions`](https://www.php.net/manual/en/functions.user-defined.php) |
| `feature-closures` | related_to | `feature-function-declarations` | Anonymous functions are functions with no name, written as expressions. | [`php-manual-anonymous-functions`](https://www.php.net/manual/en/functions.anonymous.php) |
| `feature-function-declarations` | uses | `type-void` | A function without return returns null; a void return type declares that it returns nothing. | [`php-manual-returning-values`](https://www.php.net/manual/en/functions.returning-values.php), [`php-manual-type-declarations`](https://www.php.net/manual/en/language.types.declarations.php) |
| `feature-class-declarations` | uses | `feature-function-declarations` | A class contains its own constants, variables (properties), and functions (methods). | [`php-manual-classes-basics`](https://www.php.net/manual/en/language.oop5.basic.php) |
| `feature-constructor-promotion` | depends_on | `feature-class-declarations` | Constructor promotion declares and assigns properties from the parameters of a class's `__construct()`. | [`php-manual-constructors`](https://www.php.net/manual/en/language.oop5.decon.php) |
| `semantic-visibility` | depends_on | `feature-class-declarations` | Visibility applies to the properties, methods, and constants a class declares. | [`php-manual-visibility`](https://www.php.net/manual/en/language.oop5.visibility.php) |

## Examples

Each example starts with `declare(strict_types=1);` and ends with the output it
prints, which the run test compares exactly.

| Entity | Purpose | Expected behavior |
| --- | --- | --- |
| `syntax-basic` | Show the three comment styles, statements ending in semicolons, and a file with no closing tag. Trap: a one-line comment ends at `?>`, so the code after it runs. | The comments produce no output; the // comment stops at `?>`, so the echo after the next `<?php` runs. |
| `feature-variables` | Show case-sensitive names, assignment by value, isset() and unset(), and appending to an undefined variable. Trap: $name and $Name are different variables. | Names differ by case; changing the copy leaves $name alone; isset() is false for a missing or unset variable; appending to the undefined $list creates an array without a warning. |
| `feature-constants` | Show const and define(), a constant expression, a constant array, and a magic constant. Trap: const is compile-time, so a conditional definition needs define(). | const accepts a constant expression and an array; define() works inside an if; `__LINE__` is the line it is written on; an undefined constant throws Error. |
| `feature-output` | Show echo with several arguments, print returning 1, and that neither adds a newline. Trap: print's parentheses belong to the expression, so print(1 + 2) * 3 prints 9. | echo joins its arguments with nothing between them; print returns 1; print(1 + 2) * 3 prints 9; echo converts the int 42 to a string even under strict_types. |
| `syntax-arithmetic-operators` | Show / returning int or float, intdiv(), the sign of %, and **. Trap: dividing by zero throws DivisionByZeroError. | An exact int division gives an int and an inexact one a float; % takes the sign of the dividend; dividing by zero throws DivisionByZeroError. |
| `syntax-assignment-operators` | Show the value of an assignment, combined assignment, ??=, and prefix versus postfix ++. Trap: $i++ returns the old value. | An assignment's value is the value assigned; ??= assigns only when the key is unset or null; postfix ++ returns the old value and prefix ++ the new one; str_increment('Az') is 'Ba'. |
| `syntax-string-operators` | Show . and .=, and that . binds more loosely than + and -. Trap: 'Sum: ' . $a + $b adds first. | 'Sum: ' . $a + $b is 'Sum: ' . ($a + $b); joining two ints with . gives '23'; .= appends. |
| `syntax-comparison-logical-operators` | Show == against ===, short-circuiting, and the precedence of or below =. Trap: $f = false or true assigns false. | == juggles types and === does not; 0 == 'a' is false since PHP 8.0; && and \|\| skip loud(); or binds below =, so $f is false. |
| `syntax-ternary` | Show the ternary, the short ternary, and a parenthesized nested ternary. Trap: ?: tests truthiness, so 0 and '' fall through. | The ternary picks a branch; ?: falls back on any falsy value; chained short ternaries give the first truthy operand; a nested ternary is written with parentheses. |
| `feature-if-else` | Show if, elseif, and else, and the alternative syntax. Trap: in the alternative syntax elseif must be one word. | Only the first true branch runs; the alternative syntax uses colons, elseif, and endif; the string '0' converts to false. |
| `feature-switch` | Show switch with break, a shared case, default, and fall-through. Traps: cases compare loosely, so '1e1' matches '10', and a missing break falls into the next case. | Two cases share one body; '1e1' == '10' because both are numeric strings; case 1 has no break, so case 2's body runs too. |
| `feature-loops` | Show while, do-while, for, foreach with keys, and break 2 and continue. Trap: a do-while body runs once even when the condition starts false. | while checks first; do-while runs its body once before checking; continue skips odd numbers; foreach gives keys and values; break 2 leaves both loops at 3. |
| `feature-function-declarations` | Show a function with typed parameters and a return type, a void function, passing by value, and calling before the declaration. Trap: changing a parameter does not change the caller's variable. | area() can be called before its declaration; double() changes only its own copy of $n; a void function returns null. |
| `feature-class-declarations` | Show a class with a property, a constructor, and methods that use $this, and chaining a new expression. Trap: creating an undeclared property is deprecated, so declare every property. | new calls `__construct()`; add() changes the object through $this and returns it for chaining; since PHP 8.4 new Counter()->add(4) needs no extra parentheses. |

## Calls made while drafting

- **No 8.0 record for division by zero.** The 8.0 migration guide does not
  list `/` by zero throwing `DivisionByZeroError`, only a user note on the class
  page does, so the 8.0 record on `syntax-arithmetic-operators` is the
  `TypeError` change the guide states. The entity's semantics say that
  dividing by zero throws `DivisionByZeroError`, from the class page, and the
  example shows it.
- **Overlapping records.** The 8.0 string-to-number comparison change is also
  recorded on `semantic-equality-identity`, and the 8.2 dynamic-property
  deprecation on `type-object`; they are recorded again on the basic entity a
  beginner meets first.
- **Not recorded.** The 8.0 trailing comma in parameter lists stays on
  `feature-default-variadic-parameters` and the 8.4 implicitly nullable
  parameter deprecation on `type-nullable`. The 8.5 deprecation of output from
  inside a user output handler is not recorded, because output buffering is
  not modeled.
- **Manual-only facts.** The increment page says that ++ and -- on bool, and
  -- on null, have no effect and raise E_WARNING as of PHP 8.3. The 8.3 guide
  does not list the warning, so the semantics state the no-effect rule and no
  change record is made.
- **Categories** reuse the model's existing categories: tags and output are
  `program_organization`, operators `expression`, and loops `iteration`.
- **Examples** avoid code that prints a deprecation, such as incrementing
  `'Az'` with ++, and use `str_increment()` instead.

## Decisions

| Batch | Items | Decision |
| --- | --- | --- |
| Entities | 14 | pending |
| Change records | 16 | pending |
| Relationships | 25 | pending |
| Examples | 14 | pending |

## Not reviewed

- PHP 7.x behavior, except where an 8.0 record names it, and PHP 8.6, which the
  manual pages already mention in places (for example partial function
  application in constant expressions).
- goto, declare beyond strict_types, and include_once and require_once beyond
  `feature-include-require`.
- Examples run on PHP 8.5.14 only; PHP 8.0 to 8.4 have no runnable examples.
