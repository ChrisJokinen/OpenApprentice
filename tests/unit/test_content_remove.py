"""Removing installed content packages safely (FEATURE-037, ADR 0026, Q-080)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.content import (
    ContentPackageError,
    install_package,
    installed_packages,
    remove_package,
)
from open_apprentice.environment import (
    LocalEnvironment,
    initialize_environment,
    safe_child,
)
from open_apprentice.errors import InvalidInputError
from open_apprentice.local import mutation_lock
from tests.unit.content_fixtures import TOY_CURRICULUM, toy_package

LABEL = "toy-content@1.0.0"


@pytest.fixture
def environment(tmp_path: Path) -> LocalEnvironment:
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    install_package(environment, toy_package(tmp_path / "toy"))
    return environment


def _record(environment: LocalEnvironment, relative: str, document: object) -> None:
    path = environment.control / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")


def _refused(environment: LocalEnvironment, label: str = LABEL) -> str:
    with pytest.raises(ContentPackageError) as raised:
        remove_package(environment, label)
    return "\n".join(raised.value.problems)


def _installed(environment: LocalEnvironment) -> list[str]:
    return [item.label for item in installed_packages(environment).packages]


# AC-2


def test_an_unused_package_is_removed(environment: LocalEnvironment) -> None:
    assert remove_package(environment, LABEL) == LABEL

    assert installed_packages(environment).packages == ()
    assert not (environment.control / "content" / "toy-content").exists()


# AC-1


def test_a_record_naming_a_packaged_curriculum_blocks_removal(
    environment: LocalEnvironment,
) -> None:
    _record(
        environment,
        "adaptive_learning/records.json",
        {"plans": [{"curriculum_id": TOY_CURRICULUM, "curriculum_version": "1.0.0"}]},
    )

    problems = _refused(environment)

    assert "adaptive_learning/records.json: toy-curriculum@1.0.0" in problems
    assert _installed(environment) == [LABEL]


def test_review_history_blocks_removal(environment: LocalEnvironment) -> None:
    _record(
        environment,
        f"curricula/{TOY_CURRICULUM}/1.0.0.events/0001.json",
        {"curriculum_id": TOY_CURRICULUM, "curriculum_version": "1.0.0"},
    )

    assert f"curricula/{TOY_CURRICULUM}/1.0.0.events/0001.json" in _refused(environment)


def test_a_record_naming_the_package_language_blocks_removal(
    environment: LocalEnvironment,
) -> None:
    _record(environment, "sessions/one.json", {"language_id": "toy"})

    assert "sessions/one.json: language toy" in _refused(environment)


def test_another_curriculum_version_does_not_block_removal(
    environment: LocalEnvironment,
) -> None:
    _record(
        environment,
        "adaptive_learning/records.json",
        {"curriculum_id": TOY_CURRICULUM, "curriculum_version": "2.0.0"},
    )

    assert remove_package(environment, LABEL) == LABEL


# AC-3


def test_a_dependent_package_blocks_removal(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    remove_package(environment, LABEL)
    install_package(
        environment,
        toy_package(
            tmp_path / "base", package_id="z-base", parts=("knowledge", "curriculum")
        ),
    )
    install_package(
        environment,
        toy_package(tmp_path / "tax", package_id="a-taxonomy", parts=("taxonomy",)),
    )

    problems = _refused(environment, "z-base@1.0.0")

    assert problems.startswith("package a-taxonomy@1.0.0")
    assert _installed(environment) == ["z-base@1.0.0", "a-taxonomy@1.0.0"]


# AC-4


def test_a_broken_package_is_removed(environment: LocalEnvironment) -> None:
    knowledge = environment.control / "content/toy-content/1.0.0/knowledge/toy.json"
    with knowledge.open("a") as changed:
        changed.write(" ")
    _record(environment, "sessions/one.json", {"language_id": "toy"})

    assert remove_package(environment, LABEL) == LABEL
    assert not (environment.control / "content" / "toy-content").exists()


def test_an_unreadable_record_does_not_stop_removal(
    environment: LocalEnvironment,
) -> None:
    path = environment.control / "sessions" / "broken.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")

    assert remove_package(environment, LABEL) == LABEL


def test_an_unknown_label_is_refused(environment: LocalEnvironment) -> None:
    assert "is not installed" in _refused(environment, "toy-content@9.9.9")
    assert "id@version" in _refused(environment, "toy-content")


def test_remove_holds_the_environment_lock(environment: LocalEnvironment) -> None:
    lock = safe_child(environment.control, "tmp", "mutations.lock")
    with mutation_lock(lock):
        with pytest.raises(InvalidInputError, match="Another OpenApprentice command"):
            remove_package(environment, LABEL)

    assert _installed(environment) == [LABEL]


def test_cli_remove(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    root = str(environment.root)
    _record(environment, "sessions/one.json", {"language_id": "toy"})

    assert main(["--path", root, "content", "remove", LABEL]) != 0
    assert "sessions/one.json: language toy" in capsys.readouterr().err

    (environment.control / "sessions" / "one.json").unlink()
    assert main(["--path", root, "content", "remove", LABEL]) == 0
    assert f"Removed {LABEL}." in capsys.readouterr().out


def test_copied_records_do_not_block_removal(environment: LocalEnvironment) -> None:
    # Applied taxonomies and imported assessments are copies (Q-080, C-012).
    _record(
        environment,
        "competency/profile.json",
        {"competencies": [{"language_id": "toy"}]},
    )
    _record(
        environment,
        "assessments/definitions/toy-strings-practical-1.0.0.json",
        {"language_id": "toy"},
    )

    assert remove_package(environment, LABEL) == LABEL


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="file permissions")
def test_an_unreadable_record_directory_blocks_removal(
    environment: LocalEnvironment,
) -> None:
    _record(environment, "sessions/one.json", {"language_id": "go"})
    sessions = environment.control / "sessions"
    sessions.chmod(0)
    try:
        problems = _refused(environment)
    finally:
        sessions.chmod(0o700)

    assert "sessions: could not be read" in problems
    assert _installed(environment) == [LABEL]


def test_identifiers_that_are_not_strings_do_not_crash_removal(
    environment: LocalEnvironment,
) -> None:
    _record(
        environment,
        "sessions/odd.json",
        {"language_id": [], "curriculum_id": {}, "curriculum_version": []},
    )

    assert remove_package(environment, LABEL) == LABEL
