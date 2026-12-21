"""The PHP adapter's sandbox test plan, lock checks, and wrapper (FEATURE-044)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from open_apprentice.assessment.recording import version_covered
from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.contract import TestOutcome
from open_apprentice.language_intelligence.registry import (
    LanguageAdapterRegistry,
    installed_entry_points,
)
from open_apprentice_php.adapter import (
    PHP_SANDBOX_IMAGES,
    PHP_TEST_METHOD,
    PHPUNIT_WRAPPER,
    PhpLanguageAdapter,
)
from open_apprentice_php.teamcity import TIMED_OUT_MARKER

ADAPTER = PhpLanguageAdapter()
PHPUNIT_LOCK = {
    "packages": [],
    "packages-dev": [{"name": "phpunit/phpunit", "version": "13.5.4"}],
}


def _project(tmp_path: Path, lock: object | None = PHPUNIT_LOCK) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    (project / "composer.json").write_text("{}", encoding="utf-8")
    if lock is not None:
        text = lock if isinstance(lock, str) else json.dumps(lock)
        (project / "composer.lock").write_text(text, encoding="utf-8")
    return project


def test_the_pinned_image_is_the_composer_image_by_digest() -> None:
    (image,) = ADAPTER.sandbox_images()

    assert image == PHP_SANDBOX_IMAGES[0]
    assert image.repository == "docker.io/library/composer"
    assert image.digest.startswith("sha256:") and len(image.digest) == 71
    assert image.toolchain_version.startswith("PHP 8.5.")


def test_registry_accepts_php_test_execution() -> None:
    registry = LanguageAdapterRegistry(entry_points=installed_entry_points())

    assert registry.failures() == ()
    registry.require("php", "test_execution", "test execution")  # type: ignore[arg-type]


@pytest.mark.parametrize("version", ["8.5", "PHP 8.5", "php8.5"])
def test_plan_for_the_pinned_version(tmp_path: Path, version: str) -> None:
    plan = ADAPTER.test_execution_plan(version, _project(tmp_path), 120)

    assert plan.method == PHP_TEST_METHOD == "phpunit"
    assert plan.image == PHP_SANDBOX_IMAGES[0]
    assert plan.prepare_command == (
        "composer",
        "install",
        "--no-scripts",
        "--no-plugins",
        "--no-interaction",
        "--no-progress",
        "--prefer-dist",
    )
    assert plan.prepare_environment == {
        "COMPOSER_VENDOR_DIR": "/deps/vendor",
        "COMPOSER_BIN_DIR": "/deps/vendor/bin",
        "COMPOSER_HOME": "/tmp/composer",
        "COMPOSER_CACHE_DIR": "/tmp/composer-cache",
        "HOME": "/tmp",
    }
    assert plan.test_command == ("sh", "-c", PHPUNIT_WRAPPER, "sh", "120s")
    assert plan.test_environment == {
        "OPEN_APPRENTICE_VENDOR": "/deps/vendor",
        "HOME": "/tmp",
    }
    assert plan.host_environment == {}


def test_plan_for_the_full_pinned_version(tmp_path: Path) -> None:
    version = PHP_SANDBOX_IMAGES[0].toolchain_version

    assert (
        ADAPTER.test_execution_plan(version, _project(tmp_path), 60).image
        == (PHP_SANDBOX_IMAGES[0])
    )


def test_another_php_version_is_refused_naming_the_pinned_one(tmp_path: Path) -> None:
    with pytest.raises(
        InvalidInputError, match=PHP_SANDBOX_IMAGES[0].toolchain_version
    ):
        ADAPTER.test_execution_plan("8.3", _project(tmp_path), 60)


def test_a_project_without_a_lock_is_refused(tmp_path: Path) -> None:
    with pytest.raises(InvalidInputError, match="commit composer.lock"):
        ADAPTER.test_execution_plan("8.5", _project(tmp_path, lock=None), 60)


def test_a_lock_without_phpunit_is_refused(tmp_path: Path) -> None:
    lock = {"packages": [{"name": "monolog/monolog"}], "packages-dev": []}

    with pytest.raises(InvalidInputError, match="phpunit/phpunit"):
        ADAPTER.test_execution_plan("8.5", _project(tmp_path, lock=lock), 60)


def test_phpunit_as_a_runtime_package_is_accepted(tmp_path: Path) -> None:
    lock = {"packages": [{"name": "phpunit/phpunit"}]}

    ADAPTER.test_execution_plan("8.5", _project(tmp_path, lock=lock), 60)


@pytest.mark.parametrize(
    ("lock", "reason"),
    [
        ("{not json", "could not be read"),
        ("[]", "not a JSON object"),
        ({"packages": "phpunit/phpunit"}, "phpunit/phpunit"),
    ],
)
def test_an_unusable_lock_is_refused_with_its_reason(
    tmp_path: Path, lock: object, reason: str
) -> None:
    with pytest.raises(InvalidInputError, match=reason):
        ADAPTER.test_execution_plan("8.5", _project(tmp_path, lock=lock), 60)


def test_a_linked_lock_is_refused(tmp_path: Path) -> None:
    project = _project(tmp_path, lock=None)
    outside = tmp_path / "elsewhere.lock"
    outside.write_text(json.dumps(PHPUNIT_LOCK), encoding="utf-8")
    (project / "composer.lock").symlink_to(outside)

    with pytest.raises(InvalidInputError, match="symbolic link"):
        ADAPTER.test_execution_plan("8.5", project, 60)


def test_an_oversized_lock_is_refused(tmp_path: Path) -> None:
    padding = " " * (8 * 1024 * 1024)
    project = _project(tmp_path, lock=json.dumps(PHPUNIT_LOCK) + padding)

    with pytest.raises(InvalidInputError, match="limit"):
        ADAPTER.test_execution_plan("8.5", project, 60)


def test_output_is_summarized_from_teamcity() -> None:
    summary = ADAPTER.summarize_test_output("No tests executed!\n")

    assert summary.status == TestOutcome.NOT_RUN


def test_a_host_php_version_is_covered_by_its_minor_version() -> None:
    assert version_covered("PHP 8.3.6", ("8.3",))
    assert not version_covered("PHP 8.3.6", ("8.4",))
    assert version_covered("go1.27.5", ("go1.27",))


def _fake_bin(tmp_path: Path, scripts: dict[str, str]) -> Path:
    directory = tmp_path / "fakebin"
    directory.mkdir()
    for name, body in scripts.items():
        path = directory / name
        path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        path.chmod(0o755)
    for tool in ("rm", "ln"):
        found = next(
            Path(folder) / tool
            for folder in ("/bin", "/usr/bin")
            if (Path(folder) / tool).exists()
        )
        (directory / tool).symlink_to(found)
    return directory


def _wrapper(
    tmp_path: Path, directory: Path, env: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return subprocess.run(
        ["/bin/sh", "-c", PHPUNIT_WRAPPER, "sh", "30s"],
        cwd=work,
        env={"PATH": str(directory), **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_wrapper_runs_phpunit_and_keeps_its_exit_status(tmp_path: Path) -> None:
    directory = _fake_bin(tmp_path, {"php": 'echo "php $*"; exit 1'})

    result = _wrapper(tmp_path, directory, {})

    assert result.returncode == 1
    assert result.stdout.strip() == "php vendor/bin/phpunit --teamcity"
    assert TIMED_OUT_MARKER not in result.stdout


def test_wrapper_marks_a_timeout(tmp_path: Path) -> None:
    directory = _fake_bin(
        tmp_path, {"php": "exit 0", "timeout": 'echo "timeout $1"; exit 124'}
    )

    result = _wrapper(tmp_path, directory, {})

    assert result.returncode == 124
    assert result.stdout.splitlines() == ["timeout 30s", TIMED_OUT_MARKER]


def test_wrapper_uses_the_prepared_vendor_in_the_sandbox(tmp_path: Path) -> None:
    directory = _fake_bin(tmp_path, {"php": "exit 0"})
    prepared = tmp_path / "deps" / "vendor"
    prepared.mkdir(parents=True)
    stale = tmp_path / "work" / "vendor"
    stale.mkdir(parents=True)
    (stale / "autoload.php").write_text("<?php // project's own", encoding="utf-8")

    result = _wrapper(tmp_path, directory, {"OPEN_APPRENTICE_VENDOR": str(prepared)})

    assert result.returncode == 0, result.stderr
    assert stale.is_symlink()
    assert os.readlink(stale) == str(prepared)
