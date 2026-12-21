"""PHP project inspection and toolchain detection, with no real PHP needed."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

import pytest

from open_apprentice.language_intelligence.models import (
    EvidenceType,
    ToolStatus,
    VerificationStatus,
)
from open_apprentice.providers.process import ProcessRequest, ProcessResult
from open_apprentice_php.adapter import MAX_MANIFEST_BYTES, PhpLanguageAdapter

ENVIRONMENT = {"PHP_VERSION": "8.3.6", "PHP_OS_FAMILY": "Linux", "PHP_INT_SIZE": 8}


class FakePhp:
    """Answers like php and composer would, recording every request."""

    def __init__(self, versions: dict[str, str | None], lint_exit: int = 0) -> None:
        self.versions = versions
        self.lint_exit = lint_exit
        self.requests: list[ProcessRequest] = []

    def run(
        self,
        request: ProcessRequest,
        cancellation_event: threading.Event | None = None,
    ) -> ProcessResult:
        del cancellation_event
        self.requests.append(request)
        name = Path(request.executable).name
        version = self.versions.get(name)
        if name == "composer":
            if version is None:
                return ProcessResult("", "broken", 1, 0.01)
            return ProcessResult(
                f"Composer version {version} 2024-02-09 15:26:28\n", "", 0, 0.01
            )
        if request.arguments == ("-n", "--version"):
            if version is None:
                return ProcessResult("garbled\n", "", 0, 0.01)
            return ProcessResult(
                f"PHP {version} (cli) (built: Apr 15 2024) (NTS)\n", "", 0, 0.01
            )
        if request.arguments[:2] == ("-n", "-r"):
            return ProcessResult(json.dumps(ENVIRONMENT), "", 0, 0.01)
        if request.arguments[:2] == ("-n", "-l"):
            target = request.working_directory / request.arguments[2]
            assert target.is_file()
            if self.lint_exit:
                return ProcessResult("", "PHP Parse error", self.lint_exit, 0.01)
            return ProcessResult(
                f"No syntax errors detected in {request.arguments[2]}\n", "", 0, 0.01
            )
        raise AssertionError(f"unexpected request {request}")


def _bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *names: str) -> Path:
    directory = tmp_path / "bin"
    directory.mkdir(exist_ok=True)
    for name in names:
        stub = directory / name
        stub.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
        stub.chmod(0o755)
    monkeypatch.setenv("PATH", str(directory))
    return directory


def _project(tmp_path: Path, manifest: object | None = None) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    if manifest is not None:
        text = manifest if isinstance(manifest, str) else json.dumps(manifest)
        (project / "composer.json").write_text(text, encoding="utf-8")
    return project


def _requires(constraint: object) -> dict[str, object]:
    return {"name": "example/course", "require": {"php": constraint}}


def _tools(inspection: object) -> dict[str, object]:
    return {tool.tool_id: tool for tool in inspection.toolchains}  # type: ignore[attr-defined]


def test_toolchains_and_constraint_are_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php", "php8.2", "composer")
    fake = FakePhp({"php": "8.3.6", "php8.2": "8.2.18", "composer": "2.7.1"})
    project = _project(tmp_path, _requires("^8.2"))

    inspection = PhpLanguageAdapter(fake).discover(project)
    tools = _tools(inspection)

    assert inspection.declared_version == "^8.2"
    assert inspection.installed_version == "8.3.6"
    assert inspection.installed_versions == ("8.3.6", "8.2.18")
    assert tools["php"].status == ToolStatus.AVAILABLE  # type: ignore[attr-defined]
    assert tools["php-side-by-side-8-2-18"].version == "8.2.18"  # type: ignore[attr-defined]
    assert tools["composer"].version == "2.7.1"  # type: ignore[attr-defined]
    assert inspection.conflicts == ()
    assert inspection.toolchain_ready and inspection.environment_complete
    assert inspection.environment == {
        "PHP_VERSION": "8.3.6",
        "PHP_OS_FAMILY": "Linux",
        "PHP_INT_SIZE": "8",
    }
    assert {item.name for item in inspection.introspection} == {
        "php.PHP_VERSION",
        "php.PHP_OS_FAMILY",
        "php.PHP_INT_SIZE",
    }
    assert inspection.project["php_constraint"] == "^8.2"
    (verification,) = inspection.behavioral_verifications
    assert verification.status == VerificationStatus.PASSED
    assert inspection.unresolved_questions == ()


def test_interpreter_outside_the_constraint_is_incompatible(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php", "php8.2")
    fake = FakePhp({"php": "8.3.6", "php8.2": "8.2.18"})
    project = _project(tmp_path, _requires("^8.3"))

    inspection = PhpLanguageAdapter(fake).discover(project)
    tools = _tools(inspection)

    assert tools["php"].status == ToolStatus.AVAILABLE  # type: ignore[attr-defined]
    assert tools["php-side-by-side-8-2-18"].status == ToolStatus.INCOMPATIBLE  # type: ignore[attr-defined]
    assert inspection.conflicts == (
        "PHP 8.2.18 (php8.2) does not satisfy the composer.json constraint ^8.3.",
    )


def test_active_interpreter_outside_the_constraint_is_not_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php")
    project = _project(tmp_path, _requires("^7.4 || ~8.1.0"))

    adapter = PhpLanguageAdapter(FakePhp({"php": "8.3.6"}))
    inspection = adapter.discover(project)
    report = adapter.report(inspection, "2026-12-20T00:00:00Z")

    assert _tools(inspection)["php"].status == ToolStatus.INCOMPATIBLE  # type: ignore[attr-defined]
    assert not inspection.toolchain_ready
    (conflict,) = report.conflict_details
    assert conflict.evidence_ids == ("php-version", "project-php-constraint")
    assert conflict.applicable_versions == ("8.3.6", "^7.4 || ~8.1.0")


def test_one_or_branch_admitting_the_version_is_compatible(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php")
    project = _project(tmp_path, _requires("^7.4 || ^8.3"))

    inspection = PhpLanguageAdapter(FakePhp({"php": "8.3.6"})).discover(project)

    assert inspection.conflicts == ()
    assert inspection.toolchain_ready


def test_commands_never_run_in_the_project_or_read_php_ini(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php", "php8.2", "composer")
    fake = FakePhp({"php": "8.3.6", "php8.2": "8.2.18", "composer": "2.7.1"})
    project = _project(tmp_path, _requires("^8.2"))

    PhpLanguageAdapter(fake).discover(project)

    assert fake.requests
    for request in fake.requests:
        assert not request.working_directory.resolve().is_relative_to(project.resolve())
        assert not request.working_directory.exists()  # a removed temporary
        if Path(request.executable).name == "composer":
            assert "--no-plugins" in request.arguments
            assert (request.environment or {}).get("COMPOSER_DISABLE_NETWORK") == "1"
        else:
            assert request.arguments[0] == "-n"


def test_symlinked_php_is_listed_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = _bin(tmp_path, monkeypatch, "php8.3")
    (directory / "php").symlink_to(directory / "php8.3")
    fake = FakePhp({"php": "8.3.6", "php8.3": "8.3.6"})

    inspection = PhpLanguageAdapter(fake).discover(_project(tmp_path))

    assert [
        tool.tool_id for tool in inspection.toolchains if "php" in tool.tool_id
    ] == [
        "php",
        "php-lint",
    ]
    assert inspection.installed_versions == ("8.3.6",)


def test_versioned_interpreter_inside_the_project_is_never_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php")
    project = _project(tmp_path, _requires("^8.2"))
    planted = project / "bin"
    planted.mkdir()
    (planted / "php8.1").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (planted / "php8.1").chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join([os.environ["PATH"], str(planted)]))
    fake = FakePhp({"php": "8.3.6"})

    PhpLanguageAdapter(fake).discover(project)

    assert all(Path(item.executable).name != "php8.1" for item in fake.requests)


@pytest.mark.parametrize(
    ("manifest", "reason"),
    [
        (None, "No composer.json"),
        ("{not json", "could not be read"),
        ("[]", "not a JSON object"),
        ({"name": "x"}, "does not require a PHP version"),
        ({"require": ["php"]}, "require is not an object"),
        (_requires(8.2), "require.php is not a string"),
        (_requires("^8.2@dev"), "could not be evaluated"),
    ],
)
def test_unusable_manifest_is_recorded_without_a_compatibility_claim(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    manifest: object | None,
    reason: str,
) -> None:
    _bin(tmp_path, monkeypatch, "php")
    project = _project(tmp_path, manifest)

    inspection = PhpLanguageAdapter(FakePhp({"php": "8.3.6"})).discover(project)

    assert inspection.conflicts == ()
    assert _tools(inspection)["php"].status == ToolStatus.AVAILABLE  # type: ignore[attr-defined]
    assert any(reason in item for item in inspection.unresolved_questions), (
        inspection.unresolved_questions
    )


def test_symlinked_or_oversized_manifest_is_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php")
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps(_requires("^7.0")), encoding="utf-8")
    linked = _project(tmp_path)
    (linked / "composer.json").symlink_to(outside)
    large = tmp_path / "large"
    large.mkdir()
    (large / "composer.json").write_text(
        " " * (MAX_MANIFEST_BYTES + 1), encoding="utf-8"
    )
    adapter = PhpLanguageAdapter(FakePhp({"php": "8.3.6"}))

    for project, reason in ((linked, "symbolic link"), (large, "1 MiB")):
        inspection = adapter.discover(project)
        assert inspection.declared_version is None
        assert any(reason in item for item in inspection.unresolved_questions)


def test_missing_php_is_reported_not_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch)
    fake = FakePhp({})

    inspection = PhpLanguageAdapter(fake).discover(
        _project(tmp_path, _requires("^8.2"))
    )

    assert _tools(inspection)["php"].status == ToolStatus.NOT_INSTALLED  # type: ignore[attr-defined]
    assert _tools(inspection)["composer"].status == ToolStatus.NOT_INSTALLED  # type: ignore[attr-defined]
    assert inspection.installed_version is None
    assert not inspection.toolchain_ready
    assert inspection.behavioral_verifications == ()
    assert fake.requests == []
    assert any("not installed" in item for item in inspection.unresolved_questions)


def test_unparseable_version_is_version_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php", "composer")
    fake = FakePhp({"php": None, "composer": None})

    inspection = PhpLanguageAdapter(fake).discover(
        _project(tmp_path, _requires("^8.2"))
    )

    assert _tools(inspection)["php"].status == ToolStatus.VERSION_UNKNOWN  # type: ignore[attr-defined]
    assert _tools(inspection)["composer"].status == ToolStatus.FAILED  # type: ignore[attr-defined]
    assert inspection.installed_version is None
    assert inspection.conflicts == ()


def test_failed_lint_is_a_failed_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php")

    inspection = PhpLanguageAdapter(FakePhp({"php": "8.3.6"}, lint_exit=255)).discover(
        _project(tmp_path)
    )

    (verification,) = inspection.behavioral_verifications
    assert verification.status == VerificationStatus.FAILED
    assert any("lint" in item for item in inspection.unresolved_questions)


def test_report_words_versions_and_constraint_as_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php", "php8.2", "composer")
    adapter = PhpLanguageAdapter(
        FakePhp({"php": "8.3.6", "php8.2": "8.2.18", "composer": "2.7.1"})
    )
    inspection = adapter.discover(_project(tmp_path, _requires("^8.2")))

    report = adapter.report(inspection, "2026-12-20T00:00:00Z")
    evidence = {item.evidence_id: item for item in report.evidence}

    assert set(evidence) == {
        "php-version",
        "project-php-constraint",
        "versioned-php-side-by-side-8-2-18",
        "composer-version",
    }
    assert evidence["project-php-constraint"].description == (
        "composer.json requires PHP ^8.2."
    )
    assert all(
        item.evidence_type == EvidenceType.TOOLCHAIN_OBSERVATION
        for item in report.evidence
    )
    assert {
        claim for finding in report.findings for claim in finding.evidence_ids
    } == set(evidence)
    assert report.conflict_details == ()
    assert set(report.stage_notes) == {
        "toolchain_discovery",
        "environment_inspection",
        "documentation_source_discovery",
        "compiler_introspection",
        "behavioral_verification",
    }


def test_php_and_composer_inside_the_project_are_never_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A project's vendor/bin on PATH (direnv) must not run project code."""
    _bin(tmp_path, monkeypatch, "php", "composer")
    project = _project(tmp_path, _requires("^8.2"))
    for name in ("vendor/bin/composer", "bin/php"):
        planted = project / name
        planted.parent.mkdir(parents=True, exist_ok=True)
        planted.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        planted.chmod(0o755)
    monkeypatch.setenv(
        "PATH",
        os.pathsep.join(
            [str(project / "vendor/bin"), str(project / "bin"), os.environ["PATH"]]
        ),
    )
    fake = FakePhp({"php": "8.3.6", "composer": "2.7.1"})

    inspection = PhpLanguageAdapter(fake).discover(project)
    tools = _tools(inspection)

    assert fake.requests == []
    assert tools["php"].status == ToolStatus.NOT_EXECUTABLE  # type: ignore[attr-defined]
    assert tools["composer"].status == ToolStatus.NOT_EXECUTABLE  # type: ignore[attr-defined]
    assert not inspection.toolchain_ready
    inside = [
        item for item in inspection.unresolved_questions if "inside the project" in item
    ]
    assert len(inside) == 2, inspection.unresolved_questions


