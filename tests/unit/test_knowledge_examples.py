"""Verified examples in the Go knowledge model (FEATURE-030).

The sandbox test tests/sandbox/test_example_runs.py runs them (AC-3).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.curriculum.models import CurriculumStatus
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.knowledge.models import (
    AssertionStatus,
    CompletenessStatus,
    EntityKind,
    EvidenceType,
    LanguageKnowledge,
    VerificationResult,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore

EVIDENCE_ID = "go-examples-1275"
TEST_REFERENCE = "tests/sandbox/test_example_runs.py"
TOOL_ENTITIES = {"tool-go", "tool-gofmt", "tool-go-vet"}
MODULE_ENTITIES = {"tool-go-modules"}
OFFICIAL = {EvidenceType.OFFICIAL_SPECIFICATION, EvidenceType.OFFICIAL_DOCUMENTATION}


@pytest.fixture(scope="module")
def knowledge() -> LanguageKnowledge:
    return JsonKnowledgeStore().get("go")


def test_ac1_every_entity_has_one_licensed_example(
    knowledge: LanguageKnowledge,
) -> None:
    by_entity: dict[str, int] = {}
    for example in knowledge.examples:
        by_entity[example.related_entity] = by_entity.get(example.related_entity, 0) + 1
        assert example.example_id == f"example-{example.related_entity}"
        assert example.version_id == "go1.27"
        assert example.license == "CC-BY-4.0"
        assert example.ownership == "OpenApprentice contributors"
        # Q-006: AI-assisted content names its human reviewer.
        assert "reviewed by ChrisJokinen" in example.source_attribution
        assert example.purpose.strip() and example.expected_behavior.strip()
    # Standard-library member entities have no examples (Q-091).
    assert by_entity == {
        item.entity_id: 1 for item in knowledge.entities if item.kind != EntityKind.API
    }
    # Examples arrived in 1.1.0; later metadata versions keep them.
    version = tuple(
        int(part) for part in knowledge.language.metadata_version.split(".")
    )
    assert version >= (1, 1, 0)


def test_ac2_examples_cite_the_run_and_an_official_source(
    knowledge: LanguageKnowledge,
) -> None:
    evidence = {item.evidence_id: item for item in knowledge.evidence}
    run = evidence[EVIDENCE_ID]
    assert run.source_type == EvidenceType.BEHAVIORAL_VERIFICATION
    assert run.verification_result == VerificationResult.PASSED
    assert run.toolchain_version == "go1.27.5"
    assert TEST_REFERENCE in run.verification_method
    for example in knowledge.examples:
        assert EVIDENCE_ID in example.evidence_refs
        assert any(
            evidence[ref].source_type in OFFICIAL for ref in example.evidence_refs
        )
        assert example.verification_status == VerificationResult.PASSED
        assert example.test_reference == TEST_REFERENCE
    assert Path(TEST_REFERENCE).is_file()


def test_ac3_examples_have_the_shape_the_sandbox_test_runs(
    knowledge: LanguageKnowledge,
) -> None:
    for example in knowledge.examples:
        if example.related_entity in TOOL_ENTITIES:
            assert example.code.startswith("package main\n")
            continue
        if example.related_entity in MODULE_ENTITIES:
            assert example.code.startswith("module "), example.example_id
            continue
        assert example.code.startswith("package example\n"), example.example_id
        assert re.search(r"^func Example\w*\(\) \{$", example.code, re.MULTILINE)
        assert "// Output:" in example.code, example.example_id


def test_examples_do_not_change_entity_assertions(
    knowledge: LanguageKnowledge,
) -> None:
    # An example verifies what it shows, not the entity's semantics.
    assert all(
        item.assertion_status != AssertionStatus.BEHAVIORALLY_VERIFIED
        for item in knowledge.entities
    )


def test_ac4_bundled_curricula_still_validate_against_their_snapshots(
    tmp_path: Path, knowledge: LanguageKnowledge
) -> None:
    initialize_environment(tmp_path)
    store = LocalCurriculumStore(LocalEnvironment(tmp_path))
    revisions = [
        item for item in store.list() if item.curriculum_id == "go-go1-27-curriculum"
    ]
    assert {item.curriculum_version for item in revisions} == {
        "0.1.0",
        "0.2.0",
        "0.3.0",
    }
    for curriculum in revisions:
        if curriculum.curriculum_version == "0.3.0":
            # 0.3.0 snapshots the current model, examples included (FEATURE-034).
            continue
        assert curriculum.status == CurriculumStatus.APPROVED
        assert store.validate(curriculum).errors == ()
        assert store.knowledge_snapshot(curriculum).examples == ()
        current = store.validate(curriculum, current_model=True)
        assert current.errors == ()
        assert any("fingerprint differs" in item for item in current.warnings)


def test_ac5_completeness_reports_examples_and_their_limit(
    knowledge: LanguageKnowledge,
) -> None:
    areas = {item.area_id: item for item in knowledge.scope.areas}
    assert areas["examples"].status == CompletenessStatus.VERIFIED_FOR_SELECTED_SCOPE
    behavioral = areas["behavioral_verification"]
    assert behavioral.status == CompletenessStatus.PARTIALLY_REPRESENTED
    assert "not the entity's complete semantics" in behavioral.notes
