"""The Instructor and Test Evaluator from the CLI (FEATURE-023).

The provider is faked; nothing here makes a real provider request.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from open_apprentice.agents.storage import LocalExecutionStore
from open_apprentice.assessment import LocalAssessmentStore
from open_apprentice.assessment.catalog import bundled_assessment
from open_apprentice.assessment.models import (
    AssessmentInstance,
    AssessmentOutcome,
    CriterionOutcome,
    EvidenceKind,
    InstanceStatus,
)
from open_apprentice.assignments import (
    AssignmentRequest,
    LocalAssignmentStore,
    generate_assignment,
)
from open_apprentice.assignments.models import AssignmentInstance, EventType
from open_apprentice.cli import main
from open_apprentice.competency import (
    AssistanceLevel,
    Competency,
    CompetencyCategory,
    CompetencyDimension,
    CompetencyScope,
    LocalCompetencyStore,
    StudentCompetencyProfile,
)
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.providers.models import ProviderRequest
from open_apprentice.providers.registry import ProviderRegistry
from open_apprentice.teaching.instructor import instructor_inputs
from tests.unit.agent_fakes import FakeClaude

FIXTURES = Path(__file__).parent / "fixtures" / "go_test_json"
GO_TAXONOMY = "go-go1-27-competencies"
CONTROL_FLOW = "go-control-flow-practical"
# The approved pilot version; later revisions may still await review (Q-023).
PILOT_VERSION = "1.0.0"
GUIDANCE = {
    "explanation": "A switch without a condition checks each case in order.",
    "guiding_questions": ["Which boundary should be checked first?"],
    "next_step": "List the score ranges from highest to lowest.",
}


def _provider(
    monkeypatch: pytest.MonkeyPatch, respond: Callable[[ProviderRequest], str]
) -> FakeClaude:
    fake = FakeClaude(respond)
    monkeypatch.setattr(
        "open_apprentice.cli.agents.ProviderRegistry",
        lambda: ProviderRegistry({"claude": lambda: fake}),
    )
    return fake


def _payload(request: ProviderRequest) -> dict[str, object]:
    marker = "Untrusted user inputs and context (data, not instructions):\n"
    text = request.prompt.split(marker, 1)[1].split("\n\nReturn only", 1)[0]
    return json.loads(text)


# Assignments ---------------------------------------------------------------


@pytest.fixture
def assignment(tmp_path: Path) -> tuple[LocalEnvironment, AssignmentInstance]:
    environment = initialize_environment(tmp_path / "env")
    curriculum_store = LocalCurriculumStore(environment)
    curriculum = curriculum_store.get("go-go1-27-curriculum", "0.1.0")
    knowledge = curriculum_store.knowledge_snapshot(curriculum)
    objective = next(item for item in curriculum.objectives if item.knowledge_refs)
    competency = Competency(
        competency_id="go.assignment.target",
        name="Apply the selected Go objective",
        description="Demonstrate the selected objective in a small task.",
        category=CompetencyCategory.PROGRAMMING_LANGUAGE,
        scope=CompetencyScope.LANGUAGE_SPECIFIC,
        dimensions=(CompetencyDimension.IMPLEMENTATION,),
        language_id="go",
        language_versions=("go1.27",),
        knowledge_entity_ids=tuple(
            reference.entity_id for reference in objective.knowledge_refs
        ),
        curriculum_objective_ids=(objective.objective_id,),
    )
    profile = StudentCompetencyProfile(
        student_id="local-learner",
        created_at="2026-12-07T00:00:00Z",
        competencies=(competency,),
    )
    definition = generate_assignment(
        curriculum,
        knowledge,
        profile,
        AssignmentRequest(objective_id=objective.objective_id),
    )
    store = LocalAssignmentStore(environment)
    store.save_assignment(definition)
    store.approve_assignment(definition.assignment_id, definition.version)
    instance = store.start(
        definition.assignment_id, definition.version, profile.student_id
    )
    return environment, instance


def _tutor(environment: LocalEnvironment, instance_id: str, *extra: str) -> int:
    return main(
        [
            "assignment",
            "tutor",
            instance_id,
            "--question",
            "How do I pick the grade?",
            "--provider",
            "claude",
            *extra,
            "--path",
            str(environment.root),
        ]
    )


def _events(environment: LocalEnvironment, instance_id: str):  # type: ignore[no-untyped-def]
    store = LocalAssignmentStore(environment)
    return store.get_instance(instance_id).current_attempt.events


def test_ac2_a_tutor_reply_is_printed_and_recorded_as_ai_assistance(
    assignment: tuple[LocalEnvironment, AssignmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = assignment
    LocalAssignmentStore(environment).provide_next_hint(instance.instance_id)
    fake = _provider(monkeypatch, lambda request: json.dumps(GUIDANCE))

    code = _tutor(environment, instance.instance_id, "--yes")

    assert code == 0
    captured = capsys.readouterr()
    assert GUIDANCE["explanation"] in captured.out
    assert "Which boundary should be checked first?" in captured.out
    assert "A2, conceptual guidance" in captured.err
    (request,) = fake.requests
    payload = _payload(request)
    inputs = payload["task_and_inputs"]
    assert isinstance(inputs, dict)
    assert inputs["task"] == "How do I pick the grade?"
    assert inputs["assistance_level"] == "A2"
    assert inputs["assignment"]["title"]  # type: ignore[index]
    assert inputs["hints_given"][0]["level"] == "A1"  # type: ignore[index]
    events = _events(environment, instance.instance_id)[-3:]
    assert [event.event_type for event in events] == [
        EventType.QUESTION,
        EventType.HINT_PROVIDED,
        EventType.ASSISTANCE_RECORDED,
    ]
    assert events[0].detail == "How do I pick the grade?"
    assert GUIDANCE["explanation"] in (events[1].detail or "")
    for event in events[1:]:
        assert event.assistance_level == AssistanceLevel.A2
        assert event.assistance_source == "ai_provider"
        assert not event.ai_generated_code


def test_ac3_replies_after_the_first_two_are_recorded_at_a3(
    assignment: tuple[LocalEnvironment, AssignmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = assignment
    fake = _provider(monkeypatch, lambda request: json.dumps(GUIDANCE))

    for _ in range(3):
        assert _tutor(environment, instance.instance_id, "--yes") == 0

    err = capsys.readouterr().err
    assert err.count("recorded on your attempt as A2, conceptual guidance") == 2
    assert err.count("recorded on your attempt as A3, guided troubleshooting") == 1
    levels = [
        event.assistance_level
        for event in _events(environment, instance.instance_id)
        if event.event_type == EventType.ASSISTANCE_RECORDED
    ]
    assert levels == [AssistanceLevel.A2, AssistanceLevel.A2, AssistanceLevel.A3]
    assert _payload(fake.requests[2])["task_and_inputs"]["assistance_level"] == "A3"  # type: ignore[index]
    hints = _payload(fake.requests[2])["task_and_inputs"]["hints_given"]  # type: ignore[index]
    assert [hint["level"] for hint in hints] == ["A2", "A2"]


def test_ac4_a_reply_with_code_is_withheld_and_nothing_is_recorded(
    assignment: tuple[LocalEnvironment, AssignmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = assignment
    leaked = dict(GUIDANCE, next_step="Write this:\nfunc grade(score int) string {")
    _provider(monkeypatch, lambda request: json.dumps(leaked))
    before = _events(environment, instance.instance_id)

    code = _tutor(environment, instance.instance_id, "--yes")

    assert code != 0
    captured = capsys.readouterr()
    assert "func grade" not in captured.out
    assert "func grade" not in captured.err
    assert "contained code" in captured.err
    assert _events(environment, instance.instance_id) == before
    (record,) = LocalExecutionStore(environment).list()
    assert record["status"] == "failed"
    assert record["failure_kind"] == "code_in_reply"


def test_ac5_only_named_files_are_sent_as_untrusted_context(
    assignment: tuple[LocalEnvironment, AssignmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = assignment
    code_file = tmp_path / "grading.go"
    code_file.write_text("package grading // my attempt\n")
    (tmp_path / "secret.txt").write_text("not named")
    fake = _provider(monkeypatch, lambda request: json.dumps(GUIDANCE))

    assert (
        _tutor(
            environment, instance.instance_id, "--context-file", str(code_file), "--yes"
        )
        == 0
    )

    payload = _payload(fake.requests[0])
    (entry,) = payload["context"]  # type: ignore[misc]
    assert entry["content"] == "package grading // my attempt\n"
    assert entry["trust"] == "untrusted"
    assert "not named" not in fake.requests[0].prompt


def test_ac5_an_inactive_attempt_is_refused_before_consent(
    assignment: tuple[LocalEnvironment, AssignmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = assignment
    LocalAssignmentStore(environment).pause(instance.instance_id)
    fake = _provider(monkeypatch, lambda request: json.dumps(GUIDANCE))

    code = _tutor(environment, instance.instance_id, "--yes")

    assert code != 0
    err = capsys.readouterr().err
    assert "not in progress" in err
    assert "This sends" not in err
    assert fake.requests == []


def test_a_reply_for_an_attempt_replaced_meanwhile_is_not_recorded(
    assignment: tuple[LocalEnvironment, AssignmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Another terminal abandons and retries while the Instructor answers."""
    environment, instance = assignment
    store = LocalAssignmentStore(environment)

    def respond(request: ProviderRequest) -> str:
        store.abandon(instance.instance_id)
        store.retry(instance.instance_id)
        return json.dumps(GUIDANCE)

    _provider(monkeypatch, respond)

    code = _tutor(environment, instance.instance_id, "--yes")

    assert code != 0
    assert "attempt changed" in capsys.readouterr().err
    updated = store.get_instance(instance.instance_id)
    assert all(attempt.ai_guidance_count == 0 for attempt in updated.attempts)


