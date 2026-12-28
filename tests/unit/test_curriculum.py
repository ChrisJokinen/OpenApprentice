"""Deterministic curriculum contract and local integration tests."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pytest

from open_apprentice.cli import main
from open_apprentice.curriculum import (
    Curriculum,
    CurriculumStatus,
    GenerationRequest,
    LearningMode,
    LocalCurriculumStore,
    ProficiencyLevel,
    generate_curriculum,
    validate_curriculum,
)
from open_apprentice.curriculum import store as store_module
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import (
    LanguageKnowledge,
    RelationBasis,
    RelationType,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore


@pytest.fixture
def knowledge() -> LanguageKnowledge:
    return JsonKnowledgeStore().get("go")


@pytest.fixture
def curriculum(knowledge: LanguageKnowledge) -> Curriculum:
    return generate_curriculum(
        knowledge,
        GenerationRequest("go", "go1.27"),
        created_at=datetime(2026, 12, 6, tzinfo=UTC),
    )


@pytest.fixture
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> LocalCurriculumStore:
    store = LocalCurriculumStore(LocalEnvironment(tmp_path))
    monkeypatch.setattr(store, "_bundled_curricula", lambda: ())
    monkeypatch.setattr(store_module, "_bundled_approval_documents", lambda: ())
    return store


def test_go_generation_roundtrip_and_scoped_coverage(
    knowledge: LanguageKnowledge, curriculum: Curriculum
) -> None:
    assert (
        Curriculum.from_dict(cast(dict[str, object], curriculum.to_dict()))
        == curriculum
    )
    report = validate_curriculum(curriculum, knowledge)
    assert report.status == "valid_with_warnings"
    assert not report.errors
    assert report.denominator == len(knowledge.entities) == 106
    assert len(curriculum.objectives) == 106
    assert len(curriculum.learning_paths) > 1
    assert all(objective.knowledge_refs for objective in curriculum.objectives)
    assert curriculum.unresolved_knowledge_relationships
    assert not curriculum.relationships


def test_generation_is_repeatable_and_modes_are_explicit(
    knowledge: LanguageKnowledge, curriculum: Curriculum
) -> None:
    repeated = generate_curriculum(
        knowledge,
        GenerationRequest("go", "go1.27"),
        created_at=datetime(2026, 12, 6, tzinfo=UTC),
    )
    assert repeated == curriculum
    refresher = generate_curriculum(
        knowledge,
        GenerationRequest(
            "go",
            "go1.27",
            proficiency_target=ProficiencyLevel.ADVANCED,
            learning_mode=LearningMode.REFRESHER,
            included_categories=("concurrency",),
        ),
    )
    assert refresher.learning_mode == LearningMode.REFRESHER
    assert len(refresher.objectives) < len(curriculum.objectives)
    assert all(
        item.proficiency_level == ProficiencyLevel.ADVANCED
        for item in refresher.objectives
    )
    assert any("provisional" in gap for gap in refresher.coverage_gaps)


def test_version_upgrade_and_unknown_coverage(knowledge: LanguageKnowledge) -> None:
    old = generate_curriculum(knowledge, GenerationRequest("go", "go1.18"))
    # Generic methods arrived in go1.27, so they are absent from go1.18: left
    # out, and not reported as unknown (FEATURE-054).
    assert "feature-generic-methods" not in old.excluded_unknown_entity_ids
    assert "feature-generic-methods" not in old.covered_entity_ids
    assert old.excluded_unknown_entity_ids == ()
    with pytest.raises(InvalidInputError, match="requires --from-version"):
        generate_curriculum(
            knowledge,
            GenerationRequest(
                "go", "go1.27", learning_mode=LearningMode.VERSION_UPGRADE
            ),
        )
    upgrade = generate_curriculum(
        knowledge,
        GenerationRequest(
            "go",
            "go1.27",
            learning_mode=LearningMode.VERSION_UPGRADE,
            source_language_version="go1.18",
        ),
    )
    assert set(upgrade.covered_entity_ids) <= {
        change.affected_entity
        for change in knowledge.changes_between("go1.18", "go1.27")
    }


def test_schema_and_references_reject_malformed_documents(
    curriculum: Curriculum,
) -> None:
    document = cast(dict[str, object], copy.deepcopy(curriculum.to_dict()))
    objectives = cast(list[dict[str, object]], document["objectives"])
    objectives.append(copy.deepcopy(objectives[0]))
    with pytest.raises(ConfigurationError, match="Duplicate objective"):
        Curriculum.from_dict(document)
    document = cast(dict[str, object], copy.deepcopy(curriculum.to_dict()))
    cast(list[dict[str, object]], document["objectives"])[0]["prerequisites"] = [
        "missing"
    ]
    with pytest.raises(ConfigurationError, match="unknown identifier"):
        Curriculum.from_dict(document)
    document = cast(dict[str, object], copy.deepcopy(curriculum.to_dict()))
    document["schema_version"] = 2
    with pytest.raises(ConfigurationError, match="schema_version"):
        Curriculum.from_dict(document)
    document = cast(dict[str, object], copy.deepcopy(curriculum.to_dict()))
    document["unexpected"] = True
    with pytest.raises(ConfigurationError, match="Additional properties"):
        Curriculum.from_dict(document)
    document = cast(dict[str, object], copy.deepcopy(curriculum.to_dict()))
    cast(dict[str, object], document["provenance"])["created_at"] = "not-a-timestamp"
    with pytest.raises(ConfigurationError, match="created_at"):
        Curriculum.from_dict(document)


def test_cyclic_prerequisites_are_rejected(curriculum: Curriculum) -> None:
    document = cast(dict[str, object], copy.deepcopy(curriculum.to_dict()))
    objectives = cast(list[dict[str, object]], document["objectives"])
    first, second = objectives[0]["objective_id"], objectives[1]["objective_id"]
    objectives[0]["prerequisites"] = [second]
    objectives[1]["prerequisites"] = [first]
    document["relationships"] = [
        {
            "relationship_id": f"edge-{i}",
            "source_objective_id": source,
            "target_objective_id": target,
            "relationship_type": "requires",
            "basis": "human",
            "justification": "Review prerequisite",
            "knowledge_relationship_ref": None,
            "evidence_ids": [],
        }
        for i, (source, target) in enumerate(((first, second), (second, first)))
    ]
    with pytest.raises(ConfigurationError, match="cycle"):
        Curriculum.from_dict(document)


def test_sequence_edges_only_apply_to_declared_versions(
    knowledge: LanguageKnowledge,
) -> None:
    technical = knowledge.relationships[0]
    sequence = replace(
        technical,
        relationship_type=RelationType.REQUIRES,
        basis=RelationBasis.LEARNING_SEQUENCE,
        versions=("go1.27",),
    )
    updated = replace(knowledge, relationships=(*knowledge.relationships, sequence))
    result = generate_curriculum(updated, GenerationRequest("go", "go1.27"))
    source = next(
        item
        for item in result.objectives
        if item.knowledge_refs[0].entity_id == sequence.source_id
    )
    target = next(
        item
        for item in result.objectives
        if item.knowledge_refs[0].entity_id == sequence.target_id
    )
    assert source.prerequisites == (target.objective_id,)
    assert all(
        target.objective_id in path.objective_ids
        for path in result.learning_paths
        if source.objective_id in path.objective_ids
    )
    full_path = result.learning_paths[0].objective_ids
    assert full_path.index(target.objective_id) < full_path.index(source.objective_id)
    assert not validate_curriculum(result, updated).errors


def test_evidence_and_version_mismatches_fail_validation(
    curriculum: Curriculum, knowledge: LanguageKnowledge
) -> None:
    first = curriculum.objectives[0]
    wrong_reference = replace(
        first.knowledge_refs[0], evidence_ids=("go-release-history",)
    )
    changed = replace(
        curriculum,
        objectives=(
            replace(first, knowledge_refs=(wrong_reference,)),
            *curriculum.objectives[1:],
        ),
    )
    report = validate_curriculum(changed, knowledge)
    assert report.status == "invalid"
    assert any("not linked" in error for error in report.errors)
    report = validate_curriculum(
        replace(curriculum, language_version="go1.99"), knowledge
    )
    assert report.status == "invalid"
    assert any("does not declare" in error for error in report.errors)


def test_review_publication_and_immutability(
    store: LocalCurriculumStore, curriculum: Curriculum, knowledge: LanguageKnowledge
) -> None:
    licensed = replace(curriculum, license="test-license")
    path = store.save_proposal(licensed, knowledge)
    original = path.read_bytes()
    with pytest.raises(InvalidInputError, match="under review"):
        store.approve(
            licensed.curriculum_id,
            version="0.1.0",
            reviewer_id="alice",
            comment="approve",
        )
    store.review(
        licensed.curriculum_id, version="0.1.0", reviewer_id="alice", comment="reviewed"
    )
    store.reject(
        licensed.curriculum_id, version="0.1.0", reviewer_id="alice", comment="revise"
    )
    store.review(
        licensed.curriculum_id,
        version="0.1.0",
        reviewer_id="alice",
        comment="reviewed again",
    )
    store.approve(
        licensed.curriculum_id, version="0.1.0", reviewer_id="alice", comment="approved"
    )
    store.publish(
        licensed.curriculum_id, version="0.1.0", reviewer_id="alice", comment="publish"
    )
    assert (
        store.get(licensed.curriculum_id, "0.1.0").status == CurriculumStatus.PUBLISHED
    )
    assert path.read_bytes() == original
    with pytest.raises(InvalidInputError, match="already exists"):
        store.save_proposal(licensed, knowledge)
    next_revision = replace(
        licensed, curriculum_version="0.1.1", previous_version="0.1.0"
    )
    store.save_proposal(next_revision, knowledge)
    assert (
        store.get(licensed.curriculum_id, "0.1.0").status == CurriculumStatus.PUBLISHED
    )
    assert (
        store.diff(licensed.curriculum_id, "0.1.0", "0.1.1")["changed_objectives"] == []
    )
    raw = json.loads(path.read_text())
    raw["description"] = "Modified after approval"
    path.write_text(json.dumps(raw))
    with pytest.raises(ConfigurationError, match="content changed"):
        store.get(licensed.curriculum_id, "0.1.0")


def test_unlicensed_revision_cannot_be_published(
    store: LocalCurriculumStore, curriculum: Curriculum, knowledge: LanguageKnowledge
) -> None:
    store.save_proposal(curriculum, knowledge)
    store.review(
        curriculum.curriculum_id, version="0.1.0", reviewer_id="r", comment="review"
    )
    store.approve(
        curriculum.curriculum_id, version="0.1.0", reviewer_id="r", comment="approve"
    )
    with pytest.raises(InvalidInputError, match="license"):
        store.publish(
            curriculum.curriculum_id,
            version="0.1.0",
            reviewer_id="r",
            comment="publish",
        )


def test_export_import_snapshot_and_untrusted_status(
    store: LocalCurriculumStore,
    curriculum: Curriculum,
    knowledge: LanguageKnowledge,
    tmp_path: Path,
) -> None:
    store.save_proposal(curriculum, knowledge)
    store.review(
        curriculum.curriculum_id, version="0.1.0", reviewer_id="r", comment="review"
    )
    store.approve(
        curriculum.curriculum_id, version="0.1.0", reviewer_id="r", comment="approve"
    )
    destination = tmp_path / "package.json"
    store.export_file(curriculum.curriculum_id, destination, "0.1.0")
    with pytest.raises(InvalidInputError, match="overwrite"):
        store.export_file(curriculum.curriculum_id, destination, "0.1.0")
    imported_store = LocalCurriculumStore(LocalEnvironment(tmp_path / "other"))
    imported = imported_store.import_file(destination)
    assert imported.status == CurriculumStatus.DRAFT
    assert imported_store.knowledge_snapshot(imported) == knowledge
    assert (
        imported_store.review_history(
            imported.curriculum_id, imported.curriculum_version
        )[0]["event_type"]
        == "imported"
    )
    assert destination.is_file()
    raw = json.loads(destination.read_text())
    raw["knowledge_snapshot"]["entities"][0]["description"] = "tampered"
    destination.write_text(json.dumps(raw))
    with pytest.raises(InvalidInputError, match="snapshot"):
        LocalCurriculumStore(LocalEnvironment(tmp_path / "third")).import_file(
            destination
        )


def test_import_rejects_malformed_and_unsafe_input(
    store: LocalCurriculumStore, curriculum: Curriculum, tmp_path: Path
) -> None:
    source = tmp_path / "source.json"
    source.write_text("{", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="Invalid JSON"):
        store.import_file(source)
    value = curriculum.to_dict()
    value["curriculum_id"] = "../escape"
    source.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ConfigurationError, match="curriculum_id"):
        store.import_file(source)
    link = tmp_path / "link.json"
    link.symlink_to(source)
    with pytest.raises(InvalidInputError, match="non-symbolic-link"):
        store.import_file(link)


def test_knowledge_change_impact_tracks_evidence(
    store: LocalCurriculumStore, curriculum: Curriculum, knowledge: LanguageKnowledge
) -> None:
    store.save_proposal(curriculum, knowledge)
    evidence = knowledge.evidence[0]
    modified = replace(
        knowledge,
        evidence=(
            replace(evidence, verification_method="new evidence"),
            *knowledge.evidence[1:],
        ),
    )
    report = store.change_impact(curriculum, modified)
    assert evidence.evidence_id in cast(list[str], report["changed_evidence_ids"])
    assert report["affected_objectives"]
    assert report["affected_modules"]
    assert report["affected_learning_paths"]


def test_go_bundled_artifact_and_cli(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Exercises the local review lifecycle on the bundled revision, so hide its
    # shipped project approval (ADR 0024; tested in test_curriculum_approval).
    monkeypatch.setattr(store_module, "_bundled_approval_documents", lambda: ())
    initialize_environment(tmp_path)
    store = LocalCurriculumStore(LocalEnvironment(tmp_path))
    bundled = store.get("go-go1-27-curriculum", "0.1.0")
    knowledge = store.knowledge_snapshot(bundled)
    regenerated = generate_curriculum(
        knowledge,
        GenerationRequest("go", "go1.27"),
        created_at=datetime.fromisoformat(bundled.created_at),
    )
    # 0.1.0 was generated before the outcome templates were reworded
    # (FEATURE-031); everything else is still reproduced exactly.
    old_outcomes = {item.objective_id: item.outcome for item in bundled.objectives}
    assert regenerated != bundled
    assert (
        replace(
            regenerated,
            objectives=tuple(
                replace(item, outcome=old_outcomes[item.objective_id])
                for item in regenerated.objectives
            ),
        )
        == bundled
    )
    assert main(["--path", str(tmp_path), "curriculum", "list"]) == 0
    listed = capsys.readouterr().out
    assert "go-go1-27-curriculum@0.1.0" in listed
    assert "go-go1-27-curriculum@0.2.0" in listed
    assert "go-go1-27-curriculum@0.3.0" in listed
    assert (
        main(
            ["--path", str(tmp_path), "curriculum", "validate", "go-go1-27-curriculum"]
        )
        == 0
    )
    assert (
        main(
            [
                "--path",
                str(tmp_path),
                "curriculum",
                "review",
                "go-go1-27-curriculum",
                "--reviewer",
                "alice",
                "--comment",
                "reviewed",
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "--path",
                str(tmp_path),
                "curriculum",
                "approve",
                "go-go1-27-curriculum",
                "--reviewer",
                "alice",
                "--comment",
                "approved",
            ]
        )
        == 2
    )
    assert (
        main(
            [
                "--path",
                str(tmp_path),
                "curriculum",
                "approve",
                "go-go1-27-curriculum",
                "--reviewer",
                "alice",
                "--comment",
                "approved",
                "--yes",
            ]
        )
        == 0
    )
    # validate and approve report against the current model, whose
    # standard-library members have no objectives (Q-090, FEATURE-041).
    out = capsys.readouterr().out
    assert '"status": "incomplete"' in out
    assert '"errors": []' in out
    assert '"api-strings-builder"' in out
    assert (
        main(
            [
                "--path",
                str(tmp_path),
                "curriculum",
                "generate",
                "--language-version",
                "go1.27",
            ]
        )
        == 0
    )
    # Local generation continues from the latest revision, the bundled 0.3.0.
    assert "@0.3.1" in capsys.readouterr().out
    assert (
        main(
            [
                "--path",
                str(tmp_path),
                "curriculum",
                "diff",
                "go-go1-27-curriculum",
                "0.3.0",
                "0.3.1",
            ]
        )
        == 0
    )


# FEATURE-054: an absent entity is unavailable, not unknown.


def _absent(
    knowledge: LanguageKnowledge, entity_id: str, *versions: str
) -> LanguageKnowledge:
    document = cast(dict[str, object], copy.deepcopy(knowledge.to_dict()))
    entity = next(
        item
        for item in cast(list[dict[str, object]], document["entities"])
        if item["entity_id"] == entity_id
    )
    for row in cast(list[dict[str, object]], entity["versions"]):
        if row["version_id"] in versions:
            row["state"] = "absent"
            row["evidence_refs"] = [cast(list[str], entity["evidence_refs"])[0]]
    return LanguageKnowledge.from_dict(document)


def test_absent_entities_are_left_out_but_not_reported_unknown(
    knowledge: LanguageKnowledge,
) -> None:
    changed = _absent(
        knowledge,
        "feature-generic-methods",
        "go1.18",
        "go1.23",
        "go1.26",
    )
    old = generate_curriculum(changed, GenerationRequest("go", "go1.18"))

    assert "feature-generic-methods" not in old.covered_entity_ids
    assert "feature-generic-methods" not in old.excluded_unknown_entity_ids
    unknown = len(old.excluded_unknown_entity_ids)
    gap = next((item for item in old.coverage_gaps if "unknown state" in item), None)
    if unknown:
        assert gap is not None and gap.startswith(f"{unknown} knowledge entities")
    else:
        assert gap is None
    report = validate_curriculum(old, changed)
    assert not any("feature-generic-methods" in item for item in report.errors)


def test_objective_using_an_absent_entity_is_refused(
    curriculum: Curriculum, knowledge: LanguageKnowledge
) -> None:
    entity_id = curriculum.objectives[0].knowledge_refs[0].entity_id
    changed = _absent(knowledge, entity_id, "go1.18", "go1.23", "go1.26", "go1.27")

    report = validate_curriculum(curriculum, changed)

    assert report.status == "invalid"
    assert f"Knowledge entity {entity_id!r} is absent in go1.27." in report.errors
    assert not any("Knowledge state changed" in item for item in report.errors)


# FEATURE-056 / C-014: an inferred claim citing a secondary source can be taught.

_SECONDARY = "owasp-example-cheat-sheet"
_AI = "ai-example-inference"


def _statuses(
    knowledge: LanguageKnowledge,
    *,
    secondary: tuple[str, ...] = (),
    official_inferred: tuple[str, ...] = (),
    ai: tuple[str, ...] = (),
    sequence: tuple[str, str] | None = None,
) -> LanguageKnowledge:
    document = cast(dict[str, object], copy.deepcopy(knowledge.to_dict()))
    evidence = cast(list[dict[str, object]], document["evidence"])
    template = evidence[0]
    evidence.append(
        {
            **template,
            "evidence_id": _SECONDARY,
            "source_type": "secondary_source",
            "source_identifier": "owasp_example",
            "source_url": "https://cheatsheetseries.owasp.org/example.html",
            "publisher": "OWASP Foundation",
            "retrieved_at": "2026-12-28",
            "license": "CC-BY-SA-4.0",
        }
    )
    evidence.append(
        {
            **template,
            "evidence_id": _AI,
            "source_type": "ai_inference",
            "source_identifier": "ai_example",
            "source_url": None,
            "verification_result": "indeterminate",
        }
    )
    for entity in cast(list[dict[str, object]], document["entities"]):
        entity_id = entity["entity_id"]
        rows = cast(list[dict[str, object]], entity["versions"])
        if entity_id in secondary:
            entity["assertion_status"] = "inferred"
            entity["evidence_refs"] = [_SECONDARY]
            for row in rows:
                row["evidence_refs"] = [_SECONDARY]
        elif entity_id in official_inferred:
            entity["assertion_status"] = "inferred"
        elif entity_id in ai:
            entity["assertion_status"] = "ai_interpretation"
            entity["evidence_refs"] = [_AI]
            for row in rows:
                row["evidence_refs"] = [_AI]
    if sequence is not None:
        relationships = cast(list[dict[str, object]], document["relationships"])
        relationships.append(
            {
                "source_id": sequence[0],
                "target_id": sequence[1],
                "relationship_type": "requires",
                "basis": "learning_sequence",
                "versions": ["go1.27"],
                "evidence_refs": [_SECONDARY],
                "verification_status": "inferred",
                "confidence": None,
                "explanation": "A secondary source teaches the target first.",
            }
        )
    return LanguageKnowledge.from_dict(document)


def _objective_for(result: Curriculum, entity_id: str) -> object | None:
    return next(
        (
            item
            for item in result.objectives
            if item.knowledge_refs[0].entity_id == entity_id
        ),
        None,
    )


def test_generation_secondary_source_inferred_only(
    knowledge: LanguageKnowledge,
) -> None:
    a, b, c = (
        "feature-variables-constants",
        "feature-control-flow",
        "feature-functions-methods",
    )
    changed = _statuses(knowledge, secondary=(a,), official_inferred=(b,), ai=(c,))

    result = generate_curriculum(changed, GenerationRequest("go", "go1.27"))

    objective = _objective_for(result, a)
    assert objective is not None
    reference = objective.knowledge_refs[0]  # type: ignore[attr-defined]
    assert reference.assertion_status == "inferred"
    assert _SECONDARY in reference.evidence_ids
    assert _objective_for(result, b) is None
    assert _objective_for(result, c) is None


def test_validation_accepts_secondary_inferred_rejects_others(
    curriculum: Curriculum, knowledge: LanguageKnowledge
) -> None:
    a, b, c = (
        "feature-variables-constants",
        "feature-control-flow",
        "feature-functions-methods",
    )
    changed = _statuses(knowledge, secondary=(a,), official_inferred=(b,), ai=(c,))
    generated = generate_curriculum(changed, GenerationRequest("go", "go1.27"))
    assert not validate_curriculum(generated, changed).errors

    errors = validate_curriculum(curriculum, changed).errors
    assert f"Knowledge entity {b!r} is not verified." in errors
    assert f"Knowledge entity {c!r} is not verified." in errors
    assert f"Knowledge entity {a!r} is not verified." not in errors


def test_generation_secondary_inferred_relationship_sequences(
    knowledge: LanguageKnowledge,
) -> None:
    a, b = "feature-variables-constants", "feature-control-flow"
    changed = _statuses(knowledge, secondary=(a, b), sequence=(b, a))

    result = generate_curriculum(changed, GenerationRequest("go", "go1.27"))

    source = _objective_for(result, b)
    target = _objective_for(result, a)
    assert source is not None and target is not None
    assert target.objective_id in source.prerequisites  # type: ignore[attr-defined]
    assert not validate_curriculum(result, changed).errors


def test_validation_expects_secondary_inferred_entities(
    knowledge: LanguageKnowledge,
) -> None:
    a = "feature-variables-constants"
    changed = _statuses(knowledge, secondary=(a,))
    generated = generate_curriculum(changed, GenerationRequest("go", "go1.27"))
    full = validate_curriculum(generated, changed)
    objective = _objective_for(generated, a)
    assert objective is not None
    without = replace(
        generated,
        objectives=tuple(
            item for item in generated.objectives if item is not objective
        ),
    )

    report = validate_curriculum(without, changed)

    assert full.denominator == len(generated.objectives)
    assert a in report.missing_entity_ids
