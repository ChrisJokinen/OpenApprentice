"""Tests for bundled competency taxonomies and loading them into a profile."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest

from open_apprentice.cli import main
from open_apprentice.competency import LocalCompetencyStore
from open_apprentice.competency import taxonomy as taxonomy_module
from open_apprentice.competency.models import EngineeringArea, StudentCompetencyProfile
from open_apprentice.competency.taxonomy import (
    BundledTaxonomyStore,
    TaxonomyReviewStatus,
    apply_taxonomy,
    taxonomy_document_from_dict,
    uncovered_engineering_areas,
    uncovered_objectives,
    validate_taxonomy_document,
)
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import ConfigurationError, InvalidInputError

GO_TAXONOMY = "go-go1-27-competencies"
GO_CURRICULUM = "go-go1-27-curriculum"


def _bundled_raw() -> dict[str, Any]:
    resource = files("open_apprentice").joinpath("taxonomies", f"{GO_TAXONOMY}.json")
    return dict(json.loads(resource.read_text(encoding="utf-8")))


def _approved_raw() -> dict[str, Any]:
    raw = copy.deepcopy(_bundled_raw())
    raw["review"] = {
        "status": "approved",
        "reviewer": "test-reviewer",
        "reviewed_on": "2026-12-09",
        "method": raw["review"]["method"],
    }
    return raw


@pytest.fixture
def environment(tmp_path: Path) -> LocalEnvironment:
    root = tmp_path / "learning"
    initialize_environment(root)
    return LocalEnvironment(root)


@pytest.fixture
def approved_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Serve an approved copy of the bundled taxonomy, whatever its review state."""
    directory = tmp_path / "taxonomies"
    directory.mkdir()
    (directory / f"{GO_TAXONOMY}.json").write_text(
        json.dumps(_approved_raw()), encoding="utf-8"
    )
    monkeypatch.setattr(taxonomy_module, "bundled_directory", lambda: directory)
    return directory


def _validate(raw: dict[str, Any], environment: LocalEnvironment) -> None:
    document = taxonomy_document_from_dict(raw)
    curricula = LocalCurriculumStore(environment)
    curriculum = curricula.get(document.curriculum_id, document.curriculum_version)
    validate_taxonomy_document(
        document, curriculum, curricula.knowledge_snapshot(curriculum)
    )


def test_bundled_go_taxonomy_is_valid_and_covers_every_objective(
    environment: LocalEnvironment,
) -> None:
    document = BundledTaxonomyStore().get(GO_TAXONOMY)
    curricula = LocalCurriculumStore(environment)
    curriculum = curricula.get(document.curriculum_id, document.curriculum_version)

    validate_taxonomy_document(
        document, curriculum, curricula.knowledge_snapshot(curriculum)
    )

    assert document.curriculum_id == GO_CURRICULUM
    assert document.license == "CC-BY-4.0"
    assert uncovered_objectives(document, curriculum) == ()
    assert all(
        item.taxonomy_version == document.version_label
        for item in document.competencies
    )


def test_bundled_taxonomy_review_metadata_is_consistent() -> None:
    review = BundledTaxonomyStore().get(GO_TAXONOMY).review

    if review.status == TaxonomyReviewStatus.APPROVED:
        assert review.reviewer and review.reviewed_on
    else:
        assert review.reviewer is None and review.reviewed_on is None


def test_taxonomy_schema_shares_the_profile_competency_definition() -> None:
    def defs(name: str) -> dict[str, Any]:
        resource = files("open_apprentice").joinpath("schemas", name)
        return dict(json.loads(resource.read_text(encoding="utf-8"))["$defs"])

    profile = defs("competency-profile.schema.json")
    taxonomy = defs("competency-taxonomy.schema.json")
    for name in ("competency", "relationship", "id", "stringArray", "dimension"):
        assert taxonomy[name] == profile[name], name


