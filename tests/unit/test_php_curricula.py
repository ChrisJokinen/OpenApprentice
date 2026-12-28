"""PHP content package layer 4: curricula and taxonomy (FEATURE-049, FEATURE-050)."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from graphlib import TopologicalSorter
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.competency.taxonomy import (
    TaxonomyDocument,
    taxonomy_document_from_dict,
    uncovered_objectives,
    validate_taxonomy_document,
)
from open_apprentice.content import install_package, validate_package
from open_apprentice.curriculum.generation import (
    GenerationRequest,
    generate_curriculum,
    knowledge_fingerprint,
    validate_curriculum,
)
from open_apprentice.curriculum.models import (
    Curriculum,
    LearningMode,
    LearningObjective,
    ProficiencyLevel,
)
from open_apprentice.environment import initialize_environment
from open_apprentice.knowledge.models import LanguageKnowledge
from tests.unit.test_knowledge_entities import assert_only_absent_rows_changed

PACKAGE = Path(__file__).resolve().parents[2] / "content-packages" / "php"
SCRATCH = "php-8-5-curriculum"
UPGRADE = "php-8-0-to-8-5-upgrade-curriculum"
VERSION = "0.4.0"
TAXONOMY = "php-8-5-competencies-1.3.0"
LEVELS = ("beginner", "intermediate", "advanced", "professional")
RELEASES = ("8.1", "8.2", "8.3", "8.4", "8.5")
ENGINEERING_ENTITIES = frozenset(
    {"tool-composer", "tool-phpunit", "tool-phpstan", "tool-psalm"}
)


def _read(relative: str) -> dict[str, object]:
    path = PACKAGE / relative
    if not path.is_file():
        pytest.fail(f"{relative} is missing")
    return json.loads(path.read_text("utf-8"))  # type: ignore[no-any-return]


def _knowledge() -> LanguageKnowledge:
    return LanguageKnowledge.from_dict(_read("knowledge/php.json"))


def _curriculum(curriculum_id: str) -> Curriculum:
    return Curriculum.from_dict(_read(f"curricula/{curriculum_id}-{VERSION}.json"))


def _snapshot(curriculum: Curriculum) -> LanguageKnowledge:
    stem = curriculum.knowledge_snapshot_ref.removeprefix("sha256:")
    return LanguageKnowledge.from_dict(_read(f"curricula/snapshots/{stem}.json"))


def _taxonomy() -> TaxonomyDocument:
    return taxonomy_document_from_dict(_read(f"taxonomies/{TAXONOMY}.json"))


def _objectives(curriculum: Curriculum) -> dict[str, LearningObjective]:
    return {item.objective_id: item for item in curriculum.objectives}


def _entity(objective: LearningObjective) -> str:
    return objective.knowledge_refs[0].entity_id


def _closure(curriculum: Curriculum, seeds: set[str]) -> set[str]:
    objectives = _objectives(curriculum)
    result: set[str] = set()
    stack = list(seeds)
    while stack:
        current = stack.pop()
        if current not in result:
            result.add(current)
            stack.extend(objectives[current].prerequisites)
    return result


def test_l4_package_validates() -> None:
    package = validate_package(PACKAGE)

    assert package.label == "php-content@0.12.0"
    kinds = sorted(item.kind for item in package.files if item.kind != "assessment")
    assert kinds == ["curriculum", "curriculum", "knowledge", "snapshot", "taxonomy"]


def test_l4_curricula_validate_against_knowledge() -> None:
    knowledge = _knowledge()

    for curriculum_id in (SCRATCH, UPGRADE):
        curriculum = _curriculum(curriculum_id)
        report = validate_curriculum(curriculum, knowledge)
        assert report.errors == (), curriculum_id
        assert report.missing_entity_ids == (), curriculum_id
        assert curriculum.status == "draft", curriculum_id
        assert curriculum.curriculum_id == curriculum_id
        assert curriculum.language_version == "8.5"
        assert curriculum.knowledge_model_fingerprint == knowledge_fingerprint(
            _snapshot(curriculum)
        )
    upgrade = _curriculum(UPGRADE)
    assert upgrade.learning_mode == LearningMode.VERSION_UPGRADE
    assert upgrade.source_language_version == "8.0"


def test_l4_snapshot_is_knowledge_0_9_0_before_absent_states() -> None:
    # FEATURE-054 keeps the 0.3.0 snapshots: knowledge 0.10.0 changes only
    # unknown rows to absent ones.
    curriculum = _curriculum(SCRATCH)
    snapshot = _snapshot(curriculum)
    knowledge = _knowledge()

    assert _curriculum(UPGRADE).knowledge_snapshot_ref == (
        curriculum.knowledge_snapshot_ref
    )
    assert snapshot.language.metadata_version == "0.9.0"
    assert knowledge.language.metadata_version == "0.10.0"
    current = {entity.entity_id: entity for entity in knowledge.entities}
    assert current.keys() == {entity.entity_id for entity in snapshot.entities}
    for old_entity in snapshot.entities:
        assert_only_absent_rows_changed(old_entity, current[old_entity.entity_id])
    # At the curricula's own version nothing changes; at 8.0, the upgrade's
    # source version, only unknown rows became absent, both unavailable.
    assert [state for _, state in snapshot.entities_at("8.5")] == [
        state for _, state in knowledge.entities_at("8.5")
    ]
    unchanged = ("entities", "language")
    old, new = snapshot.to_dict(), knowledge.to_dict()
    assert {k: v for k, v in old.items() if k not in unchanged} == {
        k: v for k, v in new.items() if k not in unchanged
    }


def test_l4_scratch_covers_every_entity_and_level() -> None:
    curriculum = _curriculum(SCRATCH)
    knowledge = _knowledge()
    report = validate_curriculum(curriculum, knowledge)

    assert report.denominator == len(knowledge.entities)
    assert {_entity(item) for item in curriculum.objectives} == {
        item.entity_id for item in knowledge.entities
    }
    assert {item.proficiency_level.value for item in curriculum.objectives} == set(
        LEVELS
    )
    assert curriculum.proficiency_target == ProficiencyLevel.PROFESSIONAL
    assert curriculum.learning_mode == LearningMode.LEARN_FROM_SCRATCH


def test_l4_upgrade_selection_matches_generator() -> None:
    knowledge = _knowledge()
    fresh = generate_curriculum(
        knowledge,
        GenerationRequest(
            language_id="php",
            language_version="8.5",
            learning_mode=LearningMode.VERSION_UPGRADE,
            source_language_version="8.0",
        ),
        created_at=datetime(2026, 12, 23, tzinfo=UTC),
    )

    assert set(_objectives(_curriculum(UPGRADE))) == set(_objectives(fresh))


def test_l4_prerequisites_are_authored() -> None:
    for curriculum_id in (SCRATCH, UPGRADE):
        curriculum = _curriculum(curriculum_id)
        objectives = _objectives(curriculum)
        assert curriculum.relationships, curriculum_id
        for item in curriculum.relationships:
            key = (curriculum_id, item.relationship_id)
            assert item.relationship_type == "requires", key
            assert item.basis == "authored_learning_sequence", key
            assert item.justification.strip(), key
            assert item.evidence_ids, key
            joined = {
                evidence
                for objective_id in (item.source_objective_id, item.target_objective_id)
                for ref in objectives[objective_id].knowledge_refs
                for evidence in ref.evidence_ids
            }
            assert set(item.evidence_ids) <= joined, key


def test_l4_prerequisites_match_relationships() -> None:
    for curriculum_id in (SCRATCH, UPGRADE):
        curriculum = _curriculum(curriculum_id)
        targets: dict[str, set[str]] = {}
        for item in curriculum.relationships:
            targets.setdefault(item.source_objective_id, set()).add(
                item.target_objective_id
            )
        for objective in curriculum.objectives:
            assert set(objective.prerequisites) == targets.get(
                objective.objective_id, set()
            ), (curriculum_id, objective.objective_id)


def test_l4_prerequisite_levels_do_not_rise() -> None:
    curriculum = _curriculum(SCRATCH)
    objectives = _objectives(curriculum)

    for objective in curriculum.objectives:
        for prerequisite in objective.prerequisites:
            assert LEVELS.index(
                objectives[prerequisite].proficiency_level.value
            ) <= LEVELS.index(objective.proficiency_level.value), (
                objective.objective_id,
                prerequisite,
            )


def test_l4_upgrade_reuses_scratch_levels_and_prerequisites() -> None:
    scratch = _curriculum(SCRATCH)
    upgrade = _curriculum(UPGRADE)
    levels = {key: item.proficiency_level for key, item in _objectives(scratch).items()}
    edges = {
        (item.source_objective_id, item.target_objective_id)
        for item in scratch.relationships
    }

    for objective in upgrade.objectives:
        assert objective.proficiency_level == levels[objective.objective_id]
    for item in upgrade.relationships:
        assert (item.source_objective_id, item.target_objective_id) in edges


def test_l4_paths_are_meaningful() -> None:
    curriculum = _curriculum(SCRATCH)
    paths = {item.path_id: item for item in curriculum.learning_paths}
    objectives = _objectives(curriculum)

    for path in curriculum.learning_paths:
        assert len(path.objective_ids) >= 2, path.path_id
    assert set(paths["path-php-8-5-all"].objective_ids) == set(objectives)
    for rank, level in enumerate(LEVELS):
        expected = {
            key
            for key, item in objectives.items()
            if LEVELS.index(item.proficiency_level.value) <= rank
        }
        assert set(paths[f"path-php-8-5-{level}"].objective_ids) == expected, level


def test_l4_upgrade_paths_follow_releases() -> None:
    curriculum = _curriculum(UPGRADE)
    paths = {item.path_id: item for item in curriculum.learning_paths}
    objectives = _objectives(curriculum)
    changes = _knowledge().changes

    assert set(paths) == {"path-php-8-0-to-8-5-all"} | {
        f"path-php-8-0-to-{release.replace('.', '-')}" for release in RELEASES
    }
    in_release: set[str] = set()
    for release in RELEASES:
        changed = {
            item.affected_entity for item in changes if item.target_version == release
        }
        seeds = {key for key, item in objectives.items() if _entity(item) in changed}
        path = paths[f"path-php-8-0-to-{release.replace('.', '-')}"]
        assert set(path.objective_ids) == _closure(curriculum, seeds), release
        in_release |= seeds
    assert in_release == set(objectives)


def test_l4_taxonomy_maps_every_objective() -> None:
    taxonomy = _taxonomy()
    curriculum = _curriculum(SCRATCH)

    validate_taxonomy_document(taxonomy, curriculum, _knowledge())
    assert uncovered_objectives(taxonomy, curriculum) == ()
    assert 20 <= len(taxonomy.competencies) <= 27
    assert taxonomy.review.status == "draft"
    assert (taxonomy.curriculum_id, taxonomy.curriculum_version) == (SCRATCH, VERSION)
    mapped = [
        objective_id
        for item in taxonomy.competencies
        for objective_id in item.curriculum_objective_ids
    ]
    assert len(mapped) == len(set(mapped))


def test_l4_taxonomy_separates_language_from_engineering() -> None:
    categories = set()
    for item in _taxonomy().competencies:
        engineering = any(
            entity in ENGINEERING_ENTITIES or entity.startswith("concept-composer-")
            for entity in item.knowledge_entity_ids
        )
        expected = "software_engineering" if engineering else "programming_language"
        assert item.category == expected, item.competency_id
        categories.add(item.category)
    assert categories == {"software_engineering", "programming_language"}


def test_l4_taxonomy_prerequisites_are_known_and_acyclic() -> None:
    competencies = {item.competency_id: item for item in _taxonomy().competencies}

    graph = {key: set(item.prerequisite_ids) for key, item in competencies.items()}
    for key, prerequisites in graph.items():
        assert prerequisites <= set(competencies), key
    tuple(TopologicalSorter(graph).static_order())


def test_l4_provenance_marks_ai_drafted_judgments() -> None:
    for curriculum_id in (SCRATCH, UPGRADE):
        curriculum = _curriculum(curriculum_id)
        assert curriculum.ai_assisted, curriculum_id
        assert "AI-drafted" in curriculum.description, curriculum_id
        assert "maintainer review" in curriculum.description, curriculum_id
    provenance = _taxonomy().provenance
    assert "AI-drafted" in provenance
    assert "maintainer review" in provenance


def test_l4_installed_package_lists_both_curricula(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    environment = initialize_environment(tmp_path / "env")
    install_package(environment, PACKAGE)
    capsys.readouterr()

    assert main(["curriculum", "list", "--path", str(tmp_path / "env")]) == 0
    output = capsys.readouterr().out
    assert SCRATCH in output
    assert UPGRADE in output


def test_l4_type_scalar_outcome_reads_correctly() -> None:
    outcome = _objectives(_curriculum(SCRATCH))["objective-type-scalar"].outcome

    assert "strings" not in outcome


# FEATURE-049 final review


def _competency_of() -> dict[str, str]:
    return {
        objective_id: item.competency_id
        for item in _taxonomy().competencies
        for objective_id in item.curriculum_objective_ids
    }


def test_final_importance_matches_required_lists() -> None:
    for curriculum_id in (SCRATCH, UPGRADE):
        curriculum = _curriculum(curriculum_id)
        required = {
            item.objective_id
            for item in curriculum.objectives
            if item.importance == "required"
        }
        assert required == set(_objectives(curriculum)), curriculum_id
        for group in (*curriculum.modules, *curriculum.learning_paths):
            assert set(group.required_objective_ids) <= required, curriculum_id


def test_final_outcomes_read_correctly() -> None:
    bad = re.compile(
        r"\)s\b|\b(nulls|mixeds|nevers|voids)\b|on a PHP module"
        r"|general programming idea|\b(throwable|traversable),|^Write [a-z]+ operator"
        r"|uses match expression"
    )
    for curriculum_id in (SCRATCH, UPGRADE):
        for item in _curriculum(curriculum_id).objectives:
            assert not bad.search(item.outcome), (item.objective_id, item.outcome)


def test_final_path_levels_never_decrease() -> None:
    for curriculum_id in (SCRATCH, UPGRADE):
        curriculum = _curriculum(curriculum_id)
        objectives = _objectives(curriculum)
        for path in curriculum.learning_paths:
            ranks = [
                LEVELS.index(objectives[key].proficiency_level.value)
                for key in path.objective_ids
            ]
            assert ranks == sorted(ranks), (curriculum_id, path.path_id)


def test_final_competency_prerequisites_cover_objective_prerequisites() -> None:
    competencies = {item.competency_id: item for item in _taxonomy().competencies}
    owner = _competency_of()

    def ancestors(key: str) -> set[str]:
        out: set[str] = set()
        stack = list(competencies[key].prerequisite_ids)
        while stack:
            current = stack.pop()
            if current not in out:
                out.add(current)
                stack.extend(competencies[current].prerequisite_ids)
        return out

    for objective in _curriculum(SCRATCH).objectives:
        mine = owner[objective.objective_id]
        for prerequisite in objective.prerequisites:
            theirs = owner[prerequisite]
            assert theirs == mine or theirs in ancestors(mine), (
                objective.objective_id,
                prerequisite,
            )


def test_final_justifications_are_accurate() -> None:
    texts = {
        item.relationship_id: item.justification
        for item in _curriculum(SCRATCH).relationships
    }

    constants = texts["requires-feature-typed-class-constants--type-union"]
    assert "any type declaration" not in constants
    assert all(name in constants for name in ("void", "never", "callable"))
    assert (
        "1, 0, or false" in texts["requires-api-preg-match--semantic-equality-identity"]
    )
    assert texts["requires-stdlib-date--type-object"] != "Dates and times are objects."
    assert (
        "decides when"
        in texts["requires-concept-reference-counting-gc--semantic-copy-on-write"]
    )


def test_l4b_scope_gap_is_closed() -> None:
    description = _curriculum(SCRATCH).description

    assert "does not yet cover" not in description
    assert "control structures" not in description
