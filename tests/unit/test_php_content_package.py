"""The in-repository PHP content package, layer 1 (FEATURE-045, WORK-025)."""

from __future__ import annotations

import json
from pathlib import Path

from open_apprentice.cli import main
from open_apprentice.content import install_package, validate_package
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.knowledge.models import LanguageKnowledge
from open_apprentice.knowledge.store import JsonKnowledgeStore

PACKAGE = Path(__file__).resolve().parents[2] / "content-packages" / "php"
SNAPSHOTS = ("8.0", "8.1", "8.2", "8.3", "8.4", "8.5")

EXPECTED_ENTITIES = frozenset(
    {
        # Types and values
        "type-scalar",
        "type-null",
        "type-array",
        "type-object",
        "type-mixed",
        "type-never",
        "type-void",
        "type-nullable",
        "type-union",
        "type-intersection",
        "type-dnf",
        "semantic-type-juggling",
        "feature-strict-types",
        "semantic-numeric-strings",
        "semantic-integer-float-limits",
        "feature-typed-class-constants",
        # Variables, expressions, control flow, arrays, strings
        "semantic-variable-scope",
        "feature-references",
        "semantic-copy-on-write",
        "feature-static-variables",
        "semantic-equality-identity",
        "syntax-spaceship",
        "syntax-null-coalescing",
        "syntax-nullsafe",
        "feature-match",
        "syntax-pipe-operator",
        "syntax-spread-unpacking",
        "syntax-destructuring",
        "semantic-foreach-by-reference",
        "semantic-array-key-coercion",
        "feature-string-interpolation",
        "syntax-heredoc-nowdoc",
        "concept-bytes-vs-multibyte",
        # Functions, classes and objects
        "feature-named-arguments",
        "feature-default-variadic-parameters",
        "feature-closures",
        "feature-arrow-functions",
        "syntax-first-class-callable",
        "semantic-closure-binding",
        "feature-constructor-promotion",
        "semantic-visibility",
        "feature-asymmetric-visibility",
        "feature-property-hooks",
        "feature-readonly",
        "semantic-late-static-binding",
        "feature-abstract-final",
        "feature-interfaces",
        "feature-traits",
        "feature-enums",
        "feature-magic-methods",
        "semantic-clone-and-compare",
        "feature-new-in-initializers",
        "feature-override-attribute",
        "feature-anonymous-classes",
        # Errors, generators, fibers, attributes, namespaces, execution model
        "type-throwable-hierarchy",
        "feature-exceptions",
        "semantic-engine-errors-in-8-0",
        "feature-generators",
        "type-iterator-interfaces",
        "feature-fibers",
        "feature-attributes",
        "feature-namespaces",
        "feature-include-require",
        "concept-sapi",
        "concept-reference-counting-gc",
    }
)

UNSTARTED_AREAS = (
    "standard_library",
    "apis",
    "toolchains",
    "examples",
    "behavioral_verification",
)


def _document() -> dict[str, object]:
    value = json.loads((PACKAGE / "knowledge" / "php.json").read_text("utf-8"))
    assert isinstance(value, dict)
    return value


def _model() -> LanguageKnowledge:
    return LanguageKnowledge.from_dict(_document())


def _evidence_urls() -> dict[str, str]:
    return {item.evidence_id: item.source_url for item in _model().evidence}


# AC-1


def test_ac1_package_validates() -> None:
    package = validate_package(PACKAGE)

    assert package.label == "php-content@0.1.0"
    assert {item.kind for item in package.files} == {"knowledge"}


def test_ac1_cli_validate_passes() -> None:
    assert main(["content", "validate", str(PACKAGE)]) == 0


# AC-2


def test_ac2_php_loads_beside_go(tmp_path: Path) -> None:
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    install_package(environment, PACKAGE)

    store = JsonKnowledgeStore(environment)

    assert {"go", "php"} <= set(store.list_languages())
    assert store.get("php").language.name == "PHP"


