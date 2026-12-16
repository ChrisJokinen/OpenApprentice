"""Project approval records for bundled curriculum revisions (FEATURE-018)."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from open_apprentice.cli import main
from open_apprentice.competency.store import LocalCompetencyStore
from open_apprentice.curriculum import (
    Curriculum,
    CurriculumStatus,
    LocalCurriculumStore,
)
from open_apprentice.curriculum import store as store_module
from open_apprentice.curriculum.store import _content_digest
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import ConfigurationError, InvalidInputError

GO_CURRICULUM = "go-go1-27-curriculum"
GO_VERSION = "0.1.0"
LATEST_VERSION = "0.3.0"
GO_TAXONOMY = "go-go1-27-competencies"
APPROVALS = Path(store_module.__file__).parents[1] / "curricula" / "approvals"


def _bundled_digest(version: str = GO_VERSION) -> str:
    curriculum = next(
        item
        for item in LocalCurriculumStore(
            LocalEnvironment(Path("/nonexistent"))
        )._bundled_curricula()
        if (item.curriculum_id, item.curriculum_version) == (GO_CURRICULUM, version)
    )
    return _content_digest(curriculum)


def _record(version: str = GO_VERSION, **overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema_version": 1,
        "curriculum_id": GO_CURRICULUM,
        "curriculum_version": version,
        "content_digest": _bundled_digest(version),
        "review": {
            "status": "approved",
            "reviewer": "ChrisJokinen",
            "reviewed_on": "2026-12-10",
            "method": "maintainer pull request review (Q-006)",
        },
    }
    record.update(overrides)
    return record


def _ship(monkeypatch: pytest.MonkeyPatch, *records: dict[str, Any]) -> None:
    documents = tuple(
        (f"record-{index}.json", record) for index, record in enumerate(records)
    )
    monkeypatch.setattr(store_module, "_bundled_approval_documents", lambda: documents)


@pytest.fixture(autouse=True)
def no_shipped_records(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start each test without the shipped approval records; tests ship their own."""
    _ship(monkeypatch)


@pytest.fixture
def environment(tmp_path: Path) -> LocalEnvironment:
    initialize_environment(tmp_path)
    return LocalEnvironment(tmp_path)


