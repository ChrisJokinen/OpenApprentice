# Review: PHP operations knowledge, php-content 0.14.0

Status: pending maintainer review. Package `php-content` 0.14.0, WORK-030
(FEATURE-059).

FEATURE-059 adds the operations engineering area: nineteen knowledge
entities, their objectives in both curricula, and the engineering
competency `php-operations` in a new taxonomy version,
`php-8-5-competencies` 1.5.0. Its two assessments have their own
[review record](php-operations-assessments-0.14.0.md). The content was
drafted with AI assistance (Claude Code). Knowledge metadata is
0.14.0; both curricula are 0.6.0.

## Sources

The developer chose the sources on 2026-12-29: the PHP Manual, and
Composer's documentation at getcomposer.org (MIT), which the package
already cites. General deployment practice, such as zero-downtime
deploys and health checks, is left out because no open-licensed
authoritative source covers it. PHP-FPM facts are also our own
observation in a test-only PHP-FPM image, recorded as
`toolchain_observation` evidence `php-fpm-image-8514`; the grading
sandbox is unchanged. One fact comes from neither: the error_reporting
line of php.ini-production before PHP 8.4, cited from the file as
php-src ships it at the 8.3.0 and 8.4.0 tags, after the final review
found the 8.5 observation stated for every version. No candidate
topic was dropped: each had a
fetched page that states its facts. `opcache_reset()` is described
with `opcache_invalidate()`, and `max_execution_time` with
`set_time_limit()`, rather than as entities of their own.

## Entities

| Entity | Kind | Assertion | Basis | Evidence | Example |
| --- | --- | --- | --- | --- | --- |
| `tool-php-fpm` | toolchain | documented | PHP Manual; observed in the FPM test image | `php-manual-install-fpm`, `php-manual-fpm-configuration`, `php-fpm-image-8514` | none |
| `concept-fpm-process-manager` | concept | documented | PHP Manual; observed in the FPM test image | `php-manual-fpm-configuration`, `php-fpm-image-8514` | none |
| `concept-fpm-status-page` | concept | documented | PHP Manual; observed in the FPM test image | `php-manual-fpm-status`, `php-manual-fpm-configuration`, `php-fpm-image-8514` | none |
| `concept-fpm-slow-log` | concept | documented | PHP Manual; observed in the FPM test image | `php-manual-fpm-configuration`, `php-manual-install-fpm`, `php-fpm-image-8514` | none |
| `api-fastcgi-finish-request` | api | documented | PHP Manual | `php-manual-fn-fastcgi-finish-request`, `php-manual-install-fpm` | `example-api-fastcgi-finish-request` |
| `concept-opcache-production-settings` | concept | documented | PHP Manual | `php-manual-opcache-configuration` | `example-concept-opcache-production-settings` |
| `feature-opcache-preloading` | feature | documented | PHP Manual | `php-manual-opcache-preloading`, `php-manual-opcache-configuration`, `php-migration-83-other` | none |
| `concept-opcache-jit` | concept | documented | PHP Manual | `php-manual-opcache-configuration`, `php-migration-80-other`, `php-migration-84-incompatible` | `example-concept-opcache-jit` |
| `api-opcache-get-status` | api | documented | PHP Manual | `php-manual-fn-opcache-get-status`, `php-manual-opcache-configuration` | `example-api-opcache-get-status` |
| `api-opcache-invalidate` | api | documented | PHP Manual; observed in the FPM test image | `php-manual-fn-opcache-invalidate`, `php-manual-fn-opcache-reset`, `php-fpm-image-8514` | `example-api-opcache-invalidate` |
| `semantic-memory-limit` | semantic | documented | PHP Manual; observed in the FPM test image | `php-manual-ini-core`, `php-manual-faq-using`, `php-fpm-image-8514` | `example-semantic-memory-limit` |
| `api-set-time-limit` | api | documented | PHP Manual | `php-manual-fn-set-time-limit`, `php-manual-info-configuration` | `example-api-set-time-limit` |
| `semantic-request-size-limits` | semantic | documented | PHP Manual | `php-manual-ini-core` | `example-semantic-request-size-limits` |
| `concept-php-ini-production-files` | concept | documented | PHP Manual; observed in the FPM test image | `php-manual-install-unix-apache2`, `php-manual-error-configuration`, `php-fpm-image-8514`, `php-migration-84-incompatible`, `php-src-php-ini-production-830`, `php-src-php-ini-production-840` | none |
| `api-pcntl-signal` | api | documented | PHP Manual | `php-manual-fn-pcntl-signal`, `php-manual-fn-pcntl-signal-dispatch`, `php-manual-pcntl-installation` | `example-api-pcntl-signal` |
| `api-pcntl-async-signals` | api | documented | PHP Manual | `php-manual-fn-pcntl-async-signals`, `php-manual-fn-pcntl-signal` | `example-api-pcntl-async-signals` |
| `concept-composer-production-install` | concept | documented | Composer documentation | `composer-doc-cli`, `php-image-composer-2114` | `example-concept-composer-production-install` |
| `concept-composer-autoloader-optimization` | concept | documented | Composer documentation | `composer-doc-autoloader-optimization`, `composer-doc-cli`, `php-image-composer-2114` | `example-concept-composer-autoloader-optimization` |
| `concept-composer-platform-check` | concept | documented | Composer documentation | `composer-doc-cli`, `composer-doc-config`, `php-image-composer-2114` | `example-concept-composer-platform-check` |

