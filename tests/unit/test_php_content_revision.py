"""PHP content package: revision from the taxonomy review (FEATURE-053)."""

from __future__ import annotations

import json
import shutil
import subprocess
from functools import cache
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2] / "content-packages" / "php"
BASE = "a90d9ec"  # main before the revision: php-content 0.8.0
SNAPSHOTS = ("8.0", "8.1", "8.2", "8.3", "8.4", "8.5")
REVISION_RECORD = "docs/reviews/php-content-revision-0.9.0.md"

# New entity -> the competency its objective is mapped to.
NEW_ENTITIES = {
    "semantic-bool-conversion": "php-scalars-and-juggling",
    "semantic-array-comparison": "php-arrays",
    "semantic-typed-properties": "php-classes-and-objects",
    "api-set-error-handler": "php-errors-and-exceptions",
    "concept-psr-20": "php-interoperability-interfaces",
    "api-datetimezone": "php-dates-and-times",
    "api-preg-quote": "php-regular-expressions",
    "api-preg-replace": "php-regular-expressions",
    "api-preg-match-all": "php-regular-expressions",
    "api-preg-split": "php-regular-expressions",
    "api-parse-url": "php-spl-and-uris",
    "semantic-error-display-settings": "php-runtime-and-configuration",
    "api-ini-get": "php-runtime-and-configuration",
}

# The construct an assessment must name, in a task or a limitation, when it
# maps the new entity's objective.
NEW_ENTITY_KEYWORDS = {
    "semantic-bool-conversion": "falsy",
    "semantic-array-comparison": "===",
    "semantic-typed-properties": "typed propert",
    "api-set-error-handler": "set_error_handler",
    "concept-psr-20": "ClockInterface",
    "api-datetimezone": "DateTimeZone",
    "api-preg-quote": "preg_quote",
    "api-preg-replace": "preg_replace",
    "api-preg-match-all": "preg_match_all",
    "api-preg-split": "preg_split",
    "api-parse-url": "parse_url",
    "semantic-error-display-settings": "display_errors",
    "api-ini-get": "ini_get",
}

# Competency -> prerequisites the review added (decisions 1, 6, 14, 15,
# 18, 19, 20, 21, 24, 25).
ADDED_EDGES = {
    "php-scalars-and-juggling": {"php-language-basics"},
    "php-first-scripts": {"php-arrays"},
    "php-references-and-memory": {"php-classes-and-objects"},
    "php-namespaces-and-autoloading": {"php-classes-and-objects"},
    "php-testing-and-static-analysis": {"php-errors-and-exceptions"},
    "php-json-and-serialization": {"php-errors-and-exceptions"},
    "php-dates-and-times": {"php-errors-and-exceptions"},
    "php-security-primitives": {"php-errors-and-exceptions"},
    "php-spl-and-uris": {"php-errors-and-exceptions"},
    "php-interoperability-interfaces": {"php-testing-and-static-analysis"},
}

# (entity, text) the knowledge model must contain after the review.
FACT_FIXES = (
    ("semantic-array-key-coercion", "truncated toward zero"),
    ("semantic-array-key-coercion", "deprecated"),
    ("api-hash-equals", "may reveal its length"),
    ("feature-loops", "raises a warning and skips the loop"),
    ("feature-closures", "constant expressions"),
    ("feature-exceptions", "getPrevious()"),
    ("api-htmlspecialchars", "href"),
    ("api-filter-var", "=== false"),
    ("api-json-decode", "JSON_THROW_ON_ERROR"),
    ("api-json-encode", "JSON_PRESERVE_ZERO_FRACTION"),
    ("api-preg-match", "\\z"),
    ("api-preg-match", "preg_last_error_msg()"),
    ("tool-php-ini", "PHP_INI_SCAN_DIR"),
    ("tool-php-ini", "php --ini"),
    ("tool-php-ini", "php-cli.ini"),
    ("tool-php-ini", "fatal_error_backtraces"),
    ("semantic-numeric-strings", "an explicit (int) cast takes the prefix silently"),
    ("feature-closures", "Static closures (not arrow functions, and without use)"),
    ("semantic-clone-and-compare", "from a scope allowed to write them"),
    ("semantic-closure-binding", "will be an error in PHP 9"),
    ("feature-traits", "a different property type is still an error"),
    ("feature-generators", "preserve_keys"),
    ("feature-generators", "send() passes a value back in"),
    ("semantic-copy-on-write", "rather than to each variable"),
    ("semantic-copy-on-write", "debug_zval_dump()"),
    ("concept-reference-counting-gc", "rather than each variable keeping a count"),
    ("concept-reference-counting-gc", "debug_zval_dump()"),
    ("feature-namespaces", "use function"),
    ("concept-composer-lock", "no effect on projects that depend on a library"),
    ("concept-composer-json", '"php": ">=8.5"'),
    ("api-datetimeimmutable", "gives 3 March"),
    ("stdlib-pcre", "u modifier"),
    ("stdlib-pcre", "NO_AUTO_CAPTURE"),
    # The FEATURE-053 final review.
    ("semantic-typed-properties", "except void, never, and callable"),
    ("semantic-bool-conversion", "SimpleXML"),
    ("api-datetimezone", "elapsed time"),
    ("api-datetimeimmutable", "2 March in a leap year"),
    ("stdlib-pcre", "makes the match fail with an error"),
    ("api-ini-get", "usually"),
    (
        "concept-reference-counting-gc",
        "counts the variables and references that share it",
    ),
    ("api-pdostatement", "allow-list"),
    ("api-pdostatement", "PDO::FETCH_ASSOC"),
    ("api-pdo", "rollBack()"),
    ("api-password-hash", "NUL byte throws"),
    ("api-splpriorityqueue", "no particular order"),
    ("api-uri-rfc3986-uri", "Uri\\InvalidUriException"),
)

