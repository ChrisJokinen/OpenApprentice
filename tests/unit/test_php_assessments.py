"""PHP content package layer 5a: core assessment definitions (FEATURE-051)."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from functools import cache
from pathlib import Path

import pytest

from open_apprentice.assessment import AssessmentLifecycle, LocalAssessmentStore
from open_apprentice.assessment.models import (
    Assessment,
    EvidenceKind,
    assessment_from_dict,
)
from open_apprentice.assessment.recording import TOOL_KINDS
from open_apprentice.cli import main
from open_apprentice.competency.models import AssistanceLevel, CompetencyDimension
from open_apprentice.competency.store import LocalCompetencyStore
from open_apprentice.competency.taxonomy import (
    TaxonomyReviewStatus,
    taxonomy_document_from_dict,
)
from open_apprentice.content import install_package, validate_package
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice_php.adapter import PHP_TEST_METHOD

PACKAGE = Path(__file__).resolve().parents[2] / "content-packages" / "php"
TAXONOMY_ID = "php-8-5-competencies"
TAXONOMY = PACKAGE / "taxonomies" / "php-8-5-competencies-1.3.0.json"
CURRICULUM = PACKAGE / "curricula" / "php-8-5-curriculum-0.4.0.json"
CORE = (
    "php-scalars-and-juggling",
    "php-language-basics",
    "php-comparison",
    "php-first-scripts",
    "php-arrays",
    "php-control-flow",
    "php-strings",
    "php-functions-and-closures",
    "php-type-declarations",
    "php-classes-and-objects",
    "php-inheritance-and-contracts",
    "php-errors-and-exceptions",
)
INDEPENDENT = {AssistanceLevel.A0, AssistanceLevel.A1}
RECORDABLE = (set(EvidenceKind) - TOOL_KINDS) | {
    EvidenceKind.TEST_RESULT,
    EvidenceKind.LEARNER_EXPLANATION,
}
ATTRIBUTION = (
    "OpenApprentice contributors. Written for OpenApprentice; "
    "no third-party material is copied."
)
SHARED_COUNT = 3
SHARED_SETUP = (
    "Set up a Composer project: a `composer.json` with "
    '`"require-dev": {"phpunit/phpunit": "^13"}`',
    'Add a `phpunit.xml` with `bootstrap="vendor/autoload.php"`',
    "Start every PHP file with `<?php` and `declare(strict_types=1);`",
)


@cache
def _documents() -> dict[str, dict[str, object]]:
    return {
        path.name: json.loads(path.read_text("utf-8"))
        for path in sorted((PACKAGE / "assessments").glob("*.json"))
    }


# FEATURE-053 replaces a definition with 1.1.0 only where its content
# changed, so each competency has exactly one file, at either version.
REVISION_RECORD = "docs/reviews/php-content-revision-0.9.0.md"


def _document(competency_id: str) -> dict[str, object]:
    found = [
        document
        for name, document in _documents().items()
        if name.startswith(f"{competency_id}-practical-")
    ]
    assert len(found) == 1, competency_id
    return found[0]


def _assessment(competency_id: str) -> Assessment:
    return assessment_from_dict(_document(competency_id))


def _provenance_names_review(assessment: Assessment, first_record: str) -> bool:
    if assessment.version == "1.0.0":
        return first_record in assessment.provenance
    return assessment.version == "1.1.0" and REVISION_RECORD in assessment.provenance


@cache
def _competencies() -> dict[str, dict[str, object]]:
    document = json.loads(TAXONOMY.read_text("utf-8"))
    return {item["competency_id"]: item for item in document["competencies"]}


def test_ac1_package_validates_with_the_twelve() -> None:
    package = validate_package(PACKAGE)
    assert package.label == "php-content@0.12.0"
    ids = {item["assessment_id"] for item in _documents().values()}
    # Layer 5b (FEATURE-052) adds the other 14; the twelve stay.
    assert {f"{item}-practical" for item in CORE} <= ids
    assert set(CORE) <= set(_competencies())


@pytest.fixture(scope="module")
def environment(tmp_path_factory: pytest.TempPathFactory) -> LocalEnvironment:
    root = tmp_path_factory.mktemp("php-assessments")
    initialize_environment(root)
    environment = LocalEnvironment(root)
    install_package(environment, PACKAGE)
    # Taxonomy 1.1.0 is pending maintainer review, so `student profile init
    # --taxonomy` refuses it; the profile here is the one approval yields.
    assert main(["student", "profile", "init", "--path", str(root)]) == 0
    document = taxonomy_document_from_dict(json.loads(TAXONOMY.read_text("utf-8")))
    approved = replace(
        document,
        review=replace(document.review, status=TaxonomyReviewStatus.APPROVED),
    )
    LocalCompetencyStore(environment).apply_taxonomy(approved)
    return environment


def test_the_taxonomy_awaits_review(tmp_path: Path) -> None:
    initialize_environment(tmp_path)
    install_package(LocalEnvironment(tmp_path), PACKAGE)
    command = ["student", "profile", "init", "--taxonomy", TAXONOMY_ID]
    assert main([*command, "--path", str(tmp_path)]) != 0


@pytest.mark.parametrize("competency_id", CORE)
def test_ac2_definition_validates_against_a_php_profile(
    environment: LocalEnvironment, competency_id: str
) -> None:
    assessment = _assessment(competency_id)
    competency = _competencies()[competency_id]
    assert (
        list(assessment.plan.curriculum_objective_ids)
        == (competency["curriculum_objective_ids"])
    )
    curriculum = json.loads(CURRICULUM.read_text("utf-8"))
    objectives = {item["objective_id"] for item in curriculum["objectives"]}
    assert set(assessment.plan.curriculum_objective_ids) <= objectives

    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    store = LocalAssessmentStore(environment)
    store.save_assessment(assessment)
    issues = store.validate_assessment(
        assessment.assessment_id, assessment.version, profile
    )
    assert issues == ()
    # Q-023: the approval commit turns review_required into draft.
    draft = replace(assessment, version="0.0.1", lifecycle=AssessmentLifecycle.DRAFT)
    store.save_assessment(draft)
    published = store.publish_assessment(draft.assessment_id, draft.version, profile)
    assert published.lifecycle == AssessmentLifecycle.AVAILABLE
    instance = store.start(
        draft.assessment_id,
        draft.version,
        profile,
        environment_description="test environment",
        language_version="8.5",
    )
    assert instance.assessment_id == draft.assessment_id


@pytest.mark.parametrize("competency_id", CORE)
def test_ac3_licensed_review_required_independent_and_verified(
    competency_id: str,
) -> None:
    assessment = _assessment(competency_id)
    assert assessment.assessment_id == f"{competency_id}-practical"
    assert assessment.version in {"1.0.0", "1.1.0"}
    assert assessment.lifecycle == AssessmentLifecycle.REVIEW_REQUIRED
    assert assessment.language_id == "php"
    assert tuple(assessment.language_versions) == ("8.5",)
    assert assessment.license == "CC-BY-4.0"
    assert tuple(assessment.attribution) == (ATTRIBUTION,)
    assert assessment.author == "OpenApprentice contributors"
    assert "AI assistance" in assessment.provenance
    assert _provenance_names_review(
        assessment, "docs/reviews/php-assessments-core-1.0.0.md"
    )
    assert 45 <= (assessment.expected_duration_minutes or 0) <= 90

    plan = assessment.plan
    assert [item.competency_id for item in plan.target_competencies] == [competency_id]
    assert all(item.required_level is None for item in plan.target_competencies)
    assert plan.pass_criteria.require_independent_assistance
    assert plan.pass_criteria.require_required_verifications_pass
    assert set(plan.pass_criteria.required_criterion_ids) == {
        item.criterion_id for item in plan.rubric if item.required
    }
    required = [item for item in plan.verification_requirements if item.required]
    assert [item.method for item in required] == [PHP_TEST_METHOD]

    explanation = {
        item.requirement_id
        for item in plan.evidence_requirements
        if item.accepted_kinds == (EvidenceKind.LEARNER_EXPLANATION,)
    }
    assert explanation
    assert [item.task_id for item in plan.tasks] == ["implement", "debug", "explain"]
    for task in plan.tasks:
        assert set(task.permitted_assistance) <= INDEPENDENT
    assert not set(plan.tasks[0].evidence_requirement_ids) & explanation
    assert any(
        item.dimension == CompetencyDimension.UNDERSTANDING
        and set(item.evidence_requirement_ids) <= explanation
        for item in plan.rubric
    )


@pytest.mark.parametrize("competency_id", CORE)
def test_ac4_evidence_is_cited_and_recordable(competency_id: str) -> None:
    plan = _assessment(competency_id).plan
    cited = {
        requirement_id
        for criterion in plan.rubric
        for requirement_id in criterion.evidence_requirement_ids
    }
    for requirement in plan.evidence_requirements:
        if requirement.required:
            assert requirement.requirement_id in cited, requirement.requirement_id
            assert set(requirement.accepted_kinds) & RECORDABLE
    declared = set(_competencies()[competency_id]["dimensions"])
    assert {item.dimension.value for item in plan.rubric} <= declared
    assert {
        dimension.value
        for target in plan.target_competencies
        for dimension in target.dimensions
    } <= declared
    assert any(
        item.dimension == CompetencyDimension.TROUBLESHOOTING
        and "debugging" in item.evidence_requirement_ids
        for item in plan.rubric
    )


@pytest.mark.parametrize("competency_id", CORE)
def test_the_instructions_give_the_shared_setup(competency_id: str) -> None:
    instructions = _assessment(competency_id).instructions
    for index, start in enumerate(SHARED_SETUP):
        assert instructions[index].startswith(start), instructions[index]
    assert any("autoload" in item for item in instructions[:1])


def test_tasks_do_not_repeat() -> None:
    for task_id in ("implement", "debug", "explain"):
        descriptions = [
            next(
                task.description
                for task in _assessment(item).plan.tasks
                if task.task_id == task_id
            )
            for item in CORE
        ]
        assert len(set(descriptions)) == len(CORE), task_id


@pytest.mark.parametrize("competency_id", CORE)
def test_each_names_what_it_does_not_exercise(competency_id: str) -> None:
    limitations = _assessment(competency_id).plan.limitations
    assert limitations[-1].startswith("The tasks do not exercise")


# Final review (FEATURE-051): facts, objectives, prerequisites, debug answers.


def _text(competency_id: str) -> str:
    return json.dumps(_document(competency_id))


def _task(competency_id: str, task_id: str) -> str:
    return next(
        task.description
        for task in _assessment(competency_id).plan.tasks
        if task.task_id == task_id
    )


def _instructions(competency_id: str) -> str:
    return " ".join(_assessment(competency_id).instructions)


def _indicators(competency_id: str, criterion_id: str) -> str:
    return " ".join(
        indicator
        for criterion in _assessment(competency_id).plan.rubric
        if criterion.criterion_id == criterion_id
        for indicator in criterion.observable_indicators
    )


def test_final_readonly_copies_name_clone_with() -> None:
    text = _text("php-classes-and-objects")
    assert "only inside __clone" not in text
    for criterion in ("diagnosis", "explanation"):
        assert "clone with" in _indicators("php-classes-and-objects", criterion)
    assert "protected(set)" in _indicators("php-classes-and-objects", "explanation")


def test_final_a_failed_require_throws_an_error() -> None:
    explanation = _indicators("php-first-scripts", "explanation")
    assert "a failed require is a fatal error" not in explanation
    assert "throws an Error" in explanation
    assert "Uncaught Error" in _indicators("php-first-scripts", "diagnosis")


@pytest.mark.parametrize(
    ("competency_id", "names"),
    [
        ("php-arrays", ("count(", "in_array(")),
        ("php-classes-and-objects", ("const string",)),
        ("php-strings", ("with strpos",)),
    ],
)
def test_final_mapped_objectives_are_exercised(
    competency_id: str, names: tuple[str, ...]
) -> None:
    for name in names:
        assert name in _instructions(competency_id), name


@pytest.mark.parametrize("competency_id", CORE)
def test_final_scaffolding_is_stated_for_every_definition(competency_id: str) -> None:
    limitations = " ".join(_assessment(competency_id).plan.limitations)
    assert "php-composer" in limitations
    assert "php-namespaces-and-autoloading" in limitations
    assert "expectException" in _instructions(competency_id)
    assert "&$" not in _instructions(competency_id)


def test_final_classes_need_no_stringable_or_unstated_exceptions() -> None:
    assert "Stringable" not in _instructions("php-classes-and-objects")
    for competency_id in ("php-classes-and-objects", "php-type-declarations"):
        limitations = " ".join(_assessment(competency_id).plan.limitations)
        assert "php-errors-and-exceptions" in limitations


def test_final_implement_tasks_do_not_give_away_the_debug_answer() -> None:
    assert "'1e1'" not in _instructions("php-comparison")
    assert "use (&$count)" not in _instructions("php-functions-and-closures")


def test_final_explanation_indicators_are_precise() -> None:
    assert "\\\\" in _indicators("php-first-scripts", "explanation")
    basics = _indicators("php-language-basics", "explanation")
    assert "bind tighter than `.`" in basics
    assert "middle operand" in basics
    assert "properties" in _indicators("php-inheritance-and-contracts", "explanation")
    types = _indicators("php-type-declarations", "explanation")
    assert "mixed accepts any value" in types
    assert "__clone" not in _assessment("php-classes-and-objects").plan.limitations[-1]


def test_final_listed_cases_state_their_results() -> None:
    assert "price(1234) is '12.34'" in _instructions("php-strings")
    assert "['debug' => true, 'level' => 2]" in _instructions("php-arrays")
    assert "sortByLength(['apple', 'fig', 'kiwi'])" in _instructions(
        "php-functions-and-closures"
    )
    assert "cast to int" in _instructions("php-first-scripts")
    assert "one class per file" in _task("php-inheritance-and-contracts", "debug")


# Copilot review of PR #62.

GLOBAL_CLASS = re.compile(
    r"(?<![\\\w'])(InvalidArgumentException|RuntimeException|TypeError|Error)\b"
)


@pytest.mark.parametrize("competency_id", CORE)
def test_copilot_62_namespaced_tests_name_classes_that_resolve(
    competency_id: str,
) -> None:
    instructions = _instructions(competency_id)
    assert "use PHPUnit\\Framework\\TestCase;" in instructions
    assert "leading backslash" in instructions
    for item in _assessment(competency_id).instructions[SHARED_COUNT:]:
        assert not GLOBAL_CLASS.search(item), item


def test_copilot_62_tie_break_inputs_are_letters() -> None:
    assert "only letters" in _instructions("php-comparison")
    assert "'1e1' <=> '010'" in _task("php-comparison", "explain")


def test_copilot_62_comparison_indicator_is_exact() -> None:
    indicators = _indicators("php-comparison", "explanation")
    assert "otherwise as strings" not in indicators
    assert "converted to bool" in indicators
    assert "two numbers" in indicators


def test_copilot_62_plus_includes_array_union() -> None:
    indicators = _indicators("php-language-basics", "explanation")
    assert "numeric addition only" not in indicators
    assert "union" in indicators