Every entity is in each snapshot from 8.0 to 8.5.

Changed existing entities: none.

### Examples

Each example on the pinned sandbox image ran there and printed exactly
its expected output (`plugins/php/tests/test_php_example_runs.py`); the
three Composer examples run Composer 2.11.4 offline in that image. The
examples for `fastcgi_finish_request()`, `pcntl_signal()`, and
`pcntl_async_signals()` need PHP-FPM or pcntl, so they ran in the FPM
test image, offline, and printed exactly theirs
(`plugins/php/tests/test_php_fpm_runs.py`).

### Entities without an example

- `tool-php-fpm`: A server, not a function: the FPM tests start it in the FPM test image, and `test_fpm_image_has_pcntl_and_the_fastcgi_client` checks the image.
- `concept-fpm-process-manager`: Needs a running pool. `test_fpm_requires_start_servers_within_the_spare_limits` and `test_fpm_pool_defaults_match_the_manual` check its facts in the FPM test image instead.
- `concept-fpm-status-page`: Needs a running pool and a FastCGI request. `test_fpm_status_page_reports_the_pool` checks it in the FPM test image.
- `concept-fpm-slow-log`: Needs a running pool and a slow request. `test_fpm_slow_log_records_a_slow_request` checks it in the FPM test image.
- `feature-opcache-preloading`: Needs OPcache enabled with `opcache.preload` at PHP's startup, which the example runner cannot set. Documented from the manual only.
- `concept-php-ini-production-files`: Files, not behavior. `test_bundled_php_ini_files_set_what_the_knowledge_states` reads both files in the FPM test image.

## PHP-FPM: what rests on observation

Observed in the FPM test image, PHP-FPM 8.5.14 (evidence `php-fpm-image-8514`):

- `php-fpm -tt` prints the pool defaults the manual states: pm.max_spawn_rate 32, pm.process_idle_timeout 10 (printed without a unit), pm.max_requests 0, request_terminate_timeout and request_slowlog_timeout 0s, request_terminate_timeout_track_finished no, request_slowlog_trace_depth 20, process.dumpable no, catch_workers_output no, decorate_workers_output yes, clear_env yes, and security.limit_extensions `.php .phar`. listen.backlog prints -1, unset, where the manual states the effective 511, so it is not checked.
- `php-fpm -t` refuses a dynamic pool whose pm.start_servers is outside pm.min_spare_servers to pm.max_spare_servers, or whose pm.max_spare_servers is above pm.max_children, and a pool run as root without `-R` or a `user`.
- `opcache_reset()` run with the `php` command (with opcache.enable_cli on) returns true and leaves PHP-FPM's cached script in place; the same call in a PHP-FPM request removes it (`test_fpm_cli_opcache_reset_leaves_the_pool_cache`, which sets opcache.file_update_protection to 0 so that files just written are cached).
- A request to pm.status_path returns the pool, process manager, and accepted conn lines.
- A request longer than request_slowlog_timeout is written to the slow log with its PHP backtrace; this works with the pool's user root and `-R`, with no extra container capability.
- A request past max_execution_time is stopped with a fatal error.
- `fastcgi_finish_request()` ends the response while the script goes on, and pcntl is loaded under the fpm-fcgi SAPI, so the FPM and pcntl signatures are read by Reflection in one FPM request.
- `php-fpm -n -d memory_limit=256` warns `Failed to set memory limit to 256 bytes` and keeps memory_limit at 128M (`test_fpm_refuses_a_memory_limit_below_its_use`).
- php.ini-production and php.ini-development, as the image ships them in `$PHP_INI_DIR`, set display_errors Off and On, display_startup_errors Off and On, error_reporting `E_ALL & ~E_DEPRECATED` and `E_ALL`, zend.assertions -1 and 1, and mysqlnd.collect_memory_statistics Off and On; both keep log_errors On and expose_php On.

