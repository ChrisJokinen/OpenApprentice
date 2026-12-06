"""Tests for local environment creation and safe structured-file handling."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
    detect_command,
    detect_language,
    initialize_environment,
    load_yaml,
    validate_document,
)
from open_apprentice.errors import (
    ConfigurationError,
    InvalidInputError,
    UnsafePathError,
    UnsupportedEnvironmentError,
)


def test_initialization_creates_local_structure_and_can_resume(tmp_path: Path) -> None:
    root = tmp_path / "learning"
    environment = initialize_environment(root)
    config_before = environment.config_path.read_text(encoding="utf-8")
    (environment.control / "student.yaml").unlink()

    resumed = initialize_environment(root)

    assert resumed.config_path.read_text(encoding="utf-8") == config_before
    assert resumed.profile_path.is_file()
    assert resumed.sessions_path.is_dir()
    assert (root / "workspace").is_dir()


def test_initialization_preserves_invalid_existing_files(tmp_path: Path) -> None:
    root = tmp_path / "learning"
    environment = initialize_environment(root)
    environment.config_path.write_text("invalid: [", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        initialize_environment(root)

    assert environment.config_path.read_text(encoding="utf-8") == "invalid: ["


def test_existing_workspace_is_preserved_when_resuming(tmp_path: Path) -> None:
    root = tmp_path / "learning"
    external = tmp_path / "external"
    environment = initialize_environment(root, external)

    with pytest.raises(ConfigurationError, match="different workspace"):
        initialize_environment(root, tmp_path / "another")

    assert environment.config_path.read_text(encoding="utf-8").find(str(external)) >= 0


def test_schema_version_and_required_fields_are_checked() -> None:
    with pytest.raises(UnsupportedEnvironmentError, match="supports version 1"):
        validate_document({"schema_version": 2}, "config")
    with pytest.raises(ConfigurationError, match="workspace"):
        validate_document({"schema_version": 1}, "config")


def test_atomic_write_replaces_content_and_sets_private_mode(tmp_path: Path) -> None:
    target = tmp_path / "config.yaml"
    atomic_write(target, "first")
    atomic_write(target, "second")

    assert target.read_text(encoding="utf-8") == "second"
    if os.name == "posix":
        assert target.stat().st_mode & 0o777 == 0o600


def test_atomic_write_refuses_symlink_destination(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.write_text("keep", encoding="utf-8")
    link = tmp_path / "link"
    try:
        link.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable on this platform: {exc}")

    with pytest.raises(UnsafePathError):
        atomic_write(link, "replace")

    assert target.read_text(encoding="utf-8") == "keep"


def test_atomic_write_no_overwrite_is_race_safe(tmp_path: Path) -> None:
    target = tmp_path / "existing.json"
    target.write_text("preserve", encoding="utf-8")

    with pytest.raises(InvalidInputError, match="Refusing to overwrite"):
        atomic_write(target, "replace", overwrite=False)

    assert target.read_text(encoding="utf-8") == "preserve"


def test_managed_path_rejects_traversal_and_symlink(tmp_path: Path) -> None:
    environment = LocalEnvironment(tmp_path / "learning")
    with pytest.raises(UnsafePathError):
        from open_apprentice.environment import safe_child

        safe_child(environment.control, "..", "outside")

    environment.control.mkdir(parents=True)
    target = tmp_path / "outside"
    target.mkdir()
    try:
        (environment.control / "logs").symlink_to(target, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable on this platform: {exc}")
    with pytest.raises(UnsafePathError):
        from open_apprentice.environment import safe_child

        safe_child(environment.control, "logs", "apprentice.log")


def test_environment_root_symlink_is_rejected(tmp_path: Path) -> None:
    actual = tmp_path / "actual"
    actual.mkdir()
    link = tmp_path / "environment-link"
    try:
        link.symlink_to(actual, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable on this platform: {exc}")

    with pytest.raises(UnsafePathError, match="root cannot be a symbolic link"):
        LocalEnvironment(link)


def test_yaml_loader_validates_contract(tmp_path: Path) -> None:
    environment = initialize_environment(tmp_path / "learning")

    assert load_yaml(environment.config_path, "config")["schema_version"] == 1


def test_command_detection_uses_fixed_arguments_and_handles_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from open_apprentice import environment as module

    monkeypatch.setattr(module.shutil, "which", lambda _: "/usr/bin/go")
    calls: list[tuple[list[str], dict[str, object]]] = []

    def fake_run(command: list[str], **kwargs: object) -> object:
        calls.append((command, kwargs))

        class Result:
            returncode = 0
            stdout = "go version go1.22 linux/amd64\n"
            stderr = ""

        return Result()

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    result = detect_command("go", ["version"])

    assert result["available"] is True
    assert calls[0][0] == ["/usr/bin/go", "version"]
    assert calls[0][1]["timeout"] == 4
    assert calls[0][1]["check"] is False
    assert "shell" not in calls[0][1]

    monkeypatch.setattr(module.shutil, "which", lambda _: None)
    assert detect_command("missing", ["--version"])["available"] is False


def test_language_detection_reports_selected_version_conflicts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "open_apprentice.environment.detect_command",
        lambda executable, arguments: {
            "available": True,
            "executable": executable,
            "version": "go version go1.23.1 linux/amd64",
        },
    )

    assert detect_language("go", "1.23")["version_compatible"] is True
    assert detect_language("go", "1.22")["version_compatible"] is False
