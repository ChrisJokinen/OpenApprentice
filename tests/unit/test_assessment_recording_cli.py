"""CLI entry of assessment evidence, assistance, explanations, and go test results.

FEATURE-020 (WORK-008).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from open_apprentice.assessment import AssessmentOutcome, LocalAssessmentStore
from open_apprentice.assessment.catalog import bundled_assessment
from open_apprentice.assessment.models import (
    Assessment,
    AssessmentInstance,
    CompetencyTarget,
    Confidence,
    CriterionFinding,
    CriterionOutcome,
    EvidenceKind,
    EvidenceReliability,
    EvidenceRequirement,
    InstanceStatus,
    VerificationStatus,
)
from open_apprentice.assessment.recording import resolve_kind
from open_apprentice.cli import main
from open_apprentice.competency.models import AssistanceLevel, CompetencyDimension
from open_apprentice.competency.store import LocalCompetencyStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import InvalidInputError

GO_TAXONOMY = "go-go1-27-competencies"
CONTROL_FLOW = "go-control-flow-practical"
# The approved pilot version; later revisions may still await review (Q-023).
PILOT_VERSION = "1.0.0"
ERRORS = "go-error-handling-practical"
FIXTURES = Path(__file__).parent / "fixtures" / "go_test_json"


@pytest.fixture
def environment(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> LocalEnvironment:
    initialize_environment(tmp_path)
    assert (
        main(
            [
                "student",
                "profile",
                "init",
                "--taxonomy",
                GO_TAXONOMY,
                "--path",
                str(tmp_path),
            ]
        )
        == 0
    )
    capsys.readouterr()
    return LocalEnvironment(tmp_path)


def _start(environment: LocalEnvironment, assessment_id: str) -> AssessmentInstance:
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    store = LocalAssessmentStore(environment)
    assessment = bundled_assessment(assessment_id, PILOT_VERSION)
    store.save_assessment(assessment)
    store.publish_assessment(assessment.assessment_id, assessment.version, profile)
    return store.start(
        assessment.assessment_id,
        assessment.version,
        profile,
        environment_description="test environment",
        language_version="go1.27",
    )


def _cli(environment: LocalEnvironment, *args: str) -> int:
    return main(["assessment", *args, "--path", str(environment.root)])


def _reload(
    environment: LocalEnvironment, instance: AssessmentInstance
) -> AssessmentInstance:
    return LocalAssessmentStore(environment).get_instance(instance.instance_id)


def test_ac1_evidence_add_writes_one_record_per_dimension(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    instance = _start(environment, CONTROL_FLOW)
    iid = instance.instance_id

    assert (
        _cli(
            environment,
            "evidence",
            "add",
            iid,
            "--requirement",
            "source",
            "--reference",
            "grading/",
        )
        == 0
    )
    assert "source-1-implementation" in capsys.readouterr().out
    assert (
        _cli(
            environment,
            "evidence",
            "add",
            iid,
            "--requirement",
            "source",
            "--reference",
            "grading/v2",
            "--assistance",
            "A0",
        )
        == 0
    )

    evidence = _reload(environment, instance).current_attempt.evidence
    assert [item.evidence_id for item in evidence] == [
        "source-1-implementation",
        "source-2-implementation",
    ]
    first, second = evidence
    assert first.kind == EvidenceKind.SOURCE_REFERENCE
    assert first.dimension == CompetencyDimension.IMPLEMENTATION
    assert first.competency_id == "go-control-flow"
    assert first.reliability == EvidenceReliability.DIRECT_DEMONSTRATION
    assert first.assistance_level is None  # never assumed to be A0
    assert second.assistance_level == AssistanceLevel.A0


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["--requirement", "nope"], "Unknown evidence requirement"),
        (["--requirement", "source", "--kind", "human_observation"], "does not accept"),
        (["--requirement", "test-run"], "verification add"),
        (["--requirement", "explanation"], "assessment explain"),
    ],
    ids=["unknown", "kind-not-accepted", "test-result", "explanation"],
)
def test_ac2_bad_evidence_requests_save_nothing(
    environment: LocalEnvironment,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    message: str,
) -> None:
    instance = _start(environment, CONTROL_FLOW)

    assert (
        _cli(
            environment,
            "evidence",
            "add",
            instance.instance_id,
            *arguments,
            "--reference",
            "x",
        )
        != 0
    )
    assert message in capsys.readouterr().err
    assert _reload(environment, instance).current_attempt.evidence == ()


def test_ac2_a_requirement_with_several_kinds_needs_a_kind() -> None:
    requirement = EvidenceRequirement(
        requirement_id="work",
        description="Work.",
        accepted_kinds=(EvidenceKind.SOURCE_REFERENCE, EvidenceKind.OTHER),
    )

    with pytest.raises(InvalidInputError, match="--kind"):
        resolve_kind(requirement, None)
    assert resolve_kind(requirement, EvidenceKind.OTHER) == EvidenceKind.OTHER


def test_ac3_explain_stores_text_and_evidence_per_dimension(
    environment: LocalEnvironment, tmp_path: Path
) -> None:
    instance = _start(environment, ERRORS)
    answer = tmp_path / "answer.md"
    answer.write_text("Errors are values the caller checks.\n", encoding="utf-8")

    assert (
        _cli(
            environment,
            "explain",
            instance.instance_id,
            "--requirement",
            "explanation",
            "--file",
            str(answer),
        )
        == 0
    )

    attempt = _reload(environment, instance).current_attempt
    assert attempt.learner_explanations == (
        ("explanation-1", "Errors are values the caller checks.\n"),
    )
    by_dimension = {item.dimension: item for item in attempt.evidence}
    assert set(by_dimension) == {
        CompetencyDimension.UNDERSTANDING,
        CompetencyDimension.REASONING,
    }
    for item in attempt.evidence:
        assert item.kind == EvidenceKind.LEARNER_EXPLANATION
        assert item.reference == "explanation-1"
        assert item.reliability == EvidenceReliability.LEARNER_EXPLANATION


def test_ac3_explain_takes_text_and_refuses_both_or_neither(
    environment: LocalEnvironment, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    instance = _start(environment, CONTROL_FLOW)
    iid = instance.instance_id

    assert _cli(environment, "explain", iid, "--requirement", "explanation") != 0
    assert "--text or --file" in capsys.readouterr().err
    assert (
        _cli(
            environment,
            "explain",
            iid,
            "--requirement",
            "explanation",
            "--text",
            "a",
            "--file",
            str(tmp_path / "x"),
        )
        != 0
    )
    assert (
        _cli(
            environment,
            "explain",
            iid,
            "--requirement",
            "explanation",
            "--text",
            "One loop covers every case.",
        )
        == 0
    )
    attempt = _reload(environment, instance).current_attempt
    assert attempt.learner_explanations == (
        ("explanation-1", "One loop covers every case."),
    )


def test_ac4_assistance_add_records_and_checks_the_task(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    instance = _start(environment, CONTROL_FLOW)
    iid = instance.instance_id
    base = ["assistance", "add", iid, "--task", "implement"]

    assert (
        _cli(
            environment,
            *base,
            "--level",
            "A1",
            "--source",
            "documentation",
            "--description",
            "Read the spec on switch statements.",
        )
        == 0
    )
    assert (
        _cli(
            environment,
            *base,
            "--level",
            "A2",
            "--source",
            "mentor",
            "--description",
            "Hint",
        )
        != 0
    )
    assert "not permitted" in capsys.readouterr().err
    assert (
        _cli(
            environment,
            "assistance",
            "add",
            iid,
            "--task",
            "nope",
            "--level",
            "A0",
            "--source",
            "none",
            "--description",
            "x",
        )
        != 0
    )
    assert (
        _cli(
            environment,
            *base,
            "--level",
            "A0",
            "--source",
            "none",
            "--description",
            "x",
            "--code-generated",
        )
        != 0
    )

    events = _reload(environment, instance).current_attempt.assistance_history
    assert [(item.event_id, item.level) for item in events] == [
        ("assistance-1", AssistanceLevel.A1)
    ]
    assert events[0].later_independent_demonstration is None


@pytest.mark.parametrize(
    ("fixture", "status"),
    [("pass", VerificationStatus.PASSED), ("fail", VerificationStatus.FAILED)],
)
def test_ac5_verification_add_derives_status_from_go_test_json(
    environment: LocalEnvironment, fixture: str, status: VerificationStatus
) -> None:
    instance = _start(environment, CONTROL_FLOW)

    assert (
        _cli(
            environment,
            "verification",
            "add",
            instance.instance_id,
            "--requirement",
            "go-test",
            "--go-test-json",
            str(FIXTURES / f"{fixture}.jsonl"),
            "--go-version",
            "go1.27.5",
        )
        == 0
    )

    attempt = _reload(environment, instance).current_attempt
    (result,) = attempt.verifications
    assert result.status == status
    assert result.method == "go test"
    assert result.toolchain_version == "go1.27.5"
    assert "not sandboxed" in result.environment
    assert any("did not run the tests" in item for item in result.limitations)
    (evidence,) = attempt.evidence
    assert evidence.kind == EvidenceKind.TEST_RESULT
    assert evidence.reliability == EvidenceReliability.DETERMINISTIC_MACHINE
    assert result.evidence_ids == (evidence.evidence_id,)


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["--requirement", "go-vet"], "only go test"),
        (["--requirement", "go-test", "--go-version", "go1.26.3"], "go1.27"),
        (["--requirement", "go-test", "--go-version", "1.27"], "go1.27"),
        (["--requirement", "nope"], "Unknown verification requirement"),
    ],
    ids=["go-vet", "old-go", "bad-version", "unknown"],
)
def test_ac6_unsupported_verification_requests_save_nothing(
    environment: LocalEnvironment,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    message: str,
) -> None:
    instance = _start(environment, CONTROL_FLOW)
    version = [] if "--go-version" in arguments else ["--go-version", "go1.27.5"]

    assert (
        _cli(
            environment,
            "verification",
            "add",
            instance.instance_id,
            *arguments,
            *version,
            "--go-test-json",
            str(FIXTURES / "pass.jsonl"),
        )
        != 0
    )
    assert message in capsys.readouterr().err
    attempt = _reload(environment, instance).current_attempt
    assert attempt.verifications == () and attempt.evidence == ()


def test_ac5_a_file_that_is_not_go_test_json_saves_nothing(
    environment: LocalEnvironment, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    instance = _start(environment, CONTROL_FLOW)
    plain = tmp_path / "plain.txt"
    plain.write_text("ok  \texample.com/grading\t0.002s\n", encoding="utf-8")

    assert (
        _cli(
            environment,
            "verification",
            "add",
            instance.instance_id,
            "--requirement",
            "go-test",
            "--go-test-json",
            str(plain),
            "--go-version",
            "go1.27.5",
        )
        != 0
    )
    assert "not go test -json output" in capsys.readouterr().err
    attempt = _reload(environment, instance).current_attempt
    assert attempt.verifications == () and attempt.evidence == ()


def test_ac8_a_shipped_assessment_can_be_completed_from_the_cli(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    instance = _start(environment, CONTROL_FLOW)
    iid = instance.instance_id
    steps = [
        [
            "evidence",
            "add",
            iid,
            "--requirement",
            "source",
            "--reference",
            "grading/",
            "--assistance",
            "A0",
        ],
        [
            "assistance",
            "add",
            iid,
            "--task",
            "implement",
            "--level",
            "A0",
            "--source",
            "none",
            "--description",
            "Worked alone.",
        ],
        [
            "assistance",
            "add",
            iid,
            "--task",
            "explain",
            "--level",
            "A0",
            "--source",
            "none",
            "--description",
            "Wrote it myself.",
        ],
        [
            "explain",
            iid,
            "--requirement",
            "explanation",
            "--text",
            "Go's for covers every loop; switch stops at the first match.",
        ],
        [
            "verification",
            "add",
            iid,
            "--requirement",
            "go-test",
            "--go-test-json",
            str(FIXTURES / "pass.jsonl"),
            "--go-version",
            "go1.27.5",
        ],
        ["submit", iid, "--deliverable", "source=grading/"],
    ]
    for step in steps:
        assert _cli(environment, *step) == 0, step

    store = LocalAssessmentStore(environment)
    submitted = store.get_instance(iid)
    assert submitted.status == InstanceStatus.VERIFICATION_COMPLETE

    # Findings come from the WORK-006 agent and a human (Q-026); the typed API
    # stands in here to show the recorded evidence is enough to pass (Q-029).
    evidence = {
        item.dimension: item.evidence_id
        for item in submitted.current_attempt.evidence
        if item.kind != EvidenceKind.TEST_RESULT
    }
    test_evidence = next(
        item.evidence_id
        for item in submitted.current_attempt.evidence
        if item.kind == EvidenceKind.TEST_RESULT
    )
    findings = (
        CriterionFinding(
            criterion_id="implementation",
            outcome=CriterionOutcome.DEMONSTRATED,
            evidence_ids=(evidence[CompetencyDimension.IMPLEMENTATION], test_evidence),
            explanation="Boundaries behave as specified.",
            confidence=Confidence.HIGH,
            interpreted_by="human:reviewer",
        ),
        CriterionFinding(
            criterion_id="test-cases",
            outcome=CriterionOutcome.DEMONSTRATED,
            evidence_ids=(evidence[CompetencyDimension.IMPLEMENTATION],),
            explanation="Every listed case is in a table.",
            confidence=Confidence.HIGH,
            interpreted_by="human:reviewer",
        ),
        CriterionFinding(
            criterion_id="explanation",
            outcome=CriterionOutcome.DEMONSTRATED,
            evidence_ids=(evidence[CompetencyDimension.UNDERSTANDING],),
            explanation="Correct on loops and switch.",
            confidence=Confidence.MODERATE,
            interpreted_by="human:reviewer",
        ),
    )
    evaluated = store.evaluate(iid, findings, decided_by="human-reviewer")
    result = evaluated.current_attempt.result
    assert result is not None
    assert result.outcome == AssessmentOutcome.PASSED, result.limitations


def _two_competency_explanation() -> Assessment:
    assessment = bundled_assessment(CONTROL_FLOW, PILOT_VERSION)
    plan = assessment.plan
    second = CompetencyTarget(
        competency_id="go-functions-and-methods",
        dimensions=(CompetencyDimension.UNDERSTANDING,),
    )
    extra = replace(
        next(item for item in plan.rubric if item.criterion_id == "explanation"),
        criterion_id="explanation-functions",
        competency_id="go-functions-and-methods",
    )
    requirements = tuple(
        replace(
            item,
            accepted_kinds=(EvidenceKind.LEARNER_EXPLANATION, EvidenceKind.OTHER),
        )
        if item.requirement_id == "explanation"
        else item
        for item in plan.evidence_requirements
    )
    return replace(
        assessment,
        version="1.0.1",
        plan=replace(
            plan,
            target_competencies=(*plan.target_competencies, second),
            rubric=(*plan.rubric, extra),
            evidence_requirements=requirements,
        ),
    )


def test_review_findings_shared_dimension_and_mixed_kind_explanation(
    environment: LocalEnvironment,
) -> None:
    # Copilot on PR #25: ids must differ per competency, and `explain` must
    # accept a requirement that also takes another kind.
    assessment = _two_competency_explanation()
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    store = LocalAssessmentStore(environment)
    store.save_assessment(assessment)
    store.publish_assessment(CONTROL_FLOW, "1.0.1", profile)
    instance = store.start(
        CONTROL_FLOW,
        "1.0.1",
        profile,
        environment_description="test environment",
        language_version="go1.27",
    )

    assert (
        _cli(
            environment,
            "explain",
            instance.instance_id,
            "--requirement",
            "explanation",
            "--text",
            "Loops and functions.",
        )
        == 0
    )

    evidence = _reload(environment, instance).current_attempt.evidence
    assert sorted(item.evidence_id for item in evidence) == [
        "explanation-1-go-control-flow-understanding",
        "explanation-1-go-functions-and-methods-understanding",
    ]
