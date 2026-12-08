"""Privacy boundary tests for local feedback, aggregate statistics, and consent."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from open_apprentice.cli import main
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.feedback.models import (
    AGGREGATE_CATEGORIES,
    AggregateEvent,
    AggregateType,
    ClassifiedDataKind,
    ConsentPurpose,
    DataClassification,
    FeedbackCategory,
    FeedbackStatus,
    ProposalType,
    classify_data,
    new_content_proposal,
    new_feedback_report,
)
from open_apprentice.feedback.store import LocalFeedbackStore


def _new_store(tmp_path: Path) -> LocalFeedbackStore:
    return LocalFeedbackStore(initialize_environment(tmp_path / "learning"))


def _create_aggregate(
    store: LocalFeedbackStore,
    *,
    event_type: AggregateType = AggregateType.ASSIGNMENT_DIFFICULTY,
    cohort_size: int = 20,
    counts: dict[str, int] | None = None,
    time_window: str = "2026-W48",
    framework_version: str = "0.1.0",
    curriculum_id: str | None = None,
) -> AggregateEvent:
    categories = AGGREGATE_CATEGORIES[event_type]
    language_event = event_type == AggregateType.LANGUAGE_FEATURE_DIFFICULTY
    return store.create_aggregate(
        aggregate_id=str(uuid4()),
        event_type=event_type,
        framework_version=framework_version,
        language_id="go" if language_event else None,
        language_version="go1.27" if language_event else None,
        curriculum_id=(None if language_event else curriculum_id or "go-basics"),
        content_id="arrays",
        time_window=time_window,
        cohort_size=cohort_size,
        counts=counts
        or {
            category: cohort_size if category == "appropriate" else 0
            for category in categories
        },
    )


def test_default_settings_are_off_and_purpose_consent_is_separate(
    tmp_path: Path,
) -> None:
    store = _new_store(tmp_path)

    settings = store.settings()
    assert settings["telemetry_enabled"] is False
    assert all(not value["enabled"] for value in settings["purposes"].values())
    with pytest.raises(InvalidInputError, match="at least one specific"):
        store.set_telemetry(True)

    store.set_purpose(ConsentPurpose.LEARNING_STATISTICS, True)
    assert store.settings()["telemetry_enabled"] is False
    store.set_telemetry(True)
    settings = store.settings()
    assert settings["telemetry_enabled"] is True
    assert settings["purposes"]["learning_statistics"]["enabled"] is True


def test_aggregate_requires_minimum_cohort_and_suppresses_rare_complements(
    tmp_path: Path,
) -> None:
    store = _new_store(tmp_path)
    with pytest.raises(InvalidInputError, match="below the configured threshold"):
        _create_aggregate(store, cohort_size=9)
    assert store.list_aggregates() == ()

    counts = {
        "too_easy": 0,
        "appropriate": 19,
        "too_difficult": 1,
        "unclear": 0,
    }
    with pytest.raises(InvalidInputError, match="category or its complement"):
        _create_aggregate(store, counts=counts)
    assert store.list_aggregates() == ()


def test_aggregate_schema_is_allowlisted_and_scoped_to_one_fixed_week(
    tmp_path: Path,
) -> None:
    store = _new_store(tmp_path)
    event = _create_aggregate(store)
    raw = event.to_dict()
    raw["student_id"] = "student-42"
    with pytest.raises(ConfigurationError):
        AggregateEvent.from_dict(raw)

    with pytest.raises(InvalidInputError, match="overlapping or repeated queries"):
        _create_aggregate(store)
    with pytest.raises(InvalidInputError, match="overlapping or repeated queries"):
        _create_aggregate(store, framework_version="0.2.0")
    with pytest.raises(InvalidInputError, match="overlapping or repeated queries"):
        _create_aggregate(store, curriculum_id="go-intermediate")
    assert len(store.list_aggregates()) == 1


def test_aggregate_payload_never_transmits_and_requires_purpose_consent(
    tmp_path: Path,
) -> None:
    store = _new_store(tmp_path)
    event = _create_aggregate(store)

    preview = store.aggregate_payload(event)
    assert preview["transmission_available"] is False
    assert preview["will_transmit"] is False
    assert preview["eligible_for_transmission"] is False
    assert "consent_reference" in preview["payload"]
    assert "No external telemetry destination" in preview["blocking_reasons"][-1]

    store.set_purpose(ConsentPurpose.LEARNING_STATISTICS, True)
    store.set_telemetry(True)
    opted_in_preview = store.aggregate_payload(event)
    payload = opted_in_preview["payload"]
    assert payload["consent_reference"]
    assert opted_in_preview["will_transmit"] is False
    assert "aggregate_id" not in payload
    assert "created_at" not in payload
    assert payload["time_window"] == "2026-W48"


def test_feedback_review_blocks_known_private_patterns_and_supports_edit(
    tmp_path: Path,
) -> None:
    store = _new_store(tmp_path)
    report = new_feedback_report(
        feedback_id=str(uuid4()),
        category=FeedbackCategory.DOCUMENTATION_PROBLEM,
        component="docs",
        description="The explanation is unclear; contact learner@example.test.",
    )
    store.create_report(report)

    pending, findings = store.validate_report(report.feedback_id)
    assert pending.status == FeedbackStatus.PRIVACY_VALIDATION_PENDING
    assert findings[0].reason == "possible personal email address"
    with pytest.raises(InvalidInputError, match="Validate the report"):
        store.approve_report(report.feedback_id, confirmed_no_private_data=True)

    edited = store.edit_report(
        report.feedback_id,
        description="The explanation needs a clearer example.",
    )
    assert edited.status == FeedbackStatus.DRAFT
    ready, findings = store.validate_report(report.feedback_id)
    assert ready.status == FeedbackStatus.READY_FOR_USER_REVIEW
    assert not findings


def test_feedback_export_requires_approval_and_never_submits(
    tmp_path: Path,
) -> None:
    store = _new_store(tmp_path)
    report = new_feedback_report(
        feedback_id=str(uuid4()),
        category=FeedbackCategory.ASSIGNMENT_ISSUE,
        component="assignments",
        public_reference="go-basics:arrays",
        description="The public assignment instructions omit a prerequisite.",
    )
    store.create_report(report)
    store.validate_report(report.feedback_id)
    destination = tmp_path / "reviewed-feedback.json"
    with pytest.raises(InvalidInputError, match="Only a report"):
        store.export_report(report.feedback_id, destination, confirmed=True)
    with pytest.raises(InvalidInputError, match="Explicitly confirm"):
        store.approve_report(report.feedback_id, confirmed_no_private_data=False)

    approved = store.approve_report(report.feedback_id, confirmed_no_private_data=True)
    assert approved.status == FeedbackStatus.APPROVED_FOR_SUBMISSION
    exported = store.export_report(report.feedback_id, destination, confirmed=True)
    assert exported.status == FeedbackStatus.EXPORTED
    document = json.loads(destination.read_text(encoding="utf-8"))
    assert document["description"] == report.description
    assert document["status"] == FeedbackStatus.APPROVED_FOR_SUBMISSION.value
    assert exported.external_reference is None


def test_privacy_inspection_lists_user_recorded_public_submissions(
    tmp_path: Path,
) -> None:
    store = _new_store(tmp_path)
    report = new_feedback_report(
        feedback_id=str(uuid4()),
        category=FeedbackCategory.FEATURE_REQUEST,
        component="cli",
        description="Add a local feedback export command.",
    )
    store.create_report(report)
    store.validate_report(report.feedback_id)
    store.approve_report(report.feedback_id, confirmed_no_private_data=True)
    store.export_report(report.feedback_id, tmp_path / "reviewed.json", confirmed=True)
    store.update_submission_status(
        report.feedback_id,
        FeedbackStatus.SUBMITTED,
        destination="github_issue",
        external_reference=("https://github.com/ChrisJokinen/OpenApprentice/issues/42"),
    )

    submissions = store.inventory()["external_submissions"]
    assert submissions["recallable_by_open_apprentice"] is False
    assert submissions["records"] == [
        {
            "feedback_id": report.feedback_id,
            "status": FeedbackStatus.SUBMITTED.value,
            "destination": "github_issue",
            "external_reference": (
                "https://github.com/ChrisJokinen/OpenApprentice/issues/42"
            ),
        }
    ]


def test_feedback_store_never_reads_or_changes_student_records(
    tmp_path: Path,
) -> None:
    environment = LocalEnvironment(tmp_path / "learning")
    initialize_environment(environment.root)
    student_file = environment.profile_path
    before = student_file.read_bytes()
    store = LocalFeedbackStore(environment)
    report = new_feedback_report(
        feedback_id=str(uuid4()),
        category=FeedbackCategory.FEATURE_REQUEST,
        component="cli",
        description="Add a local feedback export command.",
    )
    store.create_report(report)

    assert student_file.read_bytes() == before
    assert report.feedback_id in str(next(store.reports.glob("*.json")))
    assert not (environment.control / "telemetry").exists()


def test_clear_aggregates_preserves_feedback_and_settings(tmp_path: Path) -> None:
    store = _new_store(tmp_path)
    _create_aggregate(store)
    report = new_feedback_report(
        feedback_id=str(uuid4()),
        category=FeedbackCategory.FRAMEWORK_DEFECT,
        component="cli",
        description="A diagnostic message is misleading.",
    )
    store.create_report(report)
    store.set_purpose(ConsentPurpose.FRAMEWORK_DIAGNOSTICS, True)

    with pytest.raises(InvalidInputError, match="requires confirmation"):
        store.clear_aggregates(confirmed=False)
    assert store.clear_aggregates(confirmed=True) == 1
    assert store.list_aggregates() == ()
    assert store.get_report(report.feedback_id) == report
    assert store.settings()["purposes"]["framework_diagnostics"]["enabled"] is True


def test_duplicate_or_invalid_cohort_threshold_is_rejected(tmp_path: Path) -> None:
    store = _new_store(tmp_path)
    with pytest.raises(InvalidInputError, match="cannot be less than 10"):
        store.set_minimum_cohort_size(9)
    with pytest.raises(InvalidInputError, match="valid ISO week"):
        _create_aggregate(store, time_window="2026-W99")


def test_data_classification_covers_public_local_private_derived_and_aggregate() -> (
    None
):
    assert classify_data(ClassifiedDataKind.FRAMEWORK_SOURCE) == (
        DataClassification.PUBLIC_FRAMEWORK
    )
    assert classify_data(ClassifiedDataKind.LOCAL_CONFIGURATION) == (
        DataClassification.LOCAL_OPERATIONAL
    )
    assert classify_data(ClassifiedDataKind.STUDENT_RECORD) == (
        DataClassification.PRIVATE_STUDENT
    )
    assert classify_data(ClassifiedDataKind.LEARNING_PATTERN) == (
        DataClassification.SENSITIVE_DERIVED
    )
    assert classify_data(ClassifiedDataKind.AGGREGATE_CANDIDATE) == (
        DataClassification.SENSITIVE_DERIVED
    )
    assert classify_data(ClassifiedDataKind.APPROVED_AGGREGATE) == (
        DataClassification.APPROVED_AGGREGATE
    )


def test_knowledge_proposal_requires_evidence_and_human_review(
    tmp_path: Path,
) -> None:
    store = _new_store(tmp_path)
    proposal = new_content_proposal(
        proposal_id=str(uuid4()),
        proposal_type=ProposalType.KNOWLEDGE_CORRECTION,
        affected_id="feature-generics",
        language_id="go",
        language_version="go1.27",
        current_knowledge_version="1",
        problem="The current record may misstate a version boundary.",
        proposed_change="Review the version boundary against the specification.",
        supporting_evidence=(
            {
                "claim_classification": "verified_fact",
                "reference": "https://go.dev/ref/spec",
            },
            {
                "claim_classification": "interpretation",
                "reference": "note-version-boundary",
            },
        ),
        authoritative_sources=("https://go.dev/ref/spec",),
        expected_benefit="Keep the language version record accurate.",
        potential_consequences="A correction may change curriculum mappings.",
        validation_requirements="Have a language maintainer verify the source.",
    )
    store.create_proposal(proposal)
    validated, findings = store.validate_proposal(proposal.proposal_id)
    assert validated.status == FeedbackStatus.READY_FOR_USER_REVIEW
    assert not findings
    with pytest.raises(InvalidInputError, match="Explicitly confirm"):
        store.approve_proposal(proposal.proposal_id, confirmed_no_private_data=False)

    approved = store.approve_proposal(
        proposal.proposal_id, confirmed_no_private_data=True
    )
    assert approved.status == FeedbackStatus.APPROVED_FOR_SUBMISSION
    exported = tmp_path / "knowledge-proposal.json"
    result = store.export_proposal(proposal.proposal_id, exported, confirmed=True)
    payload = json.loads(exported.read_text(encoding="utf-8"))
    assert result.status == FeedbackStatus.EXPORTED
    assert payload["supporting_evidence"][0]["claim_classification"] == "verified_fact"
    assert payload["status"] == FeedbackStatus.APPROVED_FOR_SUBMISSION.value


def test_cli_feedback_statistics_and_privacy_controls_are_local(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)
    common = ["--path", str(root)]

    assert (
        main(
            [
                "feedback",
                "create",
                "--category",
                "documentation_problem",
                "--component",
                "docs",
                "--description",
                "The version migration explanation needs an example.",
                *common,
            ]
        )
        == 0
    )
    feedback_output = capsys.readouterr().out
    feedback_id = feedback_output.split("draft ", 1)[1].split(";", 1)[0]
    assert main(["feedback", "validate", feedback_id, *common]) == 0
    capsys.readouterr()
    assert main(["feedback", "approve", feedback_id, "--yes", *common]) == 0
    capsys.readouterr()
    feedback_path = tmp_path / "report.json"
    assert (
        main(
            [
                "feedback",
                "export",
                feedback_id,
                str(feedback_path),
                "--yes",
                *common,
            ]
        )
        == 0
    )
    assert "did not submit it" in capsys.readouterr().out

    assert (
        main(
            [
                "privacy",
                "settings",
                "--purpose",
                "learning_statistics",
                "--enable",
                "--yes",
                *common,
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert main(["privacy", "telemetry", "enable", "--yes", *common]) == 0
    capsys.readouterr()

    stats_args = [
        "statistics",
        "record",
        "--type",
        "assignment_difficulty",
        "--week",
        "2026-W48",
        "--cohort-size",
        "20",
        "--count",
        "too_easy=0",
        "--count",
        "appropriate=10",
        "--count",
        "too_difficult=10",
        "--count",
        "unclear=0",
        "--curriculum-id",
        "go-basics",
        "--content-id",
        "arrays",
        "--confirm-independent-contributors",
    ]
    assert main([*stats_args, *common]) == 0
    aggregate_output = capsys.readouterr().out
    aggregate_id = aggregate_output.split("aggregate ", 1)[1].split(" ", 1)[0]
    assert main(["statistics", "assignments", *common]) == 0
    stats_output = capsys.readouterr().out
    assert "observed_aggregate" in stats_output
    assert "percentages" in stats_output
    assert main(["privacy", "preview", aggregate_id, *common]) == 0
    preview = json.loads(capsys.readouterr().out)
    assert preview["previews"][0]["will_transmit"] is False
    assert preview["previews"][0]["payload"]["aggregate_count"] == 20

    store = LocalFeedbackStore(LocalEnvironment(root))
    assert len(store.list_reports()) == 1
    assert main(["privacy", "clear-pending", "--yes", *common]) == 0
    assert "student records unchanged" in capsys.readouterr().out
    assert store.list_aggregates() == ()
    assert len(store.list_reports()) == 1
