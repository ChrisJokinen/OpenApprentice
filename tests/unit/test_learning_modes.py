"""Learning mode, refresher, and migration plans feed adaptation (FEATURE-026)."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from open_apprentice import adaptive_learning
from open_apprentice.adaptive_learning import (
    ActivityState,
    LocalAdaptiveLearningStore,
    RecommendationKind,
    build_learning_state,
    competency_familiarity,
    learning_path_from_dict,
)
from open_apprentice.cli import main
from open_apprentice.competency import (
    AssistanceLevel,
    CompetencyInsight,
    IndependenceStatus,
    InsightConfidence,
    InsightKind,
    LocalCompetencyStore,
    StudentCompetencyProfile,
)
from open_apprentice.curriculum import (
    CurriculumStatus,
    GenerationRequest,
    LearningMode,
    generate_curriculum,
)
from open_apprentice.curriculum.models import Curriculum, ProficiencyLevel
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.knowledge.store import JsonKnowledgeStore
from open_apprentice.refresher import (
    FamiliaritySource,
    FamiliarityState,
    LocalMigrationPlanStore,
    MigrationGoal,
    MigrationPlan,
    MigrationStatus,
    MigrationTask,
    RefresherRequest,
    TaskStatus,
    build_refresher_baseline,
    generate_refresher_plan,
)
from open_apprentice.refresher.models import ImpactLevel
from tests.unit.test_adaptive_learning import _NOW, _profile
from tests.unit.test_adaptive_learning import curriculum as curriculum  # noqa: F401

# Fixtures -------------------------------------------------------------------


def _three_objective(curriculum: Curriculum) -> Curriculum:
    """The fixture curriculum with a three-objective path."""
    generated = generate_curriculum(
        JsonKnowledgeStore().get("go"),
        GenerationRequest("go", "go1.27"),
    )
    path = generated.learning_paths[0]
    chosen = path.objective_ids[:3]
    return replace(
        generated,
        status=CurriculumStatus.APPROVED,
        learning_paths=(
            replace(
                path,
                objective_ids=chosen,
                required_objective_ids=chosen,
                optional_objective_ids=(),
            ),
        ),
    )


def _with_entities(
    profile: StudentCompetencyProfile,
    curriculum: Curriculum,
    *,
    assessed: bool = True,
    independence: IndependenceStatus | None = None,
    assistance: AssistanceLevel | None = None,
) -> StudentCompetencyProfile:
    """Link each competency to its objective's knowledge entities."""
    objectives = {item.objective_id: item for item in curriculum.objectives}
    competencies = tuple(
        replace(
            competency,
            knowledge_entity_ids=tuple(
                dict.fromkeys(
                    reference.entity_id
                    for objective_id in competency.curriculum_objective_ids
                    for reference in objectives[objective_id].knowledge_refs
                )
            ),
        )
        for competency in profile.competencies
    )
    evidence = tuple(
        replace(
            item,
            assessment_reference=(
                f"assessment:{item.curriculum_objective_id}:attempt:1"
                if assessed
                else None
            ),
            assistance=(
                replace(item.assistance, level=assistance)
                if assistance is not None and item.assistance is not None
                else item.assistance
            ),
        )
        for item in profile.evidence
    )
    evaluations = tuple(
        replace(item, independence=independence) if independence else item
        for item in profile.evaluations
    )
    return replace(
        profile,
        competencies=competencies,
        evidence=evidence,
        evaluations=evaluations,
    )


def _entity_ids() -> set[str]:
    return {item.entity_id for item in JsonKnowledgeStore().get("go").entities}


def _entities_of(curriculum: Curriculum, objective_id: str) -> set[str]:
    objective = next(
        item for item in curriculum.objectives if item.objective_id == objective_id
    )
    return {reference.entity_id for reference in objective.knowledge_refs}


# Refresher (Q-046) ----------------------------------------------------------


def test_ac1_assessed_independent_evidence_skips_the_objective(curriculum) -> None:
    first, second = curriculum.learning_paths[0].objective_ids
    profile = _with_entities(_profile(curriculum, (first,)), curriculum)
    knowledge = JsonKnowledgeStore().get("go")

    evidence = competency_familiarity(profile, curriculum, _entity_ids())
    plan = generate_refresher_plan(
        knowledge,
        curriculum,
        RefresherRequest("go", target_version="go1.27"),
        evidence=evidence,
    )

    assert evidence
    assert {item.state for item in evidence} == {
        FamiliarityState.INDEPENDENTLY_VERIFIED
    }
    assert {item.source for item in evidence} == {FamiliaritySource.ASSESSMENT}
    assert first in plan.skipped_objective_ids
    assert second not in plan.skipped_objective_ids
    assert any(
        "competency evidence was applied" in r for r in plan.prioritization_reasons
    )