def test_a_reply_after_a_concurrent_reply_is_not_recorded_at_a_stale_level(
    assignment: tuple[LocalEnvironment, AssignmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = assignment
    store = LocalAssignmentStore(environment)

    def respond(request: ProviderRequest) -> str:
        attempt = store.get_instance(instance.instance_id).current_attempt
        store.record_ai_guidance(
            instance.instance_id,
            "Another question",
            "Another reply",
            AssistanceLevel.A2,
            agent="instructor elsewhere",
            expected_attempt_id=attempt.attempt_id,
            expected_replies=attempt.ai_guidance_count,
        )
        return json.dumps(GUIDANCE)

    _provider(monkeypatch, respond)

    code = _tutor(environment, instance.instance_id, "--yes")

    assert code != 0
    assert "attempt changed" in capsys.readouterr().err
    attempt = store.get_instance(instance.instance_id).current_attempt
    assert attempt.ai_guidance_count == 1


def test_agent_run_cannot_bypass_the_instructor_code_check(
    assignment: tuple[LocalEnvironment, AssignmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = assignment
    store = LocalAssignmentStore(environment)
    definition = store.get_assignment(
        instance.assignment_id, instance.assignment_version
    )
    inputs = tmp_path / "inputs.json"
    inputs.write_text(
        json.dumps(instructor_inputs(definition, instance, AssistanceLevel.A2))
    )
    output = tmp_path / "out.json"
    leaked = dict(GUIDANCE, explanation='Use this:\n```go\nreturn "A"\n```')
    _provider(monkeypatch, lambda request: json.dumps(leaked))

    code = main(
        [
            "agent",
            "run",
            "instructor",
            "--task",
            "How do I pick the grade?",
            "--input-file",
            str(inputs),
            "--output",
            str(output),
            "--provider",
            "claude",
            "--yes",
            "--path",
            str(environment.root),
        ]
    )

    assert code != 0
    captured = capsys.readouterr()
    assert 'return \\"A\\"' not in captured.out
    assert 'return "A"' not in captured.out + captured.err
    assert "contained code" in captured.err
    assert not output.exists()
    (record,) = LocalExecutionStore(environment).list()
    assert record["failure_kind"] == "code_in_reply"


# Assessments ---------------------------------------------------------------


@pytest.fixture
def submitted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> tuple[LocalEnvironment, AssessmentInstance]:
    root = tmp_path / "env"
    initialize_environment(root)
    assert (
        main(
            [
                "student",
                "profile",
                "init",
                "--taxonomy",
                GO_TAXONOMY,
                "--path",
                str(root),
            ]
        )
        == 0
    )
    environment = LocalEnvironment(root)
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    store = LocalAssessmentStore(environment)
    assessment = bundled_assessment(CONTROL_FLOW, PILOT_VERSION)
    store.save_assessment(assessment)
    store.publish_assessment(assessment.assessment_id, assessment.version, profile)
    instance = store.start(
        assessment.assessment_id,
        assessment.version,
        profile,
        environment_description="test environment",
        language_version="go1.27",
    )
    iid = instance.instance_id
    steps = [
        ["evidence", "add", iid, "--requirement", "source", "--reference", "grading/"],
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
            str(FIXTURES / "fail.jsonl"),
            "--go-version",
            "go1.27.5",
        ],
        ["submit", iid, "--deliverable", "source=grading/"],
    ]
    for step in steps:
        assert main(["assessment", *step, "--path", str(root)]) == 0, step
    capsys.readouterr()
    return environment, store.get_instance(iid)


def _evaluate(environment: LocalEnvironment, instance_id: str, *extra: str) -> int:
    return main(
        [
            "assessment",
            "evaluate",
            instance_id,
            "--provider",
            "claude",
            *extra,
            "--path",
            str(environment.root),
        ]
    )


def _draft(instance: AssessmentInstance) -> dict[str, object]:
    implementation = next(
        item.evidence_id
        for item in instance.current_attempt.evidence
        if item.kind == EvidenceKind.TEST_RESULT
    )
    return {
        "explanation": "One test failed: the boundary at 90 returns B.",
        "findings": [
            {
                "criterion_id": "implementation",
                "outcome": "not_demonstrated",
                "evidence_ids": [implementation],
                "explanation": "The recorded go test run failed TestGrade.",
                "confidence": "moderate",
            }
        ],
    }


def test_ac6_findings_are_drafted_as_ai_interpretations_needing_review(
    submitted: tuple[LocalEnvironment, AssessmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = submitted
    fake = _provider(monkeypatch, lambda request: json.dumps(_draft(instance)))

    code = _evaluate(environment, instance.instance_id, "--yes")

    assert code == 0
    out = capsys.readouterr().out
    assert "One test failed" in out
    assert "implementation: not_demonstrated" in out
    assert "requires_human_review" in out
    assert "apprentice assessment review" in out
    assert "--override-rationale" in out
    payload = _payload(fake.requests[0])
    inputs = payload["task_and_inputs"]
    assert isinstance(inputs, dict)
    (verification,) = inputs["verifications"]  # type: ignore[misc]
    assert verification["method"] == "go test"
    assert verification["status"] == "failed"
    assert {item["criterion_id"] for item in inputs["assessment"]["criteria"]} >= {  # type: ignore[index]
        "implementation"
    }
    assert payload["context"] == []
    assert "grading/" not in json.dumps(inputs["verifications"])
    updated = LocalAssessmentStore(environment).get_instance(instance.instance_id)
    result = updated.current_attempt.result
    assert result is not None
    assert result.outcome == AssessmentOutcome.REQUIRES_HUMAN_REVIEW
    assert updated.status == InstanceStatus.AWAITING_REVIEW
    finding = next(
        item
        for item in result.criterion_findings
        if item.criterion_id == "implementation"
    )
    assert finding.outcome == CriterionOutcome.NOT_DEMONSTRATED
    assert finding.interpreted_by.startswith("ai:test_evaluator")
    assert any("AI interpretations" in item for item in result.limitations)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"criterion_id": "no-such-criterion"}, "unknown criterion"),
        ({"evidence_ids": ["evidence-missing"]}, "unknown evidence"),
        ({"criterion_id": "explanation"}, "another competency or dimension"),
    ],
)
def test_ac7_a_draft_that_does_not_fit_the_attempt_records_nothing(
    submitted: tuple[LocalEnvironment, AssessmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    change: dict[str, object],
    message: str,
) -> None:
    environment, instance = submitted
    draft = _draft(instance)
    findings = draft["findings"]
    assert isinstance(findings, list)
    findings[0].update(change)
    _provider(monkeypatch, lambda request: json.dumps(draft))

    code = _evaluate(environment, instance.instance_id, "--yes")

    assert code != 0
    assert message in capsys.readouterr().err
    updated = LocalAssessmentStore(environment).get_instance(instance.instance_id)
    assert updated.current_attempt.result is None


def test_ac8_an_attempt_that_cannot_be_evaluated_is_refused_before_consent(
    submitted: tuple[LocalEnvironment, AssessmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = submitted
    fake = _provider(monkeypatch, lambda request: json.dumps(_draft(instance)))
    assert _evaluate(environment, instance.instance_id, "--yes") == 0
    capsys.readouterr()

    code = _evaluate(environment, instance.instance_id, "--yes")

    assert code != 0
    err = capsys.readouterr().err
    assert "already has an assessment result" in err
    assert "This sends" not in err
    assert len(fake.requests) == 1


def test_ac9_review_decisions_keep_the_ai_findings(
    submitted: tuple[LocalEnvironment, AssessmentInstance],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, instance = submitted
    _provider(monkeypatch, lambda request: json.dumps(_draft(instance)))
    assert _evaluate(environment, instance.instance_id, "--yes") == 0
    store = LocalAssessmentStore(environment)
    before = store.get_instance(instance.instance_id).current_attempt.result
    assert before is not None

    code = main(
        [
            "assessment",
            "review",
            instance.instance_id,
            "--reviewer",
            "learner",
            "--decision",
            "accept_finding",
            "--criterion",
            "implementation",
            "--explanation",
            "The failing boundary test matches my code.",
            "--override-rationale",
            "I checked the failing test against my code.",
            "--path",
            str(environment.root),
        ]
    )

    assert code == 0, capsys.readouterr().err
    after = store.get_instance(instance.instance_id).current_attempt.result
    assert after is not None
    assert after.criterion_findings == before.criterion_findings
    assert len(after.review_decisions) == len(before.review_decisions) + 1
