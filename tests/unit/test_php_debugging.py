"""PHP engineering content: the debugging area (FEATURE-057)."""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

from open_apprentice.assessment.models import (
    AssessmentType,
    EvidenceKind,
    assessment_from_dict,
)
from open_apprentice.competency.models import EngineeringArea
from open_apprentice.competency.taxonomy import (
    taxonomy_document_from_dict,
    uncovered_engineering_areas,
)
from open_apprentice.content import validate_package

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "content-packages" / "php"
SNAPSHOTS = ("8.0", "8.1", "8.2", "8.3", "8.4", "8.5")
COMPETENCY = "php-debugging"
KNOWLEDGE_RECORD = ROOT / "docs" / "reviews" / "php-debugging-knowledge-0.13.0.md"
ASSESSMENT_RECORD = ROOT / "docs" / "reviews" / "php-debugging-assessments-0.13.0.md"
PHP_MANUAL = "https://www.php.net/manual/en/"
XDEBUG_ORG = "https://xdebug.org/"
EXAMPLE_RUNS = "plugins/php/tests/test_php_example_runs.py"
XDEBUG_RUNS = "plugins/php/tests/test_php_xdebug_runs.py"
XDEBUG_NOTE = (
    "Xdebug 3.5 supports PHP 8.2 to 8.5; earlier Xdebug releases are not modeled."
)

MANUAL = (
    "api-debug-backtrace",
    "semantic-exception-chaining",
    "concept-reading-stack-traces",
    "api-var-dump",
    "api-var-export",
    "api-print-r",
    "api-error-log",
    "api-assert",
    "api-register-shutdown-function",
    "api-error-get-last",
    "api-set-exception-handler",
    "syntax-error-control-operator",
    "semantic-error-reporting-levels",
    "tool-phpdbg",
)
XDEBUG = (
    "tool-xdebug",
    "concept-xdebug-modes",
    "concept-xdebug-develop-mode",
    "api-xdebug-info",
    "concept-xdebug-step-debugging",
)
NEW = MANUAL + XDEBUG
XDEBUG_EXAMPLES = {
    "concept-xdebug-modes",
    "concept-xdebug-develop-mode",
    "api-xdebug-info",
}
WITHOUT_EXAMPLE = {"tool-phpdbg", "tool-xdebug", "concept-xdebug-step-debugging"}
MANUAL_EXAMPLES = set(MANUAL) - WITHOUT_EXAMPLE

# Words a generic review rubric must not contain: each names a planted
# hidden failure. One per plant, filled in with the review project.
PLANT_KEYWORDS: tuple[str, ...] = (
    "getPrevious",
    "@file",
    "Throwable",
    "error_get_last",
    "exit(0)",
    "E_WARNING",
    "zend.assertions",
    "print_r",
)


def _one(folder: str, prefix: str) -> Path:
    found = sorted((PACKAGE / folder).glob(f"{prefix}-[0-9]*.json"))
    assert len(found) == 1, (folder, prefix, found)
    return found[0]


@cache
def _knowledge() -> dict[str, list[dict[str, object]]]:
    return json.loads((PACKAGE / "knowledge" / "php.json").read_text("utf-8"))


def _entities() -> dict[str, dict[str, object]]:
    return {item["entity_id"]: item for item in _knowledge()["entities"]}  # type: ignore[misc]


def _evidence() -> dict[str, dict[str, object]]:
    return {item["evidence_id"]: item for item in _knowledge()["evidence"]}  # type: ignore[misc]


@cache
def _taxonomy() -> dict[str, object]:
    return json.loads(_one("taxonomies", "php-8-5-competencies").read_text("utf-8"))


def _competencies() -> dict[str, dict[str, object]]:
    return {
        item["competency_id"]: item
        for item in _taxonomy()["competencies"]  # type: ignore[attr-defined]
    }


@cache
def _curriculum() -> dict[str, object]:
    return json.loads(_one("curricula", "php-8-5-curriculum").read_text("utf-8"))


def _objective_of(entity_id: str) -> dict[str, object]:
    found = [
        item
        for item in _curriculum()["objectives"]  # type: ignore[attr-defined]
        if item["knowledge_refs"][0]["entity_id"] == entity_id
    ]
    assert len(found) == 1, entity_id
    return found[0]  # type: ignore[no-any-return]


def _assessment_document(assessment_id: str) -> dict[str, object]:
    path = PACKAGE / "assessments" / f"{assessment_id}-1.0.0.json"
    return json.loads(path.read_text("utf-8"))  # type: ignore[no-any-return]


def _urls(refs: object) -> list[str]:
    evidence = _evidence()
    return [str(evidence[ref]["source_url"]) for ref in refs]  # type: ignore[attr-defined]


