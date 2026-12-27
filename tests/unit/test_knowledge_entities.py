"""New Go entities with curriculum 0.3.0 and taxonomy 1.1.0 (FEATURE-034).

The sandbox test tests/sandbox/test_example_runs.py runs the examples (AC-2).
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from open_apprentice.adaptive_learning import _objective_dimension
from open_apprentice.assessment.catalog import bundled_assessments
from open_apprentice.competency import taxonomy as taxonomy_module
from open_apprentice.competency.taxonomy import (
    BundledTaxonomyStore,
    TaxonomyReviewStatus,
    uncovered_objectives,
    validate_taxonomy_document,
)
from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.curriculum.models import CurriculumStatus
from open_apprentice.curriculum.store import _content_digest
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import (
    KnowledgeEntity,
    LanguageKnowledge,
    VersionState,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore
from tests.unit.test_knowledge_apis import MEMBERS

GO_CURRICULUM = "go-go1-27-curriculum"
GO_TAXONOMY = "go-go1-27-competencies"
SHORT = {"go1.18": "118", "go1.23": "123", "go1.26": "126", "go1.27": "127"}
FUNDAMENTALS = {
    "semantic-constant-expressions",
    "type-string-rune",
    "feature-builtin-functions",
    "semantic-conversions",
    "semantic-zero-values",
    "semantic-method-sets",
}
PACKAGES = {
    "stdlib-strings",
    "stdlib-strconv",
    "stdlib-io",
    "stdlib-os",
    "stdlib-sync",
    "stdlib-time",
    "stdlib-testing",
    "stdlib-maps",
    "stdlib-cmp",
}
NEW = FUNDAMENTALS | PACKAGES | {"tool-go-modules"}
# Added in Go 1.21, which is not modeled: absent at tag go1.18.
FROM_GO_121 = {"stdlib-maps", "stdlib-cmp"}


def assert_only_absent_rows_changed(
    old_entity: KnowledgeEntity, new_entity: KnowledgeEntity
) -> None:
    """Assert FEATURE-054 is the only change: unknown rows became absent.

    An absent row keeps the version, notes, and evidence of the unknown row
    it replaces and cites at least one source, and the entity's evidence
    gains only the sources those rows cite.
    """
    assert set(old_entity.evidence_refs) <= set(new_entity.evidence_refs)
    cited = set(new_entity.evidence_refs) - set(old_entity.evidence_refs)
    absent: set[str] = set()
    for old_row, new_row in zip(old_entity.versions, new_entity.versions, strict=True):
        if old_row == new_row:
            continue
        assert old_row.state == VersionState.UNKNOWN, old_entity.entity_id
        assert new_row.state == VersionState.ABSENT
        assert new_row.evidence_refs
        assert set(old_row.evidence_refs) <= set(new_row.evidence_refs)
        assert (new_row.version_id, new_row.notes) == (
            old_row.version_id,
            old_row.notes,
        )
        absent.update(new_row.evidence_refs)
    assert cited <= absent, old_entity.entity_id
    assert replace(new_entity, versions=(), evidence_refs=()) == replace(
        old_entity, versions=(), evidence_refs=()
    )


@pytest.fixture(scope="module")
def knowledge() -> LanguageKnowledge:
    return JsonKnowledgeStore().get("go")


@pytest.fixture
def store(tmp_path: Path) -> LocalCurriculumStore:
    initialize_environment(tmp_path)
    return LocalCurriculumStore(LocalEnvironment(tmp_path))


def test_ac1_new_entities_cite_each_versions_sources(
    knowledge: LanguageKnowledge,
) -> None:
    version = tuple(
        int(part) for part in knowledge.language.metadata_version.split(".")
    )
    assert version >= (1, 4, 0)
    # 72 in 1.4.0, plus the 34 standard-library members of 1.5.0 (FEATURE-041).
    assert len(knowledge.entities) == 106
    entities = {item.entity_id: item for item in knowledge.entities}
    assert NEW <= entities.keys()
    examples = {item.related_entity: item for item in knowledge.examples}
    for entity_id in NEW:
        entity = entities[entity_id]
        for state in entity.versions:
            short = SHORT[state.version_id]
            if entity_id in FROM_GO_121 and state.version_id == "go1.18":
                assert state.state == VersionState.ABSENT
                assert state.notes and "absent at tag go1.18" in state.notes
                assert state.evidence_refs == ("go-source-118",)
                continue
            assert state.state == VersionState.AVAILABLE, (entity_id, state)
            if entity_id in FUNDAMENTALS:
                expected = f"go-spec-{short}"
            elif state.version_id == "go1.27":
                expected = (
                    "go-command-127"
                    if entity_id == "tool-go-modules"
                    else "go-stdlib-127"
                )
            else:
                expected = f"go-source-{short}"
            assert expected in state.evidence_refs, (entity_id, state.version_id)
        example = examples[entity_id]
        assert example.verification_status.value == "passed"
        assert "go-examples-1275" in example.evidence_refs
        assert "reviewed by ChrisJokinen on 2026-12-16" in example.source_attribution


def test_ac1_method_sets_back_interface_satisfaction(
    knowledge: LanguageKnowledge,
) -> None:
    relationship = next(
        item
        for item in knowledge.relationships
        if (item.source_id, item.target_id)
        == ("semantic-interface-satisfaction", "semantic-method-sets")
    )
    assert relationship.versions == tuple(SHORT)
    assert relationship.evidence_refs == tuple(f"go-spec-{s}" for s in SHORT.values())
    assert "(specification: Basic interfaces)" in (relationship.explanation or "")


def test_ac3_curriculum_0_3_0_covers_every_entity_and_keeps_0_2_0(
    store: LocalCurriculumStore, knowledge: LanguageKnowledge
) -> None:
    latest = store.get(GO_CURRICULUM)
    assert latest.curriculum_version == "0.3.0"
    assert latest.status == CurriculumStatus.APPROVED
    report = store.validate(latest)
    assert report.errors == ()
    assert report.missing_entity_ids == ()
    # 0.3.0 keeps the 1.4.0 snapshot it was approved against. The current
    # model adds the standard-library members, which have no objectives
    # (Q-090). Its only other change to a snapshot entity is FEATURE-054:
    # a row that was unknown before the entity existed is now absent and
    # cites its source, which the entity's evidence also lists.
    snapshot = store.knowledge_snapshot(latest)
    assert set(report.covered_entity_ids) == {e.entity_id for e in snapshot.entities}
    current = {e.entity_id: e for e in knowledge.entities}
    assert current.keys() == {e.entity_id for e in snapshot.entities} | MEMBERS.keys()
    for old_entity in snapshot.entities:
        assert_only_absent_rows_changed(old_entity, current[old_entity.entity_id])

    previous = store.get(GO_CURRICULUM, "0.2.0")
    old = {item.objective_id: item for item in previous.objectives}
    new = {item.objective_id: item for item in latest.objectives}
    assert old.keys() <= new.keys() and len(new) == 72
    for objective_id, item in old.items():
        kept = new[objective_id]
        assert (kept.title, kept.outcome, kept.proficiency_level, kept.dimension) == (
            item.title,
            item.outcome,
            item.proficiency_level,
            item.dimension,
        )
        assert kept.importance == item.importance
        # Interface satisfaction gains method sets; nothing else changes.
        added = set(kept.prerequisites) - set(item.prerequisites)
        if objective_id == "objective-semantic-interface-satisfaction":
            assert added == {"objective-semantic-method-sets"}
        else:
            assert added == set()

    approval = store.project_approval(latest)
    assert approval is not None
    assert approval.content_digest == _content_digest(latest)
    assert (approval.reviewer, approval.reviewed_on) == ("ChrisJokinen", "2026-12-16")
    assert "docs/reviews/go-knowledge-entities-1.4.0.md" in approval.method


def test_ac4_taxonomy_versions_ship_side_by_side(
    store: LocalCurriculumStore,
) -> None:
    taxonomies = BundledTaxonomyStore()
    assert taxonomies.list_ids() == (GO_TAXONOMY,)
    assert [item.version_label for item in taxonomies.list()] == [
        f"{GO_TAXONOMY}@1.0.0",
        f"{GO_TAXONOMY}@1.1.0",
    ]
    first = taxonomies.get(f"{GO_TAXONOMY}@1.0.0")
    assert (first.curriculum_version, len(first.competencies)) == ("0.1.0", 18)
    latest = taxonomies.get(GO_TAXONOMY)
    assert latest.taxonomy_version == "1.1.0"
    assert latest.curriculum_version == "0.3.0"
    assert latest.review.status == TaxonomyReviewStatus.APPROVED
    assert {item.competency_id for item in first.competencies} < {
        item.competency_id for item in latest.competencies
    }
    for document in (first, latest):
        curriculum = store.get(document.curriculum_id, document.curriculum_version)
        validate_taxonomy_document(
            document, curriculum, store.knowledge_snapshot(curriculum)
        )
        assert uncovered_objectives(document, curriculum) == ()
        mapped = [
            objective_id
            for competency in document.competencies
            for objective_id in competency.curriculum_objective_ids
        ]
        assert len(mapped) == len(set(mapped))
        by_objective = {item.objective_id: item for item in curriculum.objectives}
        for competency in document.competencies:
            for objective_id in competency.curriculum_objective_ids:
                dimension = by_objective[objective_id].dimension
                assert _objective_dimension(dimension, competency) in (
                    competency.dimensions
                ), (objective_id, competency.competency_id)
    with pytest.raises(InvalidInputError, match="Available: 1.0.0, 1.1.0"):
        taxonomies.get(f"{GO_TAXONOMY}@9.9.9")


def test_ac4_a_misnamed_or_duplicate_taxonomy_file_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = Path(taxonomy_module.__file__).parent.parent / "taxonomies"
    raw = json.loads((source / f"{GO_TAXONOMY}-1.1.0.json").read_text())
    monkeypatch.setattr(taxonomy_module, "bundled_directory", lambda: tmp_path)
    (tmp_path / f"{GO_TAXONOMY}-1.0.0.json").write_text(json.dumps(raw))
    with pytest.raises(ConfigurationError, match="declares .*@1.1.0"):
        BundledTaxonomyStore().list()
    (tmp_path / f"{GO_TAXONOMY}-1.0.0.json").unlink()
    (tmp_path / f"{GO_TAXONOMY}.json").write_text(json.dumps(raw))
    (tmp_path / f"{GO_TAXONOMY}-1.1.0.json").write_text(json.dumps(raw))
    with pytest.raises(ConfigurationError, match="more than once"):
        BundledTaxonomyStore().list()


def test_ac5_earlier_content_and_assessments_stay_valid(
    store: LocalCurriculumStore,
) -> None:
    revisions = store.revisions(GO_CURRICULUM)
    assert [item.curriculum_version for item in revisions] == [
        "0.1.0",
        "0.2.0",
        "0.3.0",
    ]
    for curriculum in revisions:
        assert curriculum.status == CurriculumStatus.APPROVED
        assert store.validate(curriculum).errors == ()
        assert store.validate(curriculum, current_model=True).errors == ()
    latest = store.get(GO_CURRICULUM)
    objective_ids = {item.objective_id for item in latest.objectives}
    competencies = {
        item.competency_id
        for item in BundledTaxonomyStore().get(GO_TAXONOMY).competencies
    }
    for assessment in bundled_assessments():
        assert set(assessment.plan.curriculum_objective_ids) <= objective_ids
        assert {
            item.competency_id for item in assessment.plan.target_competencies
        } <= competencies
