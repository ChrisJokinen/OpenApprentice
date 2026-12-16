"""Difficulty recommendations and learning interventions (FEATURE-027)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from open_apprentice import adaptive_learning
from open_apprentice.adaptive_learning import (
    AdaptiveLearningPolicy,
    InterventionRequirement,
    InterventionStatus,
    LocalAdaptiveLearningStore,
    RecommendationKind,
    RecommendationStatus,
    build_learning_state,
    intervention_for,
    recommend_difficulty,
)
from open_apprentice.assessment.models import (
    Assessment,
    AssessmentAttempt,
    AssessmentInstance,
    AssessmentOutcome,
    AssessmentResult,
    AttemptStatus,
    Confidence,
    CriterionFinding,
    CriterionOutcome,
    EvidenceReliability,
    InstanceStatus,
)
from open_apprentice.assignments.models import AssignmentDifficulty
from open_apprentice.cli import main
from open_apprentice.competency import (
    AssistanceLevel,
    IndependenceStatus,
    LocalCompetencyStore,
    StudentCompetencyProfile,
)
from open_apprentice.curriculum.models import Curriculum
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from tests.unit.test_adaptive_learning import _NOW, _profile
from tests.unit.test_adaptive_learning import curriculum as curriculum  # noqa: F401
from tests.unit.test_assessment import _assessment, _evidence, _independent_record

PASSED = AssessmentOutcome.PASSED
PARTIAL = AssessmentOutcome.PARTIALLY_PASSED
FAILED = AssessmentOutcome.FAILED
INDEPENDENT = (AssistanceLevel.A0,)
SUBSTANTIAL = (AssistanceLevel.A2,)
NONE_RECORDED: tuple[AssistanceLevel, ...] = ()

# Building assessment results -------------------------------------------------


def _attempt(
    number: int,
    instance_id: str,
    outcome: AssessmentOutcome,
    assistance: tuple[AssistanceLevel, ...],
    decided_at: str,
    *,
    ai: str | None = None,
) -> AssessmentAttempt:
    attempt_id = f"attempt-{number}"
    evidence = ()
    findings: tuple[CriterionFinding, ...] = ()
    if ai == "finding":
        findings = (
            CriterionFinding(
                criterion_id="implementation",
                outcome=CriterionOutcome.NOT_DEMONSTRATED,
                evidence_ids=(),
                explanation="Drafted by the Test Evaluator.",
                confidence=Confidence.LOW,
                interpreted_by="ai_test_evaluator",
            ),
        )
    elif ai == "evidence":
        evidence = (
            replace(
                _evidence(instance_id, attempt_id, "ai-evidence"),
                reliability=EvidenceReliability.AI_INTERPRETATION,
            ),
        )
        findings = (
            CriterionFinding(
                criterion_id="implementation",
                outcome=CriterionOutcome.DEMONSTRATED,
                evidence_ids=("ai-evidence",),
                explanation="Cites an AI interpretation.",
                confidence=Confidence.LOW,
            ),
        )
    return AssessmentAttempt(
        attempt_id=attempt_id,
        number=number,
        started_at="2026-12-07T00:00:00Z",
        status=AttemptStatus.COMPLETED,
        submitted_at="2026-12-07T00:10:00Z",
        evidence=evidence,
        assistance_history=tuple(
            replace(_independent_record(), event_id=f"assist-{i}", level=level)
            for i, level in enumerate(assistance)
        ),
        result=AssessmentResult(
            result_id=f"result-{number}",
            assessment_id="go-assessment-demo",
            assessment_version="1.0.0",
            instance_id=instance_id,
            attempt_id=attempt_id,
            outcome=outcome,
            criterion_findings=findings,
            verification_ids=(),
            evidence_ids=(),
            assistance_classification="fixture",
            confidence=Confidence.HIGH,
            limitations=(),
            unresolved_issues=(),
            explanation="Fixture result.",
            recommendations=(),
            decided_by="deterministic_assessor",
            decided_at=decided_at,
            human_review_required=False,
        ),
    )


def _results(
    *items: tuple[AssessmentOutcome, tuple[AssistanceLevel, ...]] | tuple,
    objective_id: str = "go.demo.objective",
    start_day: int = 8,
    learner: str = "local-learner",
) -> list[tuple[Assessment, AssessmentInstance]]:
    """One instance whose attempts have these results, a day apart."""
    instance_id = "assessment-instance-fixture"
    attempts = tuple(
        _attempt(
            number,
            instance_id,
            item[0],
            item[1],
            f"2026-12-{start_day + number:02d}T00:00:00Z",
            ai=item[2] if len(item) > 2 else None,
        )
        for number, item in enumerate(items, start=1)
    )
    assessment = _assessment()
    assessment = replace(
        assessment,
        plan=replace(assessment.plan, curriculum_objective_ids=(objective_id,)),
    )
    return [
        (
            assessment,
            AssessmentInstance(
                instance_id=instance_id,
                assessment_id="go-assessment-demo",
                assessment_version="1.0.0",
                learner_reference=learner,
                language_id="go",
                language_version="go1.27",
                environment="test",
                status=InstanceStatus.COMPLETED,
                started_at="2026-12-07T00:00:00Z",
                completed_at="2026-12-20T00:00:00Z",
                attempts=attempts,
            ),
        )
    ]


# Difficulty (AC-1..AC-4) -----------------------------------------------------


def test_ac1_no_counting_result_starts_at_introductory() -> None:
    recommendation = recommend_difficulty(())

    assert recommendation.difficulty == AssignmentDifficulty.INTRODUCTORY
    assert "No executed assessment result" in recommendation.reason
    assert recommendation.result_refs == ()


def test_ac2_two_passes_raise_and_two_failures_lower() -> None:
    up = recommend_difficulty(_results((PASSED, INDEPENDENT), (PASSED, INDEPENDENT)))
    assert up.difficulty == AssignmentDifficulty.BASIC
    assert "up to basic after 2 independent passes" in up.reason
    assert len(up.result_refs) == 2

    four = recommend_difficulty(
        _results(
            *[(PASSED, INDEPENDENT)] * 4, (FAILED, INDEPENDENT), (FAILED, INDEPENDENT)
        )
    )
    assert four.difficulty == AssignmentDifficulty.BASIC  # up, up, down
    assert "down to basic after 2 failures" in four.reason


def test_ac2_one_pass_is_not_enough() -> None:
    assert (
        recommend_difficulty(_results((PASSED, INDEPENDENT))).difficulty
        == AssignmentDifficulty.INTRODUCTORY
    )


@pytest.mark.parametrize(
    "between",
    [
        (PASSED, NONE_RECORDED),
        (PASSED, SUBSTANTIAL),
        (PARTIAL, INDEPENDENT),
    ],
    ids=["unrecorded-assistance", "assisted-pass", "partial"],
)
def test_ac3_assisted_unrecorded_or_partial_work_never_raises(
    between: tuple[AssessmentOutcome, tuple[AssistanceLevel, ...]],
) -> None:
    # The run of passes is broken, so the two independent passes are not
    # consecutive.
    recommendation = recommend_difficulty(
        _results((PASSED, INDEPENDENT), between, (PASSED, INDEPENDENT))
    )

    assert recommendation.difficulty == AssignmentDifficulty.INTRODUCTORY


@pytest.mark.parametrize("ai", ["finding", "evidence"])
def test_ac3_ai_interpreted_results_are_not_used(ai: str) -> None:
    recommendation = recommend_difficulty(
        _results((PASSED, INDEPENDENT), (PASSED, INDEPENDENT, ai))
    )

    assert recommendation.difficulty == AssignmentDifficulty.INTRODUCTORY
    assert len(recommendation.result_refs) == 1


def test_ac4_one_substantially_assisted_failure_lowers_but_not_below_introductory() -> (
    None
):
    lowered = recommend_difficulty(
        _results((PASSED, INDEPENDENT), (PASSED, INDEPENDENT), (FAILED, SUBSTANTIAL))
    )
    assert lowered.difficulty == AssignmentDifficulty.INTRODUCTORY
    assert "after a failure with substantial assistance" in lowered.reason

    floor = recommend_difficulty(_results((FAILED, SUBSTANTIAL), (FAILED, INDEPENDENT)))
    assert floor.difficulty == AssignmentDifficulty.INTRODUCTORY


def test_thresholds_come_from_the_policy() -> None:
    policy = AdaptiveLearningPolicy(difficulty_passes_to_step_up=1)

    assert (
        recommend_difficulty(_results((PASSED, INDEPENDENT)), policy).difficulty
        == AssignmentDifficulty.BASIC
    )


def test_recommendations_carry_the_difficulty(curriculum) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _with_assisted(_profile(curriculum, (first,)))
    plain = build_learning_state(profile, curriculum, now=_NOW)
    results = _results(
        (FAILED, INDEPENDENT),
        (PASSED, INDEPENDENT),
        (PASSED, INDEPENDENT),
        objective_id=first,
    )

    state = build_learning_state(
        profile, curriculum, now=_NOW, assessments=tuple(results)
    )

    recommendation = next(i for i in state.recommendations if i.objective_id == first)
    assert recommendation.kind == RecommendationKind.INDEPENDENT_PRACTICE
    assert recommendation.recommended_difficulty == "basic"
    assert len(recommendation.difficulty_refs) == 3
    # A result-based difficulty is part of the recommendation's identity.
    before = next(i for i in plain.recommendations if i.objective_id == first)
    assert recommendation.recommendation_id != before.recommendation_id


def test_without_results_recommendation_ids_are_unchanged(curriculum) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _with_assisted(_profile(curriculum, (first,)))

    state = build_learning_state(profile, curriculum, now=_NOW)

    recommendation = state.recommendations[0]
    assert recommendation.recommended_difficulty == "introductory"
    assert recommendation.difficulty_refs == ()


# Interventions (AC-5, AC-6) --------------------------------------------------


def _with_assisted(profile: StudentCompetencyProfile) -> StudentCompetencyProfile:
    """Its evaluations are assisted, so they suggest independent practice."""
    return replace(
        profile,
        evaluations=tuple(
            replace(item, independence=IndependenceStatus.ASSISTED)
            for item in profile.evaluations
        ),
    )


def _accepted(curriculum: Curriculum, kind: RecommendationKind | None = None):
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _with_assisted(_profile(curriculum, (first,)))
    state = build_learning_state(profile, curriculum, now=_NOW)
    recommendation = state.recommendations[0]
    assert recommendation.kind == RecommendationKind.INDEPENDENT_PRACTICE
    if kind is not None:
        recommendation = replace(recommendation, kind=kind)
    document = adaptive_learning._recommendation_dict(recommendation)
    return profile, first, intervention_for(document, "2026-12-08T00:00:00Z")


def test_ac5_accepting_practice_records_an_open_intervention(curriculum) -> None:
    _profile_, first, intervention = _accepted(curriculum)

    assert intervention is not None
    assert intervention.status == InterventionStatus.OPEN
    assert intervention.requirement == InterventionRequirement.INDEPENDENT_PASS
    assert intervention.objective_id == first
    assert intervention.selected_activity_reference
    assert intervention.evidence_requirements


@pytest.mark.parametrize(
    ("kind", "requirement"),
    [
        (RecommendationKind.TARGETED_PRACTICE, InterventionRequirement.PASSING_RESULT),
        (
            RecommendationKind.PREREQUISITE_REVIEW,
            InterventionRequirement.OBJECTIVE_DEMONSTRATED,
        ),
        (RecommendationKind.NEXT_OBJECTIVE, None),
        (RecommendationKind.DIAGNOSTIC_ASSESSMENT, None),
    ],
)
def test_ac5_only_gap_recommendations_become_interventions(
    curriculum,
    kind: RecommendationKind,
    requirement: InterventionRequirement | None,
) -> None:
    _profile_, _first, intervention = _accepted(curriculum, kind)

    if requirement is None:
        assert intervention is None
    else:
        assert intervention is not None and intervention.requirement == requirement


def test_ac6_an_independent_pass_after_acceptance_closes_it(curriculum) -> None:
    profile, first, intervention = _accepted(curriculum)
    assert intervention is not None
    # Results are dated from 2026-12-09, after the acceptance on 2026-12-08.
    results = _results((PASSED, SUBSTANTIAL), (PASSED, INDEPENDENT), objective_id=first)

    state = build_learning_state(
        profile,
        curriculum,
        now="2026-12-20T00:00:00Z",
        assessments=tuple(results),
        interventions=(intervention,),
    )

    (updated,) = state.interventions
    assert updated.status == InterventionStatus.CLOSED
    assert updated.closed_at == "2026-12-20T00:00:00Z"
    assert len(updated.result_refs) == 2


def test_ac6_an_assisted_pass_is_linked_but_does_not_close_it(curriculum) -> None:
    profile, first, intervention = _accepted(curriculum)
    assert intervention is not None
    results = _results((PASSED, SUBSTANTIAL), objective_id=first)

    state = build_learning_state(
        profile,
        curriculum,
        now="2026-12-20T00:00:00Z",
        assessments=tuple(results),
        interventions=(intervention,),
    )

    (updated,) = state.interventions
    assert updated.status == InterventionStatus.OPEN
    assert len(updated.result_refs) == 1


def test_ac6_evidence_from_before_acceptance_is_not_linked(curriculum) -> None:
    profile, first, intervention = _accepted(curriculum)
    assert intervention is not None
    results = _results((PASSED, INDEPENDENT), objective_id=first, start_day=1)

    state = build_learning_state(
        profile,
        curriculum,
        now="2026-12-20T00:00:00Z",
        assessments=tuple(results),
        interventions=(intervention,),
    )

    assert state.interventions == ()


def test_ac6_targeted_practice_closes_on_a_later_qualifying_evaluation(
    curriculum,
) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    _profile_, _first, intervention = _accepted(
        curriculum, RecommendationKind.TARGETED_PRACTICE
    )
    assert intervention is not None
    later = _profile(curriculum, (first,))
    later = replace(
        later,
        evaluations=tuple(
            replace(item, evaluated_at="2026-12-10T00:00:00Z")
            for item in later.evaluations
        ),
    )

    state = build_learning_state(
        later, curriculum, now="2026-12-20T00:00:00Z", interventions=(intervention,)
    )

    (updated,) = state.interventions
    assert updated.status == InterventionStatus.CLOSED
    assert updated.result_refs[0].startswith("evaluation:")


# Store and CLI (AC-5, AC-7, AC-8) --------------------------------------------


@pytest.fixture
def planned(tmp_path: Path) -> tuple[LocalEnvironment, Curriculum]:
    environment = initialize_environment(tmp_path / "env")
    curriculum = LocalCurriculumStore(environment).get("go-go1-27-curriculum")
    first = curriculum.learning_paths[0].objective_ids[0]
    LocalCompetencyStore(environment).create(
        _with_assisted(_profile(curriculum, (first,)))
    )
    return environment, curriculum


def _cli(environment: LocalEnvironment, *args: str) -> int:
    return main(["learning", *args, "--path", str(environment.root)])


def test_ac5_ac7_accept_records_and_lists_an_intervention(
    planned: tuple[LocalEnvironment, Curriculum],
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, curriculum = planned
    assert _cli(environment, "plan", curriculum.curriculum_id) == 0
    out = capsys.readouterr().out
    assert "Suggested difficulty: introductory" in out
    store = LocalAdaptiveLearningStore(environment)
    recommendations = store.load()["recommendations"]
    assert isinstance(recommendations, list)
    practice = next(
        item for item in recommendations if item["kind"] == "independent_practice"
    )

    assert _cli(environment, "interventions") == 0
    assert "No interventions" in capsys.readouterr().out
    assert _cli(environment, "accept", practice["recommendation_id"]) == 0
    assert "Recorded an intervention" in capsys.readouterr().out
    # Accepting twice does not record a second one.
    assert _cli(environment, "accept", practice["recommendation_id"]) == 0

    (intervention,) = store.interventions("local-learner")
    assert intervention.recommendation_id == practice["recommendation_id"]
    assert _cli(environment, "interventions") == 0
    listed = capsys.readouterr().out
    assert f"{intervention.intervention_id}: open" in listed
    assert "Closes with:" in listed

    assert _cli(environment, "plan", curriculum.curriculum_id) == 0
    assert f"Intervention {intervention.intervention_id}" not in (
        capsys.readouterr().out
    )  # nothing new, so nothing to report


def test_ac5_rejecting_records_no_intervention(
    planned: tuple[LocalEnvironment, Curriculum],
) -> None:
    environment, curriculum = planned
    assert _cli(environment, "plan", curriculum.curriculum_id) == 0
    store = LocalAdaptiveLearningStore(environment)
    recommendations = store.load()["recommendations"]
    assert isinstance(recommendations, list)

    assert _cli(environment, "reject", recommendations[0]["recommendation_id"]) == 0

    assert store.interventions("local-learner") == ()


def test_ac8_the_record_stays_at_schema_version_1(
    planned: tuple[LocalEnvironment, Curriculum],
) -> None:
    environment, curriculum = planned
    assert _cli(environment, "plan", curriculum.curriculum_id) == 0
    store = LocalAdaptiveLearningStore(environment)
    recommendations = store.load()["recommendations"]
    assert isinstance(recommendations, list)
    practice = next(
        item for item in recommendations if item["kind"] == "independent_practice"
    )
    assert _cli(environment, "accept", practice["recommendation_id"]) == 0
    assert _cli(environment, "explain", practice["recommendation_id"]) == 0

    document = store.load()  # validated against the schema
    assert document["schema_version"] == 1
    assert main(["records", "check", "--path", str(environment.root)]) == 0


def test_ac6_a_closed_intervention_is_saved(
    planned: tuple[LocalEnvironment, Curriculum],
) -> None:
    environment, curriculum = planned
    assert _cli(environment, "plan", curriculum.curriculum_id) == 0
    store = LocalAdaptiveLearningStore(environment)
    recommendations = store.load()["recommendations"]
    assert isinstance(recommendations, list)
    practice = next(
        item for item in recommendations if item["kind"] == "independent_practice"
    )
    store.set_recommendation_status(
        str(practice["recommendation_id"]),
        RecommendationStatus.ACCEPTED,
        learner_reference="local-learner",
        explanation="I will practise.",
        occurred_at="2026-12-08T00:00:00Z",
    )
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    results = _results(
        (PASSED, INDEPENDENT), objective_id=str(practice["objective_id"])
    )

    store.save_state(
        build_learning_state(
            profile,
            curriculum,
            now="2026-12-20T00:00:00Z",
            assessments=tuple(results),
            interventions=store.interventions("local-learner"),
        )
    )

    (saved,) = store.interventions("local-learner")
    assert saved.status == InterventionStatus.CLOSED
    assert len(saved.result_refs) == 1


# Review fixes ----------------------------------------------------------------


def test_known_a2_help_counts_even_beside_an_unrecorded_level() -> None:
    recommendation = recommend_difficulty(
        _results(
            (PASSED, INDEPENDENT),
            (PASSED, INDEPENDENT),
            (FAILED, (AssistanceLevel.A2, None)),
        )
    )

    assert recommendation.difficulty == AssignmentDifficulty.INTRODUCTORY
    assert "after a failure with substantial assistance" in recommendation.reason


def test_a_qualifying_evaluation_closes_even_if_a_weaker_one_follows(
    curriculum,
) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    _profile_, _first, intervention = _accepted(
        curriculum, RecommendationKind.TARGETED_PRACTICE
    )
    assert intervention is not None
    demonstrated = _profile(curriculum, (first,))
    good = replace(
        demonstrated.evaluations[0],
        evaluation_id="evaluation.good",
        evaluated_at="2026-12-10T00:00:00Z",
    )
    weaker = replace(
        good,
        evaluation_id="evaluation.weaker",
        evaluated_at="2026-12-11T00:00:00Z",
        independence=IndependenceStatus.ASSISTED,
    )
    profile = replace(demonstrated, evaluations=(good, weaker))

    state = build_learning_state(
        profile, curriculum, now="2026-12-20T00:00:00Z", interventions=(intervention,)
    )

    (updated,) = state.interventions
    assert updated.status == InterventionStatus.CLOSED
    assert set(updated.result_refs) == {
        "evaluation:evaluation.good",
        "evaluation:evaluation.weaker",
    }


def test_a_prerequisite_outside_the_path_closes_when_demonstrated(curriculum) -> None:
    generated = curriculum
    path = generated.learning_paths[0]
    outside = next(
        item.objective_id
        for item in generated.objectives
        if item.objective_id not in path.objective_ids
    )
    wider = replace(
        generated,
        learning_paths=(
            replace(
                path,
                objective_ids=(*path.objective_ids, outside),
                required_objective_ids=(*path.objective_ids, outside),
            ),
        ),
    )
    profile = _profile(wider, (outside,))
    intervention = intervention_for(
        {
            "kind": RecommendationKind.PREREQUISITE_REVIEW.value,
            "objective_id": outside,
            "competency_ids": [],
            "recommendation_id": "recommendation-prerequisite",
            "explanation": "Review the prerequisite.",
            "activity_reference": f"objective:{outside}",
            "learner_reference": "local-learner",
        },
        "2026-12-08T00:00:00Z",
    )
    assert intervention is not None

    state = build_learning_state(
        profile, generated, now="2026-12-20T00:00:00Z", interventions=(intervention,)
    )

    (updated,) = state.interventions
    assert updated.status == InterventionStatus.CLOSED


def test_a_changed_suggestion_supersedes_the_old_one(
    planned: tuple[LocalEnvironment, Curriculum],
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, curriculum = planned
    first = curriculum.learning_paths[0].objective_ids[0]
    store = LocalAdaptiveLearningStore(environment)
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    for results in (
        _results((PASSED, INDEPENDENT), (PASSED, INDEPENDENT), objective_id=first),
        _results(
            *[(PASSED, INDEPENDENT)] * 2,
            *[(FAILED, INDEPENDENT)] * 2,
            objective_id=first,
        ),
    ):
        store.save_state(
            build_learning_state(
                profile, curriculum, now=_NOW, assessments=tuple(results)
            )
        )

    recommendations = store.load()["recommendations"]
    assert isinstance(recommendations, list)
    mine = [item for item in recommendations if item["objective_id"] == first]
    assert [item["recommended_difficulty"] for item in mine] == [
        "basic",
        "introductory",
    ]
    assert mine[0]["status"] == "superseded"
    assert mine[0]["superseded_by"] == mine[1]["recommendation_id"]

    assert _cli(environment, "next") == 0
    shown = capsys.readouterr().out
    assert "Suggested difficulty: introductory" in shown
    assert "Suggested difficulty: basic" not in shown
    assert _cli(environment, "explain", str(mine[0]["recommendation_id"])) == 0
    assert "Suggested difficulty: basic" in capsys.readouterr().out


def test_a_recommendation_stored_before_difficulty_gains_it(
    planned: tuple[LocalEnvironment, Curriculum],
) -> None:
    environment, curriculum = planned
    store = LocalAdaptiveLearningStore(environment)
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    state = build_learning_state(profile, curriculum, now=_NOW)
    store.save_state(state)
    document = store.load()
    legacy = document["recommendations"]
    assert isinstance(legacy, list)
    for item in legacy:
        for key in ("recommended_difficulty", "difficulty_reason", "difficulty_refs"):
            item.pop(key)
    store._write(document)

    store.save_state(
        build_learning_state(profile, curriculum, now="2026-12-20T00:00:00Z")
    )

    saved = store.load()["recommendations"]
    assert isinstance(saved, list)
    assert len(saved) == len(legacy)
    assert saved[0]["recommended_difficulty"] == "introductory"
    assert saved[0]["created_at"] == _NOW
