"""Tests for local competency contracts and evidence analysis."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.competency import (
    AssistanceLevel,
    AssistanceRecord,
    AssistanceSource,
    Competency,
    CompetencyCategory,
    CompetencyDimension,
    CompetencyEvaluation,
    CompetencyEvidence,
    CompetencyRelationship,
    CompetencyRelationshipType,
    CompetencyScope,
    CrossLanguageMapping,
    EngineeringArea,
    EvaluationMethod,
    EvaluationStatus,
    EvidenceOutcome,
    EvidenceQuality,
    EvidenceSourceType,
    HumanReviewStatus,
    IndependenceStatus,
    InsightConfidence,
    InsightKind,
    LocalCompetencyStore,
    ProficiencyConfidence,
    ProficiencyLevel,
    QualityRating,
    StudentCompetencyProfile,
    Taxonomy,
    TransferMappingType,
    analyze_profile,
    validate_taxonomy,
    validate_taxonomy_against_knowledge,
)
from open_apprentice.competency.models import (
    AssistanceKind,
    VerificationMethod,
    profile_from_dict,
)
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.store import JsonKnowledgeStore


def _competency(
    competency_id: str = "go.interfaces",
    *,
    language: str = "go",
    dimensions: tuple[CompetencyDimension, ...] = (
        CompetencyDimension.IMPLEMENTATION,
        CompetencyDimension.INDEPENDENCE,
    ),
) -> Competency:
    return Competency(
        competency_id=competency_id,
        name="Implement interfaces",
        description="Use interface types in a program.",
        category=CompetencyCategory.PROGRAMMING_LANGUAGE,
        scope=CompetencyScope.LANGUAGE_IMPLEMENTATION,
        language_id=language,
        dimensions=dimensions,
        language_versions=("go1.18", "go1.27") if language == "go" else ("1.27",),
        knowledge_entity_ids=("interface-types",),
        curriculum_objective_ids=("go.interfaces.objective",),
        tags=("testing",) if competency_id == "engineering.testing" else (),
    )


def _profile(*competencies: Competency) -> StudentCompetencyProfile:
    return StudentCompetencyProfile(
        student_id="local-test",
        created_at="2026-12-07T00:00:00Z",
        competencies=competencies,
    )


def _evidence(
    evidence_id: str,
    task: str,
    *,
    outcome: EvidenceOutcome = EvidenceOutcome.SUCCESS,
    assistance: AssistanceLevel = AssistanceLevel.A0,
    review: HumanReviewStatus = HumanReviewStatus.ACCEPTED,
    version: str = "go1.27",
) -> CompetencyEvidence:
    return CompetencyEvidence(
        evidence_id=evidence_id,
        competency_id="go.interfaces",
        dimension=CompetencyDimension.IMPLEMENTATION,
        source_type=EvidenceSourceType.PRACTICAL_TASK,
        source_reference=task,
        observed_at="2026-12-07T00:00:00Z",
        outcome=outcome,
        verification_method=VerificationMethod.DETERMINISTIC_TEST,
        confidence=ProficiencyConfidence.HIGH,
        provenance="controlled local test",
        quality=EvidenceQuality(
            directness=QualityRating.HIGH,
            relevance=QualityRating.HIGH,
            repeatability=QualityRating.HIGH,
            verification=QualityRating.HIGH,
            source_reliability=QualityRating.HIGH,
        ),
        assistance=AssistanceRecord(
            level=assistance,
            sources=(
                (AssistanceSource.NONE,)
                if assistance == AssistanceLevel.A0
                else (AssistanceSource.AI_PROVIDER,)
            ),
            kinds=(
                (AssistanceKind.NONE,)
                if assistance == AssistanceLevel.A0
                else (AssistanceKind.HINT,)
            ),
            ai_generated_code=assistance == AssistanceLevel.A4,
            learner_modified_generated_code=assistance == AssistanceLevel.A4,
            learner_explained_result=True,
            independently_reproduced_later=False,
            external_human_help=False,
        ),
        language_id="go",
        language_version=version,
        human_review=review,
    )


def _evaluation(
    evidence_ids: tuple[str, ...],
    *,
    status: EvaluationStatus = EvaluationStatus.VERIFIED,
    independence: IndependenceStatus = IndependenceStatus.INDEPENDENT,
) -> CompetencyEvaluation:
    return CompetencyEvaluation(
        evaluation_id="eval-1",
        competency_id="go.interfaces",
        dimension=CompetencyDimension.IMPLEMENTATION,
        level=ProficiencyLevel.COMPETENT,
        confidence=ProficiencyConfidence.HIGH,
        evidence_ids=evidence_ids,
        method=EvaluationMethod.DETERMINISTIC,
        status=status,
        evaluated_at="2026-12-07T00:00:00Z",
        independence=independence,
        rationale="Results from cited controlled tasks.",
    )


def test_taxonomy_validates_relationships_and_prerequisite_cycles() -> None:
    first = _competency("go.interfaces")
    second = _competency("go.types")
    taxonomy = Taxonomy(
        "1.0.0",
        (first, second),
        (
            CompetencyRelationship(
                "go.interfaces",
                "go.types",
                CompetencyRelationshipType.REQUIRES,
                "Type knowledge is used by interface implementation.",
            ),
        ),
    )
    validate_taxonomy(taxonomy)

    cycle = replace(
        taxonomy,
        relationships=(
            *taxonomy.relationships,
            CompetencyRelationship(
                "go.types",
                "go.interfaces",
                CompetencyRelationshipType.DEPENDS_ON,
                "Invalid reverse prerequisite.",
            ),
        ),
    )
    with pytest.raises(InvalidInputError, match="cycle"):
        validate_taxonomy(cycle)


def test_language_specific_taxonomy_maps_only_known_lkm_entities() -> None:
    knowledge = JsonKnowledgeStore().get("go")
    competency = replace(
        _competency(),
        competency_id="go.generics",
        name="Use generics",
        knowledge_entity_ids=("feature-generics",),
        language_versions=("go1.18", "go1.27"),
    )
    validate_taxonomy_against_knowledge(Taxonomy("1.0.0", (competency,)), knowledge)

    invalid = replace(competency, knowledge_entity_ids=("unknown-feature",))
    with pytest.raises(InvalidInputError, match="unknown knowledge entities"):
        validate_taxonomy_against_knowledge(Taxonomy("1.0.0", (invalid,)), knowledge)


def test_self_report_and_assistance_cannot_establish_independence() -> None:
    with pytest.raises(InvalidInputError, match="A0"):
        AssistanceRecord(
            level=AssistanceLevel.A0,
            sources=(AssistanceSource.AI_PROVIDER,),
            kinds=(AssistanceKind.GENERATED_IMPLEMENTATION,),
            ai_generated_code=True,
            learner_modified_generated_code=True,
            learner_explained_result=True,
            independently_reproduced_later=None,
            external_human_help=False,
        )

    evidence = _evidence("ev-a4", "task-a", assistance=AssistanceLevel.A4)
    with pytest.raises(InvalidInputError, match="Independent evaluations"):
        StudentCompetencyProfile(
            student_id="local-test",
            created_at="2026-12-07T00:00:00Z",
            competencies=(_competency(),),
            evidence=(evidence,),
            evaluations=(_evaluation(("ev-a4",)),),
        )


def test_analysis_distinguishes_independent_strength_and_assisted_gap() -> None:
    competent = _competency()
    evidence = (_evidence("ev-a", "task-a"), _evidence("ev-b", "task-b"))
    profile = replace(
        _profile(competent),
        evidence=evidence,
        evaluations=(_evaluation(("ev-a", "ev-b")),),
    )
    insight = analyze_profile(profile)[0]
    assert insight.kind == InsightKind.CONSISTENT_INDEPENDENT_PERFORMANCE
    assert insight.confidence == InsightConfidence.CONFIRMED_BY_EVIDENCE

    assisted = _evidence("ev-assisted", "task-ai", assistance=AssistanceLevel.A4)
    assisted_profile = replace(
        _profile(competent),
        evidence=(assisted,),
        evaluations=(
            _evaluation(
                ("ev-assisted",),
                status=EvaluationStatus.ADVISORY,
                independence=IndependenceStatus.ASSISTED,
            ),
        ),
    )
    insights = analyze_profile(assisted_profile)
    assert any(item.kind == InsightKind.INDEPENDENCE_GAP for item in insights)
    assert any(
        item.kind == InsightKind.ASSISTED_IMPLEMENTATION_SUCCESS for item in insights
    )
    assert all(
        item.confidence != InsightConfidence.CONFIRMED_BY_EVIDENCE for item in insights
    )


def test_repeated_references_to_one_task_and_unknown_quality_stay_uncertain() -> None:
    competency = _competency()
    first = _evidence("ev-a", "same-task")
    second = replace(_evidence("ev-b", "same-task"), quality=EvidenceQuality())
    profile = replace(
        _profile(competency),
        evidence=(first, second),
        evaluations=(_evaluation(("ev-a", "ev-b")),),
    )
    insight = analyze_profile(profile)[0]
    assert insight.distinct_task_count == 1
    assert insight.confidence == InsightConfidence.POSSIBLE


def test_conflicting_and_version_specific_results_are_not_averaged() -> None:
    competency = _competency()
    evidence = (
        _evidence("ev-old", "task-old", version="go1.18"),
        _evidence("ev-new", "task-new", outcome=EvidenceOutcome.FAILURE),
    )
    profile = replace(
        _profile(competency),
        evidence=evidence,
        evaluations=(_evaluation(("ev-old", "ev-new")),),
    )
    insights = analyze_profile(profile)
    assert len(insights) == 1
    assert insights[0].kind == InsightKind.VERSION_SPECIFIC_GAP


def test_profile_roundtrip_and_cross_language_transfer_needs_verification() -> None:
    source = _competency("go.concurrency")
    target = _competency("java.concurrency", language="java")
    mapping = CrossLanguageMapping(
        mapping_id="go-java.concurrency",
        source_competency_id=source.competency_id,
        target_competency_id=target.competency_id,
        mapping_type=TransferMappingType.SHARED_CONCEPT,
        rationale="Concurrency is a shared concept with language-specific mechanisms.",
    )
    profile = replace(
        _profile(source, target),
        cross_language_mappings=(mapping,),
        language_versions=(("go", ("go1.27",)), ("java", ("25",))),
    )
    assert profile_from_dict(profile.to_dict()) == profile
    assert mapping.target_verification_required


def test_local_store_export_import_and_confirmed_deletion(tmp_path: Path) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)
    store = LocalCompetencyStore(LocalEnvironment(root))
    profile = _profile(_competency())
    store.create(profile)
    with pytest.raises(InvalidInputError, match="already exists"):
        store.create(profile)

    export = tmp_path / "complete.json"
    store.export_file(export, include_evidence=True)
    other_root = tmp_path / "other"
    initialize_environment(other_root)
    imported = LocalCompetencyStore(LocalEnvironment(other_root))
    assert imported.import_file(export) == profile

    store.delete()
    assert not store.path.exists()
    assert (root / ".apprentice" / "student.yaml").is_file()
    assert (root / ".apprentice" / "config.yaml").is_file()


def test_export_omits_evidence_unless_explicitly_requested(tmp_path: Path) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)
    store = LocalCompetencyStore(LocalEnvironment(root))
    profile = replace(
        _profile(_competency()),
        evidence=(_evidence("ev-a", "task-a"),),
        evaluations=(_evaluation(("ev-a",)),),
    )
    store.create(profile)
    destination = tmp_path / "privacy.json"
    store.export_file(destination, include_evidence=False)
    payload = __import__("json").loads(destination.read_text())
    assert payload["profile"]["evidence"] == []
    assert payload["profile"]["evaluations"] == []
    assert payload["omitted_evidence_count"] == 1
    with pytest.raises(InvalidInputError, match="omitted evidence"):
        LocalCompetencyStore(LocalEnvironment(tmp_path / "import")).import_file(
            destination
        )


def test_competency_profile_cli_shows_insufficient_evidence_and_confirms_delete(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)

    assert main(["student", "profile", "init", "--path", str(root)]) == 0
    assert "Created local competency profile" in capsys.readouterr().out
    assert main(["student", "profile", "--path", str(root)]) == 0
    assert '"competencies": []' in capsys.readouterr().out
    assert main(["competency", "list", "--path", str(root)]) == 0
    assert "No competency definitions" in capsys.readouterr().out
    assert main(["student", "profile", "delete", "--path", str(root)]) == 2
    assert "Deletion not confirmed" in capsys.readouterr().err
    assert main(["student", "profile", "delete", "--yes", "--path", str(root)]) == 0
    assert "Deleted only the local competency profile" in capsys.readouterr().out


def _engineering(**changes: object) -> Competency:
    competency = Competency(
        competency_id="php-testing",
        name="Testing",
        description="Write and run automated tests.",
        category=CompetencyCategory.SOFTWARE_ENGINEERING,
        scope=CompetencyScope.ENGINEERING,
        dimensions=(CompetencyDimension.IMPLEMENTATION,),
        language_id="php",
        engineering_area=EngineeringArea.TESTING,
    )
    return replace(competency, **changes)  # type: ignore[arg-type]


def test_engineering_areas_are_the_eight_in_order() -> None:
    assert [area.value for area in EngineeringArea] == [
        "design",
        "implementation",
        "testing",
        "debugging",
        "security",
        "maintenance",
        "operations",
        "problem_solving",
    ]


def test_engineering_competency_requires_an_area() -> None:
    with pytest.raises(InvalidInputError, match="'php-testing'.*engineering_area"):
        _engineering(engineering_area=None)


def test_engineering_competency_requires_a_language() -> None:
    with pytest.raises(InvalidInputError, match="'php-testing'.*language_id"):
        _engineering(language_id=None)


def test_non_engineering_competency_refuses_an_area() -> None:
    with pytest.raises(InvalidInputError, match="'go.interfaces'.*engineering_area"):
        replace(_competency(), engineering_area=EngineeringArea.TESTING)


def test_engineering_area_round_trips_and_old_json_loads(tmp_path: Path) -> None:
    profile = _profile(_engineering(), _competency())
    assert profile_from_dict(profile.to_dict()) == profile

    root = tmp_path / "learning"
    initialize_environment(root)
    store = LocalCompetencyStore(LocalEnvironment(root))
    store.create(profile)
    assert store.load() == profile

    raw = profile.to_dict()
    old = json.loads(json.dumps(raw))
    del old["competencies"][1]["engineering_area"]
    assert profile_from_dict(old).competencies[1].engineering_area is None


def test_competency_show_prints_engineering_area(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)
    LocalCompetencyStore(LocalEnvironment(root)).create(_profile(_engineering()))

    assert main(["competency", "show", "php-testing", "--path", str(root)]) == 0
    assert '"engineering_area": "testing"' in capsys.readouterr().out


def test_engineering_areas_doc_describes_every_area_at_every_level() -> None:
    from open_apprentice.curriculum.models import ProficiencyLevel as CurriculumLevel

    text = (
        Path(__file__).resolve().parents[2] / "docs" / "COMPETENCY_SPECIFICATION.md"
    ).read_text(encoding="utf-8")
    section = text.split("## Engineering areas", 1)[1].split("\n## ", 1)[0]
    blocks = section.split("\n### ")[1:]
    described = {block.split("`", 2)[1]: block for block in blocks if block[0] != "R"}

    assert list(described) == [area.value for area in EngineeringArea]
    assert len(CurriculumLevel) == 5
    assert "the five curriculum levels" in section
    for area, block in described.items():
        for level in CurriculumLevel:
            assert f"- **{level.value.capitalize()}:**" in block, (area, level)
