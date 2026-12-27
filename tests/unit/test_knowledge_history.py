"""Version history and changes in the Go knowledge model (FEATURE-032)."""

from __future__ import annotations

from pathlib import Path

import pytest

from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.knowledge.models import (
    ChangeType,
    EvidenceType,
    LanguageKnowledge,
    VersionState,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore

HISTORICAL = {"go1.18": "118", "go1.23": "123", "go1.26": "126"}
NEW_CHANGES = {
    "change-go126-generic-self-reference": ("type-constraint", "go1.26"),
    "change-go126-go-command": ("tool-go", "go1.26"),
    "change-go127-struct-literal-keys": ("type-struct", "go1.27"),
    "change-go127-function-type-inference": ("feature-generics", "go1.27"),
    "change-go127-go-command": ("tool-go", "go1.27"),
    "change-go127-go-test": ("tool-go-test", "go1.27"),
    "change-go127-gofmt": ("tool-gofmt", "go1.27"),
    "change-go127-go-vet": ("tool-go-vet", "go1.27"),
}


@pytest.fixture(scope="module")
def knowledge() -> LanguageKnowledge:
    return JsonKnowledgeStore().get("go")


def test_ac1_historical_states_cite_that_versions_sources(
    knowledge: LanguageKnowledge,
) -> None:
    evidence = {item.evidence_id: item for item in knowledge.evidence}
    for version, short in HISTORICAL.items():
        spec = evidence[f"go-spec-{short}"]
        source = evidence[f"go-source-{short}"]
        assert spec.source_type == EvidenceType.OFFICIAL_SPECIFICATION
        assert source.source_type == EvidenceType.OFFICIAL_DOCUMENTATION
        for item in (spec, source):
            assert item.applicable_version == version
            assert item.retrieved_at is not None
            assert item.source_url is not None
            assert item.source_url.startswith("https://github.com/golang/go/")
        assert spec.content_hash is not None
        for entity in knowledge.entities:
            state = next(s for s in entity.versions if s.version_id == version)
            # No state is left unknown: an absent one says why and cites the
            # source that shows the absence (FEATURE-054).
            assert state.state != VersionState.UNKNOWN, (entity.entity_id, version)
            if state.state == VersionState.ABSENT:
                assert state.notes, (entity.entity_id, version)
            # Standard-library members cite the api files at the tag (Q-089).
            assert {
                f"go-spec-{short}",
                f"go-source-{short}",
                f"go-api-{short}",
            } & set(state.evidence_refs), (entity.entity_id, version)
            assert set(state.evidence_refs) <= set(entity.evidence_refs)


def test_ac1_only_later_additions_are_absent(knowledge: LanguageKnowledge) -> None:
    unknown = {
        version: {
            entity.entity_id
            for entity in knowledge.entities
            for state in entity.versions
            if state.version_id == version and state.state == VersionState.ABSENT
        }
        for version in HISTORICAL
    }
    # Standard-library members added after a modeled version (FEATURE-041).
    later_members = {
        version: {
            entity_id for entity_id in unknown[version] if entity_id.startswith("api-")
        }
        for version in HISTORICAL
    }
    assert later_members == {
        "go1.18": {
            "api-cmp-compare",
            "api-cmp-less",
            "api-cmp-or",
            "api-cmp-ordered",
            "api-iter-seq",
            "api-iter-seq2",
            "api-maps-keys",
            "api-maps-values",
            "api-slices-all",
            "api-slices-index",
            "api-slices-sortfunc",
            "api-slices-sorted",
        },
        "go1.23": set(),
        "go1.26": set(),
    }
    unknown = {
        version: ids - later_members[version] for version, ids in unknown.items()
    }
    assert unknown == {
        "go1.18": {
            "feature-generic-methods",
            "feature-range-over-functions",
            "feature-new-initializer",
            "stdlib-slices",
            "stdlib-iter",
            "stdlib-json-v2",
            # Added in Go 1.21 (metadata 1.4.0); 1.21 is not modeled.
            "stdlib-maps",
            "stdlib-cmp",
        },
        "go1.23": {
            "feature-generic-methods",
            "feature-new-initializer",
            "stdlib-json-v2",
        },
        "go1.26": {"feature-generic-methods"},
    }


def test_ac2_changes_are_recorded_in_release_order(
    knowledge: LanguageKnowledge,
) -> None:
    changes = {item.change_id: item for item in knowledge.changes}
    for change_id, (entity_id, target) in NEW_CHANGES.items():
        change = changes[change_id]
        assert (change.affected_entity, change.target_version) == (entity_id, target)
        assert "go-release-" + target.replace("go1.", "1") in change.evidence_refs
        if entity_id.startswith("tool-"):
            assert change.change_type == ChangeType.BEHAVIOR_CHANGED
    order = [item.version_id for item in knowledge.versions]
    targets = [order.index(item.target_version) for item in knowledge.changes]
    assert targets == sorted(targets)


def test_ac3_version_states_record_availability_not_change(
    tmp_path: Path, knowledge: LanguageKnowledge
) -> None:
    # A "changed" state would invalidate curricula approved against
    # "available"; changes live in the changes list instead.
    assert all(
        state.state != VersionState.CHANGED
        for entity in knowledge.entities
        for state in entity.versions
    )
    initialize_environment(tmp_path)
    store = LocalCurriculumStore(LocalEnvironment(tmp_path))
    for curriculum in store.list():
        assert store.validate(curriculum, current_model=True).errors == ()


def test_ac4_scope_metadata_and_references(knowledge: LanguageKnowledge) -> None:
    # History arrived in 1.2.0; later metadata versions keep it.
    version = knowledge.language.metadata_version.split(".")
    assert tuple(int(part) for part in version) >= (1, 2, 0)
    notes = {item.area_id: item.notes for item in knowledge.scope.areas}
    assert "deprecate or remove no modeled entity" in notes["version_history"]
    assert "1.22" in notes["version_history"]
    json_v2 = next(e for e in knowledge.entities if e.entity_id == "stdlib-json-v2")
    states = {state.version_id: state.state for state in json_v2.versions}
    assert states["go1.26"] == VersionState.EXPERIMENTAL
    # The specification has no "Declarations" anchor in any version.
    assert all(
        not (entity.grammar_reference or "").endswith("#Declarations")
        for entity in knowledge.entities
    )
