"""Local record compatibility check and schema migration (FEATURE-025).

No real migration step exists yet (Q-042), so these tests raise a kind's
current version to 2 and register test-only steps.
"""

from __future__ import annotations

import dataclasses
import json
import os
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

import pytest
import yaml

from open_apprentice.cli import main
from open_apprentice.curriculum.store import (
    _REVIEW_EVENT_FIELDS,
    validate_review_event,
)
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import (
    ConfigurationError,
    InvalidInputError,
    UnsupportedEnvironmentError,
)
from open_apprentice.feedback.models import (
    FeedbackCategory,
    FeedbackPurpose,
    new_feedback_report,
)
from open_apprentice.feedback.store import LocalFeedbackStore
from open_apprentice.language_intelligence.engine import LanguageDiscoveryEngine
from open_apprentice.language_intelligence.registry import LanguageAdapterRegistry
from open_apprentice.records import kinds, migration
from open_apprentice.records.kinds import RECORD_KINDS, Document, kind_for
from open_apprentice.records.migration import (
    MigrationStep,
    RecordStatus,
    apply_migration,
    check_records,
    parse_record,
    prepare_migration,
)
from tests.unit.test_language_adapters import PhpLikeAdapter, _php_project
from tests.unit.test_teaching_cli import assignment, submitted  # noqa: F401

SESSION = "records/sessions/session-1.json"


@pytest.fixture
def environment(tmp_path: Path) -> LocalEnvironment:
    return initialize_environment(tmp_path / "env")


def _run(environment: LocalEnvironment, *args: str) -> int:
    return main(["records", *args, "--path", str(environment.root)])


def _write_session(environment: LocalEnvironment, name: str = SESSION) -> Path:
    path = environment.control / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema_version": 1, "session_id": "s-1"}) + "\n")
    return path


def _require_note(document: Document, environment: LocalEnvironment) -> None:
    if document.get("schema_version") != 2 or document.get("note") != "added":
        raise ConfigurationError("version 2 records need the added note")


def _add_note(document: Document) -> Document:
    return {**document, "schema_version": 2, "note": "added"}


def _upgrade(
    monkeypatch: pytest.MonkeyPatch,
    kind_names: tuple[str, ...] = ("session", "student"),
    migrate: Callable[[Document], Document] | None = _add_note,
    removed_fields: frozenset[str] = frozenset(),
) -> None:
    """Make version 2 current for these kinds, with a step from 1 if given."""
    monkeypatch.setattr(
        kinds,
        "RECORD_KINDS",
        tuple(
            dataclasses.replace(item, current_version=2, validate=_require_note)
            if item.kind in kind_names
            else item
            for item in RECORD_KINDS
        ),
    )
    steps = (
        ()
        if migrate is None
        else tuple(
            MigrationStep(name, 1, 2, f"add a note to {name}", migrate, removed_fields)
            for name in kind_names
        )
    )
    monkeypatch.setattr(migration, "STEPS", steps)


