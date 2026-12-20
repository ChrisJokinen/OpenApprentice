"""Aggregate statistics export for manual submission (FEATURE-039)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

import pytest

from open_apprentice.cli import main
from open_apprentice.environment import initialize_environment, validate_document
from open_apprentice.errors import InvalidInputError
from open_apprentice.feedback.models import (
    AGGREGATE_CATEGORIES,
    AggregateEvent,
    AggregateType,
    ConsentPurpose,
)
from open_apprentice.feedback.store import LocalFeedbackStore
from open_apprentice.records.kinds import kind_for


def _new_store(tmp_path: Path) -> LocalFeedbackStore:
    return LocalFeedbackStore(initialize_environment(tmp_path / "learning"))


def _create_aggregate(
    store: LocalFeedbackStore,
    *,
    cohort_size: int = 20,
    time_window: str = "2026-W48",
) -> AggregateEvent:
    event_type = AggregateType.ASSIGNMENT_DIFFICULTY
    return store.create_aggregate(
        aggregate_id=str(uuid4()),
        event_type=event_type,
        framework_version="0.1.0",
        language_id=None,
        language_version=None,
        curriculum_id="go-basics",
        content_id="arrays",
        time_window=time_window,
        cohort_size=cohort_size,
        counts={
            category: cohort_size if category == "appropriate" else 0
            for category in AGGREGATE_CATEGORIES[event_type]
        },
    )


def _ready_store(tmp_path: Path) -> LocalFeedbackStore:
    store = _new_store(tmp_path)
    store.set_purpose(ConsentPurpose.LEARNING_STATISTICS, True)
    return store


def test_export_writes_payloads_without_ids(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)

    document = store.aggregate_export()

    assert list(document) == [
        "schema_version",
        "export_type",
        "framework_version",
        "submission",
        "provenance",
        "aggregates",
    ]
    aggregates = document["aggregates"]
    assert isinstance(aggregates, list)
    assert len(aggregates) == 1
    item = aggregates[0]
    assert "aggregate_id" not in item
    assert "created_at" not in item
    assert item["consent_reference"] == "learning_statistics-consent-v1"
    validate_document(document, "aggregate_export")


def test_export_includes_only_unsuppressed_aggregates(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store, cohort_size=20, time_window="2026-W47")
    _create_aggregate(store, cohort_size=30, time_window="2026-W48")
    store.set_minimum_cohort_size(25)

    aggregates = store.aggregate_export()["aggregates"]

    assert isinstance(aggregates, list)
    assert [item["aggregate_count"] for item in aggregates] == [30]


def test_export_needs_learning_statistics_consent(tmp_path: Path) -> None:
    store = _new_store(tmp_path)
    _create_aggregate(store)

    with pytest.raises(InvalidInputError, match="learning_statistics consent purpose"):
        store.aggregate_export()


def test_export_does_not_need_the_telemetry_switch(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    assert store.settings()["telemetry_enabled"] is False

    document = store.aggregate_export()

    aggregates = document["aggregates"]
    assert isinstance(aggregates, list)
    assert aggregates[0]["consent_reference"] == "learning_statistics-consent-v1"


def test_export_refuses_when_nothing_is_eligible(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)

    with pytest.raises(InvalidInputError, match="nothing to export"):
        store.aggregate_export()


def test_a_missing_destination_folder_is_created(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    out = tmp_path / "new" / "dir" / "out.json"

    store.write_aggregate_export(store.aggregate_export(), out)

    assert out.exists()
    assert len(list((store.root / "aggregate-exports").glob("*.json"))) == 1


def test_the_privacy_inventory_lists_the_export_log(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    assert store.inventory()["local_aggregate_export_log"]["count"] == 0
    store.write_aggregate_export(store.aggregate_export(), tmp_path / "out.json")

    entry = store.inventory()["local_aggregate_export_log"]

    assert entry == {
        "classification": "B; destination paths may reveal local account names",
        "location": ".apprentice/feedback/aggregate-exports/",
        "count": 1,
        "transmitted_automatically": False,
    }


def test_export_writes_the_file_and_a_log(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    document = store.aggregate_export()
    out = tmp_path / "out.json"

    log_path = store.write_aggregate_export(document, out)

    assert json.loads(out.read_text(encoding="utf-8")) == document
    assert log_path.parent == store.root / "aggregate-exports"
    log = json.loads(log_path.read_text(encoding="utf-8"))
    assert log["aggregate_count"] == 1
    assert log["destination"] == str(out.resolve())
    validate_document(log, "aggregate_export_record")


def test_export_never_overwrites(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    document = store.aggregate_export()
    out = tmp_path / "out.json"
    out.write_text("x", encoding="utf-8")

    with pytest.raises(InvalidInputError, match="Refusing to overwrite"):
        store.write_aggregate_export(document, out)

    assert out.read_text(encoding="utf-8") == "x"
    assert not (store.root / "aggregate-exports").exists()


def test_an_unwritable_destination_is_refused(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    document = store.aggregate_export()
    blocker = tmp_path / "afile"
    blocker.write_text("x", encoding="utf-8")

    with pytest.raises(InvalidInputError, match="Could not write export"):
        store.write_aggregate_export(document, blocker / "out.json")

    assert not (store.root / "aggregate-exports").exists()


@pytest.mark.parametrize("change", ["consent", "threshold"])
def test_an_export_that_changed_since_it_was_shown_is_refused(
    tmp_path: Path, change: str
) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    document = store.aggregate_export()
    if change == "consent":
        store.set_purpose(ConsentPurpose.LEARNING_STATISTICS, False)
    else:
        store.set_minimum_cohort_size(25)
    out = tmp_path / "out.json"

    with pytest.raises(InvalidInputError, match="changed since it was shown"):
        store.write_aggregate_export(document, out)

    assert not out.exists()
    assert not (store.root / "aggregate-exports").exists()


@pytest.mark.skipif(os.name != "posix", reason="symbolic links")
def test_a_dangling_symlink_destination_is_refused(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    document = store.aggregate_export()
    elsewhere = tmp_path / "elsewhere.json"
    out = tmp_path / "out.json"
    out.symlink_to(elsewhere)

    with pytest.raises(InvalidInputError, match="Refusing to overwrite"):
        store.write_aggregate_export(document, out)

    assert not elsewhere.exists()
    assert not (store.root / "aggregate-exports").exists()


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="file permissions")
def test_a_failed_log_write_removes_the_export(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    document = store.aggregate_export()
    log_folder = store.root / "aggregate-exports"
    log_folder.mkdir()
    log_folder.chmod(0o500)
    out = tmp_path / "out.json"

    try:
        with pytest.raises(InvalidInputError, match="export file was removed"):
            store.write_aggregate_export(document, out)
    finally:
        log_folder.chmod(0o700)

    assert not out.exists()
    assert list(log_folder.iterdir()) == []


def test_export_log_is_a_known_record(tmp_path: Path) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    log_path = store.write_aggregate_export(
        store.aggregate_export(), tmp_path / "out.json"
    )

    relative = log_path.relative_to(store.environment.control).as_posix()
    record_kind = kind_for(relative)
    assert record_kind is not None
    assert record_kind.kind == "aggregate_export_record"
    assert main(["--path", str(store.environment.root), "records", "check"]) == 0


def test_cli_export_needs_confirmation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    out = tmp_path / "out.json"

    code = main(
        ["--path", str(store.environment.root), "statistics", "export", str(out)]
    )

    assert code != 0
    assert not out.exists()
    assert "Aggregate export cancelled." in capsys.readouterr().err


def test_cli_export(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    store = _ready_store(tmp_path)
    _create_aggregate(store)
    out = tmp_path / "out.json"

    code = main(
        [
            "--path",
            str(store.environment.root),
            "statistics",
            "export",
            str(out),
            "--yes",
        ]
    )

    assert code == 0
    printed = capsys.readouterr().out
    assert '"export_type"' in printed
    assert "Exported 1 aggregate(s) to" in printed
    assert "nothing was sent." in printed
    assert out.exists()
