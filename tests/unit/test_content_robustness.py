"""Content package robustness (FEATURE-040, WORK-022)."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from pathlib import Path

import pytest

from open_apprentice.content import (
    ContentPackageError,
    install_package,
    installed_packages,
    packages,
    remove_package,
    upgrade_package,
)
from open_apprentice.environment import LocalEnvironment, initialize_environment
from tests.unit.content_fixtures import toy_documents, toy_package, write_package

OLD = "toy-content@1.0.0"
NEW = "toy-content@2.0.0"


def _version(
    root: Path,
    version: str,
    curricula: Iterable[str],
    parts: tuple[str, ...] = ("knowledge", "curriculum"),
) -> Path:
    documents: dict[str, object] = {}
    for curriculum_version in curricula:
        documents.update(toy_documents(curriculum_version, parts))
    if "knowledge" not in parts:
        documents.pop("knowledge/toy.json", None)
    return write_package(root, documents, version=version)


@pytest.fixture
def environment(tmp_path: Path) -> LocalEnvironment:
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    install_package(environment, _version(tmp_path / "v1", "1.0.0", ["1.0.0"]))
    return environment


def _installed(environment: LocalEnvironment) -> list[str]:
    return [item.label for item in installed_packages(environment).packages]


def _leftovers(environment: LocalEnvironment) -> list[str]:
    return sorted(
        item.name
        for item in (environment.control / "content").iterdir()
        if item.name.startswith((".install-", ".remove-"))
    )


def _plant_leftovers(environment: LocalEnvironment) -> None:
    content = environment.control / "content"
    (content / ".remove-abc").mkdir()
    (content / ".remove-abc" / "old.json").write_text("{}", encoding="utf-8")
    (content / ".install-def").mkdir()
    (content / ".remove-ghi").write_text("stray", encoding="utf-8")


def _other(tmp_path: Path) -> Path:
    return toy_package(tmp_path / "other", package_id="other", parts=("taxonomy",))


def _partial_rmtree(path: object, ignore_errors: bool = False, **_: object) -> None:
    """Delete one file, then fail: a delete that stopped partway."""
    files = sorted(item for item in Path(str(path)).rglob("*") if item.is_file())
    if files:
        files[0].unlink()
    if not ignore_errors:
        raise OSError("partial delete")


def _failing_check_on(
    target: Path,
) -> Callable[..., packages.ContentPackage]:
    original = packages.validate_package

    def failing(path: Path, **kwargs: object) -> packages.ContentPackage:
        if Path(path) == target:
            raise OSError("final check failed")
        return original(path, **kwargs)  # type: ignore[arg-type]

    return failing


# AC-1


def test_install_sweeps_leftovers(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    _plant_leftovers(environment)

    install_package(environment, _other(tmp_path))

    assert _leftovers(environment) == []


@pytest.mark.parametrize("command", ["remove", "upgrade"])
def test_remove_and_upgrade_sweep_leftovers(
    tmp_path: Path, environment: LocalEnvironment, command: str
) -> None:
    _plant_leftovers(environment)

    if command == "remove":
        remove_package(environment, OLD)
    else:
        upgrade_package(
            environment, _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])
        )

    assert _leftovers(environment) == []


@pytest.mark.skipif(os.name != "posix", reason="symbolic links")
def test_a_linked_leftover_is_unlinked_not_followed(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("mine", encoding="utf-8")
    link = environment.control / "content" / ".remove-x"
    link.symlink_to(outside)

    remove_package(environment, OLD)

    assert not link.is_symlink()
    assert (outside / "keep.txt").read_text(encoding="utf-8") == "mine"


def test_a_failed_cleanup_does_not_fail_removal(
    tmp_path: Path, environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(path: object, ignore_errors: bool = False, **_: object) -> None:
        raise OSError("cannot delete")

    monkeypatch.setattr(packages.shutil, "rmtree", failing)

    assert remove_package(environment, OLD) == OLD
    assert _installed(environment) == []

    monkeypatch.undo()
    install_package(environment, _version(tmp_path / "again", "1.0.0", ["1.0.0"]))

    assert _installed(environment) == [OLD]
    assert _leftovers(environment) == []


def test_a_stray_file_entry_is_removed(environment: LocalEnvironment) -> None:
    stray = environment.control / "content" / "toy-content" / "9.9.9"
    stray.write_text("not a package", encoding="utf-8")

    assert remove_package(environment, "toy-content@9.9.9") == "toy-content@9.9.9"

    assert not stray.exists()
    assert _leftovers(environment) == []


# AC-2


def test_a_failed_upgrade_rollback_leaves_no_new_version(
    tmp_path: Path, environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])
    target = environment.control / "content" / "toy-content" / "2.0.0"
    monkeypatch.setattr(packages, "validate_package", _failing_check_on(target))
    monkeypatch.setattr(packages.shutil, "rmtree", _partial_rmtree)

    with pytest.raises(OSError, match="final check failed"):
        upgrade_package(environment, source)

    assert _installed(environment) == [OLD]
    assert not target.exists()

    monkeypatch.undo()
    assert upgrade_package(environment, source) == (OLD, NEW)
    assert _leftovers(environment) == []


def test_a_failed_install_check_leaves_no_partial_package(
    tmp_path: Path, environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _other(tmp_path)
    target = environment.control / "content" / "other" / "1.0.0"
    monkeypatch.setattr(packages, "validate_package", _failing_check_on(target))
    monkeypatch.setattr(packages.shutil, "rmtree", _partial_rmtree)

    with pytest.raises(OSError, match="final check failed"):
        install_package(environment, source)

    assert not target.exists()

    monkeypatch.undo()
    install_package(environment, source)
    assert _installed(environment) == [OLD, "other@1.0.0"]
    assert _leftovers(environment) == []


def test_refusals_are_unchanged(environment: LocalEnvironment) -> None:
    with pytest.raises(ContentPackageError, match="is not installed"):
        remove_package(environment, "toy-content@9.9.9")


# AC-3


def _problems_with_unreadable_folder(
    environment: LocalEnvironment, action: Callable[[], object], mode: int = 0
) -> str:
    folder = environment.control / "content" / "toy-content"
    folder.chmod(mode)
    try:
        with pytest.raises(ContentPackageError) as raised:
            action()
    finally:
        folder.chmod(0o700)
    return "\n".join(raised.value.problems)


# 0: cannot be listed. 0o400: listed, but its entries cannot be inspected.
UNREADABLE_MODES = pytest.mark.parametrize("mode", [0, 0o400])


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="file permissions")
@UNREADABLE_MODES
def test_removing_from_an_unreadable_package_folder_gives_the_reason(
    environment: LocalEnvironment, mode: int
) -> None:
    problems = _problems_with_unreadable_folder(
        environment, lambda: remove_package(environment, OLD), mode
    )

    assert "toy-content: unreadable" in problems
    assert "is not installed" not in problems


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="file permissions")
@UNREADABLE_MODES
def test_upgrading_an_unreadable_package_folder_gives_the_reason(
    tmp_path: Path, environment: LocalEnvironment, mode: int
) -> None:
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])

    problems = _problems_with_unreadable_folder(
        environment, lambda: upgrade_package(environment, source), mode
    )

    assert "toy-content: unreadable" in problems
    assert "use content install" not in problems


# AC-4


def test_a_deeply_nested_record_does_not_stop_removal(
    environment: LocalEnvironment,
) -> None:
    record = environment.control / "sessions" / "deep.json"
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text('{"a":' * 5000 + "1" + "}" * 5000, encoding="utf-8")

    assert remove_package(environment, OLD) == OLD


def test_a_parked_old_version_is_never_swept(
    tmp_path: Path, environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    # If the rollback cannot put the old version back, it stays recoverable.
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])
    target = environment.control / "content" / "toy-content" / "2.0.0"
    old_root = environment.control / "content" / "toy-content" / "1.0.0"
    monkeypatch.setattr(packages, "validate_package", _failing_check_on(target))
    real_rename = os.rename

    def rename(source_path: object, destination: object) -> None:
        if Path(str(destination)) == old_root:
            raise OSError("cannot restore")
        real_rename(source_path, destination)  # type: ignore[arg-type]

    monkeypatch.setattr(packages.os, "rename", rename)
    with pytest.raises(OSError, match="cannot restore"):
        upgrade_package(environment, source)
    monkeypatch.undo()

    # Reinstalling sweeps leftovers.
    install_package(environment, _version(tmp_path / "again", "1.0.0", ["1.0.0"]))

    parked = [
        item
        for item in (environment.control / "content").iterdir()
        if item.name.startswith(".") and (item / "content-package.json").exists()
    ]
    assert len(parked) == 1


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="file permissions")
def test_a_folder_whose_versions_cannot_be_inspected_is_listed_as_unreadable(
    environment: LocalEnvironment,
) -> None:
    folder = environment.control / "content" / "toy-content"
    folder.chmod(0o400)
    try:
        skipped = dict(installed_packages(environment).skipped)
    finally:
        folder.chmod(0o700)

    assert skipped["toy-content"].startswith("unreadable:")
    assert OLD not in skipped
