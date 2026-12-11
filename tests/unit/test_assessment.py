"""Tests for local assessment contracts, evaluation, and competency integration."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from open_apprentice.assessment import (
    Assessment,
    AssessmentLifecycle,
    AssessmentOutcome,
    AssessmentPlan,
    AssessmentTask,
    AssessmentType,
    AssistanceEvent,
    CompetencyTarget,
    Confidence,
    CriterionFinding,
    CriterionOutcome,
    EvidenceKind,
    EvidenceRecord,
    EvidenceRelationship,
    EvidenceReliability,
    EvidenceRequirement,
    LocalAssessmentStore,
    PassCriteria,
    RubricCriterion,
    VerificationRequirement,
    VerificationResult,
    VerificationStatus,
    assignment_evidence_record,
    evaluate_attempt,
    submit_competency_evidence,
    validate_assessment,
)
from open_apprentice.assessment.models import (
    AssessmentAttempt,
    AssessmentInstance,
    AssessmentResult,
    AttemptStatus,
    EvidenceConflict,
    InstanceStatus,
    ReviewDecision,
    ReviewDecisionKind,
)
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
from open_apprentice.environment import initialize_environment, validate_document
from open_apprentice.errors import (
    ConfigurationError,
    InvalidInputError,
    UnsupportedEnvironmentError,
)


def _profile() -> StudentCompetencyProfile:
    competency = Competency(
        competency_id="go.demo",
        name="Implement a Go program",
        description="Demonstrate a small Go implementation.",
        category=CompetencyCategory.PROGRAMMING_LANGUAGE,
        scope=CompetencyScope.LANGUAGE_IMPLEMENTATION,
        dimensions=(
            CompetencyDimension.IMPLEMENTATION,
            CompetencyDimension.INDEPENDENCE,
        ),
        language_id="go",
        language_versions=("go1.27",),
        curriculum_objective_ids=("go.demo.objective",),
    )
    return StudentCompetencyProfile(
        student_id="local-learner",
        created_at="2026-12-07T00:00:00Z",
        competencies=(competency,),
    )


def _assessment(
    *, lifecycle: AssessmentLifecycle = AssessmentLifecycle.DRAFT
) -> Assessment:
    plan = AssessmentPlan(
        target_competencies=(
            CompetencyTarget(
                competency_id="go.demo",
                dimensions=(
                    CompetencyDimension.IMPLEMENTATION,
                    CompetencyDimension.INDEPENDENCE,
                ),
            ),
        ),
        curriculum_objective_ids=("go.demo.objective",),
        tasks=(
            AssessmentTask(
                task_id="implement",
                description="Implement the required behavior and explain the approach.",
                evidence_requirement_ids=("source-evidence",),
                permitted_assistance=(AssistanceLevel.A0, AssistanceLevel.A1),
            ),
        ),
        evidence_requirements=(
            EvidenceRequirement(
                requirement_id="source-evidence",
                description="A reference to the learner's submitted source.",
                accepted_kinds=(
                    EvidenceKind.SOURCE_REFERENCE,
                    EvidenceKind.ASSIGNMENT_REFERENCE,
                ),
            ),
        ),
        verification_requirements=(
            VerificationRequirement(
                requirement_id="run-tests",
                method="tests",
                description="Run the assessment's required tests.",
            ),
        ),
        rubric=(
            RubricCriterion(
                criterion_id="implementation",
                title="Implementation",
                description="The learner implements the defined behavior.",
                measures="Practical implementation capability.",
                rationale="Working implementation is direct evidence of application.",
                competency_id="go.demo",
                dimension=CompetencyDimension.IMPLEMENTATION,
                observable_indicators=("Required behavior is present.",),
                evidence_requirement_ids=("source-evidence",),
            ),
        ),
        pass_criteria=PassCriteria(
            required_criterion_ids=("implementation",),
            require_required_verifications_pass=True,
            require_independent_assistance=True,
        ),
        limitations=("A single task does not establish long-term retention.",),
    )
    return Assessment(
        assessment_id="go-assessment-demo",
        version="1.0.0",
        name="Go implementation demonstration",
        description="Demonstrates a small Go implementation.",
        assessment_types=(AssessmentType.PRACTICAL_IMPLEMENTATION,),
        language_id="go",
        language_versions=("go1.27",),
        difficulty="intermediate",
        instructions=("Implement the stated behavior.",),
        constraints=("Use only the standard library.",),
        deliverables=("Source code reference",),
        plan=plan,
        lifecycle=lifecycle,
        created_at="2026-12-07T00:00:00Z",
        author="test-author",
        provenance="Synthetic test fixture.",
        expected_duration_minutes=30,
    )


def _evidence(
    instance_id: str,
    attempt_id: str,
    evidence_id: str = "source-evidence-1",
) -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id=evidence_id,
        kind=EvidenceKind.SOURCE_REFERENCE,
        reference="workspace/main.go",
        origin="learner_submission",
        observed_at="2026-12-07T00:10:00Z",
        assessment_id="go-assessment-demo",
        instance_id=instance_id,
        attempt_id=attempt_id,
        competency_id="go.demo",
        dimension=CompetencyDimension.IMPLEMENTATION,
        language_id="go",
        language_version="go1.27",
        verifier_or_reviewer=None,
        verification_method="not_run",
        assistance_level=AssistanceLevel.A0,
        reliability=EvidenceReliability.DIRECT_DEMONSTRATION,
        relationship=EvidenceRelationship.ORIGINAL,
        limitations=(),
        observation="Learner's submitted source reference.",
    )


def _passed_verification() -> VerificationResult:
    return VerificationResult(
        verification_id="verification-tests-1",
        requirement_id="run-tests",
        method="tests",
        verifier_id="local-test-harness",
        toolchain="go test",
        toolchain_version="go1.27.3",
        input_references=("workspace/main.go",),
        environment="isolated unit fixture",
        status=VerificationStatus.PASSED,
        diagnostics="All assessment test cases passed.",
        occurred_at="2026-12-07T00:15:00Z",
        exit_status=0,
        timed_out=False,
        resource_limited=False,
        reproducible=True,
        evidence_ids=(),
        limitations=(),
    )


def _independent_record() -> AssistanceEvent:
    return AssistanceEvent(
        event_id="assistance-independent",
        occurred_at="2026-12-07T00:12:00Z",
        task_id="implement",
        criterion_id="implementation",
        level=AssistanceLevel.A0,
        source="none",
        description="Assessment observation records an independent reproduction.",
        code_generated_or_modified=False,
        accepted_suggestion=None,
        later_independent_demonstration=True,
    )


def _finding(evidence_id: str = "source-evidence-1") -> CriterionFinding:
    return CriterionFinding(
        criterion_id="implementation",
        outcome=CriterionOutcome.DEMONSTRATED,
        evidence_ids=(evidence_id,),
        explanation="The cited source demonstrates the required behavior.",
        confidence=Confidence.HIGH,
    )


def _submitted_instance(tmp_path: Path):
    profile = _profile()
    environment = initialize_environment(tmp_path / "home")
    store = LocalAssessmentStore(environment)
    assessment = _assessment()
    store.save_assessment(assessment)
    published = store.publish_assessment(
        assessment.assessment_id, assessment.version, profile
    )
    instance = store.start(
        published.assessment_id,
        published.version,
        profile,
        environment_description="test platform",
    )
    instance = store.add_deliverable(
        instance.instance_id, "source", "workspace/main.go"
    )
    instance = store.add_evidence(
        instance.instance_id,
        _evidence(instance.instance_id, instance.current_attempt.attempt_id),
    )
    instance = store.record_assistance(instance.instance_id, _independent_record())
    instance = store.record_verification(instance.instance_id, _passed_verification())
    instance = store.submit(instance.instance_id)
    return environment, profile, store, published, instance


def test_assessment_definition_and_instance_schema_round_trip(tmp_path: Path) -> None:
    environment, _profile_record, store, assessment, instance = _submitted_instance(
        tmp_path
    )

    validate_document(assessment.to_dict(), "assessment_definition")
    validate_document(instance.to_dict(), "assessment_instance")
    assert (
        store.get_assessment(assessment.assessment_id, assessment.version) == assessment
    )
    loaded = store.get_instance(instance.instance_id)
    assert loaded.current_attempt.attempt_id == instance.current_attempt.attempt_id
    assert loaded.current_attempt.evidence[0].reference == "workspace/main.go"
    assert loaded.status == InstanceStatus.VERIFICATION_COMPLETE
    assert environment.control.joinpath("assessments").is_dir()


def test_instance_load_rejects_cross_attempt_evidence_reference(tmp_path: Path) -> None:
    environment, _profile_record, store, _assessment_record, instance = (
        _submitted_instance(tmp_path)
    )
    attempt = instance.current_attempt
    invalid_evidence = replace(attempt.evidence[0], attempt_id="another-attempt")
    invalid_attempt = replace(attempt, evidence=(invalid_evidence,))
    invalid_instance = replace(
        instance, attempts=(*instance.attempts[:-1], invalid_attempt)
    )
    path = (
        environment.control
        / "assessments"
        / "instances"
        / f"{instance.instance_id}.json"
    )
    path.write_text(json.dumps(invalid_instance.to_dict()), encoding="utf-8")

    with pytest.raises(ConfigurationError, match="different assessment attempt"):
        store.get_instance(instance.instance_id)


def test_pending_required_verification_blocks_evaluation(tmp_path: Path) -> None:
    _environment, profile, store, assessment, _instance = _submitted_instance(tmp_path)
    pending = store.start(
        assessment.assessment_id,
        assessment.version,
        profile,
        environment_description="test platform",
    )
    attempt_id = pending.current_attempt.attempt_id
    pending = store.add_deliverable(
        pending.instance_id, "source", "workspace/retake.go"
    )
    evidence = _evidence(pending.instance_id, attempt_id, evidence_id="retake-source")
    store.add_evidence(pending.instance_id, evidence)
    store.record_assistance(pending.instance_id, _independent_record())
    submitted = store.submit(pending.instance_id)
    assert submitted.status == InstanceStatus.VERIFICATION_PENDING

    with pytest.raises(InvalidInputError, match="completed required verifications"):
        store.evaluate(submitted.instance_id, (_finding("retake-source"),))


def test_assignment_completion_is_imported_as_unverified_evidence() -> None:
    from open_apprentice.assignments.models import (
        AssignmentAttempt as AssignmentAttemptRecord,
    )
    from open_apprentice.assignments.models import (
        AssignmentEvidence,
    )
    from open_apprentice.assignments.models import (
        AssignmentInstance as AssignmentInstanceRecord,
    )
    from open_apprentice.assignments.models import (
        AttemptStatus as AssignmentAttemptStatus,
    )
    from open_apprentice.assignments.models import (
        InstanceStatus as AssignmentInstanceStatus,
    )

    assessment = _assessment(lifecycle=AssessmentLifecycle.AVAILABLE)
    instance = _base_instance()
    assignment_evidence = AssignmentEvidence(
        evidence_id="assignment-evidence-1",
        source="assignment_completion",
        source_reference="workspace/main.go",
        observed_at="2026-12-07T00:10:00Z",
        competency_id="go.demo",
        objective_id="go.demo.objective",
        language_id="go",
        language_version="go1.27",
        verification_method="none",
        independently_verified=False,
        assistance_level=None,
        limitations=("Assignment engine did not inspect the submission.",),
    )
    assignment_instance = AssignmentInstanceRecord(
        instance_id="assignment-instance-1",
        assignment_id="assignment-demo",
        assignment_version="1.0.0",
        student_id="local-learner",
        started_at="2026-12-07T00:00:00Z",
        status=AssignmentInstanceStatus.COMPLETED,
        workspace_reference=None,
        attempts=(
            AssignmentAttemptRecord(
                attempt_id="assignment-attempt-1",
                number=1,
                started_at="2026-12-07T00:00:00Z",
                status=AssignmentAttemptStatus.COMPLETED,
                submitted_work_reference="workspace/main.go",
                completed_at="2026-12-07T00:10:00Z",
                evidence=(assignment_evidence,),
            ),
        ),
        completed_at="2026-12-07T00:10:00Z",
    )
    record = assignment_evidence_record(
        assessment,
        instance,
        assignment_instance,
        assignment_evidence,
        criterion_id="implementation",
    )
    assert record.reliability == EvidenceReliability.UNVERIFIED
    assert record.kind == EvidenceKind.ASSIGNMENT_REFERENCE
    assert "does not establish correctness" in record.limitations[-1]


def test_pass_requires_evidence_verification_and_explicit_independence(
    tmp_path: Path,
) -> None:
    _environment, _profile_record, store, assessment, instance = _submitted_instance(
        tmp_path
    )
    evaluated = store.evaluate(instance.instance_id, (_finding(),))
    result = evaluated.current_attempt.result
    assert result is not None
    assert result.outcome == AssessmentOutcome.PASSED
    assert evaluated.status == InstanceStatus.COMPLETED
    assert result.criterion_findings[0].outcome == CriterionOutcome.DEMONSTRATED


def test_missing_assistance_record_does_not_prove_independence() -> None:
    assessment = _assessment(lifecycle=AssessmentLifecycle.AVAILABLE)
    instance = _base_instance()
    attempt = instance.attempts[0]
    attempt = replace(
        attempt,
        status=AttemptStatus.SUBMITTED,
        submitted_at="2026-12-07T00:10:00Z",
        deliverables=(("source", "workspace/main.go"),),
        evidence=(_evidence(instance.instance_id, attempt.attempt_id),),
        verifications=(_passed_verification(),),
    )
    instance = replace(instance, attempts=(attempt,))
    result = evaluate_attempt(assessment, instance, (_finding(),))
    assert result.outcome == AssessmentOutcome.ADDITIONAL_EVIDENCE_REQUIRED
    assert "independence is unknown" in " ".join(result.limitations)


def _evaluate_with_assistance(*events: AssistanceEvent) -> AssessmentResult:
    assessment = _assessment(lifecycle=AssessmentLifecycle.AVAILABLE)
    instance = _base_instance()
    attempt = replace(
        instance.attempts[0],
        status=AttemptStatus.SUBMITTED,
        submitted_at="2026-12-07T00:10:00Z",
        deliverables=(("source", "workspace/main.go"),),
        evidence=(_evidence(instance.instance_id, instance.attempts[0].attempt_id),),
        verifications=(_passed_verification(),),
        assistance_history=events,
    )
    return evaluate_attempt(
        assessment, replace(instance, attempts=(attempt,)), (_finding(),)
    )


def test_complete_a0_a1_history_is_independent_without_a_later_reproduction() -> None:
    # Q-029, C-010: a fully independent attempt passes on its own (Q-003).
    events = (
        replace(_independent_record(), later_independent_demonstration=None),
        replace(
            _independent_record(),
            event_id="assistance-reference",
            level=AssistanceLevel.A1,
            source="documentation",
            later_independent_demonstration=False,
        ),
    )

    result = _evaluate_with_assistance(*events)

    assert result.outcome == AssessmentOutcome.PASSED


@pytest.mark.parametrize(
    "event",
    [
        replace(
            _independent_record(),
            level=AssistanceLevel.A2,
            source="mentor",
            later_independent_demonstration=True,
        ),
        replace(_independent_record(), level=None),
    ],
    ids=["a2-help", "unknown-level"],
)
def test_assisted_or_incomplete_history_still_blocks_independence(
    event: AssistanceEvent,
) -> None:
    result = _evaluate_with_assistance(event)

    assert result.outcome != AssessmentOutcome.PASSED


def _base_instance():
    return AssessmentInstance(
        instance_id="assessment-instance-test",
        assessment_id="go-assessment-demo",
        assessment_version="1.0.0",
        learner_reference="local-learner",
        language_id="go",
        language_version="go1.27",
        environment="test",
        status=InstanceStatus.SUBMITTED,
        started_at="2026-12-07T00:00:00Z",
        completed_at=None,
        attempts=(
            AssessmentAttempt(
                attempt_id="assessment-attempt-test",
                number=1,
                started_at="2026-12-07T00:00:00Z",
                status=AttemptStatus.IN_PROGRESS,
            ),
        ),
    )


def test_required_verification_failure_and_infrastructure_failure_are_distinct() -> (
    None
):
    assessment = _assessment(lifecycle=AssessmentLifecycle.AVAILABLE)
    instance = _base_instance()
    attempt = instance.current_attempt
    evidence = _evidence(instance.instance_id, attempt.attempt_id)
    base = replace(
        attempt,
        status=AttemptStatus.SUBMITTED,
        submitted_at="2026-12-07T00:10:00Z",
        deliverables=(("source", "workspace/main.go"),),
        evidence=(evidence,),
        assistance_history=(_independent_record(),),
    )
    failed = replace(
        _passed_verification(),
        status=VerificationStatus.FAILED,
        diagnostics="A required assertion failed.",
        exit_status=1,
        verification_id="verification-failed",
    )
    failed_result = evaluate_attempt(
        assessment,
        replace(instance, attempts=(replace(base, verifications=(failed,)),)),
        (_finding(),),
    )
    assert failed_result.outcome == AssessmentOutcome.FAILED

    infrastructure = replace(
        _passed_verification(),
        status=VerificationStatus.INFRASTRUCTURE_FAILURE,
        diagnostics="Verifier unavailable.",
        exit_status=None,
        verification_id="verification-infrastructure",
    )
    infra_result = evaluate_attempt(
        assessment,
        replace(instance, attempts=(replace(base, verifications=(infrastructure,)),)),
        (_finding(),),
    )
    assert infra_result.outcome == AssessmentOutcome.ADDITIONAL_EVIDENCE_REQUIRED


def test_passed_verification_cannot_claim_nonzero_or_timed_out_success() -> None:
    with pytest.raises(InvalidInputError, match="exit status 0"):
        replace(_passed_verification(), exit_status=2)
    with pytest.raises(InvalidInputError, match="no timeout"):
        replace(_passed_verification(), timed_out=True)


def test_conflicting_and_ai_interpreted_evidence_require_review() -> None:
    assessment = _assessment(lifecycle=AssessmentLifecycle.AVAILABLE)
    instance = _base_instance()
    attempt = instance.current_attempt
    first = _evidence(instance.instance_id, attempt.attempt_id)
    second = replace(
        first,
        evidence_id="source-evidence-2",
        observation="Contradictory observation.",
    )
    conflict = EvidenceConflict(
        conflict_id="conflicting-observations",
        evidence_ids=(first.evidence_id, second.evidence_id),
        description="The submitted implementation and explanation disagree.",
    )
    attempt = replace(
        attempt,
        status=AttemptStatus.SUBMITTED,
        submitted_at="2026-12-07T00:10:00Z",
        deliverables=(("source", "workspace/main.go"),),
        evidence=(first, second),
        conflicts=(conflict,),
        verifications=(_passed_verification(),),
        assistance_history=(_independent_record(),),
    )
    conflict_result = evaluate_attempt(
        assessment,
        replace(instance, attempts=(attempt,)),
        (_finding(),),
    )
    assert conflict_result.outcome == AssessmentOutcome.REQUIRES_HUMAN_REVIEW

    ai_result = evaluate_attempt(
        assessment,
        replace(instance, attempts=(replace(attempt, conflicts=()),)),
        (replace(_finding(), interpreted_by="ai_review_assistant"),),
    )
    assert ai_result.outcome == AssessmentOutcome.REQUIRES_HUMAN_REVIEW


def test_retake_preserves_prior_result_and_competency_integration_only_adds_evidence(
    tmp_path: Path,
) -> None:
    environment, profile, store, assessment, instance = _submitted_instance(tmp_path)
    completed = store.evaluate(instance.instance_id, (_finding(),))
    prior_result = completed.current_attempt.result
    assert prior_result is not None

    competency_store = LocalCompetencyStore(environment)
    competency_store.create(profile)
    records = submit_competency_evidence(
        assessment, completed, prior_result, competency_store
    )
    assert len(records) == 1
    updated_profile = competency_store.load()
    assert updated_profile is not None
    assert len(updated_profile.evidence) == 1
    assert updated_profile.evaluations == ()

    retaken = store.retake(instance.instance_id)
    assert retaken.current_attempt.number == 2
    assert retaken.attempts[0].result == prior_result


def test_ai_interpretation_cannot_enter_competency_evidence(tmp_path: Path) -> None:
    environment, profile, store, assessment, instance = _submitted_instance(tmp_path)
    evidence = replace(
        instance.current_attempt.evidence[0],
        evidence_id="source-evidence-ai",
        reliability=EvidenceReliability.AI_INTERPRETATION,
    )
    instance = store.add_evidence(instance.instance_id, evidence)
    instance = store.evaluate(
        instance.instance_id,
        (
            replace(
                _finding(evidence.evidence_id),
                interpreted_by="ai_review_assistant",
            ),
        ),
    )
    result = instance.current_attempt.result
    assert result is not None
    profile_store = LocalCompetencyStore(environment)
    profile_store.create(profile)
    instance = store.append_review_decision(
        instance.instance_id,
        ReviewDecision(
            decision_id="human-final-decision",
            reviewer_id="local-reviewer",
            decided_at="2026-12-07T01:00:00Z",
            decision=ReviewDecisionKind.FINALIZE,
            explanation="Human review finalized for test.",
            evidence_ids=("source-evidence-ai",),
            override_rationale=(
                "Review confirms only that the AI interpretation is advisory."
            ),
            final_outcome=AssessmentOutcome.PASSED,
        ),
    )
    result = instance.current_attempt.result
    assert result is not None
    with pytest.raises(InvalidInputError, match="AI interpretation"):
        submit_competency_evidence(assessment, instance, result, profile_store)


def test_plan_validation_rejects_missing_competency_and_objective_mappings() -> None:
    issues = validate_assessment(_assessment(), None)
    assert any("competency profile is required" in item for item in issues)
    invalid_profile = replace(
        _profile(),
        competencies=(
            replace(
                _profile().competencies[0],
                curriculum_objective_ids=("another.objective",),
            ),
        ),
    )
    issues = validate_assessment(_assessment(), invalid_profile)
    assert any("not mapped to a targeted competency" in item for item in issues)


def test_result_schema_rejects_unknown_versions(tmp_path: Path) -> None:
    _environment, _profile_record, store, _assessment_record, instance = (
        _submitted_instance(tmp_path)
    )
    altered = instance.to_dict()
    altered["schema_version"] = 2
    with pytest.raises(UnsupportedEnvironmentError):
        validate_document(altered, "assessment_instance")
    assert store.get_instance(instance.instance_id).schema_version == 1


def test_assessment_cli_manages_local_definition_and_instance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "home"
    environment = initialize_environment(root)
    LocalCompetencyStore(environment).create(_profile())
    source = tmp_path / "definition.json"
    source.write_text(json.dumps(_assessment().to_dict()), encoding="utf-8")

    assert main(["assessment", "import", str(source), "--path", str(root)]) == 0
    assert (
        main(
            [
                "assessment",
                "validate",
                "go-assessment-demo",
                "--path",
                str(root),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "assessment",
                "publish",
                "go-assessment-demo",
                "--yes",
                "--path",
                str(root),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "assessment",
                "start",
                "go-assessment-demo",
                "--path",
                str(root),
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    instance_id = output.split("instance ", 1)[1].split(",", 1)[0]
    assert (
        main(
            [
                "assessment",
                "submit",
                instance_id,
                "--deliverable",
                "source=workspace/main.go",
                "--path",
                str(root),
            ]
        )
        == 0
    )
    assert "no code was executed or verified" in capsys.readouterr().out
    assert main(["assessment", "results", instance_id, "--path", str(root)]) == 0
    assert "no assessment result recorded" in capsys.readouterr().out

    export_path = tmp_path / "assessment-export.json"
    assert (
        main(
            [
                "assessment",
                "export",
                instance_id,
                str(export_path),
                "--path",
                str(root),
            ]
        )
        == 0
    )
    exported = json.loads(export_path.read_text(encoding="utf-8"))
    assert exported["instance_id"] == instance_id
    assert (
        main(
            [
                "assessment",
                "delete",
                instance_id,
                "--yes",
                "--path",
                str(root),
            ]
        )
        == 0
    )