def test_metadata_and_versions() -> None:
    model = _model()

    assert model.language.language_id == "php"
    assert tuple(item.version_id for item in model.versions) == SNAPSHOTS
    assert "8.5" in model.language.current_versions
    assert model.version("8.5").support_status == "current"
    for version in model.versions:
        assert "php-supported-versions" in version.documentation_refs


# AC-3


def test_ac3_every_entity_has_each_snapshot_once() -> None:
    for entity in _model().entities:
        assert tuple(item.version_id for item in entity.versions) == SNAPSHOTS, (
            entity.entity_id
        )
        for record in entity.versions:
            assert record.evidence_refs, (entity.entity_id, record.version_id)


def test_ac3_entities_cite_php_net() -> None:
    urls = _evidence_urls()
    for entity in _model().entities:
        refs = set(entity.evidence_refs)
        for record in entity.versions:
            refs.update(record.evidence_refs)
        assert refs, entity.entity_id
        for ref in refs:
            assert urls[ref].startswith("https://www.php.net/"), (entity.entity_id, ref)


def test_ac3_expected_entities_present() -> None:
    present = {entity.entity_id for entity in _model().entities}

    assert sorted(EXPECTED_ENTITIES - present) == []


def test_evidence_fields() -> None:
    for item in _document()["evidence"]:  # type: ignore[union-attr]
        assert item["source_type"] == "official_documentation"
        assert item["publisher"] == "The PHP Documentation Group"
        assert item["source_url"].startswith("https://www.php.net/")
        assert item["retrieved_at"]
        assert item["publication_date"] is None
        assert item["content_hash"] is None
        assert item["excerpt_reference"]
        assert item["verification_method"] == "Official source retrieved and inspected"
        assert item["verification_result"] == "passed"
        assert item["license"] == "CC-BY-3.0"


def test_scope_declares_unstarted_areas() -> None:
    areas = {area.area_id: area.status for area in _model().scope.areas}

    for area_id in UNSTARTED_AREAS:
        assert areas[area_id] == "not_started", area_id


def test_layer_1_has_no_relationships_or_examples() -> None:
    model = _model()

    assert model.relationships == ()
    assert model.examples == ()


# AC-4

LANDMARK_CHANGES = {
    ("feature-match", "8.0", "added"),
    ("feature-enums", "8.1", "added"),
    ("feature-fibers", "8.1", "added"),
    ("feature-readonly", "8.2", "modified"),
    ("feature-typed-class-constants", "8.3", "added"),
    ("feature-property-hooks", "8.4", "added"),
    ("syntax-pipe-operator", "8.5", "added"),
}


def test_ac4_changes_name_modeled_entities_and_versions() -> None:
    model = _model()
    entity_ids = {entity.entity_id for entity in model.entities}
    urls = _evidence_urls()

    assert model.changes
    for change in model.changes:
        assert change.affected_entity in entity_ids, change.change_id
        assert change.target_version in SNAPSHOTS, change.change_id
        assert change.previous_version is None, change.change_id
        assert change.evidence_refs, change.change_id
        for ref in change.evidence_refs:
            assert "/migration" in urls[ref], (change.change_id, ref)


def test_ac4_each_release_has_changes() -> None:
    targets = {change.target_version for change in _model().changes}

    assert targets == set(SNAPSHOTS)


def test_ac4_landmark_changes() -> None:
    triples = {
        (change.affected_entity, change.target_version, change.change_type)
        for change in _model().changes
    }

    assert sorted(LANDMARK_CHANGES - triples) == []


def test_ac4_introduced_states_match_added_changes() -> None:
    model = _model()
    added = {
        (change.affected_entity, change.target_version)
        for change in model.changes
        if change.change_type == "added"
    }
    introduced = {
        (entity.entity_id, record.version_id)
        for entity in model.entities
        for record in entity.versions
        if record.state == "introduced"
    }

    assert added == introduced
