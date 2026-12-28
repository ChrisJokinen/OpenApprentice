"""PHP engineering content: the security area (FEATURE-056)."""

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
COMPETENCY = "php-secure-development"
KNOWLEDGE_RECORD = ROOT / "docs" / "reviews" / "php-security-knowledge-0.12.0.md"
ASSESSMENT_RECORD = (
    ROOT / "docs" / "reviews" / "php-secure-development-assessments-0.12.0.md"
)
PHP_MANUAL = "https://www.php.net/manual/en/"
OWASP = "https://cheatsheetseries.owasp.org/"

DOCUMENTED = (
    "concept-sql-injection",
    "concept-untrusted-input",
    "concept-filesystem-security",
    "concept-production-error-reporting",
    "concept-session-security",
    "api-session-regenerate-id",
    "concept-file-uploads",
    "api-move-uploaded-file",
    "concept-keeping-current",
)
INFERRED = (
    "concept-csrf",
    "concept-authentication-throttling",
    "concept-contextual-output-encoding",
)
NEW = DOCUMENTED + INFERRED
WITH_EXAMPLE = {
    "api-session-regenerate-id",
    "api-move-uploaded-file",
    "concept-sql-injection",
    "concept-filesystem-security",
    "concept-untrusted-input",
    "concept-csrf",
    "concept-contextual-output-encoding",
}
WITHOUT_EXAMPLE = set(NEW) - WITH_EXAMPLE

# Words a generic review rubric must not contain: each names a planted flaw.
PLANT_KEYWORDS = (
    "' OR '1'='1",
    "../",
    "session_regenerate_id",
    "htmlspecialchars",
    "hash_equals",
    "display_errors",
    "move_uploaded_file",
    "csrf",
    "concatenat",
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


def test_security_entities_cited() -> None:
    entities = _entities()
    evidence = _evidence()
    for entity_id in NEW:
        entity = entities[entity_id]
        assert [row["version_id"] for row in entity["versions"]] == list(SNAPSHOTS)  # type: ignore[union-attr]
        if entity_id in DOCUMENTED:
            assert entity["assertion_status"] == "documented", entity_id
            for row in entity["versions"]:  # type: ignore[union-attr]
                urls = [
                    str(evidence[ref]["source_url"]) for ref in row["evidence_refs"]
                ]
                assert any(url.startswith(PHP_MANUAL) for url in urls), entity_id
        else:
            assert entity["assertion_status"] == "inferred", entity_id
            owasp = [
                evidence[ref]
                for ref in entity["evidence_refs"]  # type: ignore[union-attr]
                if str(evidence[ref]["source_url"]).startswith(OWASP)
            ]
            assert owasp, entity_id
            for item in owasp:
                assert item["source_type"] == "secondary_source"
                assert item["license"] == "CC-BY-SA-4.0"
                assert item["publisher"] == "OWASP Foundation"
                assert item["retrieved_at"] == "2026-12-28"


def test_security_examples() -> None:
    examples: dict[str, list[dict[str, object]]] = {}
    for item in _knowledge()["examples"]:
        examples.setdefault(str(item["related_entity"]), []).append(item)
    for entity_id in WITH_EXAMPLE:
        found = examples.get(entity_id, [])
        assert len(found) == 1, entity_id
        code = str(found[0]["code"])
        assert code.startswith("<?php\ndeclare(strict_types=1);"), entity_id
        assert "// Output:" in code, entity_id
        assert found[0]["verification_status"] == "passed", entity_id
    for entity_id in WITHOUT_EXAMPLE:
        assert entity_id not in examples, entity_id


def test_security_competency() -> None:
    competency = _competencies()[COMPETENCY]
    assert competency["name"] == "Secure PHP application development"
    assert competency["scope"] == "engineering"
    assert competency["category"] == "software_engineering"
    assert competency["engineering_area"] == "security"
    assert competency["language_id"] == "php"
    assert competency["language_versions"] == ["8.5"]
    assert competency["criticality"] == "high"
    assert competency["minimum_independence"] == "A1"
    assert competency["prerequisite_ids"] == [
        "php-security-primitives",
        "php-databases-with-pdo",
    ]
    assert competency["tags"] == ["security", "web"]
    assert len(competency["dimensions"]) == 6  # type: ignore[arg-type]
    assert _taxonomy()["taxonomy_version"] == "1.3.0"


def test_security_engineering_areas() -> None:
    document = taxonomy_document_from_dict(_taxonomy())
    areas = {
        item.competency_id: item.engineering_area for item in document.competencies
    }
    assert areas[COMPETENCY] == EngineeringArea.SECURITY
    assert areas["php-composer"] == EngineeringArea.MAINTENANCE
    assert areas["php-testing-and-static-analysis"] == EngineeringArea.TESTING
    assert uncovered_engineering_areas(document) == (
        EngineeringArea.DESIGN,
        EngineeringArea.IMPLEMENTATION,
        EngineeringArea.DEBUGGING,
        EngineeringArea.OPERATIONS,
        EngineeringArea.PROBLEM_SOLVING,
    )


def test_security_objectives_levels() -> None:
    mapped = set(_competencies()[COMPETENCY]["curriculum_objective_ids"])  # type: ignore[arg-type]
    objectives = {entity_id: _objective_of(entity_id) for entity_id in NEW}
    assert {str(item["objective_id"]) for item in objectives.values()} == mapped
    levels = {item["proficiency_level"] for item in objectives.values()}
    assert levels == {
        "foundation",
        "beginner",
        "intermediate",
        "advanced",
        "professional",
    }
    assert objectives["concept-untrusted-input"]["proficiency_level"] == "foundation"
    assert any(
        item["proficiency_level"] == "professional"
        and item["dimension"] == "design_and_engineering_judgment"
        for item in objectives.values()
    )


def test_security_owasp_objectives_marked_inferred() -> None:
    evidence = _evidence()
    for entity_id in INFERRED:
        reference = _objective_of(entity_id)["knowledge_refs"][0]  # type: ignore[index]
        assert reference["assertion_status"] == "inferred", entity_id
        assert any(
            str(evidence[item]["source_url"]).startswith(OWASP)
            for item in reference["evidence_ids"]
        ), entity_id


def _dimensions(document: dict[str, object]) -> set[str]:
    targets = document["plan"]["target_competencies"]  # type: ignore[index]
    assert [item["competency_id"] for item in targets] == [COMPETENCY]
    return set(targets[0]["dimensions"])


def test_security_assessments() -> None:
    practical = _assessment_document("php-secure-development-practical")
    review = _assessment_document("php-secure-development-review")
    for document in (practical, review):
        assessment = assessment_from_dict(document)
        assert assessment.lifecycle.value == "review_required"
        assert [item.method for item in assessment.plan.verification_requirements] == [
            "phpunit"
        ]
    practical_model = assessment_from_dict(practical)
    review_model = assessment_from_dict(review)
    assert AssessmentType.PRACTICAL_IMPLEMENTATION in practical_model.assessment_types
    assert _dimensions(practical) == {"implementation", "independence"}
    assert 75 <= practical_model.expected_duration_minutes <= 90  # type: ignore[operator]
    assert AssessmentType.CODE_REVIEW in review_model.assessment_types
    assert _dimensions(review) == {"understanding", "recognition", "troubleshooting"}
    assert 60 <= review_model.expected_duration_minutes <= 90  # type: ignore[operator]
    assert any(
        tuple(item.accepted_kinds) == (EvidenceKind.CODE_REVIEW_FINDING,)
        for item in review_model.plan.evidence_requirements
    )
    assert review_model.plan.pass_criteria.require_human_review
    assert ASSESSMENT_RECORD.name in str(review_model.plan.human_review_reason)
    assert any(
        "answer key" in item and "open" in item
        for item in review_model.plan.limitations
    )
    indicators = " ".join(
        indicator
        for criterion in review_model.plan.rubric
        for indicator in criterion.observable_indicators
    ).lower()
    for keyword in PLANT_KEYWORDS:
        assert keyword.lower() not in indicators, keyword


def _answer_key_rows() -> list[list[str]]:
    text = ASSESSMENT_RECORD.read_text("utf-8")
    section = text.split("## Answer key", 1)[1].split("\n## ", 1)[0]
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section.splitlines()
        if line.startswith("|")
    ]
    return [row for row in rows[2:] if row]