### The FPM image pin

`plugins/php/tests/php_fpm.py` builds the test image from
`docker.io/library/php:8.5.14-fpm-alpine@sha256:5773ad51c021843cfb14c27c52b65ac090eb246ff49e46431379dee1b4cefe9c`,
the same PHP build as the pinned sandbox image, and adds pcntl, built
with `docker-php-ext-install` from the PHP source the image ships, and
Alpine's `fcgi` package for the `cgi-fcgi` client. The build also
installs `$PHPIZE_DEPS` and `linux-headers` with `apk`, which are not
pinned, so the compiler and the FastCGI client can change between
runs. A test run that cannot build the image skips the FPM tests,
which is a missing reading, not a pass.

## Evidence

| Evidence | Source | License |
| --- | --- | --- |
| `php-manual-install-fpm` | <https://www.php.net/manual/en/install.fpm.php> | CC-BY-3.0 |
| `php-manual-fpm-configuration` | <https://www.php.net/manual/en/install.fpm.configuration.php> | CC-BY-3.0 |
| `php-manual-fpm-status` | <https://www.php.net/manual/en/fpm.status.php> | CC-BY-3.0 |
| `php-manual-fn-fastcgi-finish-request` | <https://www.php.net/manual/en/function.fastcgi-finish-request.php> | CC-BY-3.0 |
| `php-manual-opcache-configuration` | <https://www.php.net/manual/en/opcache.configuration.php> | CC-BY-3.0 |
| `php-manual-opcache-preloading` | <https://www.php.net/manual/en/opcache.preloading.php> | CC-BY-3.0 |
| `php-manual-fn-opcache-get-status` | <https://www.php.net/manual/en/function.opcache-get-status.php> | CC-BY-3.0 |
| `php-manual-fn-opcache-invalidate` | <https://www.php.net/manual/en/function.opcache-invalidate.php> | CC-BY-3.0 |
| `php-manual-fn-opcache-reset` | <https://www.php.net/manual/en/function.opcache-reset.php> | CC-BY-3.0 |
| `php-manual-ini-core` | <https://www.php.net/manual/en/ini.core.php> | CC-BY-3.0 |
| `php-manual-info-configuration` | <https://www.php.net/manual/en/info.configuration.php> | CC-BY-3.0 |
| `php-manual-fn-set-time-limit` | <https://www.php.net/manual/en/function.set-time-limit.php> | CC-BY-3.0 |
| `php-manual-faq-using` | <https://www.php.net/manual/en/faq.using.php> | CC-BY-3.0 |
| `php-manual-install-unix-apache2` | <https://www.php.net/manual/en/install.unix.apache2.php> | CC-BY-3.0 |
| `php-manual-fn-pcntl-signal` | <https://www.php.net/manual/en/function.pcntl-signal.php> | CC-BY-3.0 |
| `php-manual-fn-pcntl-async-signals` | <https://www.php.net/manual/en/function.pcntl-async-signals.php> | CC-BY-3.0 |
| `php-manual-fn-pcntl-signal-dispatch` | <https://www.php.net/manual/en/function.pcntl-signal-dispatch.php> | CC-BY-3.0 |
| `php-manual-pcntl-installation` | <https://www.php.net/manual/en/pcntl.installation.php> | CC-BY-3.0 |
| `php-src-php-ini-production-830` | <https://github.com/php/php-src/blob/php-8.3.0/php.ini-production> | PHP-3.01 |
| `php-src-php-ini-production-840` | <https://github.com/php/php-src/blob/php-8.4.0/php.ini-production> | PHP-3.01 |
| `composer-doc-cli` | <https://getcomposer.org/doc/03-cli.md> | MIT |
| `composer-doc-config` | <https://getcomposer.org/doc/06-config.md> | MIT |
| `composer-doc-autoloader-optimization` | <https://getcomposer.org/doc/articles/autoloader-optimization.md> | MIT |
| `php-fpm-image-8514` | toolchain_observation | CC-BY-4.0 |

## Change records

