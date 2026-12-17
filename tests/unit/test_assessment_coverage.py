"""Assessments for curriculum 0.3.0 and taxonomy 1.1.0 (FEATURE-035).

Each definition's objectives match its taxonomy version, and the definitions
validate and publish, in tests/unit/test_assessment_catalog.py (AC-2).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from open_apprentice.assessment import AssessmentLifecycle
from open_apprentice.assessment.catalog import bundled_assessment, bundled_assessments
from open_apprentice.assessment.models import Assessment
from open_apprentice.competency.taxonomy import BundledTaxonomyStore
from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.environment import LocalEnvironment, initialize_environment

GO_TAXONOMY = "go-go1-27-competencies"
GO_CURRICULUM = "go-go1-27-curriculum"
NEW = {
    "go-strings-and-text-practical": "go-strings-and-text",
    "go-files-and-io-practical": "go-files-and-io",
    "go-time-practical": "go-time",
}
REVISED = {
    "go-declarations-and-scope-practical",
    "go-arrays-slices-maps-practical",
    "go-interfaces-practical",
    "go-generics-practical",
    "go-concurrency-practical",
    "go-testing-practical",
    "go-toolchain-practical",
}
REVIEW = "docs/reviews/go-assessments-1.1.0.md"


def _latest() -> dict[str, Assessment]:
    ids = {item.assessment_id for item in bundled_assessments()}
    return {assessment_id: bundled_assessment(assessment_id) for assessment_id in ids}


def test_ac1_every_0_3_0_objective_has_a_latest_definition(tmp_path: Path) -> None:
    initialize_environment(tmp_path)
    curriculum = LocalCurriculumStore(LocalEnvironment(tmp_path)).get(GO_CURRICULUM)
    assert curriculum.curriculum_version == "0.3.0"
    covered = {
        objective_id
        for assessment in _latest().values()
        for objective_id in assessment.plan.curriculum_objective_ids
    }
    assert covered == {item.objective_id for item in curriculum.objectives}

    taxonomy = BundledTaxonomyStore().get(GO_TAXONOMY)
    assert taxonomy.taxonomy_version == "1.1.0"
    by_competency = {
        item.plan.target_competencies[0].competency_id: item
        for item in _latest().values()
    }
    for competency in taxonomy.competencies:
        assessment = by_competency[competency.competency_id]
        assert tuple(assessment.plan.curriculum_objective_ids) == tuple(
            competency.curriculum_objective_ids
        ), assessment.assessment_id


@pytest.mark.parametrize("assessment_id", sorted(NEW))
def test_ac2_new_definitions_target_the_new_competencies(assessment_id: str) -> None:
    versions = [
        item.version
        for item in bundled_assessments()
        if item.assessment_id == assessment_id
    ]
    assert versions == ["1.0.0"]
    assessment = bundled_assessment(assessment_id)
    (target,) = assessment.plan.target_competencies
    assert target.competency_id == NEW[assessment_id]
    assert target.required_level is None


@pytest.mark.parametrize("assessment_id", sorted(REVISED))
def test_ac3_revisions_ship_beside_an_unchanged_1_0_0(assessment_id: str) -> None:
    earlier = bundled_assessment(assessment_id, "1.0.0")
    latest = bundled_assessment(assessment_id)
    assert latest.version == "1.1.0"
    assert f"Revision of {assessment_id}@1.0.0" in latest.provenance
    # The revision only adds objectives; 1.0.0 keeps the taxonomy 1.0.0 mapping.
    old = list(earlier.plan.curriculum_objective_ids)
    new = list(latest.plan.curriculum_objective_ids)
    assert new[: len(old)] == old and len(new) > len(old)
    assert earlier.lifecycle == AssessmentLifecycle.DRAFT
    assert "FEATURE-035" not in earlier.provenance
    old_criteria = {item.criterion_id for item in earlier.plan.rubric}
    assert old_criteria <= {item.criterion_id for item in latest.plan.rubric}


def test_ac4_definitions_are_maintainer_approved_drafts() -> None:
    reviewed = [
        bundled_assessment(assessment_id) for assessment_id in sorted({*NEW, *REVISED})
    ]
    assert len(reviewed) == 10
    for assessment in reviewed:
        assert assessment.lifecycle == AssessmentLifecycle.DRAFT
        assert "ChrisJokinen" in assessment.provenance
        assert "2026-12-16" in assessment.provenance
        assert REVIEW in assessment.provenance
        assert assessment.license == "CC-BY-4.0"


def test_ac4_the_review_changes_are_applied() -> None:
    # The strings definition does not repeat go-testing-practical's Truncate.
    strings = bundled_assessment("go-strings-and-text-practical")
    text = " ".join(strings.instructions)
    assert "Truncate" not in text and "func Reverse(s string) string" in text
    # Each revision adds the task its new objectives need.
    interfaces = bundled_assessment("go-interfaces-practical")
    assert "debug" in {item.task_id for item in interfaces.plan.tasks}
    assert (
        "method-set-diagnosis" in interfaces.plan.pass_criteria.required_criterion_ids
    )
    declarations = bundled_assessment("go-declarations-and-scope-practical")
    zero_value = next(
        item
        for item in declarations.plan.rubric
        if item.criterion_id == "zero-value-design"
    )
    assert zero_value.dimension.value == "reasoning"
    toolchain = bundled_assessment("go-toolchain-practical")
    assert any("`go 1.21`" in item for item in toolchain.instructions)