def test_ac2_unassessed_evidence_only_suggests_familiarity(curriculum) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _with_entities(_profile(curriculum, (first,)), curriculum, assessed=False)
    knowledge = JsonKnowledgeStore().get("go")

    evidence = competency_familiarity(profile, curriculum, _entity_ids())
    baseline = {
        item.entity_id: item
        for item in build_refresher_baseline(
            knowledge, RefresherRequest("go", target_version="go1.27"), evidence
        )
    }

    assert {item.state for item in evidence} == {
        FamiliarityState.EVIDENCE_SUGGESTS_FAMILIARITY
    }
    for entity_id in _entities_of(curriculum, first):
        entry = baseline[entity_id]
        assert entry.state == FamiliarityState.EVIDENCE_SUGGESTS_FAMILIARITY
        assert entry.confirm and not entry.skip_initially


def test_ac2_assisted_evidence_changes_nothing(curriculum) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _with_entities(
        _profile(curriculum, (first,)),
        curriculum,
        independence=IndependenceStatus.ASSISTED,
    )

    assert competency_familiarity(profile, curriculum, _entity_ids()) == ()


def test_ac2_assisted_work_is_ignored_even_where_the_policy_allows_it(
    curriculum,
) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _with_entities(
        _profile(curriculum, (first,)),
        curriculum,
        independence=IndependenceStatus.ASSISTED,
    )
    # A competency that accepts A2 work lets an assisted evaluation qualify.
    profile = replace(
        profile,
        competencies=tuple(
            replace(item, minimum_independence=AssistanceLevel.A2)
            for item in profile.competencies
        ),
    )
    assert (
        build_learning_state(profile, curriculum, now=_NOW)
        .current_path.activities[0]
        .state
        == ActivityState.DEMONSTRATED
    )

    assert competency_familiarity(profile, curriculum, _entity_ids()) == ()


def test_ac2_entities_the_model_does_not_know_are_ignored(curriculum) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _with_entities(_profile(curriculum, (first,)), curriculum)

    assert competency_familiarity(profile, curriculum, set()) == ()


def test_ac3_a_requested_topic_is_not_skipped_even_when_verified(curriculum) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _with_entities(_profile(curriculum, (first,)), curriculum)
    knowledge = JsonKnowledgeStore().get("go")
    entity_id = sorted(_entities_of(curriculum, first))[0]
    evidence = competency_familiarity(profile, curriculum, _entity_ids())

    baseline = {
        item.entity_id: item
        for item in build_refresher_baseline(
            knowledge,
            RefresherRequest("go", target_version="go1.27", topics=(entity_id,)),
            evidence,
        )
    }

    assert baseline[entity_id].state == FamiliarityState.REQUIRES_REFRESH
    assert not baseline[entity_id].skip_initially


def test_ac1_refresh_command_reads_the_local_profile(
    tmp_path: Path, curriculum, capsys: pytest.CaptureFixture[str]
) -> None:
    environment = initialize_environment(tmp_path / "env")
    first, _ = curriculum.learning_paths[0].objective_ids
    curriculum = replace(
        curriculum,
        learning_mode=LearningMode.REFRESHER,
        proficiency_target=ProficiencyLevel.BEGINNER,
    )
    LocalCompetencyStore(environment).create(
        _with_entities(_profile(curriculum, (first,)), curriculum)
    )

    assert (
        main(
            [
                "refresh",
                "go",
                "--target-version",
                "go1.27",
                "--path",
                str(environment.root),
            ]
        )
        == 0
    )

    plan = json.loads(capsys.readouterr().out)
    states = {item["entity_id"]: item["state"] for item in plan["baseline"]}
    assert {states[e] for e in _entities_of(curriculum, first)} == {
        "independently_verified"
    }
    assert any(
        "competency evidence was applied" in r for r in plan["prioritization_reasons"]
    )


# Learning mode (Q-047, Q-048) ----------------------------------------------


