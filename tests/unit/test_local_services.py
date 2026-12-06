"""Tests for metadata registries and local session lifecycle."""

from __future__ import annotations

from pathlib import Path

import pytest

from open_apprentice.environment import initialize_environment
from open_apprentice.errors import InvalidInputError
from open_apprentice.local import LocalServices


def _services(tmp_path: Path) -> LocalServices:
    return LocalServices(initialize_environment(tmp_path / "learning"))


def test_language_registration_and_removal_preserve_session_history(
    tmp_path: Path,
) -> None:
    services = _services(tmp_path)
    services.add_language("go", "1.22")
    session = services.start_session()

    services.remove_language("go")

    assert services.languages()["languages"] == []
    assert services.session_records()[0]["session_id"] == session["session_id"]


def test_language_selection_requires_registration(tmp_path: Path) -> None:
    services = _services(tmp_path)

    with pytest.raises(InvalidInputError, match="not registered"):
        services.select_language("go")


def test_provider_selection_is_metadata_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    services = _services(tmp_path)
    monkeypatch.setattr(
        "open_apprentice.local.detect_command",
        lambda executable, arguments: {
            "available": False,
            "executable": executable,
            "version": None,
        },
    )

    services.select_provider("copilot")

    assert services.providers()["selected_provider"] == "copilot"
    assert services.provider_status()[0]["available"] is False


def test_unknown_provider_is_rejected(tmp_path: Path) -> None:
    services = _services(tmp_path)

    with pytest.raises(InvalidInputError, match="not registered"):
        services.select_provider("unknown")


def test_course_metadata_registration_and_removal_preserve_files(
    tmp_path: Path,
) -> None:
    services = _services(tmp_path)
    services.add_language("go")
    course_dir = tmp_path / "external-course"
    course_dir.mkdir()
    manifest = course_dir / "course.yaml"
    manifest.write_text(
        "schema_version: 1\n"
        "id: go_basics\n"
        "name: Go basics\n"
        "language_id: go\n"
        "supported_versions: ['1.22']\n",
        encoding="utf-8",
    )

    registration = services.add_course(course_dir)
    services.switch_course("go_basics")
    services.remove_course("go_basics")

    assert registration["id"] == "go_basics"
    assert services.courses()["courses"] == []
    assert services.config()["active_course"] is None
    assert manifest.exists()


def test_course_requires_registered_language_and_valid_manifest(
    tmp_path: Path,
) -> None:
    services = _services(tmp_path)
    course_dir = tmp_path / "course"
    course_dir.mkdir()
    (course_dir / "course.yaml").write_text(
        "schema_version: 1\nid: go_basics\nname: Go\nlanguage_id: go\n"
        "supported_versions: []\n",
        encoding="utf-8",
    )

    with pytest.raises(InvalidInputError, match="must be registered"):
        services.add_course(course_dir)


def test_session_lifecycle_and_conflicting_active_session(tmp_path: Path) -> None:
    services = _services(tmp_path)
    services.add_language("go")
    services.select_mode("learn_from_scratch")
    started = services.start_session()
    assert started["status"] == "active"
    assert started["course_id"] is None

    with pytest.raises(InvalidInputError, match="already active"):
        services.start_session()

    stopped = services.stop_session(interrupted=True)
    assert stopped["status"] == "interrupted"
    assert stopped["ended_at"] is not None
    assert services.state()["active_session_id"] is None


def test_start_requires_registered_selected_language(tmp_path: Path) -> None:
    services = _services(tmp_path)

    with pytest.raises(InvalidInputError, match="select a language"):
        services.start_session()


def test_gitignore_is_scoped_and_existing_file_requires_approval(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / ".git").mkdir()
    (root / ".gitignore").write_text("existing-rule\n", encoding="utf-8")
    environment = initialize_environment(root)
    services = LocalServices(environment)

    warning = services.ensure_gitignore(
        root / "workspace", approve_existing=False, confirm=lambda: False
    )
    assert warning is not None
    assert (root / ".gitignore").read_text(encoding="utf-8") == "existing-rule\n"

    services.ensure_gitignore(
        root / "workspace", approve_existing=True, confirm=lambda: False
    )
    content = (root / ".gitignore").read_text(encoding="utf-8")
    assert "/.apprentice/" in content
    assert "/workspace/" in content


def test_empty_existing_gitignore_still_requires_approval(tmp_path: Path) -> None:
    repository = tmp_path / "repo"
    repository.mkdir()
    (repository / ".git").mkdir()
    root = repository / "learning"
    root.mkdir()
    (root / ".gitignore").write_text("", encoding="utf-8")
    services = LocalServices(initialize_environment(root))

    warning = services.ensure_gitignore(
        root / "workspace", approve_existing=False, confirm=lambda: False
    )

    assert warning is not None
    assert (root / ".gitignore").read_text(encoding="utf-8") == ""
