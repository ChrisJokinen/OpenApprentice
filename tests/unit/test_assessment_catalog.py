"""The starter Go assessment catalog shipped with the package (FEATURE-019)."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from importlib.resources import files
from pathlib import Path
from typing import cast

import pytest

from open_apprentice.assessment import (
    AssessmentLifecycle,
    LocalAssessmentStore,
    catalog,
)
from open_apprentice.assessment.catalog import bundled_assessment, bundled_assessments
from open_apprentice.assessment.models import (
    Assessment,
    EvidenceKind,
    assessment_from_dict,
)
from open_apprentice.assessment.recording import TOOL_KINDS
from open_apprentice.cli import main
from open_apprentice.competency.models import AssistanceLevel, CompetencyDimension
from open_apprentice.competency.store import LocalCompetencyStore
from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.environment import (
    LocalEnvironment,
    initialize_environment,
    validate_document,
)
from open_apprentice.errors import ConfigurationError

GO_TAXONOMY = "go-go1-27-competencies"
GO_CURRICULUM = "go-go1-27-curriculum"
CONTENT_LICENSE = "CC-BY-4.0"
PILOT = {"go-control-flow", "go-arrays-slices-maps", "go-error-handling"}
INDEPENDENT = {AssistanceLevel.A0, AssistanceLevel.A1}


@pytest.fixture
def environment(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> LocalEnvironment:
    initialize_environment(tmp_path)
    environment = LocalEnvironment(tmp_path)
    assert (
        main(
            [
                "student",
                "profile",
                "init",
                "--taxonomy",
                GO_TAXONOMY,
                "--path",
                str(tmp_path),
            ]
        )
        == 0
    )
    capsys.readouterr()
    return environment


def _cli(environment: LocalEnvironment, *args: str) -> int:
    return main(["assessment", *args, "--path", str(environment.root)])


def _key(assessment: Assessment) -> str:
    return f"{assessment.assessment_id}@{assessment.version}"


def _pilot() -> list[Assessment]:
    return [
        item
        for item in bundled_assessments()
        if item.version == "1.0.0"
        and item.plan.target_competencies[0].competency_id in PILOT
    ]


def test_the_catalog_keeps_the_three_pilot_assessments() -> None:
    pilot = _pilot()

    assert {item.plan.target_competencies[0].competency_id for item in pilot} == PILOT
    assert len(pilot) == 3


def test_the_pilot_ships_as_maintainer_approved_drafts(
    environment: LocalEnvironment,
) -> None:
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    store = LocalAssessmentStore(environment)

    for assessment in _pilot():
        assert assessment.lifecycle == AssessmentLifecycle.DRAFT
        assert "ChrisJokinen" in assessment.provenance
        store.save_assessment(assessment)
        published = store.publish_assessment(
            assessment.assessment_id, assessment.version, profile
        )
        assert published.lifecycle == AssessmentLifecycle.AVAILABLE


# Competencies that go-go1-27-competencies 1.1.0 adds (FEATURE-035).
NEW_IN_1_1 = {"go-strings-and-text", "go-files-and-io", "go-time"}


def _taxonomy(version: str = "1.0.0") -> dict[str, dict[str, object]]:
    name = (
        f"{GO_TAXONOMY}.json" if version == "1.0.0" else f"{GO_TAXONOMY}-{version}.json"
    )
    document = json.loads(
        files("open_apprentice")
        .joinpath("taxonomies", name)
        .read_text(encoding="utf-8")
    )
    assert document["taxonomy_version"] == version
    return {item["competency_id"]: item for item in document["competencies"]}


def _taxonomy_version(assessment: Assessment) -> str:
    """The taxonomy version a definition's objectives follow (Q-072)."""
    (target,) = assessment.plan.target_competencies
    if target.competency_id in NEW_IN_1_1 or assessment.version.startswith("1.1."):
        return "1.1.0"
    return "1.0.0"


def test_feature_028_ac1_every_go_competency_has_an_assessment() -> None:
    targeted = {
        target.competency_id
        for assessment in bundled_assessments()
        for target in assessment.plan.target_competencies
    }

    assert targeted == set(_taxonomy("1.1.0"))
    assert len(_taxonomy()) == 18
    assert len(_taxonomy("1.1.0")) == 21


@pytest.mark.parametrize("assessment", bundled_assessments(), ids=_key)
def test_feature_028_ac3_objectives_match_the_taxonomy_mapping(
    assessment: Assessment,
) -> None:
    (target,) = assessment.plan.target_competencies
    competency = _taxonomy(_taxonomy_version(assessment))[target.competency_id]

    assert (
        list(assessment.plan.curriculum_objective_ids)
        == competency["curriculum_objective_ids"]
    )
    assert {item.value for item in target.dimensions} <= set(
        cast(list[str], competency["dimensions"])
    )
    # Until the maintainer approves it in review, a definition is
    # review_required and names no reviewer (Q-023, Q-054).
    if assessment.lifecycle == AssessmentLifecycle.REVIEW_REQUIRED:
        assert "Awaiting the maintainer's review" in assessment.provenance
        assert "ChrisJokinen" not in assessment.provenance


