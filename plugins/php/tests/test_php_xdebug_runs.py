"""The Xdebug knowledge examples print their stated output (FEATURE-057 AC-3).

Xdebug is not in the grading sandbox. This test builds a local image from the
pinned PHP image with Xdebug 3.5.3 from PECL, whose download must match the
SHA-256 pinned in php_xdebug, and runs the examples whose test_reference names
this file there, offline, with no Xdebug setting, so Xdebug's default mode
(develop) applies. Building needs network access; when the download
cannot be reached the test skips, and a skip is a missing reading.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from php_examples import runner_script, summarize_examples, write_examples
from php_signatures import summarize_signatures, write_names
from php_xdebug import (
    XDEBUG_VERSION,
    XdebugNetworkError,
    build_xdebug_image,
    run_in_image,
)
from sandbox_support import unavailable

from open_apprentice.knowledge.models import LanguageKnowledge
from open_apprentice.language_intelligence.contract import TestOutcome
from open_apprentice.sandbox import detect_runtime

pytestmark = pytest.mark.sandbox

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT / "content-packages" / "php" / "knowledge" / "php.json"
REFERENCE = "plugins/php/tests/test_php_xdebug_runs.py"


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
def xdebug_image(
    executable: str, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[str]:
    try:
        image = build_xdebug_image(executable, tmp_path_factory.mktemp("xdebug"))
    except XdebugNetworkError as error:
        pytest.skip(f"missing reading: the Xdebug image could not be built: {error}")
    yield image


def test_xdebug_build_refuses_wrong_checksum(executable: str, tmp_path: Path) -> None:
    try:
        build_xdebug_image(executable, tmp_path, sha256="0" * 64)
    except XdebugNetworkError as error:
        pytest.skip(f"missing reading: the Xdebug image could not be built: {error}")
    except RuntimeError as error:
        assert "did NOT match" in str(error)
    else:
        pytest.fail("a download with a different SHA-256 was accepted")


def test_xdebug_image_reports_version(
    executable: str, xdebug_image: str, tmp_path: Path
) -> None:
    output = run_in_image(
        executable, xdebug_image, tmp_path, "php -r 'echo phpversion(\"xdebug\");'"
    )
    assert output == XDEBUG_VERSION


def test_every_xdebug_example_prints_its_output(
    executable: str, xdebug_image: str, tmp_path: Path
) -> None:
    knowledge = LanguageKnowledge.from_dict(json.loads(MODEL.read_text("utf-8")))
    examples = [item for item in knowledge.examples if item.test_reference == REFERENCE]
    assert examples, "no example names this test"
    project = tmp_path / "project"
    expected = write_examples(project, examples)

    output = run_in_image(
        executable,
        xdebug_image,
        project,
        runner_script(),
    )
    summary = summarize_examples(expected)(output)

    assert summary.status == TestOutcome.PASSED, summary.diagnostics
    assert set(summary.packages) == {item.related_entity for item in examples}


def test_xdebug_api_signatures_match_reflection(
    executable: str, xdebug_image: str, tmp_path: Path
) -> None:
    knowledge = LanguageKnowledge.from_dict(json.loads(MODEL.read_text("utf-8")))
    expected = {
        entity.name: entity.signature or ""
        for entity in knowledge.entities
        if entity.entity_id.startswith("api-xdebug-")
    }
    assert expected, "the model has no Xdebug api entities"
    project = tmp_path / "project"
    write_names(project, [("function", name) for name in sorted(expected)])

    output = run_in_image(
        executable,
        xdebug_image,
        project,
        "php -d display_errors=1 -d error_reporting=-1 signatures.php",
    )
    summary = summarize_signatures(expected)(output)

    assert summary.status == TestOutcome.PASSED, summary.diagnostics
    assert set(summary.packages) == set(expected)