- `change-php83-php-fpm-modified` (PHP 8.3, modified): A pool setting can give a default for an unset or empty environment variable.
- `change-php81-fpm-status-page-modified` (PHP 8.1, modified): The openmetrics output format was added.
- `change-php85-opcache-production-settings-behavior-changed` (PHP 8.5, behavior_changed): Changing opcache.memory_consumption after OPcache is set up fails with a warning instead of being silently ignored.
- `change-php83-opcache-preloading-modified` (PHP 8.3, modified): In the CLI and phpdbg SAPIs, preloading as root no longer needs opcache.preload_user.
- `change-php80-opcache-jit-added` (PHP 8.0, added): The JIT was added to OPcache.
- `change-php84-opcache-jit-behavior-changed` (PHP 8.4, behavior_changed): The JIT defaults changed from opcache.jit=tracing and opcache.jit_buffer_size=0 to disable and 64M; setting only jit_buffer_size no longer enables it, and a JIT that fails to initialize stops PHP at startup.
- `change-php83-opcache-get-status-modified` (PHP 8.3, modified): Each cached script's revalidate entry holds the Unix time of its next timestamp check.
- `change-php85-memory-limit-modified` (PHP 8.5, modified): max_memory_limit caps the value memory_limit may be set to.
- `change-php83-set-time-limit-behavior-changed` (PHP 8.3, behavior_changed): ZTS builds on Linux use the max execution timers by default, which count elapsed time.
- `change-php80-pcntl-async-signals-modified` (PHP 8.0, modified): enable is nullable.
- `change-php84-php-ini-production-files-modified` (PHP 8.4, modified): php.ini-production sets error_reporting to E_ALL & ~E_DEPRECATED instead of E_ALL & ~E_DEPRECATED & ~E_STRICT, since the E_STRICT level was removed.

Records rest on an 8.0 to 8.5 migration guide or on the entity's own
manual changelog, as FEATURE-057's amended rule allows (C-015). The
8.4 php.ini-production record also cites the file itself as PHP
8.3.0 and 8.4.0 ship it in php-src (PHP License 3.01), since no manual
page states the file's error_reporting line; the migration guide
states the removal of E_STRICT.

## Relationships

- `tool-php-fpm` related_to `concept-sapi` (documented)
- `concept-fpm-process-manager` related_to `tool-php-fpm` (documented)
- `concept-fpm-status-page` related_to `concept-fpm-process-manager` (documented)
- `concept-fpm-slow-log` related_to `api-set-time-limit` (documented)
- `api-fastcgi-finish-request` related_to `tool-php-fpm` (documented)
- `concept-opcache-production-settings` related_to `tool-opcache` (documented)
- `api-opcache-invalidate` related_to `concept-opcache-production-settings` (documented)
- `feature-opcache-preloading` related_to `tool-opcache` (documented)
- `concept-opcache-jit` related_to `tool-opcache` (documented)
- `api-opcache-get-status` related_to `tool-opcache` (documented)
- `semantic-request-size-limits` related_to `semantic-memory-limit` (documented)
- `concept-php-ini-production-files` related_to `tool-php-ini` (documented)
- `concept-php-ini-production-files` related_to `semantic-error-display-settings` (documented)
- `api-pcntl-async-signals` related_to `api-pcntl-signal` (documented)
- `concept-composer-production-install` related_to `concept-composer-lock` (documented)
- `concept-composer-autoloader-optimization` related_to `concept-composer-autoload` (documented)
- `concept-composer-production-install` related_to `concept-composer-autoloader-optimization` (documented)
- `concept-composer-platform-check` related_to `concept-composer-json` (documented)

## Objectives

One objective per entity in `php-8-5-curriculum` 0.6.0, from
intermediate, where the learner sets resource limits, starts from
php.ini-production, and installs for production with Composer, to
professional, where the learner reads the status page and slow log
and decides on preloading and the JIT. Every 0.5.1 objective id is
kept.