def test_ac8_no_mode_and_from_scratch_leave_the_path_unchanged(curriculum) -> None:
    first, _ = curriculum.learning_paths[0].objective_ids
    profile = _profile(curriculum, (first,))
    plain = build_learning_state(profile, curriculum, now=_NOW)

    scratch = build_learning_state(
        profile, curriculum, now=_NOW, learning_mode="learn_from_scratch"
    )

    assert plain.current_path.learning_mode is None
    assert scratch.current_path.activities == plain.current_path.activities
    assert scratch.recommendations == plain.recommendations
    assert scratch.current_path.reasons == plain.current_path.reasons
    assert scratch.current_path.path_id == plain.current_path.path_id
    assert scratch.current_path.learning_mode == "learn_from_scratch"
    again = build_learning_state(
        profile,
        curriculum,
        now=_NOW,
        learning_mode="learn_from_scratch",
        previous_path=plain.current_path,
    )
    assert again.current_path.path_id == plain.current_path.path_id
    assert again.adaptation_decisions == ()


def test_ac8_a_path_stored_before_this_feature_reads_with_no_mode(
    curriculum,
) -> None:
    state = build_learning_state(
        _profile(curriculum), curriculum, now=_NOW, learning_mode="advanced_study"
    )
    document = adaptive_learning._path_dict(state.current_path)
    assert document["learning_mode"] == "advanced_study"
    del document["learning_mode"]

    assert learning_path_from_dict(document).learning_mode is None


def test_ac4_refresher_mode_leaves_out_demonstrated_objectives(curriculum) -> None:
    first, second = curriculum.learning_paths[0].objective_ids

    state = build_learning_state(
        _profile(curriculum, (first,)),
        curriculum,
        now=_NOW,
        learning_mode="language_refresher",
    )

    assert [item.objective_id for item in state.current_path.activities] == [second]
    assert state.current_path.learning_mode == "language_refresher"
    assert state.current_objective_ids == (second,)
    assert "1 objective(s) already demonstrated" in state.current_path.reasons[-1]


def _plan(objective_ids: tuple[str, ...], status: TaskStatus) -> MigrationPlan:
    return MigrationPlan(
        schema_version=1,
        plan_id="go-upgrade",
        revision=2,
        previous_revision=1,
        language_id="go",
        source_version="go1.26",
        target_version="go1.27",
        goal=MigrationGoal.COMPATIBILITY_ONLY,
        status=MigrationStatus.IN_PROGRESS,
        created_at=_NOW,
        updated_at=_NOW,
        knowledge_schema_version=1,
        knowledge_metadata_version="1",
        knowledge_fingerprint="sha256:" + "0" * 64,
        curriculum_id=None,
        curriculum_version=None,
        release_sequence=("go1.27",),
        changes=(),
        tasks=(
            MigrationTask(
                task_id="task-1",
                title="Review the change",
                category="language",
                action="Review",
                required=True,
                impact_level=ImpactLevel.MODERATE,
                change_ids=(),
                objective_ids=objective_ids,
                status=status,
            ),
        ),
        unresolved_questions=(),
        known_risks=(),
    )


def test_ac5_version_upgrade_puts_open_task_objectives_first(curriculum) -> None:
    curriculum = _three_objective(curriculum)
    first, second, third = curriculum.learning_paths[0].objective_ids
    profile = _profile(curriculum)

    state = build_learning_state(
        profile,
        curriculum,
        now=_NOW,
        learning_mode="version_upgrade",
        migration_plan=_plan((third,), TaskStatus.IN_PROGRESS),
    )

    assert [item.objective_id for item in state.current_path.activities] == [
        third,
        first,
        second,
    ]
    assert "migration plan go-upgrade (revision 2" in state.current_path.reasons[-1]


def test_ac5_a_completed_task_keeps_order_and_adds_no_evidence(curriculum) -> None:
    curriculum = _three_objective(curriculum)
    ids = curriculum.learning_paths[0].objective_ids
    profile = _profile(curriculum)

    state = build_learning_state(
        profile,
        curriculum,
        now=_NOW,
        learning_mode="version_upgrade",
        migration_plan=_plan((ids[2],), TaskStatus.COMPLETED),
    )

    assert [item.objective_id for item in state.current_path.activities] == list(ids)
    assert all(
        item.state != ActivityState.DEMONSTRATED
        for item in state.current_path.activities
    )
    assert state.demonstrated_competency_ids == ()


