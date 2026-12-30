"""PHP engineering content: the operations area (FEATURE-059)."""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

import yaml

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
COMPETENCY = "php-operations"
KNOWLEDGE_RECORD = ROOT / "docs" / "reviews" / "php-operations-knowledge-0.14.0.md"
ASSESSMENT_RECORD = ROOT / "docs" / "reviews" / "php-operations-assessments-0.14.0.md"
PHP_MANUAL = "https://www.php.net/manual/en/"
COMPOSER_DOCS = "https://getcomposer.org/"
EXAMPLE_RUNS = "plugins/php/tests/test_php_example_runs.py"
FPM_RUNS = "plugins/php/tests/test_php_fpm_runs.py"
FPM_DIGEST = "sha256:5773ad51c021843cfb14c27c52b65ac090eb246ff49e46431379dee1b4cefe9c"

MANUAL = (
    "tool-php-fpm",
    "concept-fpm-process-manager",
    "concept-fpm-status-page",
    "concept-fpm-slow-log",
    "api-fastcgi-finish-request",
    "concept-opcache-production-settings",
    "feature-opcache-preloading",
    "concept-opcache-jit",
    "api-opcache-get-status",
    "api-opcache-invalidate",
    "semantic-memory-limit",
    "api-set-time-limit",
    "semantic-request-size-limits",
    "concept-php-ini-production-files",
    "api-pcntl-signal",
    "api-pcntl-async-signals",
)
COMPOSER = (
    "concept-composer-production-install",
    "concept-composer-autoloader-optimization",
    "concept-composer-platform-check",
)
NEW = MANUAL + COMPOSER
OBSERVED = (
    "tool-php-fpm",
    "concept-fpm-process-manager",
    "concept-fpm-status-page",
    "concept-fpm-slow-log",
    "concept-php-ini-production-files",
)
FPM_EXAMPLES = {
    "api-fastcgi-finish-request",
    "api-pcntl-signal",
    "api-pcntl-async-signals",
}
WITHOUT_EXAMPLE = {*OBSERVED, "feature-opcache-preloading"}
PINNED_EXAMPLES = set(NEW) - WITHOUT_EXAMPLE - FPM_EXAMPLES

