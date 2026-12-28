"""Tests for deterministic adaptive path and retention decisions."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from open_apprentice.adaptive_learning import (
    ActivityState,
    AdaptiveLearningPolicy,
    LocalAdaptiveLearningStore,
    RecommendationKind,
    RecommendationStatus,
    RetentionOutcome,
    RetentionReview,
    RetentionStatus,
    apply_retention_review,
    build_learning_state,
    learning_path_from_dict,
)
from open_apprentice.competency import (
    AssistanceKind,
    AssistanceLevel,
    AssistanceRecord,
    AssistanceSource,
    Competency,
    CompetencyCategory,
    CompetencyDimension,
    CompetencyEvaluation,
    CompetencyEvidence,
    CompetencyScope,
    CrossLanguageMapping,
    EngineeringArea,
    EvaluationMethod,
    EvaluationStatus,
    EvidenceOutcome,
    EvidenceQuality,
    EvidenceSourceType,
    HumanReviewStatus,
    IndependenceStatus,
    ProficiencyConfidence,
    ProficiencyLevel,
    StudentCompetencyProfile,
    TransferMappingType,
    VerificationMethod,
)
from open_apprentice.curriculum import (
    CurriculumStatus,
    GenerationRequest,
    generate_curriculum,
)
from open_apprentice.environment import initialize_environment
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.store import JsonKnowledgeStore

_NOW = "2026-12-07T12:00:00Z"


@pytest.fixture
def curriculum():
    generated = generate_curriculum(
        JsonKnowledgeStore().get("go"),
        GenerationRequest("go", "go1.27"),
        created_at=datetime(2026, 12, 6, tzinfo=UTC),
    )
    path = generated.learning_paths[0]
    chosen_ids = path.objective_ids[:2]
    selected_path = replace(
        path,
        objective_ids=chosen_ids,
        required_objective_ids=chosen_ids,
        optional_objective_ids=(),
    )
    return replace(
        generated,
        status=CurriculumStatus.APPROVED,
        learning_paths=(selected_path,),
    )


def _dimension(objective_dimension: str) -> CompetencyDimension:
    return {
        "conceptual_understanding": CompetencyDimension.UNDERSTANDING,
        "syntax_and_language_mechanics": CompetencyDimension.RECOGNITION,
        "practical_implementation": CompetencyDimension.IMPLEMENTATION,
        "application_and_problem_solving": CompetencyDimension.APPLICATION,
        "troubleshooting_and_debugging": CompetencyDimension.TROUBLESHOOTING,
        "design_and_engineering_judgment": CompetencyDimension.REASONING,
        "toolchain_and_development_workflow": CompetencyDimension.APPLICATION,
    }[objective_dimension]


def _profile(curriculum, demonstrated: tuple[str, ...] = ()):
    competencies: list[Competency] = []
    evidence: list[CompetencyEvidence] = []
    evaluations: list[CompetencyEvaluation] = []
    for objective_id in curriculum.learning_paths[0].objective_ids:
        objective = next(
            item for item in curriculum.objectives if item.objective_id == objective_id
        )
        dimension = _dimension(objective.dimension.value)
        competency_id = f"competency.{objective_id.replace('-', '.')}"
        competencies.append(
            Competency(
                competency_id=competency_id,
                name=objective.title,
                description=objective.outcome,
                category=CompetencyCategory.PROGRAMMING_LANGUAGE,
                scope=CompetencyScope.LANGUAGE_IMPLEMENTATION,
                language_id="go",
                dimensions=(dimension,),
                curriculum_objective_ids=(objective_id,),
            )
        )
        if objective_id not in demonstrated:
            continue
        evidence_id = f"evidence.{objective_id.replace('-', '.')}"
        evidence.append(
            CompetencyEvidence(
                evidence_id=evidence_id,
                competency_id=competency_id,
                dimension=dimension,
                source_type=EvidenceSourceType.PRACTICAL_TASK,
                source_reference=f"task:{objective_id}",
                observed_at="2026-12-06T12:00:00Z",
                outcome=EvidenceOutcome.SUCCESS,
                verification_method=VerificationMethod.DETERMINISTIC_TEST,
                confidence=ProficiencyConfidence.HIGH,
                provenance="synthetic deterministic fixture",
                quality=EvidenceQuality(),
                assistance=AssistanceRecord(
                    level=AssistanceLevel.A0,
                    sources=(AssistanceSource.NONE,),
                    kinds=(AssistanceKind.NONE,),
                    ai_generated_code=False,
                    learner_modified_generated_code=False,
                    learner_explained_result=True,
                    independently_reproduced_later=True,
                    external_human_help=False,
                ),
                language_id="go",
                language_version="go1.27",
                curriculum_objective_id=objective_id,
                human_review=HumanReviewStatus.ACCEPTED,
            )
        )
        evaluations.append(
            CompetencyEvaluation(
                evaluation_id=f"evaluation.{objective_id.replace('-', '.')}",
                competency_id=competency_id,
                dimension=dimension,
                level=ProficiencyLevel.COMPETENT,
                confidence=ProficiencyConfidence.HIGH,
                evidence_ids=(evidence_id,),
                method=EvaluationMethod.DETERMINISTIC,
                status=EvaluationStatus.VERIFIED,
                evaluated_at="2026-12-06T12:00:00Z",
                independence=IndependenceStatus.INDEPENDENT,
                rationale="Fixture result from explicit evidence.",
            )
        )
    return StudentCompetencyProfile(
        student_id="local-learner",
        created_at="2026-12-06T00:00:00Z",
        competencies=tuple(competencies),
        evidence=tuple(evidence),
        evaluations=tuple(evaluations),
    )


def test_missing_evidence_recommends_diagnostic_and_does_not_invent_proficiency(
    curriculum,
) -> None:
    profile = _profile(curriculum)
    state = build_learning_state(profile, curriculum, now=_NOW)

    assert state.current_objective_ids == (
        curriculum.learning_paths[0].objective_ids[0],
    )
    assert state.current_path.activities[0].state == ActivityState.READY
    assert state.recommendations[0].kind == RecommendationKind.DIAGNOSTIC_ASSESSMENT
    assert state.recommendations[0].confidence.value == "insufficient_evidence"
    assert state.demonstrated_competency_ids == ()
    assert not profile.evaluations


def test_demonstrated_objective_is_skipped_and_next_objective_is_recommended(
    curriculum,
) -> None:
    first, second = curriculum.learning_paths[0].objective_ids
    state = build_learning_state(
        _profile(curriculum, (first,)),
        curriculum,
        now=_NOW,
    )

    assert state.current_path.activities[0].state == ActivityState.DEMONSTRATED
    assert state.current_objective_ids == (second,)
    assert state.recommendations[0].objective_id == second


def test_prerequisite_gap_recommends_the_prerequisite(curriculum) -> None:
    prerequisite, target = curriculum.learning_paths[0].objective_ids
    objective = next(
        item for item in curriculum.objectives if item.objective_id == target
    )
    blocked_objective = replace(objective, prerequisites=(prerequisite,))
    changed_curriculum = replace(
        curriculum,
        objectives=tuple(
            blocked_objective if item.objective_id == target else item
            for item in curriculum.objectives
        ),
        learning_paths=(
            replace(
                curriculum.learning_paths[0],
                objective_ids=(target,),
                required_objective_ids=(target,),
            ),
        ),
    )

    state = build_learning_state(
        _profile(changed_curriculum), changed_curriculum, now=_NOW
    )

    assert state.prerequisite_gaps == (prerequisite,)
    assert state.recommendations[0].kind == RecommendationKind.PREREQUISITE_REVIEW
    assert state.recommendations[0].objective_id == prerequisite


def test_prerequisite_gap_selects_missing_not_already_demonstrated_prerequisite(
    curriculum,
) -> None:
    first, target = curriculum.learning_paths[0].objective_ids
    missing = next(
        item.objective_id
        for item in curriculum.objectives
        if item.objective_id not in {first, target}
    )
    objective = next(
        item for item in curriculum.objectives if item.objective_id == target
    )
    blocked_objective = replace(objective, prerequisites=(first, missing))
    changed_curriculum = replace(
        curriculum,
        objectives=tuple(
            blocked_objective if item.objective_id == target else item
            for item in curriculum.objectives
        ),
        learning_paths=(
            replace(
                curriculum.learning_paths[0],
                objective_ids=(first, target),
                required_objective_ids=(first, target),
            ),
        ),
    )

    state = build_learning_state(
        _profile(changed_curriculum, (first,)),
        changed_curriculum,
        now=_NOW,
    )

    assert state.prerequisite_gaps == (missing,)
    assert state.recommendations[0].objective_id == missing
    assert missing in state.recommendations[0].explanation
    assert target in state.recommendations[0].explanation


def test_retention_interval_advances_without_changing_proficiency(curriculum) -> None:
    first = curriculum.learning_paths[0].objective_ids[0]
    profile = _profile(curriculum, (first,))
    state = build_learning_state(profile, curriculum, now=_NOW)
    record = state.retention_records[0]
    assert record.next_review_at == "2026-12-07"
    assert record.status == RetentionStatus.DUE

    reviewed = apply_retention_review(
        record,
        RetentionReview(
            review_id="review-1",
            outcome=RetentionOutcome.APPLIED,
            occurred_at=_NOW,
            evidence_refs=("retention-evidence-1",),
            assistance=AssistanceLevel.A0,
            confidence=state.retention_records[0].confidence,
        ),
        AdaptiveLearningPolicy(),
    )

    assert reviewed.next_review_at == "2026-12-10"
    assert reviewed.status == RetentionStatus.SCHEDULED
    assert len(reviewed.reviews) == 1
    assert profile.evaluations[0].level == ProficiencyLevel.COMPETENT


def test_failed_retention_review_requires_reassessment_not_downgrade(
    curriculum,
) -> None:
    first = curriculum.learning_paths[0].objective_ids[0]
    profile = _profile(curriculum, (first,))
    record = build_learning_state(profile, curriculum, now=_NOW).retention_records[0]

    reviewed = apply_retention_review(
        record,
        RetentionReview(
            review_id="review-fail",
            outcome=RetentionOutcome.UNABLE,
            occurred_at=_NOW,
            evidence_refs=("retention-failure-1",),
            assistance=None,
            confidence=record.confidence,
        ),
    )

    assert reviewed.status == RetentionStatus.REASSESSMENT_REQUIRED
    assert reviewed.next_review_at is None
    assert profile.evaluations[0].level == ProficiencyLevel.COMPETENT


def test_cross_language_evidence_only_recommends_target_verification(
    curriculum,
) -> None:
    first = curriculum.learning_paths[0].objective_ids[0]
    curriculum = replace(
        curriculum,
        language_id="rust",
        language_version="1.80",
        learning_paths=(
            replace(
                curriculum.learning_paths[0],
                objective_ids=(first,),
                required_objective_ids=(first,),
                optional_objective_ids=(),
            ),
        ),
    )
    base = _profile(curriculum, (first,))
    source = replace(
        base.competencies[0],
        competency_id="go.shared.control-flow",
        curriculum_objective_ids=(),
    )
    target = replace(
        base.competencies[0],
        competency_id="rust.control-flow",
        language_id="rust",
        language_versions=("1.80",),
    )
    profile = replace(
        base,
        competencies=(source, target),
        evidence=(replace(base.evidence[0], competency_id=source.competency_id),),
        evaluations=(
            replace(
                base.evaluations[0],
                evaluation_id="evaluation.go.transfer",
                competency_id=source.competency_id,
            ),
        ),
        cross_language_mappings=(
            CrossLanguageMapping(
                mapping_id="mapping.go.rust.control-flow",
                source_competency_id=source.competency_id,
                target_competency_id=target.competency_id,
                mapping_type=TransferMappingType.SHARED_CONCEPT,
                rationale="Shared control-flow concept; language behavior differs.",
            ),
        ),
    )

    state = build_learning_state(profile, curriculum, now=_NOW)

    assert state.current_path.activities[0].state == ActivityState.READY
    assert state.recommendations[0].kind == RecommendationKind.DIAGNOSTIC_ASSESSMENT
    assert state.recommendations[0].evidence_refs == (profile.evidence[0].evidence_id,)
    assert "transfer hypothesis" in state.recommendations[0].explanation


def test_local_store_preserves_paths_recommendations_and_learner_decisions(
    tmp_path: Path, curriculum
) -> None:
    environment = initialize_environment(tmp_path)
    profile = _profile(curriculum)
    state = build_learning_state(profile, curriculum, now=_NOW)
    store = LocalAdaptiveLearningStore(environment)
    store.save_state(state)
    store.set_recommendation_status(
        state.recommendations[0].recommendation_id,
        RecommendationStatus.ACCEPTED,
        learner_reference=profile.student_id,
        explanation="I want to take this diagnostic.",
        occurred_at=_NOW,
    )

    loaded = store.load()
    assert len(loaded["learning_paths"]) == 1
    assert len(loaded["recommendations"]) == 1
    assert loaded["learner_actions"][0]["status"] == "accepted"
    latest = learning_path_from_dict(loaded["learning_paths"][0])
    assert latest.path_id == state.current_path.path_id


def test_unapproved_curriculum_is_not_used_for_adaptation(curriculum) -> None:
    draft = replace(curriculum, status=CurriculumStatus.GENERATED)
    with pytest.raises(InvalidInputError, match="approved or published"):
        build_learning_state(_profile(draft), draft, now=_NOW)


def _single_objective(curriculum, **changes):
    first = curriculum.learning_paths[0].objective_ids[0]
    return replace(
        curriculum,
        learning_paths=(
            replace(
                curriculum.learning_paths[0],
                objective_ids=(first,),
                required_objective_ids=(first,),
                optional_objective_ids=(),
            ),
        ),
        **changes,
    )


def _as_engineering(competency: Competency, language_id: str = "go") -> Competency:
    return replace(
        competency,
        category=CompetencyCategory.SOFTWARE_ENGINEERING,
        scope=CompetencyScope.ENGINEERING,
        language_id=language_id,
        engineering_area=EngineeringArea.TESTING,
    )


def _engineering_profile(curriculum):
    first = curriculum.learning_paths[0].objective_ids[0]
    base = _profile(curriculum, (first,))
    return replace(base, competencies=(_as_engineering(base.competencies[0]),))


def test_engineering_evidence_counts_in_its_own_language(curriculum) -> None:
    curriculum = _single_objective(curriculum)

    state = build_learning_state(_engineering_profile(curriculum), curriculum, now=_NOW)

    assert state.current_path.activities[0].state == ActivityState.DEMONSTRATED


def test_engineering_evidence_does_not_count_for_another_language(
    curriculum,
) -> None:
    profile = _engineering_profile(_single_objective(curriculum))
    rust = _single_objective(curriculum, language_id="rust", language_version="1.80")

    state = build_learning_state(profile, rust, now=_NOW)

    assert state.current_path.activities[0].state != ActivityState.DEMONSTRATED


def test_engineering_evidence_needs_the_curriculum_version(curriculum) -> None:
    profile = _engineering_profile(_single_objective(curriculum))
    older = _single_objective(curriculum, language_version="go1.26")

    state = build_learning_state(profile, older, now=_NOW)

    assert state.current_path.activities[0].state != ActivityState.DEMONSTRATED


def test_engineering_evidence_without_language_does_not_count(curriculum) -> None:
    curriculum = _single_objective(curriculum)
    profile = _engineering_profile(curriculum)
    profile = replace(
        profile,
        evidence=(
            replace(profile.evidence[0], language_id=None, language_version=None),
        ),
    )

    state = build_learning_state(profile, curriculum, now=_NOW)

    assert state.current_path.activities[0].state != ActivityState.DEMONSTRATED


def test_engineering_mapping_only_recommends_target_verification(
    curriculum,
) -> None:
    rust = _single_objective(curriculum, language_id="rust", language_version="1.80")
    base = _engineering_profile(rust)
    source = replace(
        base.competencies[0], competency_id="go.testing", curriculum_objective_ids=()
    )
    target = replace(
        base.competencies[0],
        competency_id="rust.testing",
        language_id="rust",
        language_versions=("1.80",),
    )
    profile = replace(
        base,
        competencies=(source, target),
        evidence=(replace(base.evidence[0], competency_id=source.competency_id),),
        evaluations=(
            replace(
                base.evaluations[0],
                evaluation_id="evaluation.go.testing",
                competency_id=source.competency_id,
            ),
        ),
        cross_language_mappings=(
            CrossLanguageMapping(
                mapping_id="mapping.go.rust.testing",
                source_competency_id=source.competency_id,
                target_competency_id=target.competency_id,
                mapping_type=TransferMappingType.SHARED_CONCEPT,
                rationale="Testing practice is shared; each language's tools differ.",
            ),
        ),
    )

    state = build_learning_state(profile, rust, now=_NOW)

    assert state.current_path.activities[0].state == ActivityState.READY
    assert state.recommendations[0].kind == RecommendationKind.DIAGNOSTIC_ASSESSMENT