def test_feature_028_ac4_pilot_revisions_add_the_review_notes() -> None:
    shipped = {_key(item): item for item in bundled_assessments()}
    control_flow = shipped["go-control-flow-practical@1.0.1"]
    errors = shipped["go-error-handling-practical@1.0.1"]

    assert shipped["go-control-flow-practical@1.0.0"].lifecycle == (
        AssessmentLifecycle.DRAFT
    )
    assert shipped["go-error-handling-practical@1.0.0"].lifecycle == (
        AssessmentLifecycle.DRAFT
    )
    assert any(
        "checks each value against stop first" in item
        for item in control_flow.instructions
    )
    assert any(
        "with an empty key after trimming" in item for item in errors.instructions
    )
    for revision in (control_flow, errors):
        assert not any(
            "does not run `go test`" in item for item in revision.plan.limitations
        )
        assert any("container sandbox" in item for item in revision.plan.limitations)
    assert catalog.bundled_assessment("go-control-flow-practical").version == "1.0.1"


def test_ac1_catalog_lists_shipped_definitions_without_saving(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _cli(environment, "catalog") == 0
    listed = capsys.readouterr().out

    for assessment in bundled_assessments():
        assert f"{assessment.assessment_id}@{assessment.version}" in listed
        assert assessment.lifecycle.value in listed
        for target in assessment.plan.target_competencies:
            assert target.competency_id in listed
    assert LocalAssessmentStore(environment).list_assessments() == ()


def test_ac2_import_bundled_saves_the_definition_unchanged(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    first = bundled_assessments()[0].assessment_id
    # Without --version, import takes the highest version shipped.
    shipped = bundled_assessment(first)

    assert _cli(environment, "import", "--bundled", shipped.assessment_id) == 0
    assert f"{shipped.assessment_id}@{shipped.version}" in capsys.readouterr().out
    store = LocalAssessmentStore(environment)
    assert store.get_assessment(shipped.assessment_id, shipped.version) == shipped

    assert _cli(environment, "import", "--bundled", shipped.assessment_id) != 0
    assert "already exists" in capsys.readouterr().err
    assert store.get_assessment(shipped.assessment_id, shipped.version) == shipped


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["--bundled", "go-no-such-assessment"], "not in the catalog"),
        (["--bundled", "{id}", "--version", "9.9.9"], "not in the catalog"),
        (["definition.json", "--bundled", "{id}"], "either a file or --bundled"),
        ([], "either a file or --bundled"),
    ],
    ids=["unknown-id", "unknown-version", "both", "neither"],
)
def test_ac3_bad_import_requests_save_nothing(
    environment: LocalEnvironment,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    message: str,
) -> None:
    shipped_id = bundled_assessments()[0].assessment_id
    filled = [item.replace("{id}", shipped_id) for item in arguments]

    assert _cli(environment, "import", *filled) != 0
    assert message in capsys.readouterr().err
    assert LocalAssessmentStore(environment).list_assessments() == ()


@pytest.mark.parametrize(
    "assessment", bundled_assessments(), ids=lambda item: item.assessment_id
)
def test_ac4_each_shipped_definition_validates_publishes_and_starts(
    environment: LocalEnvironment, assessment: Assessment
) -> None:
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    curriculum = LocalCurriculumStore(environment).get(GO_CURRICULUM)
    objective_ids = {item.objective_id for item in curriculum.objectives}
    assert set(assessment.plan.curriculum_objective_ids) <= objective_ids

    store = LocalAssessmentStore(environment)
    store.save_assessment(assessment)
    assert (
        store.validate_assessment(assessment.assessment_id, assessment.version, profile)
        == ()
    )

    # A shipped definition is review_required until the maintainer approves
    # it in its pull request (Q-023); the approved form is a draft.
    draft = replace(assessment, version="0.0.1", lifecycle=AssessmentLifecycle.DRAFT)
    store.save_assessment(draft)
    published = store.publish_assessment(draft.assessment_id, draft.version, profile)
    assert published.lifecycle == AssessmentLifecycle.AVAILABLE
    instance = store.start(
        draft.assessment_id,
        draft.version,
        profile,
        environment_description="test environment",
        language_version="go1.27",
    )
    assert instance.assessment_id == draft.assessment_id