# Text the review superseded; no package file may still contain it.
SUPERSEDED = (
    "leaks nothing to a timing attack",
    "uses its numeric prefix with a warning",
    "a float is truncated, a bool",
    "foreach issues an error for a value",
    "Closures can be used in constant expressions",
    "that already emitted E_WARNING, such as binding",
    '"php": ">=7.4"',
    # The FEATURE-053 final review.
    "any type except callable",
    "Every other value is true",
    "an invalid UTF-8 subject matches nothing",
    "counts the names that point to it",
    "Adding to a date follows the zone's wall-clock rules",
)


def _read(relative: str) -> dict[str, object]:
    path = PACKAGE / relative
    if not path.is_file():
        pytest.fail(f"{relative} is missing")
    return json.loads(path.read_text("utf-8"))  # type: ignore[no-any-return]


@cache
def _knowledge() -> dict[str, list[dict[str, object]]]:
    return _read("knowledge/php.json")  # type: ignore[return-value]


def _entities() -> dict[str, dict[str, object]]:
    return {str(item["entity_id"]): item for item in _knowledge()["entities"]}


def _evidence_urls() -> dict[str, str]:
    return {
        str(item["evidence_id"]): str(item["source_url"])
        for item in _knowledge()["evidence"]
    }


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return []


def _entity_text(entity_id: str) -> str:
    """The entity, its examples, and its change records as plain text."""
    parts = _strings(_entities()[entity_id])
    parts += [
        text
        for key, field in (
            ("examples", "related_entity"),
            ("changes", "affected_entity"),
        )
        for item in _knowledge()[key]
        if item[field] == entity_id
        for text in _strings(item)
    ]
    return "\n".join(parts)


def _taxonomy() -> dict[str, dict[str, object]]:
    document = _read("taxonomies/php-8-5-competencies-1.4.0.json")
    return {
        str(item["competency_id"]): item
        for item in document["competencies"]  # type: ignore[attr-defined]
    }


def _closure(competency_id: str) -> set[str]:
    taxonomy = _taxonomy()
    found: set[str] = set()
    pending = list(taxonomy[competency_id]["prerequisite_ids"])  # type: ignore[call-overload]
    while pending:
        item = pending.pop()
        if item not in found:
            found.add(item)
            pending.extend(taxonomy[item]["prerequisite_ids"])  # type: ignore[arg-type]
    return found


def _assessments() -> dict[str, dict[str, object]]:
    """Competency id -> its one assessment document."""
    found: dict[str, dict[str, object]] = {}
    for path in sorted((PACKAGE / "assessments").glob("*.json")):
        document = json.loads(path.read_text("utf-8"))
        # FEATURE-056 adds a code review beside the security practical.
        if not document["assessment_id"].endswith("-practical"):
            continue
        competency = document["plan"]["target_competencies"][0]["competency_id"]
        assert competency not in found, path.name
        found[competency] = document
    return found


def _git_show(path: str) -> str | None:
    git = shutil.which("git")
    if git is None:
        return None
    shown = subprocess.run(
        [git, "show", f"{BASE}:{path}"],
        cwd=PACKAGE,
        capture_output=True,
        text=True,
        check=False,
    )
    return shown.stdout if shown.returncode == 0 else None


def test_revision_new_entities_exist_and_cited() -> None:
    entities = _entities()
    urls = _evidence_urls()

    assert [item for item in NEW_ENTITIES if item not in entities] == []
    for entity_id in NEW_ENTITIES:
        versions = entities[entity_id]["versions"]
        assert [v["version_id"] for v in versions] == list(SNAPSHOTS), entity_id  # type: ignore[attr-defined]
        prefix = (
            "https://www.php-fig.org/psr/psr-20/"
            if entity_id == "concept-psr-20"
            else "https://www.php.net/manual/en/"
        )
        for version in versions:  # type: ignore[attr-defined]
            assert version["state"] != "unknown", entity_id
            assert any(
                urls[ref].startswith(prefix) for ref in version["evidence_refs"]
            ), entity_id