def test_debugging_entities_cited() -> None:
    entities = _entities()
    for entity_id in NEW:
        entity = entities[entity_id]
        versions = entity["versions"]
        assert [row["version_id"] for row in versions] == list(SNAPSHOTS), entity_id  # type: ignore[attr-defined]
        if entity_id in MANUAL:
            assert entity["assertion_status"] == "documented", entity_id
            for row in versions:  # type: ignore[attr-defined]
                assert any(
                    url.startswith(PHP_MANUAL) for url in _urls(row["evidence_refs"])
                ), entity_id
            continue
        for row in versions:  # type: ignore[attr-defined]
            if row["version_id"] in ("8.0", "8.1"):
                assert row["state"] == "unknown", entity_id
                assert row["notes"] == XDEBUG_NOTE, entity_id
            else:
                assert row["state"] == "available", entity_id
    step = entities["concept-xdebug-step-debugging"]
    assert step["assertion_status"] == "documented"
    urls = _urls(step["evidence_refs"])
    assert urls and all(url.startswith(XDEBUG_ORG) for url in urls)


def test_debugging_xdebug_evidence() -> None:
    evidence = _evidence()
    entities = _entities()
    xdebug_org = [
        item
        for item in evidence.values()
        if str(item["source_url"]).startswith(XDEBUG_ORG)
    ]
    assert xdebug_org
    for item in xdebug_org:
        assert item["license"] is None, item["evidence_id"]
        assert item["source_type"] == "official_documentation", item["evidence_id"]
        assert item["retrieved_at"] == "2026-12-28", item["evidence_id"]
    for entity_id in XDEBUG:
        if entity_id == "concept-xdebug-step-debugging":
            continue
        observed = [
            evidence[ref]
            for ref in entities[entity_id]["evidence_refs"]  # type: ignore[attr-defined]
            if evidence[ref]["source_type"] == "toolchain_observation"
        ]
        assert observed, entity_id
        for item in observed:
            assert item["toolchain_version"] == "Xdebug 3.5.3 on PHP 8.5.14"
            assert item["license"] == "CC-BY-4.0"
            assert "sha256:" in str(item["verification_method"])
    manifest = json.loads((PACKAGE / "content-package.json").read_text("utf-8"))
    assert any("Derick Rethans" in line for line in manifest["attribution"])


def test_debugging_examples() -> None:
    examples: dict[str, list[dict[str, object]]] = {}
    for item in _knowledge()["examples"]:
        examples.setdefault(str(item["related_entity"]), []).append(item)
    for entity_id in MANUAL_EXAMPLES | XDEBUG_EXAMPLES:
        found = examples.get(entity_id, [])
        assert len(found) == 1, entity_id
        code = str(found[0]["code"])
        assert code.startswith("<?php\ndeclare(strict_types=1);"), entity_id
        assert "// Output:" in code, entity_id
        assert found[0]["verification_status"] == "passed", entity_id
        expected = XDEBUG_RUNS if entity_id in XDEBUG_EXAMPLES else EXAMPLE_RUNS
        assert found[0]["test_reference"] == expected, entity_id
    for entity_id in WITHOUT_EXAMPLE:
        assert entity_id not in examples, entity_id


def test_debugging_competency() -> None:
    competency = _competencies()[COMPETENCY]
    assert competency["name"] == "Debugging PHP applications"
    assert competency["scope"] == "engineering"
    assert competency["category"] == "software_engineering"
    assert competency["engineering_area"] == "debugging"
    assert competency["language_id"] == "php"
    assert competency["language_versions"] == ["8.5"]
    assert competency["criticality"] == "high"
    assert competency["minimum_independence"] == "A1"
    assert competency["prerequisite_ids"] == [
        "php-errors-and-exceptions",
        "php-testing-and-static-analysis",
    ]
    assert competency["tags"] == ["debugging"]
    assert len(competency["dimensions"]) == 6  # type: ignore[arg-type]
    assert _taxonomy()["taxonomy_version"] == "1.4.1"


def test_debugging_engineering_areas() -> None:
    document = taxonomy_document_from_dict(_taxonomy())
    areas = {
        item.competency_id: item.engineering_area for item in document.competencies
    }
    assert areas[COMPETENCY] == EngineeringArea.DEBUGGING
    assert areas["php-secure-development"] == EngineeringArea.SECURITY
    assert uncovered_engineering_areas(document) == (
        EngineeringArea.DESIGN,
        EngineeringArea.IMPLEMENTATION,
        EngineeringArea.OPERATIONS,
        EngineeringArea.PROBLEM_SOLVING,
    )