def test_distribution_version_suffix_keeps_versions_consistent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ubuntu's PHP_VERSION is 8.1.2-1ubuntu2.19; the toolchain says 8.1.2."""
    _bin(tmp_path, monkeypatch, "php")
    monkeypatch.setitem(ENVIRONMENT, "PHP_VERSION", "8.1.2-1ubuntu2.19")
    fake = FakePhp({"php": "8.1.2-1ubuntu2.19"})

    inspection = PhpLanguageAdapter(fake).discover(
        _project(tmp_path, _requires("^8.1"))
    )

    assert inspection.installed_version == "8.1.2"
    assert inspection.environment["PHP_VERSION"] == "8.1.2-1ubuntu2.19"
    assert {item.applicable_version for item in inspection.introspection} == {"8.1.2"}


def test_commands_run_with_a_path_free_of_project_and_relative_folders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Composer starts through '#!/usr/bin/env php', which searches PATH."""
    outside = _bin(tmp_path, monkeypatch, "php", "composer")
    project = _project(tmp_path, _requires("^8.2"))
    (project / "bin").mkdir()
    planted = project / "bin" / "php"
    planted.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    planted.chmod(0o755)
    # The outside folder comes first, so php and composer resolve outside.
    monkeypatch.setenv(
        "PATH", os.pathsep.join([str(outside), str(project / "bin"), "relative/bin"])
    )
    fake = FakePhp({"php": "8.3.6", "composer": "2.7.1"})

    PhpLanguageAdapter(fake).discover(project)

    assert {Path(item.executable).name for item in fake.requests} >= {"composer"}
    for request in fake.requests:
        path = (request.environment or {}).get("PATH")
        assert path == str(outside.resolve()), (request.executable, path)


def test_executable_found_through_a_relative_path_entry_is_run_by_absolute_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", "bin")
    fake = FakePhp({"php": "8.3.6"})

    PhpLanguageAdapter(fake).discover(_project(tmp_path, _requires("^8.2")))

    assert fake.requests
    assert all(Path(item.executable).is_absolute() for item in fake.requests)


def test_constraint_with_an_oversized_number_is_unreadable_not_a_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php")
    project = _project(tmp_path, _requires("^" + "9" * 5000))

    inspection = PhpLanguageAdapter(FakePhp({"php": "8.3.6"})).discover(project)

    assert inspection.conflicts == ()
    assert any(
        "could not be evaluated" in item for item in inspection.unresolved_questions
    )


# FEATURE-043: ids, labels, and pre-releases.


def test_same_version_interpreters_get_distinct_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = _bin(tmp_path, monkeypatch, "php", "php8.3", "php83")
    second = tmp_path / "other"
    second.mkdir()
    (second / "php8.3").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    (second / "php8.3").chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join([str(first), str(second)]))
    adapter = PhpLanguageAdapter(
        FakePhp({"php": "8.4.1", "php8.3": "8.3.6", "php83": "8.3.6"})
    )

    inspection = adapter.discover(_project(tmp_path, _requires("^8.4")))
    report = adapter.report(inspection, "2026-12-20T00:00:00Z")
    ids = [tool.tool_id for tool in inspection.toolchains]

    side = [item for item in ids if item.startswith("php-side-by-side-")]
    assert len(side) == 3 and len(set(side)) == 3, side
    assert "php-side-by-side-8-3-6" in side
    evidence_ids = [item.evidence_id for item in report.evidence]
    assert len(evidence_ids) == len(set(evidence_ids))
    assert len({item.evidence_ids for item in report.conflict_details}) == 3


def test_linked_versioned_php_is_labelled_by_its_path_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = _bin(tmp_path, monkeypatch, "php")
    real = tmp_path / "opt" / "php" / "8.2" / "bin" / "php"
    real.parent.mkdir(parents=True)
    real.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    real.chmod(0o755)
    (directory / "php8.2").symlink_to(real)
    fake = FakePhp({"php": "8.3.6", "php8.2": "8.2.18"})

    inspection = PhpLanguageAdapter(fake).discover(
        _project(tmp_path, _requires("^8.3"))
    )
    tool = _tools(inspection)["php-side-by-side-8-2-18"]

    assert tool.executable == "php8.2"  # type: ignore[attr-defined]
    assert tool.name == "PHP interpreter (php8.2)"  # type: ignore[attr-defined]
    assert inspection.conflicts == (
        "PHP 8.2.18 (php8.2) does not satisfy the composer.json constraint ^8.3.",
    )


@pytest.mark.parametrize(
    "version", ["8.4.0RC1", "8.4.0-dev", "8.4.0beta2", "8.4.0alpha1"]
)
def test_pre_release_is_recorded_and_not_judged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: str
) -> None:
    _bin(tmp_path, monkeypatch, "php")

    inspection = PhpLanguageAdapter(FakePhp({"php": version})).discover(
        _project(tmp_path, _requires("8.4.0"))
    )

    assert inspection.installed_version == version
    assert _tools(inspection)["php"].status == ToolStatus.AVAILABLE  # type: ignore[attr-defined]
    assert inspection.conflicts == ()
    assert any("not judged" in item for item in inspection.unresolved_questions)


def test_distribution_suffix_is_still_judged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _bin(tmp_path, monkeypatch, "php")

    inspection = PhpLanguageAdapter(FakePhp({"php": "8.1.2-1ubuntu2.19"})).discover(
        _project(tmp_path, _requires("^8.3"))
    )

    assert inspection.installed_version == "8.1.2"
    assert _tools(inspection)["php"].status == ToolStatus.INCOMPATIBLE  # type: ignore[attr-defined]
    assert not any("not judged" in item for item in inspection.unresolved_questions)


def test_versioned_php_through_a_linked_project_folder_runs_the_checked_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A project folder on PATH that links outside must not be run through."""
    outside = _bin(tmp_path, monkeypatch, "php", "php8.2")
    project = _project(tmp_path, _requires("^8.2"))
    (project / "bin").symlink_to(outside, target_is_directory=True)
    monkeypatch.setenv("PATH", os.pathsep.join([str(project / "bin"), str(outside)]))
    monkeypatch.setattr(
        "open_apprentice_php.adapter.shutil.which",
        lambda name: str(outside / name) if name == "php" else None,
    )
    fake = FakePhp({"php": "8.3.6", "php8.2": "8.2.18"})

    PhpLanguageAdapter(fake).discover(project)
    run = [Path(item.executable) for item in fake.requests]

    assert outside / "php8.2" in run
    assert not any(path.is_relative_to(project) for path in run), run


def test_php_linked_from_a_project_reached_through_a_linked_folder_is_never_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With /alias -> /real, /alias/project/bin/php is still the project's."""
    outside = _bin(tmp_path, monkeypatch, "php")
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "alias").symlink_to(real, target_is_directory=True)
    project = tmp_path / "alias" / "project"
    project.mkdir()
    (project / "composer.json").write_text(json.dumps(_requires("^8.2")), "utf-8")
    (project / "bin").mkdir()
    (project / "bin" / "php").symlink_to(outside / "php")
    monkeypatch.setenv("PATH", str(project / "bin"))
    fake = FakePhp({"php": "8.3.6"})

    inspection = PhpLanguageAdapter(fake).discover(project)

    assert fake.requests == []
    assert _tools(inspection)["php"].status == ToolStatus.NOT_EXECUTABLE  # type: ignore[attr-defined]
    assert any(
        "inside the project (<project>/bin/php)" in item
        for item in inspection.unresolved_questions
    ), inspection.unresolved_questions
