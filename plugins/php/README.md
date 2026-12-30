# OpenApprentice PHP adapter

`open-apprentice-php` adds PHP to OpenApprentice as a language adapter
plugin ([ADR 0023](../../docs/architecture/decisions/0023-language-adapter-interface-and-plugins.md)).
Installing it is enough: OpenApprentice finds it through the
`open_apprentice.languages` entry point, and no core code changes.

```sh
python -m pip install ./plugins/php
apprentice language list
apprentice language discover php --project path/to/project
```

It identifies PHP projects, lists `php`, side-by-side interpreters such as
`php8.3`, and Composer, reads the project's `require.php` constraint from
`composer.json`, and lists the official PHP documentation sources. Discovery
never runs a project file. What it does and does not do is described in
[The PHP adapter](../../docs/LANGUAGE_INTELLIGENCE.md#the-php-adapter).

An installed adapter is code that OpenApprentice runs; install it only from
a source you trust.

It also runs a project's PHPUnit tests in the container sandbox, on the PHP
version of its pinned image; the project must commit a `composer.lock` that
includes `phpunit/phpunit`. Download the image first with
`apprentice sandbox pull php`.

The adapter ships no learning content; a PHP content package is planned
separately.

## Tests that need a container runtime

Some tests in `plugins/php/tests/` run PHP in the pinned sandbox image and
skip when no container runtime is available. The Xdebug tests
(`test_php_xdebug_runs.py`) also build a test-only image: the pinned image
with Xdebug 3.5.3 from PECL, checked against a pinned SHA-256. The grading
sandbox never uses it. Building it needs network access, to download Xdebug
and Alpine's build tools; without network the tests skip. The PHP-FPM
tests (`test_php_fpm_runs.py`) build another test-only image, from the
official `php:8.5.14-fpm-alpine` image pinned by digest, with pcntl and
Alpine's `fcgi` client, and run pools and FastCGI requests in it offline.
Building it also needs network access; without network those tests skip.
A skip is a missing reading, not a pass.

Licensed under the MIT License, as the rest of OpenApprentice's code
([LICENSE](../../LICENSE)).