def test_security_review_key_covers_plants() -> None:
    rows = _answer_key_rows()
    review = _assessment_document("php-secure-development-review")
    code = " ".join(
        str(task["description"])
        for task in review["plan"]["tasks"]  # type: ignore[index]
    )
    plants = re.findall(r"// PLANT \d+", code)
    assert plants == [], "plant markers must not be shipped"
    assert len(rows) >= 8
    entities = _entities()
    for row in rows:
        entity_ids = re.findall(r"`([a-z0-9-]+)`", row[3])
        assert entity_ids, row
        assert all(item in entities for item in entity_ids), row


def test_security_review_records_exist() -> None:
    knowledge = KNOWLEDGE_RECORD.read_text("utf-8")
    assert "pending maintainer review" in knowledge
    for entity_id in NEW:
        assert entity_id in knowledge, entity_id
    assert "pending maintainer review" in ASSESSMENT_RECORD.read_text("utf-8")


def test_security_package() -> None:
    package = validate_package(PACKAGE)
    assert package.label == "php-content@0.12.0"
    manifest = json.loads((PACKAGE / "content-package.json").read_text("utf-8"))
    assert any("OWASP" in line for line in manifest["attribution"])
    _one("curricula", "php-8-5-curriculum")
    _one("curricula", "php-8-0-to-8-5-upgrade-curriculum")
    assert _one("taxonomies", "php-8-5-competencies").name.endswith("-1.3.0.json")
    assert len(list((PACKAGE / "curricula" / "snapshots").glob("*.json"))) == 1


def _answer_key_section() -> str:
    text = ASSESSMENT_RECORD.read_text("utf-8")
    return text.split("## Answer key", 1)[1].split("\n## ", 1)[0]


def test_final_review_key_credits_unplanted_login_findings() -> None:
    # The given login has no throttle and skips password_verify for an
    # unknown email; a learner who reports either is right.
    key = _answer_key_section()
    assert "concept-authentication-throttling" in key
    assert "unknown email" in key
    review = _assessment_document("php-secure-development-review")
    limitations = " ".join(review["plan"]["limitations"])  # type: ignore[index]
    assert "does not exercise login throttling" not in limitations


def test_final_review_delete_checks_the_owner() -> None:
    review = _assessment_document("php-secure-development-review")
    findings = review["plan"]["tasks"][0]["description"]  # type: ignore[index]
    assert "DELETE FROM comments WHERE id = ? AND user_id = ?" in findings


def test_final_review_key_fixes_match_the_manual() -> None:
    key = _answer_key_section()
    # The manual advises against deleting the old session at once.
    assert "session_regenerate_id(true)" not in key
    # basename('..') is '..', so it is no confinement check on its own.
    assert "basename($name) === $name" not in key


def test_final_practical_explanation_allows_emulated_prepares() -> None:
    practical = _assessment_document("php-secure-development-practical")
    rubric = practical["plan"]["rubric"]  # type: ignore[index]
    (explanation,) = [item for item in rubric if item["criterion_id"] == "explanation"]
    assert any("emulat" in item for item in explanation["observable_indicators"])
