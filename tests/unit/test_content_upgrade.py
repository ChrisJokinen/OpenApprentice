"""Upgrading installed content packages (FEATURE-038, ADR 0026, Q-082, Q-083)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.content import (
    ContentPackageError,
    install_package,
    installed_packages,
    packages,
    upgrade_package,
)
from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.environment import (
    LocalEnvironment,
    initialize_environment,
    safe_child,
)
from open_apprentice.errors import InvalidInputError
from open_apprentice.local import mutation_lock
from tests.unit.content_fixtures import (
    TOY_CURRICULUM,
    toy_documents,
    toy_package,
    write_package,
)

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


def _record(environment: LocalEnvironment, relative: str, document: object) -> None:
    path = environment.control / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")


def _refused(environment: LocalEnvironment, source: Path) -> str:
    with pytest.raises(ContentPackageError) as raised:
        upgrade_package(environment, source)
    return "\n".join(raised.value.problems)


def _installed(environment: LocalEnvironment) -> list[str]:
    return [item.label for item in installed_packages(environment).packages]


def _leftovers(environment: LocalEnvironment) -> list[str]:
    return sorted(
        item.name
        for item in (environment.control / "content").rglob(".*")
        if item.name.startswith((".install-", ".remove-"))
    )


# AC-1


def test_upgrade_replaces_the_installed_version(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])

    assert upgrade_package(environment, source) == (OLD, NEW)

    assert _installed(environment) == [NEW]
    assert not (environment.control / "content" / "toy-content" / "1.0.0").exists()
    assert _leftovers(environment) == []


def test_records_keep_working_after_an_upgrade(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    _record(
        environment,
        "adaptive_learning/records.json",
        {"plans": [{"curriculum_id": TOY_CURRICULUM, "curriculum_version": "1.0.0"}]},
    )

    upgrade_package(environment, _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"]))

    store = LocalCurriculumStore(environment)
    curriculum = store.get(TOY_CURRICULUM, "1.0.0")
    assert store.source(curriculum) == NEW


# AC-2


def test_dropping_a_used_curriculum_is_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    _record(
        environment,
        "adaptive_learning/records.json",
        {"plans": [{"curriculum_id": TOY_CURRICULUM, "curriculum_version": "1.0.0"}]},
    )

    problems = _refused(environment, _version(tmp_path / "v2", "2.0.0", ["2.0.0"]))

    assert (
        "adaptive_learning/records.json: toy-curriculum@1.0.0 is not in "
        "toy-content@2.0.0" in problems
    )
    assert _installed(environment) == [OLD]
    assert _leftovers(environment) == []


def test_dropping_a_used_language_is_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    _record(environment, "sessions/one.json", {"language_id": "toy"})
    source = _version(
        tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"], parts=("curriculum",)
    )

    problems = _refused(environment, source)

    assert "sessions/one.json: language toy is not in toy-content@2.0.0" in problems
    assert _installed(environment) == [OLD]


def test_copies_do_not_block_an_upgrade(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    _record(
        environment,
        "competency/profile.json",
        {"competencies": [{"language_id": "toy"}]},
    )
    source = _version(
        tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"], parts=("curriculum",)
    )

    assert upgrade_package(environment, source) == (OLD, NEW)
    assert _installed(environment) == [NEW]


def _edited(root: Path) -> Path:
    """A 2.0.0 that keeps toy-curriculum@1.0.0 with changed content."""
    documents: dict[str, object] = {}
    for curriculum_version in ("1.0.0", "2.0.0"):
        documents.update(toy_documents(curriculum_version, ("knowledge", "curriculum")))
    kept = documents[f"curricula/{TOY_CURRICULUM}-1.0.0.json"]
    assert isinstance(kept, dict)
    kept["description"] = "Edited after it was published."
    return write_package(root, documents, version="2.0.0")


def test_a_changed_revision_in_use_is_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    _record(
        environment,
        "adaptive_learning/records.json",
        {"plans": [{"curriculum_id": TOY_CURRICULUM, "curriculum_version": "1.0.0"}]},
    )

    problems = _refused(environment, _edited(tmp_path / "v2"))

    assert (
        "adaptive_learning/records.json: toy-curriculum@1.0.0 changed in "
        "toy-content@2.0.0" in problems
    )
    assert _installed(environment) == [OLD]
    assert _leftovers(environment) == []


def test_a_changed_revision_nobody_uses_is_accepted(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    assert upgrade_package(environment, _edited(tmp_path / "v2")) == (OLD, NEW)
    assert _installed(environment) == [NEW]


# AC-3


def test_a_dependent_package_blocks_the_upgrade(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    install_package(
        environment,
        toy_package(tmp_path / "tax", package_id="a-taxonomy", parts=("taxonomy",)),
    )

    problems = _refused(environment, _version(tmp_path / "v2", "2.0.0", ["2.0.0"]))

    assert problems.startswith("package a-taxonomy@1.0.0")
    assert sorted(_installed(environment)) == ["a-taxonomy@1.0.0", OLD]


# AC-4


def test_an_uninstalled_package_is_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    source = write_package(
        tmp_path / "other",
        toy_documents("1.0.0", ("assessment",)),
        package_id="other",
    )

    assert "use content install" in _refused(environment, source)


def test_equal_and_lower_versions_are_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    same = _version(tmp_path / "same", "1.0.0", ["1.0.0"])
    assert "already installed" in _refused(environment, same)

    upgrade_package(environment, _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"]))
    lower = _version(tmp_path / "v15", "1.5.0", ["1.0.0", "2.0.0"])

    assert "downgrades are not supported" in _refused(environment, lower)
    assert _installed(environment) == [NEW]


def test_several_installed_versions_are_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    install_package(
        environment,
        write_package(
            tmp_path / "v09", toy_documents("1.0.0", ("assessment",)), version="0.9.0"
        ),
    )
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])

    assert "several versions" in _refused(environment, source)
    assert sorted(_installed(environment)) == ["toy-content@0.9.0", OLD]


def test_an_invalid_new_version_changes_nothing(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])
    with (source / "knowledge" / "toy.json").open("a") as changed:
        changed.write(" ")

    assert "digest does not match" in _refused(environment, source)
    assert _installed(environment) == [OLD]
    assert _leftovers(environment) == []


# AC-5


def test_a_failed_final_check_restores_the_old_version(
    tmp_path: Path, environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])
    target = environment.control / "content" / "toy-content" / "2.0.0"
    original = packages.validate_package

    def failing(path: Path, **kwargs: object) -> packages.ContentPackage:
        if Path(path) == target:
            raise OSError("final check failed")
        return original(path, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(packages, "validate_package", failing)

    with pytest.raises(OSError, match="final check failed"):
        upgrade_package(environment, source)

    assert _installed(environment) == [OLD]
    assert not target.exists()
    assert _leftovers(environment) == []


# AC-6


def test_a_broken_old_version_is_replaced(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    knowledge = environment.control / "content/toy-content/1.0.0/knowledge/toy.json"
    with knowledge.open("a") as changed:
        changed.write(" ")
    _record(environment, "sessions/one.json", {"language_id": "toy"})
    assert _installed(environment) == []

    source = _version(tmp_path / "v2", "2.0.0", ["2.0.0"])

    assert upgrade_package(environment, source) == (OLD, NEW)
    assert _installed(environment) == [NEW]
    assert not (environment.control / "content" / "toy-content" / "1.0.0").exists()


def test_upgrade_holds_the_environment_lock(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])
    lock = safe_child(environment.control, "tmp", "mutations.lock")
    with mutation_lock(lock):
        with pytest.raises(InvalidInputError, match="Another OpenApprentice command"):
            upgrade_package(environment, source)

    assert _installed(environment) == [OLD]


def test_cli_upgrade(
    tmp_path: Path, environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    source = _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])

    assert (
        main(["--path", str(environment.root), "content", "upgrade", str(source)]) == 0
    )
    assert f"Upgraded {OLD} to {NEW}." in capsys.readouterr().out


def _plan_using(environment: LocalEnvironment, version: str = "1.0.0") -> None:
    _record(
        environment,
        "adaptive_learning/records.json",
        {"plans": [{"curriculum_id": TOY_CURRICULUM, "curriculum_version": version}]},
    )


def test_a_kept_revision_with_another_status_is_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    # Same content digest, another starting status: review history breaks.
    documents: dict[str, object] = {}
    for curriculum_version in ("1.0.0", "2.0.0"):
        documents.update(toy_documents(curriculum_version, ("knowledge", "curriculum")))
    kept = documents[f"curricula/{TOY_CURRICULUM}-1.0.0.json"]
    assert isinstance(kept, dict)
    kept["status"] = "generated"
    _plan_using(environment)

    problems = _refused(
        environment, write_package(tmp_path / "v2", documents, version="2.0.0")
    )

    assert "toy-curriculum@1.0.0 changed in toy-content@2.0.0" in problems
    assert _installed(environment) == [OLD]


def test_a_kept_revision_that_loses_its_approval_is_refused(tmp_path: Path) -> None:
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    approved = ("knowledge", "curriculum", "approval")
    install_package(
        environment, _version(tmp_path / "v1", "1.0.0", ["1.0.0"], approved)
    )
    _plan_using(environment)

    problems = _refused(
        environment, _version(tmp_path / "v2", "2.0.0", ["1.0.0", "2.0.0"])
    )

    assert "toy-curriculum@1.0.0 changed in toy-content@2.0.0" in problems
    assert _installed(environment) == [OLD]


def _taxonomy_for(curriculum_version: str, taxonomy_version: str) -> dict[str, object]:
    taxonomy = toy_documents(curriculum_version, ("taxonomy",))[
        "taxonomies/toy-competencies-1.0.0.json"
    ]
    assert isinstance(taxonomy, dict)
    taxonomy["taxonomy_version"] = taxonomy_version
    for competency in taxonomy["competencies"]:
        competency["taxonomy_version"] = f"toy-competencies@{taxonomy_version}"
    return {f"taxonomies/toy-competencies-{taxonomy_version}.json": taxonomy}


def test_an_upgrade_that_creates_a_dependency_cycle_is_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    # B adds curriculum 2.0.0 and a taxonomy for A's curriculum 1.0.0.
    b_documents = toy_documents("2.0.0", ("curriculum",))
    b_documents.update(_taxonomy_for("1.0.0", "1.0.0"))
    install_package(
        environment, write_package(tmp_path / "b", b_documents, package_id="b-extra")
    )
    # A 2.0.0 keeps 1.0.0 and adds a taxonomy for B's curriculum 2.0.0.
    a_documents = toy_documents("1.0.0", ("knowledge", "curriculum"))
    a_documents.update(_taxonomy_for("2.0.0", "2.0.0"))

    problems = _refused(
        environment, write_package(tmp_path / "v2", a_documents, version="2.0.0")
    )

    assert "toy-content@2.0.0" in problems
    assert sorted(_installed(environment)) == ["b-extra@1.0.0", OLD]