def test_ac1_project_approval_makes_the_bundled_revision_approved(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = LocalCurriculumStore(environment)
    assert store.get(GO_CURRICULUM, GO_VERSION).status == CurriculumStatus.GENERATED

    _ship(monkeypatch, _record())
    store = LocalCurriculumStore(environment)

    assert store.get(GO_CURRICULUM, GO_VERSION).status == CurriculumStatus.APPROVED
    # A record approves only its own revision; the latest, 0.3.0, needs its own.
    assert store.get(GO_CURRICULUM).status == CurriculumStatus.DRAFT

    _ship(monkeypatch, _record(), _record("0.2.0"), _record(LATEST_VERSION))
    store = LocalCurriculumStore(environment)
    assert store.get(GO_CURRICULUM).status == CurriculumStatus.APPROVED
    listed = {item.curriculum_version: item for item in store.list()}
    assert {item.status for item in listed.values()} == {CurriculumStatus.APPROVED}


def test_ac1_learning_plan_accepts_the_project_approved_curriculum(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = str(environment.root)
    assert (
        main(["student", "profile", "init", "--taxonomy", GO_TAXONOMY, "--path", root])
        == 0
    )
    assert LocalCompetencyStore(environment).load() is not None
    capsys.readouterr()

    assert main(["learning", "plan", GO_CURRICULUM, "--path", root]) != 0
    assert "approved or published" in capsys.readouterr().err

    _ship(monkeypatch, _record(LATEST_VERSION))
    assert main(["learning", "plan", GO_CURRICULUM, "--path", root]) == 0


def test_ac2_an_existing_local_history_governs(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    LocalCurriculumStore(environment).review(
        GO_CURRICULUM, version=GO_VERSION, reviewer_id="learner", comment="reading"
    )

    _ship(monkeypatch, _record())
    store = LocalCurriculumStore(environment)

    assert store.get(GO_CURRICULUM, GO_VERSION).status == (
        CurriculumStatus.UNDER_REVIEW
    )
    approved = store.approve(
        GO_CURRICULUM, version=GO_VERSION, reviewer_id="learner", comment="ok"
    )
    assert approved.status == CurriculumStatus.APPROVED
    assert store.get(GO_CURRICULUM, GO_VERSION).status == CurriculumStatus.APPROVED


def test_ac3_local_events_after_a_project_approval_continue_from_approved(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 0.1.0 has no license, so ship a licensed copy to reach publication.
    original = LocalCurriculumStore._bundled_curricula

    def licensed(self: LocalCurriculumStore) -> tuple[Curriculum, ...]:
        return tuple(
            replace(item, license="CC-BY-4.0")
            if item.curriculum_id == GO_CURRICULUM
            else item
            for item in original(self)
        )

    monkeypatch.setattr(LocalCurriculumStore, "_bundled_curricula", licensed)
    bundled = LocalCurriculumStore(environment).get(GO_CURRICULUM, GO_VERSION)
    _ship(monkeypatch, _record(content_digest=_content_digest(bundled)))
    store = LocalCurriculumStore(environment)
    assert store.get(GO_CURRICULUM, GO_VERSION).status == CurriculumStatus.APPROVED

    published = store.publish(
        GO_CURRICULUM, version=GO_VERSION, reviewer_id="learner", comment="share"
    )

    assert published.status == CurriculumStatus.PUBLISHED
    reloaded = LocalCurriculumStore(environment)
    assert reloaded.get(GO_CURRICULUM, GO_VERSION).status == (
        CurriculumStatus.PUBLISHED
    )
    history = reloaded.review_history(GO_CURRICULUM, GO_VERSION)
    assert [item["from_status"] for item in history] == ["approved"]


def test_ac3_without_a_license_publication_stays_refused(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ship(monkeypatch, _record())
    store = LocalCurriculumStore(environment)

    with pytest.raises(InvalidInputError, match="explicit curriculum license"):
        store.publish(
            GO_CURRICULUM, version=GO_VERSION, reviewer_id="learner", comment="x"
        )
    assert store.get(GO_CURRICULUM, GO_VERSION).status == CurriculumStatus.APPROVED


@pytest.mark.parametrize(
    ("record", "message"),
    [
        (lambda: _record(content_digest="sha256:" + "0" * 64), "does not match"),
        (lambda: _record(curriculum_version="9.9.9"), "no bundled curriculum"),
        (
            lambda: _record(
                review={
                    "status": "draft",
                    "reviewer": "ChrisJokinen",
                    "reviewed_on": "2026-12-10",
                    "method": "x",
                }
            ),
            "Invalid curriculum_approval",
        ),
        (lambda: {**_record(), "extra": True}, "Invalid curriculum_approval"),
        (
            lambda: {k: v for k, v in _record().items() if k != "schema_version"},
            "schema version None is unsupported",
        ),
        (lambda: _record(schema_version=2), "schema version 2 is unsupported"),
    ],
    ids=[
        "digest",
        "unknown-revision",
        "not-approved",
        "schema",
        "missing-version",
        "unsupported-version",
    ],
)
def test_ac4_a_bad_approval_record_is_a_packaging_error(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    record: Any,
    message: str,
) -> None:
    _ship(monkeypatch, record())
    store = LocalCurriculumStore(environment)

    with pytest.raises(ConfigurationError, match=message) as error:
        store.list()
    assert "record-0.json" in str(error.value)


def test_ac4_duplicate_records_for_one_revision_are_refused(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ship(monkeypatch, _record(), _record())

    with pytest.raises(ConfigurationError, match="more than one"):
        LocalCurriculumStore(environment).get(GO_CURRICULUM, GO_VERSION)


def test_ac5_show_and_history_name_the_project_approval(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = str(environment.root)
    assert main(["curriculum", "show", GO_CURRICULUM, "--path", root]) == 0
    assert "Project approval: none" in capsys.readouterr().out

    _ship(monkeypatch, _record(LATEST_VERSION))
    assert main(["curriculum", "show", GO_CURRICULUM, "--path", root]) == 0
    shown = capsys.readouterr().out
    assert f"Version: {LATEST_VERSION}" in shown
    assert "Status: approved" in shown
    assert (
        "Project approval: approved by ChrisJokinen on 2026-12-10 "
        "(maintainer pull request review (Q-006))"
    ) in shown

    assert main(["curriculum", "history", GO_CURRICULUM, "--path", root]) == 0
    history = json.loads(capsys.readouterr().out)
    assert history["project_approval"]["reviewer"] == "ChrisJokinen"
    assert history["project_approval"]["applies"] is True
    assert history["local_events"] == []


def test_ac6_shipped_approval_records_match_their_bundled_revision(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.undo()  # use the records that ship with the package
    store = LocalCurriculumStore(environment)
    shipped = sorted(APPROVALS.glob("*.json"))
    assert shipped

    for path in shipped:
        record = json.loads(path.read_text(encoding="utf-8"))
        curriculum = store.get(record["curriculum_id"], record["curriculum_version"])
        assert record["content_digest"] == _content_digest(curriculum)
        assert record["review"]["reviewer"] == "ChrisJokinen"
        assert curriculum.status == CurriculumStatus.APPROVED
    # Loading the store validates every shipped record (AC-4).
    store.list()


def test_the_bundled_go_curriculum_ships_approved(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.undo()
    store = LocalCurriculumStore(environment)
    curriculum = store.get(GO_CURRICULUM, GO_VERSION)

    assert curriculum.status == CurriculumStatus.APPROVED
    approval = store.project_approval(curriculum)
    assert approval is not None
    assert (approval.reviewer, approval.reviewed_on) == ("ChrisJokinen", "2026-12-10")
