# Review: PHP taxonomy engineering areas, php-content 0.11.0

Status: pending maintainer review. Package `php-content` 0.11.0, WORK-030
(FEATURE-055).

FEATURE-055 gives every engineering competency the
[engineering area](../COMPETENCY_SPECIFICATION.md#engineering-areas) it
covers. Draft taxonomy `php-8-5-competencies` 1.2.0 has two engineering
competencies. It has never been approved, so it is edited in place rather
than versioned. Nothing else in the package changes: knowledge metadata
stays 0.10.0, and the curricula and assessments are unchanged.

## Areas

| Competency | Area | Why |
| --- | --- | --- |
| `php-testing-and-static-analysis` | `testing` | PHPUnit tests and PHPStan or Psalm analysis check that code does what it should. |
| `php-composer` | `maintenance` | Composer declares, locks, and updates a project's dependencies, keeping them current and the installed set reproducible. |

`operations` was considered for Composer and not chosen. Composer prepares
a codebase's dependencies, but it does not run or observe software in
production.

## Coverage

`apprentice content validate content-packages/php` now reports the areas
the taxonomy does not cover yet: design, implementation, debugging,
security, operations, and problem_solving. Later WORK-030 features add PHP
engineering content for them.
