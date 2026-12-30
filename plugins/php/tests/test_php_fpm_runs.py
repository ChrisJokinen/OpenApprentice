"""PHP-FPM and pcntl facts, observed in a test-only FPM image (FEATURE-059 AC-3).

Neither PHP-FPM nor pcntl is in the grading sandbox. This module builds a
local image from the official PHP 8.5.14 FPM image, pinned by digest in
php_fpm, with pcntl and a FastCGI client, and checks there:

- the pool defaults the knowledge states, against php-fpm -tt;
- that FPM refuses a pool whose start_servers is outside its spare-server
  limits, or whose max_spare_servers exceeds max_children;
- that the CLI's opcache_reset() leaves PHP-FPM's cache alone;
- the status page, the slow log, and max_execution_time, by real requests;
- the examples whose test_reference names this file, and the signatures of
  the api entities that exist only in this image.

Building needs network access; when a download cannot be reached the tests
skip, and a skip is a missing reading. Each run is a named container that is
removed afterwards, and the last test checks that none is left.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from php_examples import END, MARKER, runner_script, summarize_examples, write_examples
from php_fpm import (
    FPM_CONF,
    FPM_START,
    NAME_PREFIX,
    FpmNetworkError,
    build_fpm_image,
    fcgi_request,
    run_in_fpm_image,
)
from php_signatures import summarize_signatures, write_names
from php_xdebug import _run
from sandbox_support import unavailable

from open_apprentice.knowledge.models import LanguageKnowledge
from open_apprentice.language_intelligence.contract import TestOutcome
from open_apprentice.sandbox import detect_runtime

pytestmark = pytest.mark.sandbox

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT / "content-packages" / "php" / "knowledge" / "php.json"
REFERENCE = "plugins/php/tests/test_php_fpm_runs.py"
# Examples that run as an FPM request; the other examples naming this file
# run with the image's php CLI.
REQUEST_EXAMPLES = {"api-fastcgi-finish-request"}
# Api entities that exist only in this image (test_php_signature_runs.py
# skips them). fastcgi_finish_request exists only under the FPM SAPI.
FPM_ONLY_APIS = ("api-fastcgi-finish-request", "api-pcntl-")

# Pool defaults the PHP Manual's FPM configuration page states
# (install.fpm.configuration, retrieved 2026-12-29), as php-fpm -tt prints
# them: a time the page gives as 10s prints as 10, and a timeout of 0 as 0s.
# Only built-in defaults: the www.conf the official image ships sets other
# values (pm.max_children = 5 and so on). listen.backlog is left out: the
# page states the effective value (511 on Linux), and -tt prints the unset
# setting (-1).
FPM_STATED_DEFAULTS: dict[str, str] = {
    "pm.max_spawn_rate": "32",
    "pm.process_idle_timeout": "10",
    "pm.max_requests": "0",
    "request_terminate_timeout": "0s",
    "request_terminate_timeout_track_finished": "no",
    "request_slowlog_timeout": "0s",
    "request_slowlog_trace_depth": "20",
    "process.dumpable": "no",
    "catch_workers_output": "no",
    "decorate_workers_output": "yes",
    "clear_env": "yes",
    "security.limit_extensions": ".php .phar",
}


@pytest.fixture(scope="module", params=["docker", "podman"])
def executable(request: pytest.FixtureRequest) -> str:
    name = request.param
    found = detect_runtime(
        which=lambda item: shutil.which(item) if item == name else None
    )
    if found.runtime is None:
        unavailable(name, "; ".join(n for n in found.notes if n.startswith(name)))
    assert found.runtime is not None
    return found.runtime.executable


@pytest.fixture(scope="module")
def fpm_image(
    executable: str, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[str]:
    try:
        image = build_fpm_image(executable, tmp_path_factory.mktemp("fpm"))
    except FpmNetworkError as error:
        pytest.skip(f"missing reading: the FPM image could not be built: {error}")
    yield image


def _project(tmp_path: Path, files: dict[str, str]) -> Path:
    project = tmp_path / "project"
    project.mkdir(parents=True, exist_ok=True)
    (project / "fpm.conf").write_text(FPM_CONF, "utf-8")
    for name, text in files.items():
        (project / name).write_text(text, "utf-8")
    return project


def _body(response: str) -> str:
    """The response body: what follows the first blank line of the headers."""
    return re.split(r"\r?\n\r?\n", response, maxsplit=1)[-1]


def test_fpm_image_has_pcntl_and_the_fastcgi_client(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    output = run_in_fpm_image(
        executable, fpm_image, tmp_path, "php -m && command -v cgi-fcgi"
    )
    assert "pcntl" in output.splitlines()
    assert output.rstrip().endswith("cgi-fcgi")


def test_fpm_pool_defaults_match_the_manual(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    assert FPM_STATED_DEFAULTS, "no pool default is stated"
    pool = (
        "[global]\nerror_log = /tmp/fpm.log\n\n[defaults]\nuser = www-data\n"
        "listen = 127.0.0.1:9000\npm = dynamic\npm.max_children = 5\n"
        "pm.start_servers = 2\npm.min_spare_servers = 1\npm.max_spare_servers = 3\n"
    )
    project = _project(tmp_path, {"defaults.conf": pool})
    output = run_in_fpm_image(
        executable, fpm_image, project, "php-fpm -tt -y /work/defaults.conf 2>&1"
    )
    dumped = dict(re.findall(r"NOTICE:\s+(\S+) = (.*?)\s*$", output, re.MULTILINE))
    for key, value in FPM_STATED_DEFAULTS.items():
        assert dumped.get(key) == value, (key, dumped.get(key), output)


def test_fpm_requires_start_servers_within_the_spare_limits(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    # pm.start_servers 8 is within pm.max_children 10 but above
    # pm.max_spare_servers 6; pm.max_spare_servers 12 is above max_children.
    pools = {
        "start.conf": (10, 8, 2, 6),
        "spare.conf": (10, 4, 2, 12),
    }
    files = {
        name: (
            f"[global]\nerror_log = /tmp/fpm.log\n\n[bad]\nuser = www-data\n"
            f"listen = 127.0.0.1:9000\npm = dynamic\npm.max_children = {children}\n"
            f"pm.start_servers = {start}\npm.min_spare_servers = {low}\n"
            f"pm.max_spare_servers = {high}\n"
        )
        for name, (children, start, low, high) in pools.items()
    }
    project = _project(tmp_path, files)
    output = run_in_fpm_image(
        executable,
        fpm_image,
        project,
        "for f in start spare; do php-fpm -t -y /work/$f.conf 2>&1; echo exit=$?; done",
    )
    assert (
        "pm.start_servers(8) must not be less than pm.min_spare_servers(2) "
        "and not greater than pm.max_spare_servers(6)"
    ) in output, output
    assert (
        "pm.min_spare_servers(2) and pm.max_spare_servers(12) cannot be greater "
        "than pm.max_children(10)"
    ) in output, output
    assert "exit=0" not in output, output


def test_fpm_cli_opcache_reset_leaves_the_pool_cache(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    # The CLI's opcache_reset() empties the CLI process's cache only; a reset
    # in a request PHP-FPM serves empties the pool's.
    status = (
        "<?php\n$s = opcache_get_status();\n"
        "echo isset($s['scripts']['/work/cached.php']) ? 'in cache' : 'not in cache', "
        '"\\n";\n'
    )
    project = _project(
        tmp_path,
        {
            "cached.php": '<?php\necho "cached\\n";\n',
            "status.php": status,
            "reset.php": "<?php\nvar_dump(opcache_reset());\n",
            # Cache files just written: by default OPcache skips files
            # changed in the last two seconds (opcache.file_update_protection).
            "fpm.conf": FPM_CONF
            + "php_admin_value[opcache.file_update_protection] = 0\n",
        },
    )
    output = run_in_fpm_image(
        executable,
        fpm_image,
        project,
        FPM_START
        + fcgi_request("/work/cached.php")
        + "\necho; echo STEP1; "
        + fcgi_request("/work/status.php")
        + "\necho; echo STEP2; "
        + "php -d opcache.enable_cli=1 -r 'var_dump(opcache_reset());'"
        + "\necho STEP3; "
        + fcgi_request("/work/status.php")
        + "\necho; echo STEP4; "
        + fcgi_request("/work/reset.php")
        + "\necho; echo STEP5; "
        + fcgi_request("/work/status.php")
        + "\n",
    )
    steps = re.split(r"^STEP\d$", output, flags=re.MULTILINE)
    assert len(steps) == 6, output
    assert "in cache" in steps[1] and "not in cache" not in steps[1], output
    assert "bool(true)" in steps[2], output
    assert "in cache" in steps[3] and "not in cache" not in steps[3], output
    assert "bool(true)" in steps[4], output
    assert "not in cache" in steps[5], output


def test_fpm_refuses_a_memory_limit_below_its_use(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    # A bare number is bytes: at startup PHP refuses 256 bytes, which is less
    # than it already uses, and keeps the default, 128M.
    project = _project(tmp_path, {})
    output = run_in_fpm_image(
        executable,
        fpm_image,
        project,
        "php-fpm -n -d memory_limit=256 -i 2>&1",
    )
    assert "Failed to set memory limit to 256 bytes" in output, output
    assert "memory_limit => 128M => 128M" in output, output


def test_fpm_status_page_reports_the_pool(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    project = _project(tmp_path, {})
    output = run_in_fpm_image(
        executable,
        fpm_image,
        project,
        FPM_START + fcgi_request("/status"),
    )
    body = _body(output)
    assert re.search(r"^pool:\s+probe$", body, re.MULTILINE), output
    assert re.search(r"^process manager:\s+static$", body, re.MULTILINE), output
    assert re.search(r"^accepted conn:\s+\d+$", body, re.MULTILINE), output


def test_fpm_slow_log_records_a_slow_request(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    script = (
        "<?php\nfunction slow_work(): void\n{\n    sleep(2);\n}\n"
        "slow_work();\necho 'done';\n"
    )
    project = _project(tmp_path, {"slow.php": script})
    output = run_in_fpm_image(
        executable,
        fpm_image,
        project,
        FPM_START
        + fcgi_request("/work/slow.php")
        + " > /dev/null; sleep 0.5; cat /tmp/slow.log",
    )
    assert "slow_work()" in output, output
    assert "sleep()" in output, output


def test_fpm_max_execution_time_stops_a_request(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    script = "<?php\nini_set('max_execution_time', '1');\nwhile (true) {\n}\n"
    project = _project(tmp_path, {"busy.php": script})
    output = run_in_fpm_image(
        executable,
        fpm_image,
        project,
        FPM_START + fcgi_request("/work/busy.php") + "; sleep 0.5; cat /tmp/fpm.log",
    )
    assert "Maximum execution time of 1 second exceeded" in output, output


def _request_runner(names: list[str]) -> str:
    """Run each request example through the pool, in the runner's format."""
    lines = [FPM_START]
    for name in names:
        lines.append(
            f"{fcgi_request(f'/work/examples/{name}.php')} > /tmp/response 2>&1\n"
            f"code=$?\nprintf '%s %s %s\\n' '{MARKER}' '{name}' \"$code\"\n"
            "sed '1,/^\\r\\{0,1\\}$/d' /tmp/response\n"
            f"printf '\\n%s\\n' '{END}'"
        )
    return "\n".join(lines) + "\n"