def test_debugging_objectives_levels() -> None:
    mapped = set(_competencies()[COMPETENCY]["curriculum_objective_ids"])  # type: ignore[arg-type]
    objectives = {entity_id: _objective_of(entity_id) for entity_id in NEW}
    assert {str(item["objective_id"]) for item in objectives.values()} == mapped
    levels = {item["proficiency_level"] for item in objectives.values()}
    assert levels == {"beginner", "intermediate", "advanced", "professional"}
    for entity_id in ("api-var-dump", "concept-reading-stack-traces"):
        assert objectives[entity_id]["proficiency_level"] == "beginner", entity_id
    for entity_id in ("tool-phpdbg", *XDEBUG):
        assert objectives[entity_id]["proficiency_level"] in (
            "intermediate",
            "advanced",
        ), entity_id
    assert any(
        item["proficiency_level"] == "professional"
        and item["dimension"] == "troubleshooting_and_debugging"
        for item in objectives.values()
    )
    paths = {
        item["path_id"]: item
        for item in _curriculum()["learning_paths"]  # type: ignore[attr-defined]
    }
    path = paths["path-php-8-5-debugging"]
    # A specialization path is its seeds plus their prerequisite closure.
    assert mapped <= set(path["objective_ids"])


def _dimensions(document: dict[str, object]) -> set[str]:
    targets = document["plan"]["target_competencies"]  # type: ignore[index]
    assert [item["competency_id"] for item in targets] == [COMPETENCY]
    return set(targets[0]["dimensions"])


def _limitations(document: dict[str, object]) -> str:
    return " ".join(document["plan"]["limitations"]).lower()  # type: ignore[index]


def test_debugging_assessments() -> None:
    practical = _assessment_document("php-debugging-practical")
    review = _assessment_document("php-debugging-review")
    for document in (practical, review):
        assessment = assessment_from_dict(document)
        assert assessment.lifecycle.value == "review_required"
        assert [item.method for item in assessment.plan.verification_requirements] == [
            "phpunit"
        ]
        assert 75 <= assessment.expected_duration_minutes <= 90  # type: ignore[operator]
        evidence_ids = {
            item.requirement_id for item in assessment.plan.evidence_requirements
        }
        assert {"given-run", "test-run"} <= evidence_ids
        limitations = _limitations(document)
        assert "given-run" in limitations
        assert "explanation" in limitations
        assert "xdebug" in limitations and "phpdbg" in limitations
    practical_model = assessment_from_dict(practical)
    review_model = assessment_from_dict(review)
    assert practical_model.assessment_types[:2] == (
        AssessmentType.DEBUGGING,
        AssessmentType.INDEPENDENT_CHALLENGE,
    )
    assert _dimensions(practical) == {"troubleshooting", "independence"}
    assert not practical_model.plan.pass_criteria.require_human_review
    assert AssessmentType.CODE_REVIEW in review_model.assessment_types
    assert _dimensions(review) == {"understanding", "recognition", "troubleshooting"}
    assert any(
        tuple(item.accepted_kinds) == (EvidenceKind.CODE_REVIEW_FINDING,)
        for item in review_model.plan.evidence_requirements
    )
    assert review_model.plan.pass_criteria.require_human_review
    assert ASSESSMENT_RECORD.name in str(review_model.plan.human_review_reason)
    assert "answer key" in _limitations(review) and "open" in _limitations(review)
    indicators = " ".join(
        indicator
        for criterion in review_model.plan.rubric
        for indicator in criterion.observable_indicators
    ).lower()
    assert PLANT_KEYWORDS, "one keyword per plant"
    for keyword in PLANT_KEYWORDS:
        assert keyword.lower() not in indicators, keyword
    for document in (practical, review):
        code = " ".join(
            str(task["description"])
            for task in document["plan"]["tasks"]  # type: ignore[index]
        )
        assert re.findall(r"// PLANT \d+", code) == []


def _key_rows(heading: str) -> list[list[str]]:
    text = ASSESSMENT_RECORD.read_text("utf-8")
    section = text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section.splitlines()
        if line.startswith("|")
    ]
    return [row for row in rows[2:] if row]


def test_debugging_review_key_covers_plants() -> None:
    entities = _entities()
    for heading, minimum in (("Practical answer key", 1), ("Review answer key", 8)):
        rows = _key_rows(heading)
        assert len(rows) >= minimum, heading
        for row in rows:
            entity_ids = re.findall(r"`([a-z0-9-]+)`", row[3])
            assert entity_ids, row
            assert all(item in entities for item in entity_ids), row
    assert len(_key_rows("Review answer key")) == len(PLANT_KEYWORDS)


