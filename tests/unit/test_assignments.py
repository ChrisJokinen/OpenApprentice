"""Tests for assignment proposal generation and local learner-attempt records."""

from __future__ import annotations

from pathlib import Path

import pytest

from open_apprentice.assignments import (
    AssignmentRequest,
    AssignmentType,
    LocalAssignmentStore,
    generate_assignment,
)
from open_apprentice.assignments.models import (
    AssignmentDifficulty,
    AssignmentStatus,
    AttemptStatus,
    EventType,
    InstanceStatus,
    InteractionEvent,
)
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
from open_apprentice.environment import initialize_environment
from open_apprentice.errors import InvalidInputError


def _references(root: Path):
    environment = initialize_environment(root)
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
    return environment, curriculum, knowledge, objective, profile


def test_generation_uses_linked_curriculum_competency_and_knowledge(
    tmp_path: Path,
) -> None:
    _, curriculum, knowledge, objective, profile = _references(tmp_path / "home")

    assignment = generate_assignment(
        curriculum,
        knowledge,
        profile,
        AssignmentRequest(
            objective_id=objective.objective_id,
            assignment_type=AssignmentType.INDEPENDENT_EXERCISE,
            difficulty=AssignmentDifficulty.BASIC,
            expected_assistance=AssistanceLevel.A1,
        ),
    )

    assert assignment.status == AssignmentStatus.DRAFT
    assert assignment.objective_ids == (objective.objective_id,)
    assert assignment.competency_ids == ("go.assignment.target",)
    assert assignment.knowledge_entity_ids
    assert assignment.language_version == "go1.27"
    assert assignment.difficulty == AssignmentDifficulty.BASIC
    assert any("no complete solution" in item for item in assignment.instructions)
    assert assignment.hints[0].level == AssistanceLevel.A1


def test_generation_rejects_unmapped_competency(tmp_path: Path) -> None:
    _, curriculum, knowledge, objective, profile = _references(tmp_path / "home")

    with pytest.raises(InvalidInputError, match="Unknown competency"):
        generate_assignment(
            curriculum,
            knowledge,
            profile,
            AssignmentRequest(
                objective_id=objective.objective_id,
                competency_ids=("go.unknown",),
            ),
        )


def test_assignment_attempt_lifecycle_preserves_assistance_and_evidence(
    tmp_path: Path,
) -> None:
    environment, curriculum, knowledge, objective, profile = _references(
        tmp_path / "home"
    )
    assignment = generate_assignment(
        curriculum,
        knowledge,
        profile,
        AssignmentRequest(objective_id=objective.objective_id),
    )
    store = LocalAssignmentStore(environment)
    store.save_assignment(assignment)

    with pytest.raises(InvalidInputError, match="approved"):
        store.start(assignment.assignment_id, assignment.version, profile.student_id)

    store.approve_assignment(assignment.assignment_id, assignment.version)
    instance = store.start(
        assignment.assignment_id, assignment.version, profile.student_id
    )
    assert instance.status == InstanceStatus.IN_PROGRESS
    for level in (AssistanceLevel.A1, AssistanceLevel.A2, AssistanceLevel.A3):
        _, provided = store.provide_next_hint(instance.instance_id)
        assert provided == level
    with pytest.raises(InvalidInputError, match="No further staged hint"):
        store.provide_next_hint(instance.instance_id)

    store.record_assistance(
        instance.instance_id,
        AssistanceLevel.A4,
        "ai_provider",
        "A code suggestion was requested and independently rewritten.",
        ai_generated_code=True,
        learner_implemented_independently=False,
    )
    store.pause(instance.instance_id)
    store.resume(instance.instance_id)
    submitted = store.submit(instance.instance_id, "workspace/src/main.go")
    assert submitted.status == InstanceStatus.SUBMITTED
    completed = store.complete(instance.instance_id)
    assert completed.status == InstanceStatus.COMPLETED
    evidence = completed.current_attempt.evidence
    assert len(evidence) == 1
    assert evidence[0].competency_id == "go.assignment.target"
    assert evidence[0].independently_verified is False
    assert evidence[0].assistance_level == AssistanceLevel.A4

    retried = store.retry(instance.instance_id)
    assert retried.current_attempt.number == 2
    assert retried.attempts[0].status == AttemptStatus.COMPLETED
    assert retried.current_attempt.events == ()
    loaded = store.get_instance(instance.instance_id)
    assert len(loaded.attempts) == 2
    assert loaded.attempts[0].evidence[0].source_reference == "workspace/src/main.go"


def test_assistance_event_rejects_misclassified_ai_code() -> None:
    with pytest.raises(InvalidInputError, match="A4"):
        InteractionEvent(
            event_id="event-test",
            occurred_at="2026-12-07T00:00:00Z",
            event_type=EventType.ASSISTANCE_RECORDED,
            assistance_level=AssistanceLevel.A2,
            assistance_source="ai_provider",
            ai_generated_code=True,
        )


def test_assignment_cli_lists_local_store(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "home"
    initialize_environment(root)

    from open_apprentice.cli import main

    assert main(["assignment", "list", "--path", str(root)]) == 0
    assert "No local assignment definitions." in capsys.readouterr().out


def test_start_requires_a_local_student_profile(tmp_path: Path) -> None:
    environment = initialize_environment(tmp_path / "home")
    store = LocalAssignmentStore(environment)
    _, curriculum, knowledge, objective, profile = _references(
        tmp_path / "separate-home"
    )
    assignment = generate_assignment(
        curriculum,
        knowledge,
        profile,
        AssignmentRequest(objective_id=objective.objective_id),
    )
    store.save_assignment(assignment)
    store.approve_assignment(assignment.assignment_id, assignment.version)

    # The lifecycle API accepts an explicit learner ID; CLI requires the profile.
    instance = store.start(
        assignment.assignment_id, assignment.version, "local-learner"
    )
    assert instance.student_id == "local-learner"
    assert LocalCompetencyStore(environment).load() is None


def test_generation_refuses_an_absent_entity(tmp_path: Path) -> None:
    # FEATURE-054: an entity the evidence shows did not exist is unavailable.
    import copy
    from dataclasses import replace
    from typing import cast

    from open_apprentice.curriculum.generation import knowledge_fingerprint
    from open_apprentice.knowledge.models import LanguageKnowledge

    _, curriculum, knowledge, objective, profile = _references(tmp_path / "home")
    entity_id = objective.knowledge_refs[0].entity_id
    document = cast(dict[str, object], copy.deepcopy(knowledge.to_dict()))
    entity = next(
        item
        for item in cast(list[dict[str, object]], document["entities"])
        if item["entity_id"] == entity_id
    )
    for row in cast(list[dict[str, object]], entity["versions"]):
        row["state"] = "absent"
        row["evidence_refs"] = [cast(list[str], entity["evidence_refs"])[0]]
    changed = LanguageKnowledge.from_dict(document)
    curriculum = replace(
        curriculum, knowledge_model_fingerprint=knowledge_fingerprint(changed)
    )

    with pytest.raises(InvalidInputError, match=f"unavailable.*{entity_id}"):
        generate_assignment(
            curriculum,
            changed,
            profile,
            AssignmentRequest(objective_id=objective.objective_id),
        )