| Objective | Level | Dimension | Prerequisites |
| --- | --- | --- | --- |
| `objective-semantic-memory-limit` | intermediate | conceptual_understanding | `objective-tool-php-ini` |
| `objective-semantic-request-size-limits` | intermediate | conceptual_understanding | `objective-semantic-memory-limit` |
| `objective-api-set-time-limit` | intermediate | application_and_problem_solving | `objective-tool-php-ini` |
| `objective-concept-php-ini-production-files` | intermediate | toolchain_and_development_workflow | `objective-tool-php-ini`, `objective-semantic-error-display-settings` |
| `objective-concept-composer-production-install` | intermediate | toolchain_and_development_workflow | `objective-concept-composer-lock` |
| `objective-concept-composer-autoloader-optimization` | intermediate | toolchain_and_development_workflow | `objective-concept-composer-autoload` |
| `objective-concept-composer-platform-check` | intermediate | toolchain_and_development_workflow | `objective-concept-composer-json` |
| `objective-tool-php-fpm` | advanced | toolchain_and_development_workflow | `objective-tool-php-ini` |
| `objective-concept-fpm-process-manager` | advanced | design_and_engineering_judgment | `objective-semantic-memory-limit`, `objective-tool-php-fpm` |
| `objective-api-fastcgi-finish-request` | advanced | practical_implementation | `objective-tool-php-fpm` |
| `objective-concept-opcache-production-settings` | advanced | design_and_engineering_judgment | `objective-tool-php-ini` |
| `objective-api-opcache-get-status` | advanced | troubleshooting_and_debugging | `objective-concept-opcache-production-settings` |
| `objective-api-opcache-invalidate` | advanced | practical_implementation | `objective-concept-opcache-production-settings` |
| `objective-api-pcntl-signal` | advanced | practical_implementation | `objective-feature-closures` |
| `objective-api-pcntl-async-signals` | advanced | practical_implementation | `objective-api-pcntl-signal` |
| `objective-concept-fpm-status-page` | professional | troubleshooting_and_debugging | `objective-concept-fpm-process-manager` |
| `objective-concept-fpm-slow-log` | professional | troubleshooting_and_debugging | `objective-api-set-time-limit`, `objective-concept-fpm-process-manager` |
| `objective-feature-opcache-preloading` | professional | design_and_engineering_judgment | `objective-concept-opcache-production-settings`, `objective-tool-opcache` |
| `objective-concept-opcache-jit` | professional | conceptual_understanding | `objective-tool-opcache` |

`concept-sapi` and `tool-opcache` are professional objectives, and a
prerequisite may not sit above the objective that needs it, so the
intermediate and advanced operations objectives build on the php.ini
objective instead; the professional ones may build on both.

New learning path: `path-php-8-5-operations`, the
nineteen objectives and their prerequisites.

The upgrade curriculum 0.6.0 adds `objective-api-opcache-get-status`, `objective-api-set-time-limit`, `objective-concept-fpm-status-page`, `objective-concept-opcache-jit`, `objective-concept-opcache-production-settings`, `objective-concept-php-ini-production-files`, `objective-feature-opcache-preloading`, `objective-semantic-memory-limit`, `objective-tool-php-fpm`: the entities
with a change between PHP 8.1 and 8.5. `pcntl_async_signals()`'s only
change is at 8.0, so it is not in it.

## Taxonomy

`php-8-5-competencies` 1.5.0 adds `php-operations`: scope engineering,
category software_engineering, engineering area operations, dimensions
`understanding`, `recognition`, `implementation`, `troubleshooting`, `independence`, `retention`, criticality high,
prerequisites `php-runtime-and-configuration`, `php-composer`. Each new
objective maps to it, and every objective still maps exactly once.
`apprentice content validate` now reports design, implementation, and
problem_solving as the uncovered areas.

## Facts checked while drafting

- In the pinned CLI image, whose php-cli.ini sets memory_limit -1, `set_time_limit()` counts CPU time: `sleep(2)` under a one-second limit completes.
- `ini_set('memory_limit', '128')` warns `Failed to set memory limit to 128 bytes` and returns false; with `-n`, a startup value of 128 is refused the same way and the default 128M stays.
- `opcache_get_status()`, `opcache_invalidate()`, and `opcache_reset()` return false in the CLI, where opcache.enable_cli is 0, and `ini_set('opcache.jit', 'tracing')` warns that the JIT is disabled.
- post_max_size and upload_max_filesize cannot be changed with `ini_set()`.
- With Composer 2.11.4, `install --ignore-platform-reqs` succeeds without a required extension and the generated platform_check.php leaves it out, so the autoloader loads; `check-platform-reqs` exits 2, and so does a plain `install`. This is recorded as observed, not as a documented fact.
- `pcntl_signal()`'s handler parameter has no type in Reflection; the model records Reflection's form, and the description says `callable|int`.
- The memory_limit soft limit and memory_hard_limit_percent arrived in patch releases (8.5.12, 8.4.27, 8.3.36, 8.2.35), so they are stated in the semantics, not as change records: the snapshots are minor versions.

## Not reviewed

- Whether each objective's level and prerequisites suit learners.
- Whether the observed Composer platform-check behavior should be
  marked as version-specific in a learner's view.

## Maintainer decision

Pending. Approval changes the taxonomy and curricula status and names
the reviewer in their provenance.
