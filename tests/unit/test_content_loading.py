"""Stores load installed content packages (FEATURE-036 AC-3..AC-6, ADR 0026)."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from open_apprentice.assessment.catalog import bundled_assessment, bundled_assessments
from open_apprentice.cli import main
from open_apprentice.competency.taxonomy import BundledTaxonomyStore
from open_apprentice.content import content_sources, install_package, installed_packages
from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.curriculum.models import Curriculum, CurriculumStatus
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import LanguageKnowledge
from open_apprentice.knowledge.store import JsonKnowledgeStore
from tests.unit.content_fixtures import (
    MANIFEST,
    TOY_ASSESSMENT,
    TOY_CURRICULUM,
    TOY_TAXONOMY,
    toy_documents,
    toy_package,
)

PACKAGE = "toy-content@1.0.0"


@pytest.fixture(scope="module")
def installed(tmp_path_factory: pytest.TempPathFactory) -> LocalEnvironment:
    root = tmp_path_factory.mktemp("installed")
    initialize_environment(root / "env")
    environment = LocalEnvironment(root / "env")
    install_package(environment, toy_package(root / "toy"))
    return environment


@pytest.fixture
def tampered(tmp_path: Path) -> LocalEnvironment:
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    package = install_package(environment, toy_package(tmp_path / "toy"))
    with (package.root / "knowledge" / "toy.json").open("a") as changed:
        changed.write(" ")
    return environment


# AC-3: installed content loads beside bundled content


def test_ac3_knowledge_models(installed: LocalEnvironment) -> None:
    store = JsonKnowledgeStore(installed)

    assert store.list_languages() == ("go", "toy")
    assert store.get("toy").language.name == "Toy"
    assert store.get("go").language.language_id == "go"


def test_ac3_curricula_and_snapshots(installed: LocalEnvironment) -> None:
    store = LocalCurriculumStore(installed)

    curriculum = store.get(TOY_CURRICULUM)
    assert curriculum.curriculum_version == "1.0.0"
    assert store.validate(curriculum).errors == ()
    assert store.knowledge_snapshot(curriculum).language.language_id == "toy"
    assert store.get("go-go1-27-curriculum").curriculum_version == "0.3.0"


def test_ac3_taxonomies(installed: LocalEnvironment) -> None:
    store = BundledTaxonomyStore(installed)

    assert store.list_ids() == ("go-go1-27-competencies", TOY_TAXONOMY)
    assert store.get(TOY_TAXONOMY).curriculum_id == TOY_CURRICULUM


def test_ac3_assessments(installed: LocalEnvironment) -> None:
    ids = {item.assessment_id for item in bundled_assessments(installed)}

    assert TOY_ASSESSMENT in ids and "go-time-practical" in ids
    assert bundled_assessment(TOY_ASSESSMENT, environment=installed).version == (
        "1.0.0"
    )


def test_ac3_each_item_records_its_source(installed: LocalEnvironment) -> None:
    sources = content_sources(installed)

    assert sources[("knowledge", "toy")] == PACKAGE
    assert sources[("curriculum", TOY_CURRICULUM, "1.0.0")] == PACKAGE
    assert sources[("taxonomy", TOY_TAXONOMY, "1.0.0")] == PACKAGE
    assert sources[("assessment", TOY_ASSESSMENT, "1.0.0")] == PACKAGE
    assert ("knowledge", "go") not in sources


def test_ac3_the_cli_uses_installed_content(
    installed: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    root = str(installed.root)
    assert main(["knowledge", "show", "toy", "--path", root]) == 0
    assert "Language: Toy (toy)" in capsys.readouterr().out

    assert main(["curriculum", "show", TOY_CURRICULUM, "--path", root]) == 0
    assert f"Source: {PACKAGE}" in capsys.readouterr().out

    assert main(["competency", "taxonomy", "list", "--path", root]) == 0
    assert f"{TOY_TAXONOMY}@1.0.0" in capsys.readouterr().out

    assert main(["assessment", "catalog", "--path", root]) == 0
    assert f"{TOY_ASSESSMENT}@1.0.0" in capsys.readouterr().out


# AC-4: without an environment, only bundled content


def test_ac4_stores_without_an_environment_are_unchanged(
    installed: LocalEnvironment,
) -> None:
    assert JsonKnowledgeStore().list_languages() == ("go",)
    assert BundledTaxonomyStore().list_ids() == ("go-go1-27-competencies",)
    assert TOY_ASSESSMENT not in {item.assessment_id for item in bundled_assessments()}
    with pytest.raises(InvalidInputError):
        JsonKnowledgeStore().get("toy")


# AC-5: a changed package is skipped, not fatal


def test_ac5_a_changed_package_is_skipped(tampered: LocalEnvironment) -> None:
    content = installed_packages(tampered)

    assert content.packages == ()
    ((label, reason),) = content.skipped
    assert label == PACKAGE and "digest does not match" in reason
    assert JsonKnowledgeStore(tampered).list_languages() == ("go",)
    assert LocalCurriculumStore(tampered).get("go-go1-27-curriculum")
    assert BundledTaxonomyStore(tampered).list_ids() == ("go-go1-27-competencies",)
    assert TOY_ASSESSMENT not in {
        item.assessment_id for item in bundled_assessments(tampered)
    }


def test_ac5_content_list_reports_the_skipped_package(
    tampered: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["content", "list", "--path", str(tampered.root)]) == 0

    out = capsys.readouterr().out
    assert f"{PACKAGE}: skipped:" in out and "digest does not match" in out


def test_ac5_a_package_whose_content_collides_is_skipped(tmp_path: Path) -> None:
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    package = install_package(environment, toy_package(tmp_path / "toy"))
    # Placed by hand, not installed: the same content under another package.
    copy = package.root.parent.parent / "toy-copy" / "1.0.0"
    shutil.copytree(package.root, copy)
    manifest = json.loads((copy / MANIFEST).read_text())
    manifest["package_id"] = "toy-copy"
    (copy / MANIFEST).write_text(json.dumps(manifest))

    content = installed_packages(environment)

    assert [item.label for item in content.packages] == [PACKAGE]
    ((label, reason),) = content.skipped
    assert label == "toy-copy@1.0.0"
    assert f"already in installed package {PACKAGE}" in reason


# AC-6: package approvals are honored and labelled


def test_ac6_a_matching_package_approval_counts_and_is_labelled(
    installed: LocalEnvironment,
) -> None:
    store = LocalCurriculumStore(installed)
    curriculum = store.get(TOY_CURRICULUM)

    assert curriculum.status == CurriculumStatus.APPROVED
    approval = store.project_approval(curriculum)
    assert approval is not None
    assert approval.source == PACKAGE
    assert approval.reviewer == "Toy Maintainer"
    bundled = store.project_approval(store.get("go-go1-27-curriculum"))
    assert bundled is not None and bundled.source is None


def test_ac6_without_a_record_local_review_applies(tmp_path: Path) -> None:
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    install_package(
        environment,
        toy_package(tmp_path / "toy", parts=("knowledge", "curriculum", "assessment")),
    )
    store = LocalCurriculumStore(environment)
    curriculum = store.get(TOY_CURRICULUM)

    assert curriculum.status == CurriculumStatus.DRAFT
    assert store.project_approval(curriculum) is None


def test_ac6_the_cli_labels_a_package_approval(
    installed: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    root = str(installed.root)
    assert main(["curriculum", "show", TOY_CURRICULUM, "--path", root]) == 0
    out = capsys.readouterr().out
    assert (
        "Package approval: approved by Toy Maintainer on 2026-12-17 "
        f"(toy package review; package {PACKAGE}, not a project approval)"
    ) in out
    assert "Project approval:" not in out

    assert main(["curriculum", "history", TOY_CURRICULUM, "--path", root]) == 0
    assert f'"source": "{PACKAGE}"' in capsys.readouterr().out


def test_ac6_a_learning_plan_accepts_the_package_approved_curriculum(
    installed: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    root = str(installed.root)
    assert (
        main(
            [
                "student",
                "profile",
                "init",
                "--taxonomy",
                TOY_TAXONOMY,
                "--path",
                root,
            ]
        )
        == 0
    )
    assert main(["learning", "plan", TOY_CURRICULUM, "--path", root]) == 0
    assert TOY_CURRICULUM in capsys.readouterr().out


@pytest.fixture
def local_and_packaged(tmp_path: Path) -> LocalEnvironment:
    """A reviewed local toy-curriculum@1.0.0, then a package with another one."""
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    documents = toy_documents(parts=("knowledge", "curriculum"))
    raw = copy.deepcopy(documents[f"curricula/{TOY_CURRICULUM}-1.0.0.json"])
    assert isinstance(raw, dict)
    raw["name"] = "Local toy curriculum"
    knowledge = LanguageKnowledge.from_dict(documents["knowledge/toy.json"])  # type: ignore[arg-type]
    store = LocalCurriculumStore(environment)
    store.save_proposal(Curriculum.from_dict(raw), knowledge)
    store.review(
        TOY_CURRICULUM, version="1.0.0", reviewer_id="reviewer", comment="Checked."
    )
    install_package(
        environment, toy_package(tmp_path / "toy", parts=("knowledge", "curriculum"))
    )
    return environment


def test_a_local_revision_takes_precedence_over_a_packaged_one(
    local_and_packaged: LocalEnvironment,
) -> None:
    store = LocalCurriculumStore(local_and_packaged)

    (listed,) = (c for c in store.list() if c.curriculum_id == TOY_CURRICULUM)

    assert listed.name == "Local toy curriculum"
    assert listed.status == CurriculumStatus.UNDER_REVIEW
    assert store.source(store.get(TOY_CURRICULUM, "1.0.0")) == "local"