def test_init_with_taxonomy_enables_assignment_generation(
    environment: LocalEnvironment,
    approved_store: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = str(environment.root)

    assert (
        main(["student", "profile", "init", "--taxonomy", GO_TAXONOMY, "--path", root])
        == 0
    )
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    assert profile.taxonomy_version == f"{GO_TAXONOMY}@1.0.0"
    assert len(profile.competencies) > 0
    capsys.readouterr()

    assert (
        main(
            [
                "assignment",
                "generate",
                GO_CURRICULUM,
                "objective-feature-control-flow",
                "--path",
                root,
            ]
        )
        == 0
    )
    assert "Saved draft" in capsys.readouterr().out


def test_apply_fills_an_empty_profile_and_keeps_everything_else(
    environment: LocalEnvironment,
    approved_store: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = str(environment.root)
    assert (
        main(
            [
                "student",
                "profile",
                "init",
                "--student-id",
                "local-ada",
                "--display-name",
                "Ada",
                "--path",
                root,
            ]
        )
        == 0
    )
    before = LocalCompetencyStore(environment).load()
    assert before is not None

    assert main(["competency", "taxonomy", "apply", GO_TAXONOMY, "--path", root]) == 0

    after = LocalCompetencyStore(environment).load()
    assert after is not None
    assert len(after.competencies) > 0
    assert (after.student_id, after.created_at, after.display_name) == (
        before.student_id,
        before.created_at,
        before.display_name,
    )
    assert f"Applied taxonomy {GO_TAXONOMY}@1.0.0" in capsys.readouterr().out


def test_apply_refuses_a_populated_profile_and_leaves_it_unchanged(
    environment: LocalEnvironment,
    approved_store: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = str(environment.root)
    assert (
        main(["student", "profile", "init", "--taxonomy", GO_TAXONOMY, "--path", root])
        == 0
    )
    path = LocalCompetencyStore(environment).path
    original = path.read_bytes()
    capsys.readouterr()

    assert main(["competency", "taxonomy", "apply", GO_TAXONOMY, "--path", root]) != 0

    assert "already has competencies" in capsys.readouterr().err
    assert path.read_bytes() == original


def test_unapproved_taxonomy_is_refused() -> None:
    raw = _approved_raw()
    raw["review"] = {
        "status": "draft",
        "reviewer": None,
        "reviewed_on": None,
        "method": raw["review"]["method"],
    }
    document = taxonomy_document_from_dict(raw)
    profile = StudentCompetencyProfile(
        student_id="local-ada", created_at="2026-12-09T00:00:00Z", competencies=()
    )

    with pytest.raises(InvalidInputError, match="not approved"):
        apply_taxonomy(profile, document)


def _first_competency(raw: dict[str, Any]) -> dict[str, Any]:
    return dict(raw["competencies"][0])


def _unknown_entity(raw: dict[str, Any]) -> None:
    raw["competencies"][0]["knowledge_entity_ids"] = ["feature-does-not-exist"]


def _unknown_objective(raw: dict[str, Any]) -> None:
    raw["competencies"][0]["curriculum_objective_ids"] = ["objective-does-not-exist"]


def _cycle(raw: dict[str, Any]) -> None:
    first, second = raw["competencies"][0], raw["competencies"][1]
    first["prerequisite_ids"] = [second["competency_id"]]
    second["prerequisite_ids"] = [first["competency_id"]]


def _schema_violation(raw: dict[str, Any]) -> None:
    raw["competencies"][0]["dimensions"] = ["telepathy"]


def _wrong_label(raw: dict[str, Any]) -> None:
    raw["competencies"][0]["taxonomy_version"] = "something-else@9.9.9"


@pytest.mark.parametrize(
    ("break_document", "message"),
    [
        (_unknown_entity, "unknown knowledge entities"),
        (_unknown_objective, "unknown curriculum objectives"),
        (_cycle, "cycle"),
        (_schema_violation, "Invalid competency_taxonomy"),
        (_wrong_label, "taxonomy_version"),
    ],
    ids=["entity", "objective", "cycle", "schema", "label"],
)
def test_invalid_taxonomy_is_rejected(
    environment: LocalEnvironment,
    break_document: Callable[[dict[str, Any]], None],
    message: str,
) -> None:
    raw = _approved_raw()
    break_document(raw)

    with pytest.raises((InvalidInputError, ConfigurationError), match=message):
        _validate(raw, environment)


def test_taxonomy_list_and_show(
    environment: LocalEnvironment,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = str(environment.root)

    assert main(["competency", "taxonomy", "list", "--path", root]) == 0
    listing = capsys.readouterr().out
    assert f"{GO_TAXONOMY}@1.0.0" in listing
    assert GO_CURRICULUM in listing
    assert "CC-BY-4.0" in listing

    assert main(["competency", "taxonomy", "show", GO_TAXONOMY, "--path", root]) == 0
    shown = capsys.readouterr().out
    assert "go-interfaces" in shown
    assert "objective-feature-interfaces" in shown
    assert "Prerequisites:" in shown


def test_go_taxonomy_covers_no_engineering_area() -> None:
    document = BundledTaxonomyStore().get(GO_TAXONOMY)

    assert document.version_label == "go-go1-27-competencies@1.1.0"
    assert uncovered_engineering_areas(document) == tuple(EngineeringArea)