@pytest.mark.parametrize(
    "assessment", bundled_assessments(), ids=lambda item: item.assessment_id
)
def test_ac5_shipped_definitions_are_licensed_independent_and_verified(
    assessment: Assessment,
) -> None:
    assert assessment.license == CONTENT_LICENSE
    assert any("OpenApprentice contributors" in item for item in assessment.attribution)
    assert assessment.lifecycle in {
        AssessmentLifecycle.REVIEW_REQUIRED,
        AssessmentLifecycle.DRAFT,
    }
    if assessment.lifecycle == AssessmentLifecycle.DRAFT:
        assert "ChrisJokinen" in assessment.provenance

    plan = assessment.plan
    assert plan.pass_criteria.require_independent_assistance
    assert plan.pass_criteria.require_required_verifications_pass
    assert any(
        item.required and "go test" in item.method
        for item in plan.verification_requirements
    )
    # No target claims a proficiency level; Q-003 needs more than one task.
    assert all(target.required_level is None for target in plan.target_competencies)

    explanation_requirements = {
        item.requirement_id
        for item in plan.evidence_requirements
        if item.accepted_kinds == (EvidenceKind.LEARNER_EXPLANATION,)
    }
    assert explanation_requirements
    implementation_tasks = [
        task
        for task in plan.tasks
        if not set(task.evidence_requirement_ids) & explanation_requirements
    ]
    assert implementation_tasks
    for task in implementation_tasks:
        assert set(task.permitted_assistance) <= INDEPENDENT
    assert any(
        criterion.dimension == CompetencyDimension.UNDERSTANDING
        and set(criterion.evidence_requirement_ids) <= explanation_requirements
        for criterion in plan.rubric
    )


def test_ac6_license_fields_are_optional_and_kept(
    environment: LocalEnvironment,
) -> None:
    shipped = bundled_assessments()[0]
    document = shipped.to_dict()
    assert document["license"] == CONTENT_LICENSE

    unlicensed: dict[str, object] = {
        key: value
        for key, value in document.items()
        if key not in {"license", "attribution"}
    }
    validate_document(unlicensed, "assessment_definition")
    parsed = assessment_from_dict(unlicensed)
    assert parsed.license is None and parsed.attribution == ()
    assert "license" not in parsed.to_dict()

    store = LocalAssessmentStore(environment)
    store.save_assessment(shipped)
    saved = json.loads(
        (
            store.definitions / shipped.assessment_id / f"{shipped.version}.json"
        ).read_text(encoding="utf-8")
    )
    assert saved["license"] == CONTENT_LICENSE
    assert saved["attribution"] == list(shipped.attribution)


def _shipped_document() -> dict[str, object]:
    return dict(bundled_assessments()[0].to_dict())


@pytest.mark.parametrize(
    ("documents", "message"),
    [
        (lambda: [("wrong-name.json", _shipped_document())], "must be named"),
        (
            lambda: [
                (f"{_shipped_document()['assessment_id']}-1.0.0.json", doc)
                for doc in (_shipped_document(), _shipped_document())
            ],
            "repeats",
        ),
        (
            lambda: [("bad.json", {**_shipped_document(), "schema_version": 2})],
            "schema version 2 is unsupported",
        ),
        (
            lambda: [("bad.json", {**_shipped_document(), "license": ""})],
            "Invalid assessment_definition",
        ),
    ],
    ids=["misnamed", "duplicate", "unsupported-version", "schema"],
)
def test_ac7_a_bad_shipped_definition_is_a_packaging_error(
    monkeypatch: pytest.MonkeyPatch,
    documents: Callable[[], list[tuple[str, dict[str, object]]]],
    message: str,
) -> None:
    shipped = tuple(documents())
    monkeypatch.setattr(catalog, "_bundled_assessment_documents", lambda: shipped)

    with pytest.raises(ConfigurationError, match=message) as error:
        bundled_assessments()
    assert shipped[0][0] in str(error.value)


def test_ac7_an_invalid_model_value_names_the_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A whitespace-only license passes the schema's minLength but fails the
    # model; it is still a packaging error that names the file.
    shipped = (("bad.json", {**_shipped_document(), "license": "   "}),)
    monkeypatch.setattr(catalog, "_bundled_assessment_documents", lambda: shipped)

    with pytest.raises(ConfigurationError, match="bad.json"):
        bundled_assessments()


