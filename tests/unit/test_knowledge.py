"""Deterministic tests for language knowledge contracts and queries."""

from __future__ import annotations

import copy
import json
from typing import cast

import pytest

from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import (
    AssertionStatus,
    EntityKind,
    LanguageKnowledge,
    RelationBasis,
    RelationType,
    VersionState,
    validate_knowledge_document,
)
from open_apprentice.knowledge.reconciliation import (
    append_approved_evidence,
    reconcile_discovery,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore


@pytest.fixture
def store() -> JsonKnowledgeStore:
    return JsonKnowledgeStore()


@pytest.fixture
def go_model(store: JsonKnowledgeStore) -> LanguageKnowledge:
    return store.get("go")


def _document(model: LanguageKnowledge) -> dict[str, object]:
    return cast(dict[str, object], copy.deepcopy(model.to_dict()))


def test_bundled_schema_is_valid_and_go_knowledge_round_trips(
    go_model: LanguageKnowledge,
) -> None:
    document = go_model.to_dict()

    validate_knowledge_document(cast(dict[str, object], document))
    restored = LanguageKnowledge.from_dict(cast(dict[str, object], document))

    assert restored == go_model
    assert json.loads(json.dumps(restored.to_dict())) == document


def test_unknown_optional_top_level_fields_are_preserved(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    document["future_extension"] = {"source": "test fixture"}

    restored = LanguageKnowledge.from_dict(document)

    assert restored.to_dict()["future_extension"] == {"source": "test fixture"}


def test_unsupported_schema_version_is_rejected(go_model: LanguageKnowledge) -> None:
    document = _document(go_model)
    document["schema_version"] = 2

    with pytest.raises(ConfigurationError, match="schema_version"):
        validate_knowledge_document(document)


def test_language_current_versions_must_resolve(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    language = cast(dict[str, object], document["language"])
    language["current_versions"] = ["go1.99"]

    with pytest.raises(ConfigurationError, match="unknown current version"):
        validate_knowledge_document(document)


def test_declared_completeness_areas_must_have_a_status(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    scope = cast(dict[str, object], document["scope"])
    scope["declared_scope"] = ["missing-area"]

    with pytest.raises(ConfigurationError, match="unknown area"):
        validate_knowledge_document(document)


def test_invalid_required_fields_are_reported(go_model: LanguageKnowledge) -> None:
    document = _document(go_model)
    del cast(dict[str, object], document["language"])["official_website"]

    with pytest.raises(ConfigurationError, match="official_website"):
        validate_knowledge_document(document)


def test_entity_and_evidence_identifiers_must_be_unique(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    entities = cast(list[dict[str, object]], document["entities"])
    entities.append(copy.deepcopy(entities[0]))

    with pytest.raises(ConfigurationError, match="Duplicate knowledge entity"):
        validate_knowledge_document(document)

    document = _document(go_model)
    evidence = cast(list[dict[str, object]], document["evidence"])
    evidence.append(copy.deepcopy(evidence[0]))
    with pytest.raises(ConfigurationError, match="Duplicate evidence"):
        validate_knowledge_document(document)


def test_dangling_entity_and_evidence_references_are_rejected(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    entity = cast(list[dict[str, object]], document["entities"])[0]
    entity["evidence_refs"] = ["missing-evidence"]
    with pytest.raises(ConfigurationError, match="unknown evidence"):
        validate_knowledge_document(document)

    document = _document(go_model)
    entity = cast(list[dict[str, object]], document["entities"])[0]
    entity["type_refs"] = ["missing-type"]
    with pytest.raises(ConfigurationError, match="unknown entity"):
        validate_knowledge_document(document)


def test_version_scoped_feature_queries_do_not_leak_newer_features(
    go_model: LanguageKnowledge,
) -> None:
    go18 = {
        entity.entity_id: state
        for entity, state in go_model.entities_at("go1.18", kind=EntityKind.FEATURE)
    }
    go27 = {
        entity.entity_id: state
        for entity, state in go_model.entities_at("go1.27", kind=EntityKind.FEATURE)
    }

    assert go18["feature-generics"] == VersionState.INTRODUCED
    assert go18["feature-generic-methods"] == VersionState.UNKNOWN
    assert go18["feature-range-over-functions"] == VersionState.UNKNOWN
    assert go27["feature-generic-methods"] == VersionState.INTRODUCED
    assert go27["feature-range-over-functions"] == VersionState.AVAILABLE


def test_unknown_language_versions_are_explicit_errors(
    go_model: LanguageKnowledge,
) -> None:
    with pytest.raises(InvalidInputError, match="Unknown Go language version"):
        go_model.entities_at("go1.99")


def test_relationship_cycles_are_rejected_only_for_technical_dependencies(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    relations = cast(list[dict[str, object]], document["relationships"])
    relations.extend(
        [
            {
                "source_id": "concept-packages",
                "target_id": "concept-abstraction",
                "relationship_type": RelationType.REQUIRES.value,
                "basis": RelationBasis.TECHNICAL_DEPENDENCY.value,
                "versions": ["go1.27"],
                "evidence_refs": ["go-spec-127"],
                "verification_status": AssertionStatus.DOCUMENTED.value,
                "confidence": None,
                "explanation": None,
            },
            {
                "source_id": "concept-abstraction",
                "target_id": "concept-packages",
                "relationship_type": RelationType.DEPENDS_ON.value,
                "basis": RelationBasis.TECHNICAL_DEPENDENCY.value,
                "versions": ["go1.27"],
                "evidence_refs": ["go-spec-127"],
                "verification_status": AssertionStatus.DOCUMENTED.value,
                "confidence": None,
                "explanation": None,
            },
        ]
    )
    with pytest.raises(ConfigurationError, match="dependency relationship cycle"):
        validate_knowledge_document(document)

    document = _document(go_model)
    relations = cast(list[dict[str, object]], document["relationships"])
    relations.extend(
        [
            {
                "source_id": "concept-packages",
                "target_id": "concept-abstraction",
                "relationship_type": RelationType.RELATED_TO.value,
                "basis": RelationBasis.CONCEPTUAL_PREREQUISITE.value,
                "versions": ["go1.27"],
                "evidence_refs": ["go-spec-127"],
                "verification_status": AssertionStatus.INFERRED.value,
                "confidence": 0.6,
                "explanation": None,
            },
            {
                "source_id": "concept-abstraction",
                "target_id": "concept-packages",
                "relationship_type": RelationType.RELATED_TO.value,
                "basis": RelationBasis.CONCEPTUAL_PREREQUISITE.value,
                "versions": ["go1.27"],
                "evidence_refs": ["go-spec-127"],
                "verification_status": AssertionStatus.INFERRED.value,
                "confidence": 0.6,
                "explanation": None,
            },
        ]
    )
    validate_knowledge_document(document)


def test_behaviorally_verified_claim_requires_passing_behavioral_evidence(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    entity = cast(list[dict[str, object]], document["entities"])[0]
    entity["assertion_status"] = AssertionStatus.BEHAVIORALLY_VERIFIED.value

    with pytest.raises(ConfigurationError, match="without passing behavioral evidence"):
        validate_knowledge_document(document)


def test_ai_interpretation_requires_evidence(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    entity = cast(list[dict[str, object]], document["entities"])[0]
    entity["assertion_status"] = AssertionStatus.AI_INTERPRETATION.value
    entity["evidence_refs"] = []

    with pytest.raises(ConfigurationError, match="requires supporting evidence"):
        validate_knowledge_document(document)


def test_version_order_and_removed_feature_history_are_validated(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    versions = cast(list[dict[str, object]], document["entities"])[0]["versions"]
    cast(list[dict[str, object]], versions).append(
        {
            "version_id": "go1.27",
            "state": "removed",
            "evidence_refs": ["go-spec-127"],
            "notes": None,
        }
    )
    with pytest.raises(ConfigurationError, match="duplicate version states"):
        validate_knowledge_document(document)


def test_type_references_must_resolve_to_type_entities(
    go_model: LanguageKnowledge,
) -> None:
    document = _document(go_model)
    entity = cast(list[dict[str, object]], document["entities"])[0]
    entity["type_refs"] = ["feature-generics"]

    with pytest.raises(ConfigurationError, match="does not target a type entity"):
        validate_knowledge_document(document)


def test_complete_declared_scope_is_not_inferred_from_nonempty_model(
    go_model: LanguageKnowledge,
) -> None:
    report = go_model.completeness_report()

    assert report["complete_for_declared_scope"] is False
    assert "apis" in [
        area["area_id"] for area in cast(list[dict[str, object]], report["areas"])
    ]
    assert "examples" in cast(list[str], report["limitations"]) or any(
        area["area_id"] == "examples"
        for area in cast(list[dict[str, object]], report["areas"])
    )
    assert report["stale_sources"] == []
    assert len(cast(list[str], report["sources_without_retrieval_date"])) == 8


def test_discovery_reconciliation_adds_provenance_but_not_canonical_claims(
    go_model: LanguageKnowledge,
) -> None:
    discovery = {
        "discovery_id": "fixture-discovery-1",
        "language": {"language_id": "go", "display_name": "Go"},
        "retrieved_sources": [],
        "evidence": [
            {
                "evidence_id": "go-version",
                "evidence_type": "toolchain_observation",
                "description": "go version reported 1.27.3.",
                "source_id": None,
                "source_url": None,
                "applicable_version": "1.27.3",
                "observed_at": "2026-12-06T20:00:00Z",
            },
            {
                "evidence_id": "go-generated-smoke-v1",
                "evidence_type": "behavioral_verification",
                "description": "Generated Go test passed.",
                "source_id": None,
                "source_url": None,
                "applicable_version": "1.27.3",
                "observed_at": "2026-12-06T20:00:00Z",
            },
        ],
        "behavioral_verifications": [
            {
                "verification_id": "go-generated-smoke-v1",
                "fixture_id": "go-generated-integer-addition-v1",
                "execution_method": "generated go test fixture",
                "status": "passed",
            }
        ],
        "findings": [
            {
                "claim": (
                    "This toolchain compiled and ran the generated arithmetic test."
                ),
                "evidence_type": "behavioral_verification",
                "evidence_ids": ["go-generated-smoke-v1"],
                "applicable_version": "1.27.3",
            }
        ],
        "conflict_details": [],
    }

    report = reconcile_discovery(go_model, discovery)

    assert len(report.added_evidence) == 2
    assert report.added_evidence[0].toolchain_version == "1.27.3"
    assert report.added_evidence[0].applicable_version is None
    assert report.candidate_claims[0].evidence_type.value == "behavioral_verification"
    assert report.requires_human_review is True
    assert len(go_model.entities) == 106

    updated = append_approved_evidence(go_model, report)
    assert len(updated.evidence) == len(go_model.evidence) + 2
    assert len(updated.entities) == len(go_model.entities)


def test_reconciliation_rejects_mismatched_language(
    go_model: LanguageKnowledge,
) -> None:
    with pytest.raises(InvalidInputError, match="does not match"):
        reconcile_discovery(
            go_model,
            {"discovery_id": "fixture", "language": {"language_id": "python"}},
        )


def test_package_api_entities_are_queryable_and_version_changes_are_traced(
    go_model: LanguageKnowledge,
) -> None:
    packages = go_model.entities_of_kind(EntityKind.LIBRARY_PACKAGE)

    assert any(item.entity_id == "stdlib-json-v2" for item in packages)
    assert go_model.relationships_for("feature-generics")
    assert go_model.evidence_for_entity("feature-generics")
    assert go_model.changes_between("go1.18", "go1.27")
    with pytest.raises(InvalidInputError, match="must precede"):
        go_model.changes_between("go1.27", "go1.18")


# FEATURE-054: the absent version state.


def _with_states(
    model: LanguageKnowledge, entity_id: str, states: dict[str, tuple[str, list[str]]]
) -> dict[str, object]:
    document = _document(model)
    entity = next(
        item
        for item in cast(list[dict[str, object]], document["entities"])
        if item["entity_id"] == entity_id
    )
    entity["versions"] = [
        {"version_id": version, "state": state, "evidence_refs": refs, "notes": None}
        for version, (state, refs) in states.items()
    ]
    refs = {ref for _, ref_list in states.values() for ref in ref_list}
    entity["evidence_refs"] = sorted(
        set(cast(list[str], entity["evidence_refs"])) | refs
    )
    return document


def test_absent_before_introduction_validates(go_model: LanguageKnowledge) -> None:
    document = _with_states(
        go_model,
        "feature-generic-methods",
        {
            "go1.18": ("absent", ["go-spec-118"]),
            "go1.23": ("absent", ["go-spec-123"]),
            "go1.26": ("absent", ["go-spec-126"]),
            "go1.27": ("introduced", ["go-spec-127"]),
        },
    )
    validate_knowledge_document(document)
    model = LanguageKnowledge.from_dict(document)
    states = dict(
        (entity.entity_id, state) for entity, state in model.entities_at("go1.18")
    )
    assert states["feature-generic-methods"] == VersionState.ABSENT


def test_absent_before_available_between_snapshots_validates(
    go_model: LanguageKnowledge,
) -> None:
    # cmp arrived in go1.21, between the go1.18 and go1.23 snapshots.
    document = _with_states(
        go_model,
        "stdlib-cmp",
        {
            "go1.18": ("absent", ["go-source-118"]),
            "go1.23": ("available", ["go-source-123"]),
            "go1.26": ("available", ["go-source-126"]),
            "go1.27": ("available", ["go-stdlib-127"]),
        },
    )
    validate_knowledge_document(document)


@pytest.mark.parametrize("earlier", ["available", "introduced", "removed"])
def test_absent_after_existence_or_removal_is_refused(
    go_model: LanguageKnowledge, earlier: str
) -> None:
    document = _with_states(
        go_model,
        "stdlib-cmp",
        {
            "go1.18": ("introduced", ["go-source-118"]),
            "go1.23": (earlier, ["go-source-123"]),
            "go1.26": ("absent", ["go-source-126"]),
            "go1.27": ("absent", ["go-stdlib-127"]),
        },
    )
    with pytest.raises(ConfigurationError, match="is absent in go1.26 after it exists"):
        validate_knowledge_document(document)


def test_absent_requires_evidence(go_model: LanguageKnowledge) -> None:
    document = _with_states(
        go_model,
        "stdlib-cmp",
        {
            "go1.18": ("absent", []),
            "go1.23": ("available", ["go-source-123"]),
            "go1.26": ("available", ["go-source-126"]),
            "go1.27": ("available", ["go-stdlib-127"]),
        },
    )
    with pytest.raises(
        ConfigurationError, match="absent state for go1.18 cites no evidence"
    ):
        validate_knowledge_document(document)


def test_missing_row_is_still_unknown(go_model: LanguageKnowledge) -> None:
    document = _with_states(
        go_model,
        "stdlib-cmp",
        {"go1.27": ("available", ["go-stdlib-127"])},
    )
    model = LanguageKnowledge.from_dict(document)
    states = dict(
        (entity.entity_id, state) for entity, state in model.entities_at("go1.18")
    )
    assert states["stdlib-cmp"] == VersionState.UNKNOWN
