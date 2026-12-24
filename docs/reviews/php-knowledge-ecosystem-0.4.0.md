# Review: PHP ecosystem, php-content 0.4.0

- Reviewer: ChrisJokinen (maintainer)
- Date: pending
- Method: in the WORK-025 layer 3b pull request (FEATURE-048): the four tools,
  then the four Composer concepts, then the nine PSRs, then the relationships.
- Outcome: **pending maintainer review**.

Descriptions, states, notes, and relationships were drafted with AI assistance
from the Composer, PHP-FIG, PHPUnit, PHPStan, and Psalm pages fetched and read
on 2026-12-23, and are paraphrased, not copied. Each fact rests on the page the
entity cites. There are no runnable examples in this layer.

## What was added

- 4 `toolchain` entities: Composer, PHPUnit, PHPStan, and Psalm.
- 4 Composer concepts: composer.json, composer.lock, version
  constraints, and the autoloader.
- 9 PSR concepts: PSR-1, 3, 4, 7, 11, 12, 15, 17, and 18, the core
  subset the developer chose on 2026-12-23.
- 14 relationships and 26 evidence records: 25 documentation pages and one
  observation of Composer 2.11.4 in the pinned PHP 8.5.14 image.
- Package and metadata version 0.4.0. Layers 1 to 3a are unchanged, except
  that their scope notes no longer say this layer is pending.

## How it is checked

- `tests/unit/test_php_content_package.py` checks the entity set, kinds,
  categories, and fields, the exact PSR set, that the interface PSRs name a
  package or namespace and interfaces, the shape of every state and note, the evidence
  hosts and publishers, the Composer observation, the key relationships, and
  the scope notes.
- Nothing in this layer runs. The layer 2 example check and the layer 3a
  signature check still run every earlier example and signature.

### Version states

Tools release on their own schedules, so a tool's state for a PHP version
says whether its documentation states a supported release for that version,
and the note names it. Where a page names no release, the note gives the
current release as documented on 2026-12-23. Where the documentation does not
say, the state is `unknown` and the note says so: the Psalm pages say only that
Psalm 7 runs on 64-bit PHP 8.2 to 8.6 and that the latest version requires PHP
8.2 or newer, so Psalm is `unknown` on PHP 8.0 and 8.1. A PSR or Composer
concept does not depend on the PHP version and is `available` in every
snapshot. There are no change records.

## Tools

Each tool's states name the releases that support that PHP version.

### `tool-composer`: Composer

PHP's dependency manager: a project declares the libraries it needs, and Composer installs them and their own dependencies per project, in a directory such as vendor/, and by default installs nothing globally.

Role: Manages a project's dependencies and autoloading.

- 8.0 to 8.4 available: The latest Composer, as documented on 2026-12-23, needs PHP 7.2.5 or newer; the 2.2 long-term-support release still supports PHP 5.3.2 and newer.
- 8.5 available: The latest Composer, as documented on 2026-12-23, needs PHP 7.2.5 or newer; the 2.2 long-term-support release still supports PHP 5.3.2 and newer. Composer 2.11.4 runs on PHP 8.5.14 in the pinned image.

