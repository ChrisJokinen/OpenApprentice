"""PHP-FPM and pcntl facts, observed in a test-only FPM image (FEATURE-059 AC-3).

Neither PHP-FPM nor pcntl is in the grading sandbox. This module builds a
local image from the official PHP 8.5.14 FPM image, pinned by digest in
php_fpm, with pcntl and a FastCGI client, and checks there:

- the pool defaults the knowledge states, against php-fpm -tt;
- that FPM refuses a pool whose start_servers exceeds max_children;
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
REQUEST_APIS = {"fastcgi_finish_request"}

# Pool defaults the PHP Manual's FPM configuration page states, as php-fpm
# -tt prints them. Only built-in defaults: the www.conf the official image
# ships sets other values (pm.max_children = 5 and so on).
FPM_STATED_DEFAULTS: dict[str, str] = {}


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


def test_fpm_rejects_start_servers_above_max_children(
    executable: str, fpm_image: str, tmp_path: Path
) -> None:
    pool = (
        "[global]\nerror_log = /tmp/fpm.log\n\n[bad]\nuser = www-data\n"
        "listen = 127.0.0.1:9000\npm = dynamic\npm.max_children = 2\n"
        "pm.start_servers = 3\npm.min_spare_servers = 1\npm.max_spare_servers = 2\n"
    )
    project = _project(tmp_path, {"bad.conf": pool})
    output = run_in_fpm_image(
        executable,
        fpm_image,
        project,
        "php-fpm -t -y /work/bad.conf 2>&1; echo exit=$?",
    )
    assert "start_servers" in output
    assert not output.rstrip().endswith("exit=0"), output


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
    knowledge = LanguageKnowledge.from_dict(json.loads(MODEL.read_text("utf-8")))
    expected = {
        entity.name: entity.signature or ""
        for entity in knowledge.entities
        if entity.entity_id.startswith(FPM_ONLY_APIS)
    }
    assert expected, "the model has no FPM or pcntl api entities"
    request_names = sorted(set(expected) & REQUEST_APIS)
    cli_names = sorted(set(expected) - REQUEST_APIS)
    output = ""
    if cli_names:
        project = _project(tmp_path / "cli", {})
        write_names(project, [("function", name) for name in cli_names])
        output += run_in_fpm_image(
            executable,
            fpm_image,
            project,
            "php -d display_errors=1 -d error_reporting=-1 signatures.php",
        )
    if request_names:
        project = _project(tmp_path / "requests", {})
        write_names(project, [("function", name) for name in request_names])
        response = run_in_fpm_image(
            executable,
            fpm_image,
            project,
            FPM_START + fcgi_request("/work/signatures.php"),
        )
        output = _body(response) + output
    summary = summarize_signatures(expected)(output)

    assert summary.status == TestOutcome.PASSED, summary.diagnostics
    assert set(summary.packages) == set(expected)


def test_fpm_runs_leave_no_container(executable: str, fpm_image: str) -> None:
    # Runs last in this module: every run above removes its named container.
    code, output = _run(
        executable,
        ("ps", "--all", "--filter", f"name={NAME_PREFIX}-", "--format", "{{.Names}}"),
        60,
    )
    assert code == 0, output
    assert output.strip() == "", output
