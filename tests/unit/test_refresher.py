"""Deterministic tests for refresher baselines and version migration planning."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import AssertionStatus, ChangeType, VersionChange
from open_apprentice.knowledge.store import JsonKnowledgeStore
from open_apprentice.refresher import (
    FamiliarityEvidence,
    FamiliaritySource,
    FamiliarityState,
    LocalMigrationPlanStore,
    MigrationGoal,
    ProjectAnalysisRequest,
    ProjectAnalysisStatus,
    RefresherMode,
    RefresherRequest,
    RefresherScope,
    TaskStatus,
    UnsupportedProjectCompatibilityAnalyzer,
    build_refresher_baseline,
    compare_language_versions,
    generate_migration_plan,
    generate_refresher_plan,
    revise_migration_task,
)


@pytest.fixture
def knowledge():
    return JsonKnowledgeStore().get("go")


@pytest.fixture
def curriculum(tmp_path: Path, knowledge):
    store = LocalCurriculumStore(LocalEnvironment(tmp_path))
    return next(
        item
        for item in store.list()
        if item.language_id == "go" and item.language_version == "go1.27"
    )


def test_baseline_preserves_unknown_self_report_and_verified_evidence(knowledge):
    baseline = build_refresher_baseline(
        knowledge,
        RefresherRequest("go"),
        (
            FamiliarityEvidence(
                "feature-generics",
                FamiliarityState.INDEPENDENTLY_VERIFIED,
                FamiliaritySource.ASSESSMENT,
                reference="assessment:generics",
            ),
        ),
    )
    by_id = {item.entity_id: item for item in baseline}
    assert by_id["feature-generics"].state == FamiliarityState.INDEPENDENTLY_VERIFIED
    assert by_id["feature-generics"].skip_initially
    assert by_id["feature-interfaces"].state == FamiliarityState.UNKNOWN
    assert by_id["feature-interfaces"].confirm

    self_report = build_refresher_baseline(
        knowledge,
        RefresherRequest("go", familiar_areas=("generics",)),
    )
    generics = next(
        item for item in self_report if item.entity_id == "feature-generics"
    )
    assert generics.state == FamiliarityState.SELF_REPORTED_FAMILIAR
    assert not generics.skip_initially
    assert generics.confirm


def test_conflicting_baseline_evidence_requires_confirmation(knowledge):
    baseline = build_refresher_baseline(
        knowledge,
        RefresherRequest("go"),
        (
            FamiliarityEvidence(
                "feature-generics",
                FamiliarityState.PREVIOUSLY_COVERED,
                FamiliaritySource.CURRICULUM_PROGRESS,
            ),
            FamiliarityEvidence(
                "feature-generics",
                FamiliarityState.REQUIRES_REFRESH,
                FamiliaritySource.SELF_REPORT,
            ),
        ),
    )
    generics = next(item for item in baseline if item.entity_id == "feature-generics")
    assert generics.state == FamiliarityState.REQUIRES_REFRESH
    assert generics.confirm
    assert generics.revisit


def test_refresher_reuses_curriculum_and_limits_topic_scope(knowledge, curriculum):
    plan = generate_refresher_plan(
        knowledge,
        curriculum,
        RefresherRequest("go", topics=("interfaces",), mode=RefresherMode.TOPICS),
    )
    assert plan.curriculum_id == curriculum.curriculum_id
    assert plan.objective_ids
    assert len(plan.objective_ids) < len(curriculum.objectives)
    assert plan.verification_objective_ids


def test_quick_refresher_prioritizes_required_objectives(knowledge, curriculum):
    plan = generate_refresher_plan(
        knowledge,
        curriculum,
        RefresherRequest("go", mode=RefresherMode.QUICK),
    )
    selected = set(plan.objective_ids)
    assert selected
    assert all(
        prerequisite in selected
        for objective in curriculum.objectives
        if objective.objective_id in selected
        for prerequisite in objective.prerequisites
    )
    assert len(selected) <= len(curriculum.objectives)


def test_standard_library_and_toolchain_refresher_scopes(knowledge, curriculum):
    entity_by_id = {entity.entity_id: entity for entity in knowledge.entities}
    for scope, allowed_kinds in (
        (
            RefresherScope.STANDARD_LIBRARY,
            {"library_package", "api"},
        ),
        (RefresherScope.TOOLCHAIN, {"toolchain"}),
    ):
        plan = generate_refresher_plan(
            knowledge,
            curriculum,
            RefresherRequest("go", scope=scope),
        )
        selected_kinds = {
            entity_by_id[reference.entity_id].kind.value
            for objective in curriculum.objectives
            if objective.objective_id in plan.objective_ids
            for reference in objective.knowledge_refs
        }
        assert selected_kinds
        assert selected_kinds <= allowed_kinds


def test_project_contextual_refresher_fails_without_analyzer(knowledge, curriculum):
    with pytest.raises(InvalidInputError, match="no safe project analyzer"):
        generate_refresher_plan(
            knowledge,
            curriculum,
            RefresherRequest("go", scope=RefresherScope.PROJECT_CONTEXT),
        )


def test_version_aware_refresher_selects_recorded_changes_only(knowledge, curriculum):
    request = RefresherRequest(
        "go",
        target_version="go1.27",
        previous_versions=("go1.18",),
        mode=RefresherMode.VERSION_AWARE,
    )
    plan = generate_refresher_plan(knowledge, curriculum, request)
    selected_entities = {
        reference.entity_id
        for objective in curriculum.objectives
        if objective.objective_id in plan.objective_ids
        for reference in objective.knowledge_refs
    }
    assert "feature-range-over-functions" in selected_entities
    # No change is recorded for maps between go1.18 and go1.27.
    assert "type-map" not in selected_entities

    baseline = build_refresher_baseline(
        knowledge,
        request,
        (
            FamiliarityEvidence(
                "feature-range-over-functions",
                FamiliarityState.INDEPENDENTLY_VERIFIED,
                FamiliaritySource.ASSESSMENT,
                reference="assessment:range-functions",
            ),
        ),
    )
    changed = next(
        item for item in baseline if item.entity_id == "feature-range-over-functions"
    )
    assert changed.affected_by_version_change
    assert changed.confirm and changed.revisit
    assert not changed.skip_initially


def test_version_comparison_preserves_intermediate_go_releases(knowledge, curriculum):
    comparison = compare_language_versions(knowledge, "go1.18", "go1.27", curriculum)
    assert comparison.release_sequence == ("go1.23", "go1.26", "go1.27")
    releases = [item.release for item in comparison.changes]
    assert releases == sorted(releases, key=comparison.release_sequence.index)
    assert set(releases) == {"go1.23", "go1.26", "go1.27"}
    assert all(item.evidence_ids for item in comparison.changes)
    assert any(
        "scope" in item.lower() or "selected" in item.lower()
        for item in comparison.evidence_gaps
    )


def test_change_classifications_keep_impact_uncertainty_and_evidence(
    knowledge, curriculum
):
    changes = (
        VersionChange(
            "test-deprecated",
            "go",
            "go1.26",
            "go1.27",
            "feature-range-over-functions",
            ChangeType.DEPRECATED,
            "Synthetic deprecation fixture.",
            None,
            "Existing use may need review.",
            "Review the documented replacement.",
            ("go-release-127",),
            AssertionStatus.DOCUMENTED,
        ),
        VersionChange(
            "test-removed",
            "go",
            "go1.26",
            "go1.27",
            "feature-range-over-functions",
            ChangeType.REMOVED,
            "Synthetic removal fixture.",
            None,
            "The feature is no longer available.",
            "Inspect use and identify a replacement.",
            ("go-release-127",),
            AssertionStatus.DOCUMENTED,
        ),
        VersionChange(
            "test-uncertain",
            "go",
            "go1.26",
            "go1.27",
            "feature-range-over-functions",
            ChangeType.API_CHANGED,
            "Synthetic unverified fixture.",
            None,
            None,
            "",
            (),
            AssertionStatus.UNVERIFIED,
        ),
    )
    model = replace(knowledge, changes=(*knowledge.changes, *changes))
    comparison = compare_language_versions(model, "go1.26", "go1.27", curriculum)
    by_id = {item.change_id: item for item in comparison.changes}
    assert by_id["test-deprecated"].impact_level.value == "moderate"
    assert by_id["test-deprecated"].action_requirement.value == "recommended"
    assert by_id["test-removed"].impact_level.value == "high"
    assert by_id["test-removed"].evidence_ids == ("go-release-127",)
    assert by_id["test-uncertain"].impact_level.value == "unknown"
    assert by_id["test-uncertain"].action_requirement.value == "investigate"

    plan = generate_migration_plan(
        model,
        "go1.26",
        "go1.27",
        MigrationGoal.COMPATIBILITY_ONLY,
        curriculum=curriculum,
    )
    removed_task = next(
        item for item in plan.tasks if "test-removed" in item.change_ids
    )
    assert removed_task.required


def test_incomplete_release_history_is_reported(knowledge):
    model = replace(knowledge, changes=())
    comparison = compare_language_versions(model, "go1.18", "go1.23")
    assert comparison.release_sequence == ("go1.23",)
    assert any("No version-change records" in item for item in comparison.evidence_gaps)


def test_unsupported_project_analysis_does_not_inspect_or_execute(tmp_path: Path):
    report = UnsupportedProjectCompatibilityAnalyzer().analyze_read_only(
        ProjectAnalysisRequest("go", tmp_path / "uninspected", "go1.18", "go1.27")
    )
    assert report.status == ProjectAnalysisStatus.UNSUPPORTED
    assert report.read_only
    assert not report.execution_performed
    assert report.files_examined == ()
    assert not (tmp_path / "uninspected").exists()


def test_migration_goals_and_revision_history_are_explicit(
    tmp_path: Path, knowledge, curriculum
):
    plan = generate_migration_plan(
        knowledge,
        "go1.18",
        "go1.27",
        MigrationGoal.COMPREHENSIVE,
        curriculum=curriculum,
    )
    assert plan.release_sequence == ("go1.23", "go1.26", "go1.27")
    assert plan.tasks
    assert any("Project source" in item for item in plan.unresolved_questions)
    assert all(
        task.required is False or task.category == "curriculum_review"
        for task in plan.tasks
    )

    store = LocalMigrationPlanStore(LocalEnvironment(tmp_path))
    store.save_new(plan)
    changed = revise_migration_task(plan, plan.tasks[0].task_id, TaskStatus.COMPLETED)
    revision = replace(changed, revision=2, previous_revision=1)
    store.save_revision(revision)
    assert store.get(plan.plan_id, 1).tasks[0].status == TaskStatus.NOT_STARTED
    assert store.get(plan.plan_id).tasks[0].status == TaskStatus.COMPLETED
    assert store.diff(plan.plan_id, 1, 2)["changed_tasks"] == [plan.tasks[0].task_id]


def test_compatibility_only_does_not_promote_optional_features(knowledge, curriculum):
    plan = generate_migration_plan(
        knowledge,
        "go1.18",
        "go1.27",
        MigrationGoal.COMPATIBILITY_ONLY,
        curriculum=curriculum,
    )
    # Only changes that can break a build are selected: the recorded tool
    # behavior changes. Added language features stay optional.
    selected = {item.change_id for item in plan.changes}
    assert selected == {
        "change-go126-go-command",
        "change-go127-go-command",
        "change-go127-go-test",
        "change-go127-gofmt",
        "change-go127-go-vet",
    }
    assert {task.change_ids[0] for task in plan.tasks} == selected
    assert not any(
        "not evidence that no changes exist" in item
        for item in plan.unresolved_questions
    )

    # go1.18 to go1.23 records only an added feature, so nothing is selected,
    # and the plan says that is not evidence of compatibility.
    earlier = generate_migration_plan(
        knowledge, "go1.18", "go1.23", MigrationGoal.COMPATIBILITY_ONLY
    )
    assert earlier.changes == ()
    assert earlier.tasks == ()
    assert any(
        "not evidence that no changes exist" in item
        for item in earlier.unresolved_questions
    )


def test_unknown_version_and_nonmatching_topic_fail_explicitly(knowledge, curriculum):
    with pytest.raises(InvalidInputError, match="Unknown"):
        compare_language_versions(knowledge, "go1.20", "go1.27")
    with pytest.raises(InvalidInputError, match="did not match"):
        generate_refresher_plan(
            knowledge,
            curriculum,
            RefresherRequest("go", topics=("made-up-area",)),
        )


def test_cli_creates_and_lists_local_migration_plan(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    initialize_environment(tmp_path)
    assert (
        main(
            [
                "migrate",
                "plan",
                "go",
                "--from",
                "go1.18",
                "--to",
                "go1.27",
                "--goal",
                "compatibility_only",
                "--path",
                str(tmp_path),
            ]
        )
        == 0
    )
    created = capsys.readouterr().out
    assert "Created migration plan" in created
    assert "project compatibility has not been verified" in created.lower()
    assert main(["migrate", "list", "--path", str(tmp_path)]) == 0
    assert "go go1.18 → go1.27" in capsys.readouterr().out
    plan_id = created.split("Created migration plan ", 1)[1].split("@", 1)[0]
    assert main(["migrate", "status", plan_id, "--path", str(tmp_path)]) == 0
    status = capsys.readouterr().out
    assert "Status: draft" in status
    assert "not a migration-success or mastery determination" in status
    update_args = [
        "migrate",
        "update",
        plan_id,
        "--status",
        "approved",
        "--reviewer",
        "local-reviewer",
        "--decision",
        "Reviewed recorded evidence.",
        "--path",
        str(tmp_path),
    ]
    assert main(update_args) == 2
    capsys.readouterr()
    assert main([*update_args, "--yes"]) == 0
    assert main(["migrate", "show", plan_id, "--path", str(tmp_path)]) == 0
    revised = capsys.readouterr().out
    assert '"curriculum_version": "0.3.0"' in revised
    assert '"status": "approved"' in revised
    assert "local-reviewer: Reviewed recorded evidence." in revised


def test_cli_creates_refresher_plan(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    initialize_environment(tmp_path)
    assert main(["refresh", "go", "--mode", "quick", "--path", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert '"language_version": "go1.27"' in output
    assert '"objective_ids": [' in output
    # Three Go revisions ship; the plan uses the newest (PR #37 review).
    assert json.loads(output)["curriculum_version"] == "0.3.0"