Evidence: [`composer-doc-intro`](https://getcomposer.org/doc/00-intro.md), `php-image-composer-2114`

### `tool-phpunit`: PHPUnit

The testing framework for PHP. Each major version gets bugfix support, then life support, which only keeps it compatible with new PHP versions, then reaches end of life. It needs a 64-bit build of PHP and is supported only when installed per project, as a PHAR or with Composer, not globally.

Role: Runs a project's tests.

- 8.0 available: The supported-versions page lists a minimum PHP version at or below 8.0 for PHPUnit 8 and 9; it gives minimums, not upper bounds. PHPUnit 8 to 11 are in life support, which only keeps them compatible with new PHP versions. A PHPUnit that runs on a newer PHP does not support language features added after the PHP version it requires: PHPUnit 8.5, which requires PHP 7.2, cannot create test doubles for union types.
- 8.1 available: The supported-versions page lists a minimum PHP version at or below 8.1 for PHPUnit 8, 9, and 10; it gives minimums, not upper bounds. PHPUnit 8 to 11 are in life support, which only keeps them compatible with new PHP versions. A PHPUnit that runs on a newer PHP does not support language features added after the PHP version it requires: PHPUnit 8.5, which requires PHP 7.2, cannot create test doubles for union types.
- 8.2 available: The supported-versions page lists a minimum PHP version at or below 8.2 for PHPUnit 8, 9, 10, and 11; it gives minimums, not upper bounds. PHPUnit 8 to 11 are in life support, which only keeps them compatible with new PHP versions. A PHPUnit that runs on a newer PHP does not support language features added after the PHP version it requires: PHPUnit 8.5, which requires PHP 7.2, cannot create test doubles for union types.
- 8.3 available: The supported-versions page lists a minimum PHP version at or below 8.3 for PHPUnit 8, 9, 10, 11, and 12; it gives minimums, not upper bounds. PHPUnit 8 to 11 are in life support, which only keeps them compatible with new PHP versions. A PHPUnit that runs on a newer PHP does not support language features added after the PHP version it requires: PHPUnit 8.5, which requires PHP 7.2, cannot create test doubles for union types.
- 8.4 available: The supported-versions page lists a minimum PHP version at or below 8.4 for PHPUnit 8, 9, 10, 11, 12, and 13; it gives minimums, not upper bounds. PHPUnit 8 to 11 are in life support, which only keeps them compatible with new PHP versions. A PHPUnit that runs on a newer PHP does not support language features added after the PHP version it requires: PHPUnit 8.5, which requires PHP 7.2, cannot create test doubles for union types.
- 8.5 available: The supported-versions page lists a minimum PHP version at or below 8.5 for PHPUnit 8, 9, 10, 11, 12, and 13; it gives minimums, not upper bounds. PHPUnit 8 to 11 are in life support, which only keeps them compatible with new PHP versions. A PHPUnit that runs on a newer PHP does not support language features added after the PHP version it requires: PHPUnit 8.5, which requires PHP 7.2, cannot create test doubles for union types.

Evidence: [`phpunit-doc-home`](https://phpunit.de/), [`phpunit-doc-supported-versions`](https://phpunit.de/supported-versions.html)

### `tool-phpstan`: PHPStan

A static analyser: it finds bugs in PHP code without running it, by working out the type of every variable and expression and reporting code that cannot work, such as calls to methods that do not exist or values that might be null. It is usually installed with composer require --dev phpstan/phpstan.

Role: Analyses code without running it to find type errors and other bugs.

- 8.0 to 8.1 available: PHPStan, as documented on 2026-12-23, needs PHP 7.4 or newer; the phpVersion option names the PHP version of the analysed code when it differs.
- 8.2 to 8.5 available: PHPStan, as documented on 2026-12-23, needs PHP 7.4 or newer; the phpVersion option names the PHP version of the analysed code when it differs. PHPStan installed with Composer loads its PHPStan Turbo native extension, which speeds up analysis, on PHP 8.2 and newer on Linux x86_64 and arm64, macOS arm64, and Windows x86_64; on macOS only for non-thread-safe PHP, and not for debug builds of PHP.

Evidence: [`phpstan-doc-getting-started`](https://phpstan.org/user-guide/getting-started), [`phpstan-doc-turbo`](https://phpstan.org/user-guide/turbo)

### `tool-psalm`: Psalm

A static analysis tool that tries to find as many type-related bugs in a program as possible. It is installed with composer require --dev vimeo/psalm or run in the official Docker image, which the installation page recommends; psalm --init generates its configuration file.

Role: Analyses code without running it to find type-related bugs.

- 8.0 to 8.1 unknown: Not stated in the Psalm documentation, which says only that Psalm 7 runs on 64-bit PHP 8.2 to 8.6 and that the latest version requires PHP 8.2 or newer.
- 8.2 to 8.5 available: Psalm 7 runs on 64-bit PHP 8.2 to 8.6. The latest Psalm, as documented on 2026-12-23, requires PHP 8.2 or newer and Composer.

Evidence: [`psalm-doc-home`](https://psalm.dev/docs/), [`psalm-doc-installation`](https://psalm.dev/docs/running_psalm/installation/), [`psalm-doc-psalm-7`](https://psalm.dev/articles/psalm-7)

## Composer concepts

Each concept cites the Composer pages it rests on.

### `concept-composer-json`: composer.json

A project's Composer manifest. require lists the packages the project needs, each with a version constraint; require-dev lists those needed only for development, such as testing and static analysis; and autoload says how the project's own classes are loaded. require can also name the PHP version and the extensions the project needs, such as "php": ">=7.4" and "ext-mbstring": "*".

- 8.0 to 8.5 available

Evidence: [`composer-doc-basic-usage`](https://getcomposer.org/doc/01-basic-usage.md), [`composer-doc-schema`](https://getcomposer.org/doc/04-schema.md)

### `concept-composer-lock`: composer.lock

Records the exact version of every installed package. composer install installs exactly those versions, so everyone on the project gets the same dependencies; composer update fetches the newest versions that composer.json allows and rewrites the lock file. Commit composer.lock to version control, in libraries as well as applications. Trap: install warns when composer.json has changed since the lock file was last updated, and still installs the locked versions. Since Composer 2.5, a package that composer.json requires but composer.lock lacks makes install fail with an error.

- 8.0 to 8.5 available

Evidence: [`composer-doc-basic-usage`](https://getcomposer.org/doc/01-basic-usage.md), [`composer-doc-merge-conflicts`](https://getcomposer.org/doc/articles/resolving-merge-conflicts.md)

### `concept-composer-version-constraints`: Composer version constraints

Say which releases of a package are acceptable. ~1.2 means >=1.2 <2.0.0, and ~1.2.3 means >=1.2.3 <1.3.0. ^1.2.3 means >=1.2.3 <2.0.0, allowing every non-breaking update under semantic versioning, and for versions before 1.0 it is stricter: ^0.3 means >=0.3.0 <0.4.0. The caret is the operator Composer recommends for library code. Beta and release-candidate versions are installed only when minimum-stability or a stability flag allows them.

- 8.0 to 8.5 available

Evidence: [`composer-doc-versions`](https://getcomposer.org/doc/articles/versions.md)

### `concept-composer-autoload`: Composer autoloader

Composer generates vendor/autoload.php, and requiring it lets code use the classes of the installed packages. The autoload key in composer.json adds the project's own code, with PSR-4, PSR-0, classmap, or files rules. Trap: after changing the autoload key, run composer dump-autoload to regenerate the autoloader.

- 8.0 to 8.5 available

Evidence: [`composer-doc-basic-usage`](https://getcomposer.org/doc/01-basic-usage.md), [`composer-doc-schema`](https://getcomposer.org/doc/04-schema.md)

## PSRs

Each PSR cites its own php-fig.org page.

### `concept-psr-1`: PSR-1: Basic Coding Standard

Files use only <?php and <?= tags and UTF-8 without a BOM, and should either declare symbols or cause side effects, not both. Namespaces and classes follow an autoloading PSR. Class names are StudlyCaps, class constants upper case with underscores, and method names camelCase.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-1`](https://www.php-fig.org/psr/psr-1/)

### `concept-psr-3`: PSR-3: Logger Interface

Psr\Log\LoggerInterface, in the psr/log package, has a method for each of the eight RFC 5424 levels, from debug to emergency, and log(). A message may contain {placeholders} named after keys of the context array, and an exception is passed under the context's 'exception' key. LoggerAwareInterface lets an object be given a logger.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-3`](https://www.php-fig.org/psr/psr-3/)

### `concept-psr-4`: PSR-4: Autoloader

Maps class names to files: a namespace prefix corresponds to a base directory, the sub-namespaces after it to subdirectories, and the class name to a file name ending in .php, matching case. Underscores have no special meaning. An autoloader must not throw exceptions or raise errors. PSR-0, the earlier autoloading standard, is deprecated.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-4`](https://www.php-fig.org/psr/psr-4/), [`php-fig-psr-index`](https://www.php-fig.org/psr/)

### `concept-psr-7`: PSR-7: HTTP message interfaces

Interfaces for HTTP messages in the psr/http-message package, namespace Psr\Http\Message: MessageInterface, RequestInterface, ServerRequestInterface, ResponseInterface, StreamInterface, UriInterface, and UploadedFileInterface. Messages are immutable: a method that would change one returns a new instance with the change, so code must use the returned object. Streams are the exception: StreamInterface does not model immutability, so code that writes to a body changes it. Versions 1.1 and 2.0 of the package added argument and return type declarations.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-7`](https://www.php-fig.org/psr/psr-7/)

### `concept-psr-11`: PSR-11: Container interface

Psr\Container\ContainerInterface, in the psr/container package, has get(), which returns the entry for an identifier or throws NotFoundExceptionInterface, and has(). Exceptions the container itself throws should implement ContainerExceptionInterface, but an exception from code outside the container's scope, such as one thrown while creating an entry, need not be wrapped. The recommendation advises against passing the container into an object so that it fetches its own dependencies. Version 1.1 of the package added argument type declarations, and 2.0 a return type declaration on has() only.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-11`](https://www.php-fig.org/psr/psr-11/), [`php-fig-psr-11-meta`](https://www.php-fig.org/psr/psr-11/meta/)

### `concept-psr-12`: PSR-12: Extended Coding Style Guide

Requires PSR-1 and extends, expands, and replaces PSR-2, which is deprecated, so that coding style covers newer PHP syntax. PHP-FIG has since published PER Coding Style, which extends, expands, and replaces PSR-12 for PHP features added after PSR-12 was accepted in 2019.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-12`](https://www.php-fig.org/psr/psr-12/), [`php-fig-per-cs`](https://www.php-fig.org/per/coding-style/), [`php-fig-psr-index`](https://www.php-fig.org/psr/)

### `concept-psr-15`: PSR-15: HTTP Server Request Handlers

Interfaces in namespace Psr\Http\Server: a RequestHandlerInterface turns a PSR-7 server request into a response, and a MiddlewareInterface takes part in processing a request, either returning a response itself or delegating to a request handler.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-15`](https://www.php-fig.org/psr/psr-15/)

### `concept-psr-17`: PSR-17: HTTP Factories

Factory interfaces in the psr/http-factory package, one per PSR-7 object: RequestFactoryInterface, ResponseFactoryInterface, ServerRequestFactoryInterface, StreamFactoryInterface, UploadedFileFactoryInterface, and UriFactoryInterface, so code can create PSR-7 objects without depending on one implementation.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-17`](https://www.php-fig.org/psr/psr-17/)

### `concept-psr-18`: PSR-18: HTTP Client

Psr\Http\Client\ClientInterface::sendRequest(), in the psr/http-client package, sends a PSR-7 request and returns a PSR-7 response. A response with a 4xx or 5xx status is returned, not thrown; ClientExceptionInterface, RequestExceptionInterface, and NetworkExceptionInterface report a request that could not be sent or a response that could not be parsed.

- 8.0 to 8.5 available

Evidence: [`php-fig-psr-18`](https://www.php-fig.org/psr/psr-18/), [`php-fig-psr-18-meta`](https://www.php-fig.org/psr/psr-18/meta/)

## Relationships

Each is a documented technical dependency that the cited page states, scoped
to the snapshots in which both entities are known.

| Source | Type | Target | Versions | Evidence | Explanation |
| --- | --- | --- | --- | --- | --- |
| `concept-composer-autoload` | implements | `concept-psr-4` | 8.0 to 8.5 | `composer-doc-basic-usage` | A psr-4 entry in composer.json's autoload key makes Composer register a PSR-4 autoloader for that namespace. |
| `concept-composer-lock` | depends_on | `concept-composer-json` | 8.0 to 8.5 | `composer-doc-basic-usage` | composer update resolves the versions that composer.json allows and writes them to composer.lock. |
| `concept-composer-version-constraints` | related_to | `concept-composer-json` | 8.0 to 8.5 | `composer-doc-basic-usage` | Each package that composer.json requires is given with a version constraint. |
| `concept-psr-4` | uses | `feature-namespaces` | 8.0 to 8.5 | `php-fig-psr-4` | PSR-4 maps a namespace prefix to a base directory and sub-namespaces to subdirectories. |
| `concept-psr-1` | related_to | `concept-psr-4` | 8.0 to 8.5 | `php-fig-psr-1` | PSR-1 requires namespaces and classes to follow an autoloading PSR, such as PSR-4. |
| `concept-psr-12` | requires | `concept-psr-1` | 8.0 to 8.5 | `php-fig-psr-12` | PSR-12 requires adherence to PSR-1. |
| `concept-psr-15` | depends_on | `concept-psr-7` | 8.0 to 8.5 | `php-fig-psr-15` | PSR-15 request handlers and middleware take PSR-7 server requests and return PSR-7 responses. |
| `concept-psr-17` | depends_on | `concept-psr-7` | 8.0 to 8.5 | `php-fig-psr-17` | PSR-17 factories create the HTTP objects that PSR-7 defines. |
| `concept-psr-18` | depends_on | `concept-psr-7` | 8.0 to 8.5 | `php-fig-psr-18` | A PSR-18 client sends a PSR-7 request and returns a PSR-7 response. |
| `concept-psr-3` | uses | `feature-interfaces` | 8.0 to 8.5 | `php-fig-psr-3` | PSR-3 is a common interface, LoggerInterface, that logging libraries implement. |
| `concept-psr-11` | uses | `feature-interfaces` | 8.0 to 8.5 | `php-fig-psr-11` | PSR-11 is a common interface, ContainerInterface, that dependency injection containers implement. |
| `tool-psalm` | requires | `tool-composer` | 8.2 to 8.5 | `psalm-doc-installation` | The latest Psalm requires Composer, as well as PHP 8.2 or newer. |
| `tool-phpstan` | related_to | `tool-composer` | 8.0 to 8.5 | `phpstan-doc-getting-started` | PHPStan is installed with Composer; without Composer, its extensions cannot be installed. |
| `tool-phpunit` | related_to | `tool-composer` | 8.0 to 8.5 | `phpunit-doc-supported-versions` | PHPUnit is supported when installed per project, as a PHAR or with Composer. |

## Calls made while drafting

- **Dropped relationships.** `tool-phpstan` alternative_to `tool-psalm` and
  `concept-composer-autoload` uses `api-spl-autoload-register` were planned
  and dropped: no fetched page states them.
- **PSR-12 requires PSR-1**, as its page says; it extends and replaces PSR-2.
- **PSR-15** names its namespace, not a `psr/*` package: no php-fig.org page
  fetched names its packages. The developer approved this on 2026-12-23.
- **PSR-18** names `psr/http-client`, which its meta page names.
- **Psalm requires Composer**, as the installation page states; it also
  recommends the official Docker image, which the description mentions.
- **PHPUnit ranges** are the minimums the supported-versions page lists; the
  page gives no upper bounds, and the notes say so.
- **Licenses.** Composer's documentation states the MIT license; the other
  sites state none, so their evidence records have no license.
- **Composer 2.11.4** is recorded as a `toolchain_observation` from
  `composer --version` in the pinned image, with no new sandbox test.

## Decisions

| Batch | Items | Decision |
| --- | --- | --- |
| Tools | 4 entities | pending |
| Composer concepts | 4 entities | pending |
| PSRs | 9 entities | pending |
| Relationships | 14 relationships | pending |

## Not reviewed

- Tool behavior: nothing in this layer is run, and the support ranges are as
  the documentation stated on 2026-12-23.
- PSRs other than the nine, PER Coding Style beyond naming it, and other
  tools such as PHP_CodeSniffer, PHP-CS-Fixer, Rector, Pest, Infection,
  Xdebug, and PCOV.
- Layers 1 to 3a, reviewed in [php-knowledge-core-0.1.0.md](php-knowledge-core-0.1.0.md),
  [php-knowledge-relationships-examples-0.2.0.md](php-knowledge-relationships-examples-0.2.0.md),
  and [php-knowledge-stdlib-0.3.0.md](php-knowledge-stdlib-0.3.0.md).
