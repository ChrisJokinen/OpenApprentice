"""Bundled Go curriculum 0.2.0, revised from the 0.1.0 review (FEATURE-029)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from open_apprentice.adaptive_learning import _objective_dimension
from open_apprentice.assessment.catalog import bundled_assessments
from open_apprentice.competency.taxonomy import BundledTaxonomyStore
from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.curriculum.models import (
    Curriculum,
    CurriculumRelationshipType,
    CurriculumStatus,
    ObjectiveImportance,
)
from open_apprentice.curriculum.store import _content_digest
from open_apprentice.environment import LocalEnvironment, initialize_environment

GO_CURRICULUM = "go-go1-27-curriculum"
GO_TAXONOMY = "go-go1-27-competencies"
# The 0.1.0 digest recorded in its approval record (ADR 0024); 0.1.0 never changes.
DIGEST_0_1_0 = "sha256:75b5f53d9b17aa2d803e49d12720329248936d0cb7cd94d0014986055b347c86"
JARGON = re.compile(
    r"knowledge model|knowledge entit|knowledge-model entit|its documented "
    r"behavior|explain its role|in Go code and explain",
    re.IGNORECASE,
)
SPECIALIZATIONS = {
    "path-go-go1-27-abstraction": {
        "concept-abstraction",
        "type-interface",
        "semantic-interface-satisfaction",
        "feature-interfaces",
        "feature-type-assertions-switches",
    },
    "path-go-go1-27-concurrency": {
        "concept-concurrency",
        "semantic-goroutine-communication",
        "type-channel",
        "feature-channels-select",
        "feature-goroutines",
        "stdlib-context",
    },
    "path-go-go1-27-error-handling": {
        "concept-error-handling",
        "semantic-error-values",
        "type-error-interface",
        "feature-error-handling",
        "stdlib-errors",
        "feature-defer-panic-recover",
    },
    "path-go-go1-27-packages": {
        "concept-packages",
        "feature-program-structure",
        "syntax-package-import",
        "tool-go",
    },
}


@pytest.fixture
def store(tmp_path: Path) -> LocalCurriculumStore:
    initialize_environment(tmp_path)
    return LocalCurriculumStore(LocalEnvironment(tmp_path))


@pytest.fixture
def revision(store: LocalCurriculumStore) -> Curriculum:
    return store.get(GO_CURRICULUM, "0.2.0")


def test_ac1_both_revisions_ship_unchanged(
    store: LocalCurriculumStore,
) -> None:
    versions = {
        item.curriculum_version: item
        for item in store.list()
        if item.curriculum_id == GO_CURRICULUM
    }
    # 0.3.0 (FEATURE-034) is a later revision; 0.1.0 and 0.2.0 stay.
    assert {"0.1.0", "0.2.0"} <= set(versions)
    assert _content_digest(versions["0.1.0"]) == DIGEST_0_1_0
    assert versions["0.1.0"].license is None


def test_ac1_local_generation_cannot_produce_the_bundled_version(
    store: LocalCurriculumStore,
) -> None:
    # Local revisions are patch increments of the latest revision, 0.3.0.
    assert store.next_version(GO_CURRICULUM) == ("0.3.1", "0.3.0")


def test_ac2_0_2_0_is_valid_and_keeps_the_objectives_and_coverage(
    store: LocalCurriculumStore, revision: Curriculum
) -> None:
    previous = store.get(GO_CURRICULUM, "0.1.0")
    report = store.validate(revision)

    assert report.errors == ()
    assert report.missing_entity_ids == ()
    assert report.covered_entity_ids == store.validate(previous).covered_entity_ids
    assert [item.objective_id for item in revision.objectives] == [
        item.objective_id for item in previous.objectives
    ]
    assert revision.knowledge_snapshot_ref == previous.knowledge_snapshot_ref
    assert revision.previous_version == "0.1.0"
    assert revision.license == "CC-BY-4.0"


def test_ac3_no_outcome_or_description_uses_the_template_jargon(
    revision: Curriculum,
) -> None:
    texts = [item.outcome for item in revision.objectives]
    texts += [item.title for item in revision.objectives]
    texts += [item.description for item in revision.topics]
    texts += [item.description for item in revision.modules]
    texts += [item.description for item in revision.learning_paths]
    flagged = [text for text in texts if JARGON.search(text)]
    # The eight objectives approved as they were keep their 0.1.0 wording.
    kept = ("Describe the documented role", "Identify the documented role")
    assert all(text.startswith(kept) for text in flagged), flagged


def test_ac4_prerequisites_are_justified_requires_relationships(
    revision: Curriculum,
) -> None:
    by_source: dict[str, set[str]] = {}
    for relation in revision.relationships:
        assert relation.relationship_type == CurriculumRelationshipType.REQUIRES
        assert relation.justification.strip()
        assert relation.evidence_ids
        by_source.setdefault(relation.source_objective_id, set()).add(
            relation.target_objective_id
        )
    assert by_source
    for objective in revision.objectives:
        assert set(objective.prerequisites) == by_source.get(
            objective.objective_id, set()
        )


def test_ac4_levels_importance_and_paths(revision: Curriculum) -> None:
    objectives = {item.objective_id: item for item in revision.objectives}
    assert len({item.proficiency_level for item in revision.objectives}) > 1
    for name in ("stdlib-fmt", "stdlib-errors"):
        assert objectives[f"objective-{name}"].importance == (
            ObjectiveImportance.REQUIRED
        )
    # No required objective depends on one that is not required.
    for objective in revision.objectives:
        if objective.importance == ObjectiveImportance.REQUIRED:
            for prerequisite in objective.prerequisites:
                assert (
                    objectives[prerequisite].importance == ObjectiveImportance.REQUIRED
                ), (objective.objective_id, prerequisite)
    paths = {item.path_id: item for item in revision.learning_paths}
    for path_id, names in SPECIALIZATIONS.items():
        assert {f"objective-{name}" for name in names} <= set(
            paths[path_id].objective_ids
        )


def test_ac5_0_2_0_ships_with_the_maintainers_approval(
    store: LocalCurriculumStore, revision: Curriculum
) -> None:
    assert revision.status == CurriculumStatus.APPROVED
    approval = store.project_approval(revision)
    assert approval is not None
    assert approval.content_digest == _content_digest(revision)
    assert (approval.reviewer, approval.reviewed_on) == ("ChrisJokinen", "2026-12-15")
    assert approval.record == "go-go1-27-curriculum-0.2.0.json"
    assert "docs/reviews/go-go1-27-curriculum-0.2.0.md" in approval.method


def test_ac6_the_taxonomy_and_assessments_apply_to_0_2_0(
    revision: Curriculum,
) -> None:
    objective_ids = {item.objective_id for item in revision.objectives}
    taxonomy = BundledTaxonomyStore().get(f"{GO_TAXONOMY}@1.0.0")
    mapped = {
        objective_id
        for competency in taxonomy.competencies
        for objective_id in competency.curriculum_objective_ids
    }
    assert mapped == objective_ids
    # The 1.0.x definitions follow taxonomy 1.0.0; the FEATURE-035 definitions
    # and 1.1.0 revisions follow taxonomy 1.1.0 and curriculum 0.3.0 (Q-072).
    competencies = {item.competency_id for item in taxonomy.competencies}
    earlier = [
        assessment
        for assessment in bundled_assessments()
        if assessment.version.startswith("1.0.")
        and assessment.plan.target_competencies[0].competency_id in competencies
    ]
    assert len(earlier) == 21  # 18 at 1.0.0 and three 1.0.1 revisions
    for assessment in earlier:
        assert set(assessment.plan.curriculum_objective_ids) <= objective_ids


@pytest.mark.parametrize("version", ["0.1.0", "0.2.0"])
def test_ac6_every_objective_dimension_is_one_its_competency_declares(
    store: LocalCurriculumStore, version: str
) -> None:
    # Adaptive learning records evidence for an objective in the competency
    # dimension it maps to; a dimension the competency lacks is rejected.
    curriculum = store.get(GO_CURRICULUM, version)
    taxonomy = BundledTaxonomyStore().get(f"{GO_TAXONOMY}@1.0.0")
    mismatches = [
        (objective.objective_id, objective.dimension.value, competency.competency_id)
        for competency in taxonomy.competencies
        for objective in curriculum.objectives
        if objective.objective_id in competency.curriculum_objective_ids
        and _objective_dimension(objective.dimension, competency)
        not in competency.dimensions
    ]
    assert mismatches == []