# Words a generic review rubric must not contain: each names a planted
# problem. One per plant, filled in with the review project.
PLANT_KEYWORDS: tuple[str, ...] = (
    "start_servers",
    "display_errors",
    "validate_timestamps",
    "post_max_size",
    "memory_limit",
    "zend.assertions",
    "--no-dev",
    "ignore-platform",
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


def test_operations_entities_cited() -> None:
    entities = _entities()
    for entity_id in NEW:
        entity = entities[entity_id]
        versions = entity["versions"]
        assert [row["version_id"] for row in versions] == list(SNAPSHOTS), entity_id  # type: ignore[attr-defined]
        assert entity["assertion_status"] == "documented", entity_id
        prefix = PHP_MANUAL if entity_id in MANUAL else COMPOSER_DOCS
        for row in versions:  # type: ignore[attr-defined]
            assert any(url.startswith(prefix) for url in _urls(row["evidence_refs"])), (
                entity_id,
                row["version_id"],
            )


def test_operations_fpm_evidence() -> None:
    evidence = _evidence()
    entities = _entities()
    for entity_id in OBSERVED:
        observed = [
            evidence[ref]
            for ref in entities[entity_id]["evidence_refs"]  # type: ignore[attr-defined]
            if evidence[ref]["source_type"] == "toolchain_observation"
        ]
        assert observed, entity_id
        for item in observed:
            assert item["toolchain_version"] == "PHP-FPM 8.5.14"
            assert item["license"] == "CC-BY-4.0"
            assert FPM_DIGEST in str(item["verification_method"])


def test_memory_limit_startup_refusal_observed() -> None:
    entity = _entities()["semantic-memory-limit"]
    assert "php-fpm-image-8514" in entity["evidence_refs"]  # type: ignore[operator]
    assert "keeps the default, 128M" in str(entity["semantics"])


def test_final_review_facts() -> None:
    # FEATURE-059 final review: each fact as the page or the run states it.
    entities = _entities()
    process = str(entities["concept-fpm-process-manager"]["semantics"])
    assert "between pm.min_spare_servers and pm.max_spare_servers" in process
    assert "greater than pm.max_children" not in process
    memory = str(entities["semantic-memory-limit"]["semantics"])
    assert "memory_limit plus 1G" in memory
    invalidate = entities["api-opcache-invalidate"]
    assert "php-fpm-image-8514" in invalidate["evidence_refs"]  # type: ignore[operator]
    assert "(observed" in str(invalidate["semantics"])
    files = entities["concept-php-ini-production-files"]
    assert "PHP 8.4 and 8.5" in str(files["description"])
    states = {row["version_id"]: row["state"] for row in files["versions"]}  # type: ignore[union-attr]
    assert states["8.4"] == "changed"
    changes = {
        item["change_id"]: item
        for item in _knowledge()["changes"]  # type: ignore[union-attr]
    }
    assert changes["change-php83-php-fpm-modified"]["evidence_refs"] == [
        "php-manual-fpm-configuration"
    ]
    ini = changes["change-php84-php-ini-production-files-modified"]
    assert "php-migration-84-incompatible" in ini["evidence_refs"]
    assert "php-src-php-ini-production-830" in ini["evidence_refs"]


def test_records_cite_existing_fpm_tests() -> None:
    # Every FPM test a review record names must exist (PR #70 review).
    suite = (ROOT / "plugins" / "php" / "tests" / "test_php_fpm_runs.py").read_text(
        "utf-8"
    )
    defined = set(re.findall(r"^def (test_\w+)\(", suite, re.MULTILINE))
    assert re.search(r"`test_fpm_\w+`", KNOWLEDGE_RECORD.read_text("utf-8"))
    for record in (KNOWLEDGE_RECORD, ASSESSMENT_RECORD):
        cited = set(re.findall(r"`(test_fpm_\w+)`", record.read_text("utf-8")))
        assert cited <= defined, (record.name, sorted(cited - defined))


def test_operations_examples() -> None:
    examples: dict[str, list[dict[str, object]]] = {}
    for item in _knowledge()["examples"]:
        examples.setdefault(str(item["related_entity"]), []).append(item)
    for entity_id in PINNED_EXAMPLES | FPM_EXAMPLES:
        found = examples.get(entity_id, [])
        assert len(found) == 1, entity_id
        code = str(found[0]["code"])
        assert code.startswith("<?php\ndeclare(strict_types=1);"), entity_id
        assert "// Output:" in code, entity_id
        assert found[0]["verification_status"] == "passed", entity_id
        expected = FPM_RUNS if entity_id in FPM_EXAMPLES else EXAMPLE_RUNS
        assert found[0]["test_reference"] == expected, entity_id
    for entity_id in WITHOUT_EXAMPLE:
        assert entity_id not in examples, entity_id
    fpm = {
        str(item["related_entity"])
        for item in _knowledge()["examples"]
        if item["test_reference"] == FPM_RUNS
    }
    assert fpm == FPM_EXAMPLES


def test_operations_competency() -> None:
    competency = _competencies()[COMPETENCY]
    assert competency["name"] == "Operating PHP in production"
    assert competency["scope"] == "engineering"
    assert competency["category"] == "software_engineering"
    assert competency["engineering_area"] == "operations"
    assert competency["language_id"] == "php"
    assert competency["language_versions"] == ["8.5"]
    assert competency["criticality"] == "high"
    assert competency["minimum_independence"] == "A1"
    assert competency["prerequisite_ids"] == [
        "php-runtime-and-configuration",
        "php-composer",
    ]
    assert competency["tags"] == ["operations"]
    assert len(competency["dimensions"]) == 6  # type: ignore[arg-type]
    assert _taxonomy()["taxonomy_version"] == "1.5.0"


def test_operations_engineering_areas() -> None:
    document = taxonomy_document_from_dict(_taxonomy())
    areas = {
        item.competency_id: item.engineering_area for item in document.competencies
    }
    assert areas[COMPETENCY] == EngineeringArea.OPERATIONS
    assert uncovered_engineering_areas(document) == (
        EngineeringArea.DESIGN,
        EngineeringArea.IMPLEMENTATION,
        EngineeringArea.PROBLEM_SOLVING,
    )


def test_operations_objectives_levels() -> None:
    mapped = set(_competencies()[COMPETENCY]["curriculum_objective_ids"])  # type: ignore[arg-type]
    objectives = {entity_id: _objective_of(entity_id) for entity_id in NEW}
    assert {str(item["objective_id"]) for item in objectives.values()} == mapped
    levels = {item["proficiency_level"] for item in objectives.values()}
    assert levels == {"intermediate", "advanced", "professional"}
    assert any(
        item["proficiency_level"] == "professional"
        and item["dimension"] == "troubleshooting_and_debugging"
        for item in objectives.values()
    )
    paths = {
        item["path_id"]: item
        for item in _curriculum()["learning_paths"]  # type: ignore[attr-defined]
    }
    path = paths["path-php-8-5-operations"]
    # A specialization path is its seeds plus their prerequisite closure.
    assert mapped <= set(path["objective_ids"])


def test_operations_changes_cite_their_basis() -> None:
    # The amended rule (C-015): a migration guide that lists the change, or
    # the entity's own manual page whose changelog records it.
    entities = _entities()
    changes = [
        item for item in _knowledge()["changes"] if item["affected_entity"] in NEW
    ]
    for change in changes:
        refs = change["evidence_refs"]
        found = re.search(
            r"PHP (\d)\.(\d) migration guide", str(change["compatibility_impact"])
        )
        if found:
            guide = f"php-migration-{found[1]}{found[2]}-"
            assert any(
                str(ref).startswith(guide)
                for ref in refs  # type: ignore[attr-defined]
            ), change["change_id"]
            continue
        own = set(_urls(entities[str(change["affected_entity"])]["evidence_refs"]))
        assert own & set(_urls(refs)), change["change_id"]


def _dimensions(document: dict[str, object]) -> set[str]:
    targets = document["plan"]["target_competencies"]  # type: ignore[index]
    assert [item["competency_id"] for item in targets] == [COMPETENCY]
    return set(targets[0]["dimensions"])


def _limitations(document: dict[str, object]) -> str:
    return " ".join(document["plan"]["limitations"]).lower()  # type: ignore[index]


def test_operations_assessments() -> None:
    practical = _assessment_document("php-operations-practical")
    review = _assessment_document("php-operations-review")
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
        assert "php-fpm" in limitations
    practical_model = assessment_from_dict(practical)
    review_model = assessment_from_dict(review)
    assert practical_model.assessment_types[:2] == (
        AssessmentType.PRACTICAL_IMPLEMENTATION,
        AssessmentType.INDEPENDENT_CHALLENGE,
    )
    assert _dimensions(practical) == {"implementation", "independence"}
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
    assert len(PLANT_KEYWORDS) == 8, "one keyword per plant"
    for keyword in PLANT_KEYWORDS:
        assert keyword.lower() not in indicators, keyword
    for document in (practical, review):
        text = " ".join(
            str(task["description"])
            for task in document["plan"]["tasks"]  # type: ignore[index]
        )
        assert re.findall(r"[#;] PLANT \d+", text) == []


def _key_rows(heading: str) -> list[list[str]]:
    text = ASSESSMENT_RECORD.read_text("utf-8")
    section = text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section.splitlines()
        if line.startswith("|")
    ]
    return [row for row in rows[2:] if row]