def test_debugging_practical_symptom_patch_recorded() -> None:
    # One patch at each project line the given trace names; both must fail
    # the given suite.
    text = ASSESSMENT_RECORD.read_text("utf-8")
    lines = [line for line in text.splitlines() if line.startswith("Symptom patch")]
    assert len(lines) == 2
    assert all("given suite failed" in line for line in lines)
    assert "src/Ledger.php:21" in lines[0]
    assert "src/BankImport.php:17" in lines[1]


def test_debugging_partial_deprecations_keep_a_changed_state() -> None:
    # assert() and the error levels are not deprecated; only parts of them
    # are, which earlier entities record as a changed state.
    entities = _entities()
    for entity_id in NEW:
        states = {
            str(row["state"])
            for row in entities[entity_id]["versions"]  # type: ignore[union-attr]
        }
        assert "deprecated" not in states, entity_id


def test_debugging_changes_cite_the_guide_they_name() -> None:
    changes = [
        item for item in _knowledge()["changes"] if item["affected_entity"] in NEW
    ]
    for change in changes:
        found = re.search(
            r"PHP (\d)\.(\d) migration guide", str(change["compatibility_impact"])
        )
        if found:
            guide = f"php-migration-{found[1]}{found[2]}-incompatible"
            assert guide in change["evidence_refs"], change["change_id"]  # type: ignore[operator]
    var_export_change = "change-php82-var-export-behavior-changed"
    (var_export,) = [item for item in changes if item["change_id"] == var_export_change]
    assert "php-migration-82-incompatible" in var_export["evidence_refs"]  # type: ignore[operator]


def test_debugging_review_records_exist() -> None:
    knowledge = KNOWLEDGE_RECORD.read_text("utf-8")
    assert "pending maintainer review" in knowledge
    for entity_id in NEW:
        assert entity_id in knowledge, entity_id
    assert "trust on first use" in knowledge
    assert "pending maintainer review" in ASSESSMENT_RECORD.read_text("utf-8")


def test_debugging_package() -> None:
    package = validate_package(PACKAGE)
    assert package.label == "php-content@0.13.1"
    _one("curricula", "php-8-5-curriculum")
    _one("curricula", "php-8-0-to-8-5-upgrade-curriculum")
    assert _one("taxonomies", "php-8-5-competencies").name.endswith("-1.4.1.json")
    assert len(list((PACKAGE / "curricula" / "snapshots").glob("*.json"))) == 1


# FEATURE-058: the 0.13.0 claim, true only without strict types. Observed in
# the pinned PHP 8.5.14 image: with declare(strict_types=1) the call prints
# the value and then throws TypeError, because print_r returns true.
OLD_PRINT_R_CLAIM = "error_log(print_r($value)) prints the value and logs 1."
OLD_PRINT_R_OUTCOME = "explain why error_log(print_r($x)) logs 1."


def _print_r_texts() -> dict[str, str]:
    entity = _entities()["api-print-r"]
    example = next(
        item
        for item in _knowledge()["examples"]
        if item["example_id"] == "example-api-print-r"
    )
    texts = {
        "semantics": str(entity["semantics"]),
        "example purpose": str(example["purpose"]),
    }
    for name in ("php-8-5-curriculum", "php-8-0-to-8-5-upgrade-curriculum"):
        curriculum = json.loads(_one("curricula", name).read_text("utf-8"))
        (objective,) = [
            item
            for item in curriculum["objectives"]
            if item["knowledge_refs"][0]["entity_id"] == "api-print-r"
        ]
        texts[name] = str(objective["outcome"])
    return texts


def test_print_r_logging_names_both_typing_modes() -> None:
    for where, text in _print_r_texts().items():
        assert "strict_types" in text, where
        assert "TypeError" in text, where
        assert re.search(r"\blogs? (?:\"1\"|1\b)", text), where
        assert OLD_PRINT_R_CLAIM not in text, where
        assert OLD_PRINT_R_OUTCOME not in text, where


def test_print_r_example_code_is_unchanged() -> None:
    (example,) = [
        item
        for item in _knowledge()["examples"]
        if item["example_id"] == "example-api-print-r"
    ]
    code = str(example["code"])
    assert code.startswith("<?php\ndeclare(strict_types=1);")
    assert "error_log" not in code


def test_package_description_names_the_correction() -> None:
    manifest = json.loads((PACKAGE / "content-package.json").read_text("utf-8"))
    description = manifest["description"]
    assert len(description) <= 2000
    assert "0.13.1" in description
    assert "print_r" in description
    # The knowledge model is unreviewed too: every PHP review record is pending.
    assert "Everything in it is pending maintainer review." in description
    assert "drafts pending maintainer review" not in description