def test_ac2_an_unrelated_broken_definition_does_not_block_import(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    store = LocalAssessmentStore(environment)
    broken = store.definitions / "go-unrelated" / "1.0.0.json"
    broken.parent.mkdir(parents=True)
    broken.write_text("{not json", encoding="utf-8")
    first = bundled_assessments()[0].assessment_id
    # Without --version, import takes the highest version shipped.
    shipped = bundled_assessment(first)

    assert _cli(environment, "import", "--bundled", shipped.assessment_id) == 0
    capsys.readouterr()
    assert _cli(environment, "import", "--bundled", shipped.assessment_id) != 0
    assert "already exists" in capsys.readouterr().err


def test_ac1_catalog_works_without_an_environment(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "not-initialized"

    assert main(["assessment", "catalog", "--path", str(root)]) == 0
    listed = capsys.readouterr().out
    assert all(
        f"{item.assessment_id}@{item.version}" in listed
        for item in bundled_assessments()
    )
    assert not root.exists()


# Kinds a learner can record: anything `evidence add` accepts, test results
# through `verification add` or `verification run`, and explanations through
# `explain`.
RECORDABLE = (set(EvidenceKind) - TOOL_KINDS) | {
    EvidenceKind.TEST_RESULT,
    EvidenceKind.LEARNER_EXPLANATION,
}


@pytest.mark.parametrize("assessment", bundled_assessments(), ids=_key)
def test_every_required_evidence_requirement_can_be_recorded(
    assessment: Assessment,
) -> None:
    cited = {
        requirement_id
        for criterion in assessment.plan.rubric
        for requirement_id in criterion.evidence_requirement_ids
    }
    for requirement in assessment.plan.evidence_requirements:
        if not requirement.required:
            continue
        # evidence_records() derives its targets from the citing criteria.
        assert requirement.requirement_id in cited, requirement.requirement_id
        assert set(requirement.accepted_kinds) & RECORDABLE, requirement.requirement_id


def test_the_toolchain_transcript_is_recorded_with_evidence_add(
    environment: LocalEnvironment, capsys: pytest.CaptureFixture[str]
) -> None:
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    store = LocalAssessmentStore(environment)
    shipped = bundled_assessment("go-toolchain-practical", "1.0.0")
    draft = replace(shipped, version="0.0.1", lifecycle=AssessmentLifecycle.DRAFT)
    store.save_assessment(draft)
    store.publish_assessment(draft.assessment_id, draft.version, profile)
    instance = store.start(
        draft.assessment_id,
        draft.version,
        profile,
        environment_description="test environment",
        language_version="go1.27",
    )
    capsys.readouterr()

    assert (
        _cli(
            environment,
            "evidence",
            "add",
            instance.instance_id,
            "--requirement",
            "tool-output",
            "--reference",
            "transcript.txt",
        )
        == 0
    ), capsys.readouterr().err
    recorded = store.get_instance(instance.instance_id).current_attempt.evidence
    assert recorded
    assert {item.kind for item in recorded} == {EvidenceKind.OTHER}
    assert {item.dimension for item in recorded} == {
        CompetencyDimension.APPLICATION,
        CompetencyDimension.TROUBLESHOOTING,
    }


def test_the_toolchain_instructions_ask_for_a_run_after_the_vet_fix() -> None:
    instructions = bundled_assessment("go-toolchain-practical", "1.0.0").instructions
    vet_fix = next(
        index
        for index, item in enumerate(instructions)
        if item.startswith("Fix only the go vet finding first")
    )
    divisor_fix = next(
        index
        for index, item in enumerate(instructions)
        if item.startswith("Fix the defect that makes TestMean fail")
    )

    assert vet_fix < divisor_fix
    assert "`go test ./...` again" in instructions[vet_fix]


@pytest.mark.parametrize("assessment", bundled_assessments(), ids=_key)
def test_an_approved_definition_publishes_as_shipped(
    environment: LocalEnvironment, assessment: Assessment
) -> None:
    if assessment.lifecycle != AssessmentLifecycle.DRAFT:
        pytest.skip("awaiting the maintainer's review (Q-023)")
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    store = LocalAssessmentStore(environment)

    store.save_assessment(assessment)
    published = store.publish_assessment(
        assessment.assessment_id, assessment.version, profile
    )

    assert published.lifecycle == AssessmentLifecycle.AVAILABLE
    assert "Reviewed and approved by the maintainer (ChrisJokinen)" in (
        assessment.provenance
    )


def test_formatted_io_1_0_1_names_the_value_its_indicator_expects() -> None:
    shipped = {_key(item): item for item in bundled_assessments()}
    revision = shipped["go-formatted-io-practical@1.0.1"]
    original = shipped["go-formatted-io-practical@1.0.0"]
    (explain,) = [task for task in revision.plan.tasks if task.task_id == "explain"]
    (criterion,) = [
        item for item in revision.plan.rubric if item.criterion_id == "explanation"
    ]

    assert 'Line{Name: "Pen", Qty: 2, Price: 150}' in explain.description
    assert any("Price shows as 150" in item for item in criterion.observable_indicators)
    assert any("{Pen 2 $1.50}" in item for item in criterion.observable_indicators)
    assert original.lifecycle == AssessmentLifecycle.DRAFT
    assert "Line{" not in original.plan.tasks[-1].description
    assert bundled_assessment("go-formatted-io-practical").version == "1.0.1"