def test_operations_review_key_covers_plants() -> None:
    entities = _entities()
    rows = _key_rows("Review answer key")
    assert len(rows) == len(PLANT_KEYWORDS) == 8
    for row in rows:
        assert re.search(r"`(www\.conf|php\.ini|deploy\.sh):\d+`", row[1]), row
        entity_ids = re.findall(r"`([a-z0-9-]+)`", row[3])
        assert entity_ids, row
        assert all(item in entities for item in entity_ids), row


def test_operations_practical_faults_recorded() -> None:
    # One fault solution per requirement, each ignoring it; each must fail
    # the given suite.
    text = ASSESSMENT_RECORD.read_text("utf-8")
    lines = [line for line in text.splitlines() if line.startswith("Fault run R")]
    assert [line.split(":", 1)[0] for line in lines] == [
        f"Fault run R{number}" for number in range(1, 7)
    ]
    assert all("given suite failed" in line for line in lines)


def test_operations_review_records_exist() -> None:
    knowledge = KNOWLEDGE_RECORD.read_text("utf-8")
    assert "pending maintainer review" in knowledge
    for entity_id in NEW:
        assert entity_id in knowledge, entity_id
    assert FPM_DIGEST in knowledge
    assert "pending maintainer review" in ASSESSMENT_RECORD.read_text("utf-8")


def test_operations_package() -> None:
    package = validate_package(PACKAGE)
    assert package.label == "php-content@0.14.0"
    _one("curricula", "php-8-5-curriculum")
    _one("curricula", "php-8-0-to-8-5-upgrade-curriculum")
    assert _one("taxonomies", "php-8-5-competencies").name.endswith("-1.5.0.json")
    assert len(list((PACKAGE / "curricula" / "snapshots").glob("*.json"))) == 1


def test_c015_resolved() -> None:
    conflicts = yaml.safe_load(
        (ROOT / ".ai-spec" / "evidence" / "conflicts.yaml").read_text("utf-8")
    )
    entries = conflicts["conflicts"] if isinstance(conflicts, dict) else conflicts
    (c015,) = [item for item in entries if item["id"] == "C-015"]
    assert c015["status"] == "resolved"
    feature = yaml.safe_load(
        (ROOT / ".ai-spec" / "features" / "FEATURE-057.yaml").read_text("utf-8")
    )
    assert "records it in its changelog" in feature["design"]
