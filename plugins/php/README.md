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

Licensed under the MIT License, as the rest of OpenApprentice's code
([LICENSE](../../LICENSE)).
