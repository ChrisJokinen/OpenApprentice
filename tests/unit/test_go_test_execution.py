"""The Go adapter's test-execution capability (FEATURE-021 AC-2, Q-030, Q-032)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence import contract
from open_apprentice.language_intelligence.contract import (
    AdapterCapability,
    TestOutcome,
)
from open_apprentice.language_intelligence.go import GoLanguageAdapter
from open_apprentice.language_intelligence.registry import LanguageAdapterRegistry

DIGEST = "sha256:69a66737734b5ce5a8fd0d5f4a6f2cfa052d4c5771d9617947b0603680551deb"


def _module(tmp_path: Path, body: str = "") -> Path:
    (tmp_path / "go.mod").write_text(
        "module example.com/grading\n\ngo 1.27\n" + body, encoding="utf-8"
    )
    return tmp_path


def test_go_declares_test_execution_and_loads() -> None:
    adapter = GoLanguageAdapter()

    assert AdapterCapability.TEST_EXECUTION in adapter.capabilities
    assert isinstance(adapter, contract.TestExecutionAdapter)
    assert LanguageAdapterRegistry(builtins=(GoLanguageAdapter,)).ids() == ("go",)


def test_the_pinned_image_is_the_official_golang_image_by_digest() -> None:
    (image,) = GoLanguageAdapter().sandbox_images()

    assert image.pinned_reference == f"docker.io/library/golang@{DIGEST}"
    assert image.toolchain_version == "go1.27.5"
    assert image.label == f"docker.io/library/golang:1.27.5@{DIGEST}"


@pytest.mark.parametrize("version", ["go1.27", "go1.27.5", "1.27"])
def test_a_standard_library_module_runs_go_test_offline(
    tmp_path: Path, version: str
) -> None:
    plan = GoLanguageAdapter().test_execution_plan(version, _module(tmp_path), 90)

    assert plan.method == "go test"
    assert plan.image.digest == DIGEST
    assert plan.test_command == ("go", "test", "-json", "-timeout=90s", "./...")
    assert plan.prepare_command is None
    assert plan.test_environment["GOPROXY"] == "off"
    assert plan.test_environment["GOTOOLCHAIN"] == "local"
    assert plan.test_environment["GOMODCACHE"].startswith("/deps")


def test_a_module_with_requirements_downloads_them_first(tmp_path: Path) -> None:
    project = _module(tmp_path, "require golang.org/x/text v0.20.0\n")

    plan = GoLanguageAdapter().test_execution_plan("go1.27", project, 90)

    assert plan.prepare_command == ("go", "mod", "download")
    assert "GOPROXY" not in plan.prepare_environment
    assert plan.prepare_environment["GOMODCACHE"] == plan.test_environment["GOMODCACHE"]


@pytest.mark.parametrize("version", ["go1.26", "go1.2", "go1.27.4", "latest"])
def test_a_version_without_a_pinned_image_is_refused(
    tmp_path: Path, version: str
) -> None:
    with pytest.raises(InvalidInputError, match="go1.27.5"):
        GoLanguageAdapter().test_execution_plan(version, _module(tmp_path), 90)


def test_the_output_summary_comes_from_go_test_json() -> None:
    events = [
        {"Action": "run", "Package": "p", "Test": "TestA"},
        {"Action": "fail", "Package": "p", "Test": "TestA"},
        {"Action": "fail", "Package": "p"},
    ]
    summary = GoLanguageAdapter().summarize_test_output(
        "".join(json.dumps(item) + "\n" for item in events)
    )

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("p.TestA",)