def _snapshot(environment: LocalEnvironment) -> dict[str, bytes]:
    snapshot = {
        path.relative_to(environment.control).as_posix(): path.read_bytes()
        for path in sorted(environment.control.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }
    # Locks and the CLI's log are not records.
    return {
        name: data
        for name, data in snapshot.items()
        if not name.startswith(("tmp/", "logs/"))
    }


# The catalogue -------------------------------------------------------------

EXAMPLES = {
    "config": "config.yaml",
    "student": "student.yaml",
    "state": "state.json",
    "provider_registry": "providers/providers.yaml",
    "language_registry": "languages/registry.yaml",
    "language": "languages/go/language.yaml",
    "course_registry": "courses/registry.yaml",
    "session": "records/sessions/s.json",
    "agent_execution": "records/agent-executions/e.json",
    "agent_approval": "records/agent-approvals/a.json",
    "language_discovery": "cache/language-intelligence/discovery/go.json",
    "competency_profile": "competency/profile.json",
    "adaptive_learning": "adaptive_learning/records.json",
    "assessment_definition": "assessments/definitions/go-x/1.0.0.json",
    "assessment_instance": "assessments/instances/i.json",
    "assignment_definition": "assignments/definitions/a/1.0.0.json",
    "assignment_instance": "assignments/instances/i.json",
    "knowledge_snapshot": "curricula/knowledge-snapshots/k.json",
    "curriculum_review_event": "curricula/c/0.1.0.events/e.json",
    "curriculum": "curricula/c/0.1.0.json",
    "feedback_report": "feedback/reports/r.json",
    "aggregate_feedback": "feedback/aggregates/a.json",
    "aggregate_export_record": "feedback/aggregate-exports/e.json",
    "content_proposal": "feedback/proposals/p.json",
    "privacy_settings": "privacy/settings.json",
    "migration_plan": "migrations/plan-1/1.json",
}


def test_every_record_kind_has_one_place_and_a_current_version() -> None:
    assert set(EXAMPLES) == {item.kind for item in RECORD_KINDS}
    for name, relative in EXAMPLES.items():
        found = kind_for(relative)
        assert found is not None and found.kind == name, relative
        assert found.current_version == 1
    assert kind_for("tmp/mutations.lock") is None


# AC-1, AC-2 ----------------------------------------------------------------


def test_ac1_a_fresh_environment_is_current(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(environment, "check") == 0
    out = capsys.readouterr().out
    assert "0 with problems, 0 not recognized" in out


@pytest.mark.parametrize("fixture", ["assignment", "submitted"])
def test_ac1_records_written_by_the_stores_are_current(
    fixture: str, request: pytest.FixtureRequest
) -> None:
    environment, _ = request.getfixturevalue(fixture)

    report = check_records(environment)

    assert {item.status for item in report.records} == {RecordStatus.CURRENT}
    assert len({item.kind for item in report.records}) >= 8


def test_ac2_each_problem_is_reported(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _upgrade(monkeypatch, ("session",), migrate=None)
    _write_session(environment)  # version 1, no step: no_path
    newer = environment.control / "records/agent-executions/e.json"
    newer.write_text(json.dumps({"schema_version": 5}))
    (environment.control / "privacy").mkdir()
    (environment.control / "privacy/settings.json").write_text("{not json")
    (environment.control / "records/agent-approvals/link.json").symlink_to(newer)
    (environment.control / "notes.txt").write_text("mine")

    assert _run(environment, "check") == 4

    out = capsys.readouterr().out
    assert "no_path: records/sessions/session-1.json" in out
    assert "newer: records/agent-executions/e.json" in out
    assert "invalid: privacy/settings.json" in out
    assert "invalid: records/agent-approvals/link.json" in out
    assert "symbolic link" in out
    assert "unrecognized: notes.txt" in out


def test_a_linked_config_is_reported_not_refused(
    environment: LocalEnvironment,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = environment.control / "config.yaml"
    elsewhere = tmp_path / "config.yaml"
    elsewhere.write_bytes(config.read_bytes())
    config.unlink()
    config.symlink_to(elsewhere)

    assert _run(environment, "check") == 1
    out = capsys.readouterr().out
    assert "invalid: config.yaml" in out
    assert "symbolic link" in out
    assert "student.yaml" not in out  # the rest were still checked: all current
    assert _run(environment, "migrate", "--apply", "--yes") == 4


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0,
    reason="needs POSIX permissions that bind the current user",
)
def test_an_unreadable_directory_is_invalid_not_skipped(
    environment: LocalEnvironment,
) -> None:
    _write_session(environment)
    sessions = environment.control / "records/sessions"
    sessions.chmod(0)
    try:
        report = check_records(environment)
    finally:
        sessions.chmod(0o700)

    (item,) = report.problems
    assert item.path == "records/sessions"
    assert item.status == RecordStatus.INVALID
    assert "not readable" in item.detail
    assert report.exit_status == 1


def _current_status(environment: LocalEnvironment, relative: str) -> RecordStatus:
    (item,) = [i for i in check_records(environment).records if i.path == relative]
    return item.status


def test_feedback_records_are_checked_by_their_store_rules(
    environment: LocalEnvironment,
) -> None:
    store = LocalFeedbackStore(environment)
    report = new_feedback_report(
        feedback_id=str(uuid4()),
        category=FeedbackCategory.DOCUMENTATION_PROBLEM,
        component="docs",
        description="The explanation is unclear.",
    )
    store.create_report(report)
    relative = f"feedback/reports/{report.feedback_id}.json"
    path = environment.control / relative
    assert _current_status(environment, relative) == RecordStatus.CURRENT

    document = json.loads(path.read_text())
    other = {purpose.value for purpose in FeedbackPurpose} - {document["purpose"]}
    document["purpose"] = sorted(other)[0]  # schema-valid, wrong for its category
    path.write_text(json.dumps(document))

    assert _current_status(environment, relative) == RecordStatus.INVALID


def test_discovery_findings_must_cite_known_evidence(
    environment: LocalEnvironment, tmp_path: Path
) -> None:
    registry = LanguageAdapterRegistry(builtins=())
    registry.register(PhpLikeAdapter)
    LanguageDiscoveryEngine(environment, registry=registry).discover(
        project_path=_php_project(tmp_path)
    )
    relative = "cache/language-intelligence/discovery/phplike.json"
    path = environment.control / relative
    assert _current_status(environment, relative) == RecordStatus.CURRENT

    document = json.loads(path.read_text())
    document["evidence"].append(dict(document["evidence"][0]))
    path.write_text(json.dumps(document))

    assert _current_status(environment, relative) == RecordStatus.INVALID


def test_unlocked_writers_now_wait_for_the_migration_lock(
    environment: LocalEnvironment, tmp_path: Path
) -> None:
    registry = LanguageAdapterRegistry(builtins=())
    registry.register(PhpLikeAdapter)
    engine = LanguageDiscoveryEngine(environment, registry=registry)
    result = engine.discover(project_path=_php_project(tmp_path))
    path = environment.control / "cache/language-intelligence/discovery/phplike.json"
    before = path.read_bytes()

    with migration._locked(environment):
        with pytest.raises(InvalidInputError, match="Another OpenApprentice"):
            engine.cache.save("phplike", result.to_dict())
        with pytest.raises(InvalidInputError, match="Another OpenApprentice"):
            engine.cache.invalidate("phplike")

    assert path.read_bytes() == before


def test_review_events_must_name_known_statuses() -> None:
    event = {field: None for field in _REVIEW_EVENT_FIELDS}
    event.update(schema_version=1, from_status="draft", to_status="under_review")
    validate_review_event(event)

    with pytest.raises(ConfigurationError, match="unknown status"):
        validate_review_event({**event, "to_status": "shipped"})


def test_a_current_record_that_fails_validation_is_invalid(
    environment: LocalEnvironment,
) -> None:
    (environment.control / "state.json").write_text(json.dumps({"schema_version": 1}))

    report = check_records(environment)

    (item,) = report.problems
    assert item.path == "state.json"
    assert item.status == RecordStatus.INVALID
    assert report.exit_status == 1


# AC-3, AC-4 ----------------------------------------------------------------


def test_ac3_without_apply_the_plan_is_shown_and_nothing_changes(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _upgrade(monkeypatch)
    _write_session(environment)
    before = _snapshot(environment)

    assert _run(environment, "migrate") == 4

    out = capsys.readouterr().out
    assert "records/sessions/session-1.json (session): version 1 -> 2" in out
    assert "student.yaml (student): version 1 -> 2: add a note to student" in out
    assert _snapshot(environment) == before
    assert not (environment.control / "backups").exists()


def test_ac4_apply_backs_up_originals_and_migrates_every_record(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _upgrade(monkeypatch)
    _write_session(environment)
    before = _snapshot(environment)

    assert _run(environment, "migrate", "--apply", "--yes") == 0

    out = capsys.readouterr().out
    assert "Migrated 2 record(s)" in out
    (backup,) = (environment.control / "backups").iterdir()
    assert (backup / SESSION).read_bytes() == before[SESSION]
    assert (backup / "student.yaml").read_bytes() == before["student.yaml"]
    manifest = json.loads((backup / "manifest.json").read_text())
    assert {item["path"] for item in manifest["records"]} == {SESSION, "student.yaml"}
    session = json.loads((environment.control / SESSION).read_text())
    assert session == {"schema_version": 2, "session_id": "s-1", "note": "added"}
    student = yaml.safe_load((environment.control / "student.yaml").read_text())
    assert student["schema_version"] == 2
    assert student["note"] == "added"
    assert check_records(environment).exit_status == 0


# AC-5, AC-6 ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("migrate", "removed", "message"),
    [
        (lambda doc: {**doc, "schema_version": 2}, frozenset(), "does not validate"),
        (lambda doc: {"schema_version": 2, "note": "added"}, frozenset(), "removed"),
        (lambda doc: {**doc, "note": "added"}, frozenset(), "did not set"),
    ],
)
def test_ac5_a_faulty_step_changes_nothing(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    migrate: Callable[[Document], Document],
    removed: frozenset[str],
    message: str,
) -> None:
    _upgrade(monkeypatch, ("session",), migrate, removed)
    _write_session(environment)
    before = _snapshot(environment)

    assert _run(environment, "migrate", "--apply", "--yes") == 2

    assert message in capsys.readouterr().err
    assert _snapshot(environment) == before
    assert not (environment.control / "backups").exists()


def test_a_step_may_remove_a_field_it_declares(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    def drop(document: Document) -> Document:
        return {"schema_version": 2, "note": "added"}

    _upgrade(monkeypatch, ("session",), drop, frozenset({"session_id"}))
    _write_session(environment)

    assert _run(environment, "migrate", "--apply", "--yes") == 0


def test_ac6_a_problem_anywhere_refuses_the_migration(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _upgrade(monkeypatch)
    _write_session(environment)
    (environment.control / "state.json").write_text(json.dumps({"schema_version": 9}))
    before = _snapshot(environment)

    assert _run(environment, "migrate", "--apply", "--yes") == 4

    assert "state.json (newer)" in capsys.readouterr().err
    assert _snapshot(environment) == before


# AC-7, AC-8 ----------------------------------------------------------------


def test_ac7_without_yes_or_a_terminal_nothing_changes(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _upgrade(monkeypatch)
    before = _snapshot(environment)

    assert _run(environment, "migrate", "--apply") == 2

    assert "cancelled" in capsys.readouterr().err
    assert _snapshot(environment) == before


def test_ac7_a_declined_confirmation_changes_nothing(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _upgrade(monkeypatch)
    monkeypatch.setattr("open_apprentice.cli.app.is_interactive", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    before = _snapshot(environment)

    assert _run(environment, "migrate", "--apply") == 2

    assert _snapshot(environment) == before


def test_ac8_a_record_changed_after_planning_refuses(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    _upgrade(monkeypatch)
    path = _write_session(environment)
    report = check_records(environment)
    prepared = prepare_migration(environment, report)
    path.write_text(json.dumps({"schema_version": 1, "session_id": "s-2"}))
    before = _snapshot(environment)

    with pytest.raises(InvalidInputError, match="changed since"):
        apply_migration(environment, report, prepared)

    assert _snapshot(environment) == before


def test_ac8_a_failed_write_restores_the_originals(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    _upgrade(monkeypatch)
    _write_session(environment)
    report = check_records(environment)
    prepared = prepare_migration(environment, report)
    before = _snapshot(environment)
    real_write = migration.atomic_write
    calls: list[Path] = []

    def failing_write(path: Path, data: str, *, overwrite: bool = True) -> None:
        if path.name != "manifest.json":
            calls.append(path)
            if len(calls) == 2:
                raise OSError("disk full")
        real_write(path, data, overwrite=overwrite)

    monkeypatch.setattr(migration, "atomic_write", failing_write)

    with pytest.raises(OSError, match="disk full"):
        apply_migration(environment, report, prepared)

    after = _snapshot(environment)
    assert {k: v for k, v in after.items() if not k.startswith("backups/")} == before


@pytest.mark.parametrize(
    "change",
    [
        lambda control: (control / "notes.txt").write_text("added"),
        lambda control: (control / "state.json").write_text(
            (control / "state.json").read_text() + " "
        ),
        lambda control: (control / "courses/registry.yaml").unlink(),
    ],
    ids=["added", "current-record-edited", "removed"],
)
def test_ac8_any_record_changed_after_planning_refuses(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    change: Callable[[Path], object],
) -> None:
    _upgrade(monkeypatch)
    _write_session(environment)
    report = check_records(environment)
    prepared = prepare_migration(environment, report)
    change(environment.control)
    before = _snapshot(environment)

    with pytest.raises(InvalidInputError, match="changed since"):
        apply_migration(environment, report, prepared)

    assert _snapshot(environment) == before


def test_ac8_a_write_that_fails_after_replacing_is_restored(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    _upgrade(monkeypatch)
    _write_session(environment)
    report = check_records(environment)
    prepared = prepare_migration(environment, report)
    before = _snapshot(environment)
    real_write = migration.atomic_write
    failed: list[Path] = []

    def write_then_fail(path: Path, data: str, *, overwrite: bool = True) -> None:
        real_write(path, data, overwrite=overwrite)
        if path.name != "manifest.json" and not failed:
            failed.append(path)
            raise OSError("chmod failed after the replace")

    monkeypatch.setattr(migration, "atomic_write", write_then_fail)

    with pytest.raises(OSError, match="after the replace"):
        apply_migration(environment, report, prepared)

    after = _snapshot(environment)
    assert {k: v for k, v in after.items() if not k.startswith("backups/")} == before


def test_a_newer_record_is_never_downgraded_even_with_steps(
    environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    _upgrade(monkeypatch)
    newer = environment.control / SESSION
    newer.parent.mkdir(parents=True, exist_ok=True)
    newer.write_text(json.dumps({"schema_version": 3}))

    report = check_records(environment)

    assert {item.path: item.status for item in report.problems} == {
        SESSION: RecordStatus.NEWER
    }
    with pytest.raises(UnsupportedEnvironmentError):
        prepare_migration(environment, report)


def test_steps_that_overlap_or_go_backwards_are_refused(
    environment: LocalEnvironment,
) -> None:
    forward = MigrationStep("session", 1, 2, "one", _add_note)
    with pytest.raises(ConfigurationError, match="Two migration steps"):
        check_records(environment, (forward, forward))
    with pytest.raises(ConfigurationError, match="later version"):
        check_records(environment, (MigrationStep("session", 2, 1, "back", _add_note),))


# AC-9 ----------------------------------------------------------------------


def test_ac9_the_privacy_inventory_lists_migration_backups(
    environment: LocalEnvironment,
) -> None:
    entry = LocalFeedbackStore(environment).inventory()["migration_backups"]

    assert isinstance(entry, dict)
    assert entry["location"] == ".apprentice/backups/"
    assert entry["classification"] == "C"
    assert entry["deleted_automatically"] is False


def _nested(depth: int) -> str:
    return '{"a":' * depth + "1" + "}" * depth


@pytest.mark.parametrize("depth", [5000, 200000])
def test_a_deeply_nested_record_is_reported_invalid(
    environment: LocalEnvironment, depth: int
) -> None:
    # FEATURE-040 AC-4.
    settings = environment.control / "privacy" / "settings.json"
    settings.parent.mkdir(exist_ok=True)
    settings.write_text(_nested(depth), encoding="utf-8")

    report = check_records(environment)

    entry = next(
        item for item in report.records if item.path == "privacy/settings.json"
    )
    assert entry.status is RecordStatus.INVALID
    assert "too deeply nested" in entry.detail


def test_a_record_at_the_depth_limit_parses() -> None:
    assert isinstance(parse_record("x.json", _nested(100)), dict)
    with pytest.raises(ValueError, match="too deeply nested"):
        parse_record("x.json", _nested(101))


def test_a_deep_yaml_record_is_too_deeply_nested() -> None:
    with pytest.raises(ValueError, match="too deeply nested"):
        parse_record("x.yaml", "[" * 5000 + "]" * 5000)