def test_ac5_version_upgrade_without_a_plan_says_so(curriculum) -> None:
    state = build_learning_state(
        _profile(curriculum), curriculum, now=_NOW, learning_mode="version_upgrade"
    )

    assert "no active migration plan" in state.current_path.reasons[-1]


def test_ac6_proficiency_assessment_recommends_diagnostics_first(
    curriculum,
) -> None:
    curriculum = _three_objective(curriculum)
    first, second, third = curriculum.learning_paths[0].objective_ids

    state = build_learning_state(
        _profile(curriculum, (first,)),
        curriculum,
        now=_NOW,
        learning_mode="proficiency_assessment",
    )

    diagnostics = [
        item
        for item in state.recommendations
        if item.kind == RecommendationKind.DIAGNOSTIC_ASSESSMENT
    ]
    assert [item.objective_id for item in diagnostics] == [second, third]
    assert list(state.recommendations[: len(diagnostics)]) == diagnostics
    assert "Proficiency assessment mode" in diagnostics[0].explanation
    assert not any(
        item.kind == RecommendationKind.NEXT_OBJECTIVE for item in state.recommendations
    )


@pytest.mark.parametrize(
    "gap",
    [kind for kind in InsightKind if kind.name.endswith("_GAP")],
    ids=lambda kind: kind.value,
)
def test_ac7_targeted_mode_keeps_only_objectives_with_gaps(
    curriculum, monkeypatch: pytest.MonkeyPatch, gap: InsightKind
) -> None:
    first, second = curriculum.learning_paths[0].objective_ids
    profile = _profile(curriculum)
    gap_competency = profile.competencies[1].competency_id
    real_analyze = adaptive_learning.analyze_profile

    def with_gap(value: StudentCompetencyProfile) -> tuple[CompetencyInsight, ...]:
        return (
            *real_analyze(value),
            CompetencyInsight(
                competency_id=gap_competency,
                dimension=profile.competencies[1].dimensions[0],
                kind=gap,
                confidence=InsightConfidence.POSSIBLE,
                evidence_ids=(),
                distinct_task_count=1,
                language_id="go",
                language_version="go1.27",
                rationale="fixture gap",
            ),
        )

    monkeypatch.setattr(adaptive_learning, "analyze_profile", with_gap)

    state = build_learning_state(
        profile,
        curriculum,
        now=_NOW,
        learning_mode="targeted_competency_improvement",
    )

    assert [item.objective_id for item in state.current_path.activities] == [second]


def test_ac7_advanced_mode_keeps_only_advanced_objectives(curriculum) -> None:
    curriculum = _three_objective(curriculum)
    ids = curriculum.learning_paths[0].objective_ids
    advanced = ids[1]
    curriculum = replace(
        curriculum,
        objectives=tuple(
            replace(item, proficiency_level=ProficiencyLevel.ADVANCED)
            if item.objective_id == advanced
            else replace(item, proficiency_level=ProficiencyLevel.BEGINNER)
            for item in curriculum.objectives
        ),
    )

    state = build_learning_state(
        _profile(curriculum), curriculum, now=_NOW, learning_mode="advanced_study"
    )

    assert [item.objective_id for item in state.current_path.activities] == [advanced]


def test_an_unknown_mode_is_refused(curriculum) -> None:
    with pytest.raises(Exception, match="Unknown learning mode"):
        build_learning_state(
            _profile(curriculum), curriculum, now=_NOW, learning_mode="speedrun"
        )


# CLI (AC-4, AC-5, AC-9) -----------------------------------------------------


@pytest.fixture
def planned(tmp_path: Path) -> tuple[LocalEnvironment, Curriculum]:
    """An environment whose bundled Go curriculum ships approved."""
    environment = initialize_environment(tmp_path / "env")
    curriculum = LocalCurriculumStore(environment).get("go-go1-27-curriculum")
    first = curriculum.learning_paths[0].objective_ids[0]
    LocalCompetencyStore(environment).create(_profile(curriculum, (first,)))
    return environment, curriculum


def _set_mode(environment: LocalEnvironment, mode: str) -> None:
    config = yaml.safe_load(environment.config_path.read_text())
    config["learning_mode"] = mode
    environment.config_path.write_text(yaml.safe_dump(config))


def _plan_cli(
    environment: LocalEnvironment, curriculum: Curriculum, *extra: str
) -> int:
    return main(
        [
            "learning",
            "plan",
            curriculum.curriculum_id,
            "--version",
            curriculum.curriculum_version,
            *extra,
            "--path",
            str(environment.root),
        ]
    )