def test_every_fpm_example_prints_its_output(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    knowledge = LanguageKnowledge.from_dict(json.loads(MODEL.read_text("utf-8")))
    examples = [item for item in knowledge.examples if item.test_reference == REFERENCE]
    assert examples, "no example names this test"
    requests = [item for item in examples if item.related_entity in REQUEST_EXAMPLES]
    cli = [item for item in examples if item.related_entity not in REQUEST_EXAMPLES]
    outputs = ""
    if cli:
        project = _project(tmp_path / "cli", {})
        write_examples(project, cli)
        outputs += run_in_fpm_image(executable, fpm_image, project, runner_script())
    if requests:
        project = _project(tmp_path / "requests", {})
        write_examples(project, requests)
        outputs += run_in_fpm_image(
            executable,
            fpm_image,
            project,
            _request_runner(sorted(item.related_entity for item in requests)),
        )
    expected = write_examples(tmp_path / "expected", examples)
    summary = summarize_examples(expected)(outputs)

    assert summary.status == TestOutcome.PASSED, summary.diagnostics
    assert set(summary.packages) == {item.related_entity for item in examples}


def test_fpm_and_pcntl_signatures_match_reflection(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    # One FPM request renders them all: fastcgi_finish_request exists only
    # under the FPM SAPI, and pcntl is loaded there too.
    knowledge = LanguageKnowledge.from_dict(json.loads(MODEL.read_text("utf-8")))
    expected = {
        entity.name: entity.signature or ""
        for entity in knowledge.entities
        if entity.entity_id.startswith(FPM_ONLY_APIS)
    }
    assert expected, "the model has no FPM or pcntl api entities"
    project = _project(tmp_path, {})
    write_names(project, [("function", name) for name in sorted(expected)])
    response = run_in_fpm_image(
        executable,
        fpm_image,
        project,
        FPM_START + fcgi_request("/work/signatures.php"),
    )
    summary = summarize_signatures(expected)(_body(response))

    assert summary.status == TestOutcome.PASSED, summary.diagnostics
    assert set(summary.packages) == set(expected)


# The settings the knowledge states for the bundled php.ini files
# (concept-php-ini-production-files), as the official image ships them.
BUNDLED_INI = {
    "production": {
        "display_errors": "Off",
        "display_startup_errors": "Off",
        "error_reporting": "E_ALL & ~E_DEPRECATED",
        "zend.assertions": "-1",
        "log_errors": "On",
    },
    "development": {
        "display_errors": "On",
        "display_startup_errors": "On",
        "error_reporting": "E_ALL",
        "zend.assertions": "1",
        "log_errors": "On",
    },
}


def test_bundled_php_ini_files_set_what_the_knowledge_states(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    for kind, settings in BUNDLED_INI.items():
        output = run_in_fpm_image(
            executable,
            fpm_image,
            tmp_path,
            f'grep -E "^[a-z_.]+ = " "$PHP_INI_DIR/php.ini-{kind}"',
        )
        found = dict(
            line.split(" = ", 1) for line in output.splitlines() if " = " in line
        )
        for name, value in settings.items():
            assert found.get(name) == value, (kind, name, found.get(name))
    quick = run_in_fpm_image(
        executable,
        fpm_image,
        tmp_path,
        'grep -c "Quick Reference" "$PHP_INI_DIR/php.ini-production"',
    )
    assert quick.strip() != "0"


def test_fpm_runs_leave_no_container(executable: str, fpm_image: str) -> None:
    # Runs last in this module: every run above removes its named container.
    code, output = _run(
        executable,
        ("ps", "--all", "--filter", f"name={NAME_PREFIX}-", "--format", "{{.Names}}"),
        60,
    )
    assert code == 0, output
    assert output.strip() == "", output
