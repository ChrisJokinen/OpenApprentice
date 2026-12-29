"""PHP content package layer 4b: language basics for beginners (FEATURE-050)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2] / "content-packages" / "php"
SCRATCH = "curricula/php-8-5-curriculum-0.5.1.json"
OLD_SCRATCH = "content-packages/php/curricula/php-8-5-curriculum-0.1.0.json"
SNAPSHOTS = ("8.0", "8.1", "8.2", "8.3", "8.4", "8.5")
BASICS = (
    "syntax-basic",
    "feature-variables",
    "feature-constants",
    "feature-output",
    "syntax-arithmetic-operators",
    "syntax-assignment-operators",
    "syntax-string-operators",
    "syntax-comparison-logical-operators",
    "syntax-ternary",
    "feature-if-else",
    "feature-switch",
    "feature-loops",
    "feature-function-declarations",
    "feature-class-declarations",
)
NAMED_CHANGES = {
    ("syntax-string-operators", "8.0"),
    ("syntax-ternary", "8.0"),
    ("syntax-arithmetic-operators", "8.0"),
    ("syntax-assignment-operators", "8.3"),
}
DIRECT_PREREQUISITES = {
    "semantic-foreach-by-reference": "feature-loops",
    "feature-match": "feature-switch",
    "feature-constructor-promotion": "feature-class-declarations",
    "semantic-visibility": "feature-class-declarations",
    "feature-named-arguments": "feature-function-declarations",
    "feature-default-variadic-parameters": "feature-function-declarations",
    "feature-closures": "feature-function-declarations",
    "semantic-equality-identity": "syntax-comparison-logical-operators",
    "syntax-null-coalescing": "syntax-ternary",
}


def _read(relative: str) -> dict[str, object]:
    path = PACKAGE / relative
    if not path.is_file():
        pytest.fail(f"{relative} is missing")
    return json.loads(path.read_text("utf-8"))  # type: ignore[no-any-return]


def _knowledge() -> dict[str, list[dict[str, object]]]:
    return _read("knowledge/php.json")  # type: ignore[return-value]


def _entities() -> dict[str, dict[str, object]]:
    return {str(item["entity_id"]): item for item in _knowledge()["entities"]}


def _evidence_urls() -> dict[str, str]:
    return {
        str(item["evidence_id"]): str(item["source_url"])
        for item in _knowledge()["evidence"]
    }


def _objectives() -> dict[str, dict[str, object]]:
    curriculum = _read(SCRATCH)
    return {
        str(item["objective_id"]): item
        for item in curriculum["objectives"]  # type: ignore[attr-defined]
    }


def test_l4b_basics_entities_exist() -> None:
    entities = _entities()

    assert [entity for entity in BASICS if entity not in entities] == []


def test_l4b_basics_cited_every_snapshot() -> None:
    entities = _entities()
    urls = _evidence_urls()

    for entity_id in BASICS:
        versions = entities[entity_id]["versions"]
        assert [v["version_id"] for v in versions] == list(SNAPSHOTS), entity_id  # type: ignore[attr-defined]
        for version in versions:  # type: ignore[attr-defined]
            assert version["state"] != "unknown", entity_id
            assert version["evidence_refs"], entity_id
            assert any(
                urls[ref].startswith("https://www.php.net/manual/en/")
                for ref in version["evidence_refs"]
            ), entity_id


def test_l4b_basics_have_one_example() -> None:
    examples = _knowledge()["examples"]

    for entity_id in BASICS:
        found = [item for item in examples if item["related_entity"] == entity_id]
        assert len(found) == 1, entity_id
        code = str(found[0]["code"])
        assert code.startswith("<?php\ndeclare(strict_types=1);"), entity_id
        assert "// Output:" in code, entity_id


def test_l4b_basics_changes_cite_migration_guides() -> None:
    urls = _evidence_urls()
    changes = [
        item for item in _knowledge()["changes"] if item["affected_entity"] in BASICS
    ]

    assert changes
    for change in changes:
        assert change["evidence_refs"], change
        assert all(
            "/migration8" in urls[ref]
            for ref in change["evidence_refs"]  # type: ignore[attr-defined]
        ), change


def test_l4b_named_changes_recorded() -> None:
    recorded = {
        (str(item["affected_entity"]), str(item["target_version"]))
        for item in _knowledge()["changes"]
    }

    assert NAMED_CHANGES - recorded == set()


def test_l4b_basics_related() -> None:
    joined = {
        str(item[key])
        for item in _knowledge()["relationships"]
        for key in ("source_id", "target_id")
    }

    assert [entity for entity in BASICS if entity not in joined] == []


def test_l4b_beginner_objectives() -> None:
    objectives = _objectives()
    curriculum = _read(SCRATCH)
    paths = {
        str(item["path_id"]): item["objective_ids"]
        for item in curriculum["learning_paths"]  # type: ignore[attr-defined]
    }

    for entity_id in BASICS:
        objective = objectives[f"objective-{entity_id}"]
        assert objective["proficiency_level"] == "beginner", entity_id
    assert objectives["objective-syntax-basic"]["prerequisites"] == []
    # FEATURE-056 adds foundation objectives, which precede every beginner
    # one; the first beginner objective is still the PHP tags.
    for path_id in ("path-php-8-5-all", "path-php-8-5-beginner"):
        beginner = [
            item
            for item in paths[path_id]  # type: ignore[attr-defined]
            if objectives[item]["proficiency_level"] != "foundation"
        ]
        assert beginner[0] == "objective-syntax-basic", path_id


def test_l4b_objective_ids_kept() -> None:
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not installed")
    shown = subprocess.run(
        [
            git,
            "show",
            f"19b6397:{OLD_SCRATCH}",
        ],
        cwd=PACKAGE,
        capture_output=True,
        text=True,
        check=False,
    )
    if shown.returncode != 0:
        pytest.skip("the 0.1.0 curriculum is not in this checkout's history")
    old = {item["objective_id"] for item in json.loads(shown.stdout)["objectives"]}

    assert old - set(_objectives()) == set()


def test_l4b_old_versions_removed() -> None:
    curricula = sorted(path.name for path in (PACKAGE / "curricula").glob("*.json"))
    taxonomies = sorted(path.name for path in (PACKAGE / "taxonomies").glob("*.json"))
    snapshots = list((PACKAGE / "curricula" / "snapshots").glob("*.json"))

    assert curricula == [
        "php-8-0-to-8-5-upgrade-curriculum-0.5.1.json",
        "php-8-5-curriculum-0.5.1.json",
    ]
    assert taxonomies == ["php-8-5-competencies-1.4.1.json"]
    assert len(snapshots) == 1


def test_l4b_direct_prerequisites() -> None:
    objectives = _objectives()

    missing = [
        (dependent, prerequisite)
        for dependent, prerequisite in DIRECT_PREREQUISITES.items()
        if f"objective-{prerequisite}"
        not in objectives[f"objective-{dependent}"]["prerequisites"]  # type: ignore[operator]
    ]
    assert missing == []


def test_final_increment_semantics_name_diagnostics() -> None:
    semantics = str(_entities()["syntax-assignment-operators"]["semantics"])

    assert "E_WARNING" in semantics
    assert "PHP 8.5" in semantics
    assert "E_DEPRECATED" in semantics


def test_final_float_to_int_deprecation_on_operators() -> None:
    recorded = {
        (str(item["affected_entity"]), str(item["target_version"]))
        for item in _knowledge()["changes"]
    }
    semantics = str(_entities()["syntax-arithmetic-operators"]["semantics"])

    assert ("syntax-arithmetic-operators", "8.1") in recorded
    assert "deprecated" in semantics


def test_final_more_direct_prerequisites() -> None:
    objectives = _objectives()
    pairs = {
        "feature-string-interpolation": "feature-variables",
        "feature-references": "feature-variables",
        "feature-strict-types": "feature-function-declarations",
    }

    missing = [
        (dependent, prerequisite)
        for dependent, prerequisite in pairs.items()
        if f"objective-{prerequisite}"
        not in objectives[f"objective-{dependent}"]["prerequisites"]  # type: ignore[operator]
    ]
    assert missing == []


def test_final_ternary_rule_is_exact() -> None:
    semantics = str(_entities()["syntax-ternary"]["semantics"])

    assert "a nested ternary needs parentheses" not in semantics
    assert "$a ? $b : $c ? $d : $e" in semantics


def test_final_new_chaining_wording() -> None:
    semantics = str(_entities()["feature-class-declarations"]["semantics"])

    assert "even an empty ()" in semantics


def test_copilot_61_ternary_change_record_is_exact() -> None:
    record = next(
        item
        for item in _knowledge()["changes"]
        if item["affected_entity"] == "syntax-ternary"
        and item["target_version"] == "8.0"
    )
    description = str(record["description"])
    semantics = str(_entities()["syntax-ternary"]["semantics"])

    assert "A nested ternary without explicit parentheses" not in description
    assert "middle operand" in description
    assert "$a ?: $b ? $c : $d" in description
    assert "$a ?: $b ? $c : $d" in semantics
    assert "middle operand" in semantics
