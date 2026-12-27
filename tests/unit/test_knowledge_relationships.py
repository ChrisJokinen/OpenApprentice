"""Technical relationships in the Go knowledge model (FEATURE-033)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from open_apprentice.curriculum import (
    GenerationRequest,
    LocalCurriculumStore,
    generate_curriculum,
)
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.knowledge.models import (
    AssertionStatus,
    LanguageKnowledge,
    RelationBasis,
    VersionState,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore

SPEC = {
    "go1.18": "go-spec-118",
    "go1.23": "go-spec-123",
    "go1.26": "go-spec-126",
    "go1.27": "go-spec-127",
}


@pytest.fixture(scope="module")
def knowledge() -> LanguageKnowledge:
    return JsonKnowledgeStore().get("go")


def technical(knowledge: LanguageKnowledge) -> list:
    return [
        item
        for item in knowledge.relationships
        if item.basis == RelationBasis.TECHNICAL_DEPENDENCY
        and "(specification: " in (item.explanation or "")
    ]


def test_ac1_each_relationship_cites_the_spec_of_each_version(
    knowledge: LanguageKnowledge,
) -> None:
    added = technical(knowledge)
    # 22 in metadata 1.3.0, and one for method sets in 1.4.0.
    assert len(added) == 23
    states = {
        (entity.entity_id, state.version_id): state.state
        for entity in knowledge.entities
        for state in entity.versions
    }
    for item in added:
        assert item.verification_status == AssertionStatus.DOCUMENTED
        assert item.evidence_refs == tuple(SPEC[v] for v in item.versions)
        for version in item.versions:
            # Both ends exist in every version the relationship claims.
            for end in (item.source_id, item.target_id):
                assert states[(end, version)] not in {
                    VersionState.UNKNOWN,
                    VersionState.ABSENT,
                }
    by_pair = {(item.source_id, item.target_id): item for item in added}
    assert by_pair[("feature-generic-methods", "type-type-parameter")].versions == (
        "go1.27",
    )
    assert by_pair[("type-slice", "type-array")].versions == tuple(SPEC)


def test_ac2_no_learning_sequence_so_no_generated_prerequisites(
    knowledge: LanguageKnowledge,
) -> None:
    assert all(
        item.basis != RelationBasis.LEARNING_SEQUENCE
        for item in knowledge.relationships
    )
    curriculum = generate_curriculum(
        knowledge,
        GenerationRequest("go", "go1.27"),
        created_at=datetime(2026, 12, 16, tzinfo=UTC),
    )
    assert curriculum.relationships == ()
    assert all(not item.prerequisites for item in curriculum.objectives)
    # Technical dependencies are reported for review instead.
    assert len(curriculum.unresolved_knowledge_relationships) >= len(
        technical(knowledge)
    )


def test_ac3_bundled_curricula_still_validate(
    tmp_path: Path, knowledge: LanguageKnowledge
) -> None:
    initialize_environment(tmp_path)
    store = LocalCurriculumStore(LocalEnvironment(tmp_path))
    for curriculum in store.list():
        assert store.validate(curriculum, current_model=True).errors == ()


def test_ac4_metadata_and_scope(knowledge: LanguageKnowledge) -> None:
    # Relationships arrived in 1.3.0; later metadata versions keep them.
    version = knowledge.language.metadata_version.split(".")
    assert tuple(int(part) for part in version) >= (1, 3, 0)
    notes = {item.area_id: item.notes for item in knowledge.scope.areas}
    assert "not curriculum prerequisites" in notes["concepts_and_relationships"]
