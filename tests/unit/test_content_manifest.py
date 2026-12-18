"""Writing a content package's file list (FEATURE-037 AC-5, AC-6, ADR 0026)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.content import (
    ContentPackageError,
    validate_package,
    write_manifest,
)
from tests.unit.content_fixtures import MANIFEST, toy_package


def _manifest(root: Path) -> dict[str, object]:
    return json.loads((root / MANIFEST).read_text(encoding="utf-8"))


@pytest.fixture
def emptied(tmp_path: Path) -> tuple[Path, dict[str, object]]:
    """A valid toy package whose manifest lists nothing, and the original."""
    root = toy_package(tmp_path / "toy")
    original = _manifest(root)
    (root / MANIFEST).write_text(json.dumps({**original, "files": []}, indent=2))
    return root, original


def _refused(root: Path) -> str:
    before = (root / MANIFEST).read_bytes() if (root / MANIFEST).exists() else None
    with pytest.raises(ContentPackageError) as raised:
        write_manifest(root)
    if before is not None:
        assert (root / MANIFEST).read_bytes() == before
    return "\n".join(raised.value.problems)


# AC-5


def test_manifest_lists_every_file(emptied: tuple[Path, dict[str, object]]) -> None:
    root, original = emptied

    listed = write_manifest(root)

    validate_package(root)
    assert _manifest(root)["files"] == original["files"]
    assert list(listed) == [
        entry["path"]
        for entry in original["files"]  # type: ignore[attr-defined]
    ]


def test_manifest_keeps_other_fields_and_order(
    emptied: tuple[Path, dict[str, object]],
) -> None:
    root, original = emptied

    write_manifest(root)

    written = _manifest(root)
    assert list(written) == list(original)
    assert {k: v for k, v in written.items() if k != "files"} == {
        k: v for k, v in original.items() if k != "files"
    }


def test_manifest_is_idempotent(emptied: tuple[Path, dict[str, object]]) -> None:
    root, _ = emptied
    write_manifest(root)
    first = (root / MANIFEST).read_bytes()

    write_manifest(root)

    assert (root / MANIFEST).read_bytes() == first


def test_manifest_ignores_hidden_paths(
    emptied: tuple[Path, dict[str, object]],
) -> None:
    root, original = emptied
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text("[core]\n")
    (root / ".DS_Store").write_bytes(b"\0")

    write_manifest(root)

    assert _manifest(root)["files"] == original["files"]
    validate_package(root)


# AC-6


@pytest.mark.skipif(os.name != "posix", reason="symbolic links")
def test_manifest_refuses_a_symlink(emptied: tuple[Path, dict[str, object]]) -> None:
    root, _ = emptied
    (root / "knowledge" / "linked.json").symlink_to(root / "knowledge" / "toy.json")

    assert "knowledge/linked.json: symbolic link" in _refused(root)


def test_manifest_refuses_a_stray_file(
    emptied: tuple[Path, dict[str, object]],
) -> None:
    root, _ = emptied
    (root / "notes.txt").write_text("todo\n")
    (root / "knowledge" / "extra").mkdir()
    (root / "knowledge" / "extra" / "go.json").write_text("{}\n")

    problems = _refused(root)

    assert "notes.txt: not a content file" in problems
    assert "knowledge/extra/go.json: not a content file" in problems


def test_manifest_needs_an_existing_manifest(tmp_path: Path) -> None:
    root = toy_package(tmp_path / "toy")
    (root / MANIFEST).unlink()

    assert f"no {MANIFEST}" in _refused(root)


def test_cli_manifest(
    emptied: tuple[Path, dict[str, object]], capsys: pytest.CaptureFixture[str]
) -> None:
    root, original = emptied
    count = len(original["files"])  # type: ignore[arg-type]

    assert main(["content", "manifest", str(root)]) == 0

    out = capsys.readouterr().out
    assert f"Wrote {count} files to {root / MANIFEST}." in out
    assert "toy-content@1.0.0 is valid" in out


def test_cli_manifest_reports_remaining_problems(
    emptied: tuple[Path, dict[str, object]], capsys: pytest.CaptureFixture[str]
) -> None:
    root, original = emptied
    manifest = {**original, "files": [], "requires_open_apprentice": "999.0.0"}
    (root / MANIFEST).write_text(json.dumps(manifest, indent=2))

    assert main(["content", "manifest", str(root)]) != 0

    captured = capsys.readouterr()
    assert "Wrote" in captured.out
    assert "999.0.0" in captured.err


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="file permissions")
def test_manifest_refuses_an_unreadable_folder(
    emptied: tuple[Path, dict[str, object]],
) -> None:
    root, _ = emptied
    assessments = root / "assessments"
    assessments.chmod(0)
    try:
        problems = _refused(root)
    finally:
        assessments.chmod(0o700)

    assert "assessments: could not be read" in problems