def test_revision_new_entities_have_one_example() -> None:
    examples = _knowledge()["examples"]

    for entity_id in NEW_ENTITIES:
        found = [item for item in examples if item["related_entity"] == entity_id]
        if entity_id == "concept-psr-20":
            # Layer 3b: PSRs are cited without runnable examples.
            assert found == []
            continue
        assert len(found) == 1, entity_id
        code = str(found[0]["code"])
        assert code.startswith("<?php\ndeclare(strict_types=1);"), entity_id
        assert "// Output:" in code, entity_id


def test_revision_fact_fixes_present() -> None:
    missing = [
        (entity_id, text)
        for entity_id, text in FACT_FIXES
        if text not in _entity_text(entity_id)
    ]

    assert missing == []
    versions = {
        str(v["version_id"]): v
        for v in _entities()["semantic-array-key-coercion"]["versions"]  # type: ignore[attr-defined]
    }
    assert versions["8.1"]["state"] == "changed"


def test_revision_stale_claims_gone() -> None:
    found = [
        (path.relative_to(PACKAGE).as_posix(), phrase)
        for path in sorted(PACKAGE.rglob("*.json"))
        for phrase in SUPERSEDED
        if phrase in path.read_text("utf-8")
    ]

    assert found == []


def test_revision_taxonomy_edges() -> None:
    taxonomy = _taxonomy()
    old_text = _git_show(
        "content-packages/php/taxonomies/php-8-5-competencies-1.1.0.json"
    )
    roots = [cid for cid, item in taxonomy.items() if not item["prerequisite_ids"]]

    assert roots == ["php-language-basics"]
    assert "php-language-basics" in _closure("php-scalars-and-juggling")
    for competency_id in taxonomy:
        assert competency_id not in _closure(competency_id), competency_id
    if old_text is None:
        pytest.skip("taxonomy 1.1.0 is not in this checkout's history")
    old = {
        item["competency_id"]: set(item["prerequisite_ids"])
        for item in json.loads(old_text)["competencies"]
    }
    old["php-language-basics"] = set()  # decision 1 flips this edge
    for competency_id, item in taxonomy.items():
        if competency_id not in old:
            continue  # added after the revision (FEATURE-056)
        expected = old[competency_id] | ADDED_EDGES.get(competency_id, set())
        assert set(item["prerequisite_ids"]) == expected, competency_id  # type: ignore[call-overload]


def test_revision_descriptions() -> None:
    taxonomy = _taxonomy()

    assert str(taxonomy["php-language-basics"]["description"]).endswith(
        "; how comparisons convert values of different types is covered in "
        "php-comparison."
    )
    assert "property" not in str(taxonomy["php-type-declarations"]["description"])


def test_revision_new_objectives_mapped() -> None:
    curriculum = _read("curricula/php-8-5-curriculum-0.5.0.json")
    objectives = {
        str(item["objective_id"])
        for item in curriculum["objectives"]  # type: ignore[attr-defined]
    }
    taxonomy = _taxonomy()

    for entity_id, competency_id in NEW_ENTITIES.items():
        objective = f"objective-{entity_id}"
        assert objective in objectives, entity_id
        mapped = taxonomy[competency_id]["curriculum_objective_ids"]
        assert objective in mapped, entity_id  # type: ignore[operator]


@pytest.mark.parametrize(
    "name", ["php-8-5-curriculum", "php-8-0-to-8-5-upgrade-curriculum"]
)
def test_revision_objective_ids_kept(name: str) -> None:
    old_text = _git_show(f"content-packages/php/curricula/{name}-0.2.0.json")
    if old_text is None:
        pytest.skip("the 0.2.0 curricula are not in this checkout's history")
    old = {item["objective_id"] for item in json.loads(old_text)["objectives"]}
    new = {
        str(item["objective_id"])
        for item in _read(f"curricula/{name}-0.5.0.json")["objectives"]  # type: ignore[attr-defined]
    }

    assert old - new == set()


def test_revision_old_versions_removed() -> None:
    curricula = sorted(path.name for path in (PACKAGE / "curricula").glob("*.json"))
    taxonomies = sorted(path.name for path in (PACKAGE / "taxonomies").glob("*.json"))
    snapshots = list((PACKAGE / "curricula" / "snapshots").glob("*.json"))

    assert curricula == [
        "php-8-0-to-8-5-upgrade-curriculum-0.5.0.json",
        "php-8-5-curriculum-0.5.0.json",
    ]
    assert taxonomies == ["php-8-5-competencies-1.4.0.json"]
    assert len(snapshots) == 1
    assert set(_assessments()) == set(_taxonomy())


