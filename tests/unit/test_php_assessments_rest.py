"""PHP content package layer 5b: the remaining assessment definitions (FEATURE-052)."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from functools import cache

import pytest

from open_apprentice.assessment import AssessmentLifecycle, LocalAssessmentStore
from open_apprentice.assessment.models import EvidenceKind
from open_apprentice.competency.models import CompetencyDimension
from open_apprentice.competency.store import LocalCompetencyStore
from open_apprentice.content import validate_package
from open_apprentice.environment import LocalEnvironment
from open_apprentice_php.adapter import PHP_TEST_METHOD
from tests.unit.test_php_assessments import (
    ATTRIBUTION,
    CORE,
    CURRICULUM,
    GLOBAL_CLASS,
    INDEPENDENT,
    PACKAGE,
    RECORDABLE,
    SHARED_COUNT,
    SHARED_SETUP,
    _assessment,
    _competencies,
    _documents,
    _provenance_names_review,
    _task,
    environment,  # noqa: F401  (the shared module fixture)
)

REST = (
    "php-references-and-memory",
    "php-namespaces-and-autoloading",
    "php-runtime-and-configuration",
    "php-regular-expressions",
    "php-security-primitives",
    "php-iteration-and-fibers",
    "php-json-and-serialization",
    "php-dates-and-times",
    "php-databases-with-pdo",
    "php-spl-and-uris",
    "php-interoperability-interfaces",
    "php-coding-standards",
    "php-composer",
    "php-testing-and-static-analysis",
)
ADVANCED = {
    "php-references-and-memory",
    "php-iteration-and-fibers",
    "php-spl-and-uris",
    "php-interoperability-interfaces",
    "php-testing-and-static-analysis",
}
OWN_SETUP = {"php-composer", "php-testing-and-static-analysis"}
SCAFFOLDED = (
    "php-composer",
    "php-testing-and-static-analysis",
    "php-namespaces-and-autoloading",
)
EXCEPTIONS = "php-errors-and-exceptions"
REFERENCES = "php-references-and-memory"
NAMES_EXCEPTION = re.compile(r"\\\w*(Exception|Error)\b")
EXAMPLE_CLASS = "such as `\\InvalidArgumentException`"
# Objectives that are not an API member: the phrase that shows each is exercised.
OBJECTIVE_PHRASES = {
    "objective-feature-references": "&$",
    "objective-semantic-foreach-by-reference": "by-reference foreach",
    "objective-semantic-copy-on-write": "unchanged",
    "objective-concept-reference-counting-gc": "gc_collect_cycles",
    "objective-feature-namespaces": "use function",
    "objective-concept-psr-1": "PSR-1",
    "objective-concept-psr-4": "PSR-4",
    "objective-concept-psr-12": "PSR-12",
    "objective-concept-psr-3": "Psr\\Log\\AbstractLogger",
    "objective-concept-psr-7": "Psr\\Http\\Message",
    "objective-concept-psr-11": "Psr\\Container\\ContainerInterface",
    "objective-concept-psr-15": "Psr\\Http\\Server\\MiddlewareInterface",
    "objective-concept-psr-17": "ResponseFactoryInterface",
    "objective-concept-psr-18": "Psr\\Http\\Client\\ClientInterface",
    "objective-type-iterator-interfaces": "IteratorAggregate",
    "objective-feature-generators": "yield",
    "objective-feature-fibers": "Fiber",
    "objective-concept-sapi": "PHP_SAPI",
    "objective-tool-php-ini": "ini_get",
    "objective-tool-opcache": "opcache_get_status",
    "objective-tool-composer": "composer install",
    "objective-concept-composer-json": "composer.json",
    "objective-concept-composer-lock": "composer.lock",
    "objective-concept-composer-version-constraints": "Semver::satisfies",
    "objective-concept-composer-autoload": "autoload-dev",
    "objective-tool-phpunit": "#[DataProvider",
    "objective-tool-phpstan": "phpstan analyse",
    "objective-tool-psalm": "Psalm",
    # FEATURE-053.
    "objective-semantic-error-display-settings": "display_errors",
    "objective-concept-psr-20": "ClockInterface",
}
# What the implement instructions must not say: it answers the debugging task.
GIVEAWAYS = {
    "php-references-and-memory": ("' c '", "unset("),
    "php-namespaces-and-autoloading": ("client.php", "case-sensitive"),
    "php-runtime-and-configuration": ("ini_parse_quantity", "memory_limit"),
    "php-regular-expressions": ("\\z", "D modifier", '"hello\\n"'),
    "php-security-primitives": ("240610708", "md5"),
    "php-iteration-and-fibers": ("already closed", "iterator_count"),
    "php-json-and-serialization": ("nameOf", "stdClass"),
    "php-dates-and-times": ("weekRange", "+6 days"),
    "php-databases-with-pdo": ("prepare", "bind", "placeholder"),
    "php-spl-and-uris": ("parse_url",),
    "php-interoperability-interfaces": ("withJson",),
    "php-coding-standards": ("loaded",),
    "php-composer": ("namespace separator",),
    "php-testing-and-static-analysis": ("@dataProvider", "annotation"),
}


@cache
def _closure(competency_id: str) -> frozenset[str]:
    found: set[str] = set()
    pending = list(_competencies()[competency_id]["prerequisite_ids"])
    while pending:
        item = pending.pop()
        if item not in found:
            found.add(item)
            pending.extend(_competencies()[item]["prerequisite_ids"])
    return frozenset(found)


def _instructions(competency_id: str) -> str:
    return " ".join(_assessment(competency_id).instructions)


def _limitations(competency_id: str) -> str:
    return " ".join(_assessment(competency_id).plan.limitations)


def test_rest_ac1_every_competency_has_one() -> None:
    package = validate_package(PACKAGE)
    assert package.label == "php-content@0.14.0"
    ids = {item["assessment_id"] for item in _documents().values()}
    # FEATURE-056 adds php-secure-development, FEATURE-057 php-debugging, and
    # FEATURE-059 php-operations, each with a practical and a review; every
    # other competency has one practical.
    assert ids == {f"{item}-practical" for item in _competencies()} | {
        "php-secure-development-review",
        "php-debugging-review",
        "php-operations-review",
    }
    assert set(CORE) | set(REST) | {
        "php-secure-development",
        "php-debugging",
        "php-operations",
    } == set(_competencies())
    assert len(_documents()) == 32


@pytest.mark.parametrize("competency_id", REST)
def test_rest_ac2_validates_publishes_and_starts(
    environment: LocalEnvironment,  # noqa: F811
    competency_id: str,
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


@pytest.mark.parametrize("competency_id", REST)
def test_rest_ac3_license_lifecycle_verification(competency_id: str) -> None:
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
        assessment, "docs/reviews/php-assessments-rest-1.0.0.md"
    )
    if assessment.version == "1.0.0":
        assert "FEATURE-052" in assessment.provenance
    assert 60 <= (assessment.expected_duration_minutes or 0) <= 90
    expected = "advanced" if competency_id in ADVANCED else "intermediate"
    assert assessment.difficulty == expected

    plan = assessment.plan
    assert [item.competency_id for item in plan.target_competencies] == [competency_id]
    assert all(item.required_level is None for item in plan.target_competencies)
    assert plan.pass_criteria.require_independent_assistance
    assert plan.pass_criteria.require_required_verifications_pass
    assert not plan.pass_criteria.require_human_review
    assert set(plan.pass_criteria.required_criterion_ids) == {
        item.criterion_id for item in plan.rubric if item.required
    }
    # Only PHPUnit can be recorded, so it is the only verification.
    verifications = plan.verification_requirements
    assert [(item.method, item.required) for item in verifications] == [
        (PHP_TEST_METHOD, True)
    ]
    assert [item.task_id for item in plan.tasks] == ["implement", "debug", "explain"]
    for task in plan.tasks:
        assert set(task.permitted_assistance) <= INDEPENDENT
    explanation = {
        item.requirement_id
        for item in plan.evidence_requirements
        if item.accepted_kinds == (EvidenceKind.LEARNER_EXPLANATION,)
    }
    assert explanation
    assert not set(plan.tasks[0].evidence_requirement_ids) & explanation
    assert any(
        item.dimension == CompetencyDimension.UNDERSTANDING
        and set(item.evidence_requirement_ids) <= explanation
        for item in plan.rubric
    )


@pytest.mark.parametrize("competency_id", REST)
def test_rest_evidence_cited_and_recordable(competency_id: str) -> None:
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
    assert any(
        item.dimension == CompetencyDimension.TROUBLESHOOTING
        and "debugging" in item.evidence_requirement_ids
        for item in plan.rubric
    )
    assert plan.limitations[-1].startswith("The tasks do not exercise")


@pytest.mark.parametrize("competency_id", REST)
def test_rest_scaffolding_follows_the_prerequisites(competency_id: str) -> None:
    missing = set(SCAFFOLDED) - _closure(competency_id) - {competency_id}
    limitations = _limitations(competency_id)
    for item in SCAFFOLDED:
        assert (item in limitations) == (item in missing), item
    assert ("given in the instructions" in limitations) == bool(missing)


@pytest.mark.parametrize("competency_id", REST)
def test_rest_exceptions_limitation_follows_the_prerequisites(
    competency_id: str,
) -> None:
    # The shared tests item names one only as an example of a global class.
    text = _instructions(competency_id).replace(EXAMPLE_CLASS, "")
    named = bool(NAMES_EXCEPTION.search(text))
    expected = named and EXCEPTIONS not in _closure(competency_id)
    assert (EXCEPTIONS in _limitations(competency_id)) == expected


@pytest.mark.parametrize("competency_id", REST)
def test_rest_no_references_before_their_competency(competency_id: str) -> None:
    allowed = REFERENCES in _closure(competency_id) | {competency_id}
    assert ("&$" in _instructions(competency_id)) == allowed


@pytest.mark.parametrize("competency_id", REST)
def test_rest_namespaced_tests_name_classes_that_resolve(competency_id: str) -> None:
    instructions = _assessment(competency_id).instructions
    text = " ".join(instructions)
    assert "use PHPUnit\\Framework\\TestCase;" in text
    assert "leading backslash" in text
    start = 0 if competency_id in OWN_SETUP else SHARED_COUNT
    for item in instructions[start:]:
        assert not GLOBAL_CLASS.search(item), item


@pytest.mark.parametrize("competency_id", REST)
def test_rest_objectives_are_exercised_or_named(competency_id: str) -> None:
    curriculum = json.loads(CURRICULUM.read_text("utf-8"))
    titles = {item["objective_id"]: item["title"] for item in curriculum["objectives"]}
    shown = _instructions(competency_id) + " " + _task(competency_id, "explain")
    for objective in _assessment(competency_id).plan.curriculum_objective_ids:
        if objective.startswith("objective-stdlib-"):
            continue
        if objective.startswith("objective-api-"):
            # Fixing the debugging snippet exercises an API as much as the
            # instructions do, and naming parse_url there would give it away.
            exercised = (
                _instructions(competency_id) + " " + _task(competency_id, "debug")
            )
            assert titles[objective] in exercised, objective
        else:
            assert OBJECTIVE_PHRASES[objective] in shown, objective


def test_rest_tasks_do_not_repeat() -> None:
    every = (*CORE, *REST)
    for task_id in ("implement", "debug", "explain"):
        descriptions = {_task(item, task_id) for item in every}
        assert len(descriptions) == len(every), task_id


@pytest.mark.parametrize("competency_id", REST)
def test_rest_composer_and_testing_write_their_own_setup(competency_id: str) -> None:
    instructions = _assessment(competency_id).instructions
    shared = all(
        instructions[index].startswith(start)
        for index, start in enumerate(SHARED_SETUP)
    )
    assert shared == (competency_id not in OWN_SETUP)


def test_rest_composer_setup_is_the_learners() -> None:
    text = _instructions("php-composer")
    for phrase in (
        "practice/units",
        '"php": "^8.5"',
        "composer/semver",
        "autoload-dev",
        "src/helpers.php",
        "composer test",
        "composer.lock",
    ):
        assert phrase in text, phrase


def test_rest_testing_setup_is_the_learners() -> None:
    text = _instructions("php-testing-and-static-analysis")
    for phrase in (
        'failOnWarning="true"',
        'failOnRisky="true"',
        "createStub",
        "expectException",
        "#[CoversClass",
        "--level 8",
    ):
        assert phrase in text, phrase


@pytest.mark.parametrize("competency_id", REST)
def test_rest_debug_inputs_not_in_implement_cases(competency_id: str) -> None:
    text = _instructions(competency_id)
    for phrase in GIVEAWAYS[competency_id]:
        assert phrase not in text, phrase
    assert "&$" not in _task(competency_id, "debug") or competency_id == REFERENCES


# Final review (FEATURE-052).

CLASSES = "php-classes-and-objects"
WRITES_CLASS = re.compile(r"\bclass (?!extends\b|that\b|with\b)[A-Za-z_]")


def _rubric(competency_id: str, criterion_id: str) -> str:
    return " ".join(
        indicator
        for criterion in _assessment(competency_id).plan.rubric
        if criterion.criterion_id == criterion_id
        for indicator in criterion.observable_indicators
    )


@pytest.mark.parametrize("competency_id", REST)
def test_final_classes_limitation_follows_the_prerequisites(competency_id: str) -> None:
    writes = bool(WRITES_CLASS.search(_instructions(competency_id)))
    expected = writes and CLASSES not in _closure(competency_id)
    assert (CLASSES in _limitations(competency_id)) == expected


def test_final_composer_validate_needs_description_and_license() -> None:
    first = _assessment("php-composer").instructions[0]
    assert "`description`" in first
    assert "`license`" in first


def test_final_phpstan_levels_are_exact() -> None:
    indicators = _rubric("php-testing-and-static-analysis", "explanation")
    assert "at level 8 reports the missing value type and the unknown offsets" not in (
        indicators
    )
    assert "level 10" in indicators
    assert "since PHPUnit 10 they must" not in indicators


def test_final_psr1_names_no_property_rule() -> None:
    assert "properties follow the PSR-1" not in _rubric(
        "php-coding-standards", "implementation"
    )


def test_final_psalm_is_named_as_not_required() -> None:
    last = _assessment("php-testing-and-static-analysis").plan.limitations[-1]
    assert "running Psalm" in last


def test_final_learner_facing_fixes() -> None:
    assert not re.search(r"\bmutable\b", _instructions("php-dates-and-times"))
    assert "Linux container" in _task("php-namespaces-and-autoloading", "debug")
    assert "-d opcache.enable=1" in _instructions("php-runtime-and-configuration")
    runtime = _rubric("php-runtime-and-configuration", "explanation")
    assert "logs errors instead" not in runtime
    for competency_id, name in (
        ("php-coding-standards", "phpcs.txt"),
        ("php-testing-and-static-analysis", "phpstan.txt"),
    ):
        source = next(
            item.description
            for item in _assessment(competency_id).plan.evidence_requirements
            if item.requirement_id == "source"
        )
        assert name in source, competency_id


def test_copilot_name_resolution_starts_with_imports() -> None:
    explanation = _rubric("php-namespaces-and-autoloading", "explanation")
    assert "first matched against the file's imports" in explanation
    assert "is resolved relative to the current namespace and" not in explanation


def test_copilot_opcache_check_is_about_the_process() -> None:
    instructions = _instructions("php-runtime-and-configuration")
    assert "OPcache is enabled for this PHP process" in instructions
    assert "caching this script" not in instructions


def test_copilot_hash_equals_admits_the_length_leak() -> None:
    explanation = _rubric("php-security-primitives", "explanation")
    assert "may reveal its length" in explanation
    assert "leaks no timing information" not in explanation


def test_copilot_psr7_does_not_demand_a_new_instance() -> None:
    explanation = _rubric("php-interoperability-interfaces", "explanation")
    assert "leaves the original unchanged" in explanation
    assert "each with-method returns a new instance" not in explanation