def _latest_path(environment: LocalEnvironment) -> dict[str, object]:
    document = LocalAdaptiveLearningStore(environment).load()
    paths = document["learning_paths"]
    assert isinstance(paths, list)
    return paths[-1]


def test_ac4_learning_plan_uses_the_configured_mode(
    planned: tuple[LocalEnvironment, Curriculum],
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, curriculum = planned
    ids = curriculum.learning_paths[0].objective_ids
    _set_mode(environment, "language_refresher")

    assert _plan_cli(environment, curriculum) == 0

    out = capsys.readouterr().out
    assert "Learning mode: language_refresher" in out
    assert "1 objective(s) already demonstrated" in out
    path = _latest_path(environment)
    assert path["learning_mode"] == "language_refresher"
    assert [item["objective_id"] for item in path["activities"]] == list(ids[1:])

    assert main(["learning", "path", "--path", str(environment.root)]) == 0
    assert "Learning mode: language_refresher" in capsys.readouterr().out


def test_ac9_an_explicit_mode_overrides_the_configured_one(
    planned: tuple[LocalEnvironment, Curriculum],
) -> None:
    environment, curriculum = planned
    _set_mode(environment, "language_refresher")

    assert _plan_cli(environment, curriculum, "--mode", "learn_from_scratch") == 0

    path = _latest_path(environment)
    assert path["learning_mode"] == "learn_from_scratch"
    assert len(path["activities"]) == len(curriculum.learning_paths[0].objective_ids)


def test_ac5_learning_plan_finds_the_active_migration_plan(
    planned: tuple[LocalEnvironment, Curriculum],
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, curriculum = planned
    later = curriculum.learning_paths[0].objective_ids[5]
    store = LocalMigrationPlanStore(environment)
    store.save_new(
        replace(
            _plan((later,), TaskStatus.NOT_STARTED), revision=1, previous_revision=None
        )
    )
    # Newer and touching another objective, but abandoned: not active.
    abandoned = replace(
        _plan(
            (curriculum.learning_paths[0].objective_ids[10],), TaskStatus.NOT_STARTED
        ),
        plan_id="old-upgrade",
        revision=1,
        previous_revision=None,
        status=MigrationStatus.ABANDONED,
        updated_at="2026-12-09T00:00:00Z",
    )
    store.save_new(abandoned)

    assert _plan_cli(environment, curriculum, "--mode", "version_upgrade") == 0

    path = _latest_path(environment)
    assert [item["objective_id"] for item in path["activities"]][0] == later
    assert "go-upgrade" in capsys.readouterr().out


def test_returning_to_an_earlier_mode_makes_it_the_latest_path(
    planned: tuple[LocalEnvironment, Curriculum],
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment, curriculum = planned

    for mode in ("language_refresher", "advanced_study", "language_refresher"):
        assert _plan_cli(environment, curriculum, "--mode", mode) == 0

    document = LocalAdaptiveLearningStore(environment).load()
    paths = document["learning_paths"]
    assert isinstance(paths, list)
    assert len(paths) == 3
    assert len({item["path_id"] for item in paths}) == 3
    assert paths[-1]["learning_mode"] == "language_refresher"
    capsys.readouterr()
    assert main(["learning", "path", "--path", str(environment.root)]) == 0
    assert "Learning mode: language_refresher" in capsys.readouterr().out


def test_the_active_plan_is_chosen_by_time_not_by_text(
    planned: tuple[LocalEnvironment, Curriculum],
) -> None:
    environment, curriculum = planned
    ids = curriculum.learning_paths[0].objective_ids
    store = LocalMigrationPlanStore(environment)
    # 10:00+02:00 is 08:00 UTC: older, though it sorts later as text.
    for plan_id, objective_id, updated_at in (
        ("older-upgrade", ids[10], "2026-12-13T10:00:00+02:00"),
        ("newer-upgrade", ids[5], "2026-12-13T09:00:00+00:00"),
    ):
        store.save_new(
            replace(
                _plan((objective_id,), TaskStatus.NOT_STARTED),
                plan_id=plan_id,
                revision=1,
                previous_revision=None,
                updated_at=updated_at,
            )
        )

    assert _plan_cli(environment, curriculum, "--mode", "version_upgrade") == 0

    path = _latest_path(environment)
    assert [item["objective_id"] for item in path["activities"]][0] == ids[5]