CLASSES_MARK = "Classes are taught in php-classes-and-objects"
EXCEPTIONS_MARK = (
    "Throwing and catching exceptions are taught in php-errors-and-exceptions"
)
SCAFFOLDED = (
    "php-composer",
    "php-testing-and-static-analysis",
    "php-namespaces-and-autoloading",
)


def test_revision_limitations_match_closure() -> None:
    for competency_id, document in _assessments().items():
        closure = _closure(competency_id)
        limitations = " ".join(document["plan"]["limitations"])  # type: ignore[index]
        if "php-classes-and-objects" in closure:
            assert CLASSES_MARK not in limitations, competency_id
        if "php-errors-and-exceptions" in closure:
            assert EXCEPTIONS_MARK not in limitations, competency_id
        for scaffolded in SCAFFOLDED:
            if scaffolded in closure:
                assert f"taught in {scaffolded}" not in limitations, competency_id
                assert f"({scaffolded}" not in limitations, competency_id
                assert f", {scaffolded}" not in limitations, competency_id
    named = _assessments()
    for competency_id in (
        "php-namespaces-and-autoloading",
        "php-coding-standards",
        "php-composer",
        "php-testing-and-static-analysis",
        "php-interoperability-interfaces",
    ):
        text = " ".join(named[competency_id]["plan"]["limitations"])  # type: ignore[index]
        assert CLASSES_MARK not in text, competency_id
    for competency_id in (
        "php-testing-and-static-analysis",
        "php-interoperability-interfaces",
    ):
        text = " ".join(named[competency_id]["plan"]["limitations"])  # type: ignore[index]
        assert EXCEPTIONS_MARK not in text, competency_id


def test_revision_new_objectives_exercised_or_limited() -> None:
    assessments = _assessments()

    for entity_id, competency_id in NEW_ENTITIES.items():
        document = assessments[competency_id]
        assert f"objective-{entity_id}" in document["plan"]["curriculum_objective_ids"]  # type: ignore[index]
        # A debugging or explanation task exercises a construct as much as
        # the implementation instructions do.
        text = json.dumps(
            [
                document["instructions"],
                [task["description"] for task in document["plan"]["tasks"]],  # type: ignore[index]
                document["plan"]["limitations"],  # type: ignore[index]
            ],
            ensure_ascii=False,
        )
        assert NEW_ENTITY_KEYWORDS[entity_id] in text, entity_id


def test_revision_replaced_definitions_are_1_1_0() -> None:
    for path in sorted((PACKAGE / "assessments").glob("*.json")):
        document = json.loads(path.read_text("utf-8"))
        assert path.name.endswith(f"-{document['version']}.json"), path.name
        if document["assessment_id"].startswith("php-secure-development-"):
            continue  # FEATURE-056, not part of the revision
        if document["version"] == "1.1.0":
            assert REVISION_RECORD in document["provenance"], path.name
            assert "php-8-5-competencies 1.2.0" in document["provenance"], path.name
            assert "FEATURE-053" in document["provenance"], path.name
            continue
        assert document["version"] == "1.0.0", path.name
        old = _git_show(f"content-packages/php/assessments/{path.name}")
        if old is None:
            pytest.skip("php-content 0.8.0 is not in this checkout's history")
        assert path.read_text("utf-8") == old, path.name


def _authored_text() -> list[tuple[str, str]]:
    """Prose in the taxonomy, the curricula, and the knowledge entities."""
    found = [
        (path.name, text)
        for path in (
            *sorted((PACKAGE / "curricula").glob("*.json")),
            *sorted((PACKAGE / "taxonomies").glob("*.json")),
        )
        for text in _strings(json.loads(path.read_text("utf-8")))
    ]
    found += [
        (entity_id, text)
        for entity_id, entity in _entities().items()
        for text in _strings(entity)
    ]
    return found


def test_revision_authored_text_has_no_dropped_tokens() -> None:
    # A token lost to interpolation, such as $1 in a preg_replace outcome,
    # leaves two spaces where it stood.
    # leaves two spaces where it stood. Code (multi-line text) is indented.
    found = [
        item for item in _authored_text() if "  " in item[1] and "\n" not in item[1]
    ]

    assert found == []


def test_revision_scope_describes_the_revision() -> None:
    scope = json.dumps(_knowledge()["scope"], ensure_ascii=False)
    concepts = next(
        area["notes"]
        for area in _knowledge()["scope"]["areas"]  # type: ignore[index]
        if area["area_id"] == "concepts_and_relationships"
    )
    modeled, _, unmodeled = concepts.partition("are not modeled")[0].rpartition(
        "The accepted"
    )
    assert "18, and 20 are concepts" in modeled
    assert "PSR-20" not in unmodeled
    assert "2026-12-26" in scope
    assert "packagist.org" in scope
