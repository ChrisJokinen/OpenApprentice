"""The in-repository PHP content package, layers 1 to 3a (FEATURE-045 to 047)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.competency.models import EngineeringArea
from open_apprentice.competency.taxonomy import (
    taxonomy_document_from_dict,
    uncovered_engineering_areas,
)
from open_apprentice.content import install_package, validate_package
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.knowledge.models import (
    EntityKind,
    KnowledgeEntity,
    LanguageKnowledge,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore

PACKAGE = Path(__file__).resolve().parents[2] / "content-packages" / "php"
SNAPSHOTS = ("8.0", "8.1", "8.2", "8.3", "8.4", "8.5")

EXPECTED_ENTITIES = frozenset(
    {
        # Types and values
        "type-scalar",
        "type-null",
        "type-array",
        "type-object",
        "type-mixed",
        "type-never",
        "type-void",
        "type-nullable",
        "type-union",
        "type-intersection",
        "type-dnf",
        "semantic-type-juggling",
        "feature-strict-types",
        "semantic-numeric-strings",
        "semantic-integer-float-limits",
        "feature-typed-class-constants",
        # Variables, expressions, control flow, arrays, strings
        "semantic-variable-scope",
        "feature-references",
        "semantic-copy-on-write",
        "feature-static-variables",
        "semantic-equality-identity",
        "syntax-spaceship",
        "syntax-null-coalescing",
        "syntax-nullsafe",
        "feature-match",
        "syntax-pipe-operator",
        "syntax-spread-unpacking",
        "syntax-destructuring",
        "semantic-foreach-by-reference",
        "semantic-array-key-coercion",
        "feature-string-interpolation",
        "syntax-heredoc-nowdoc",
        "concept-bytes-vs-multibyte",
        # Functions, classes and objects
        "feature-named-arguments",
        "feature-default-variadic-parameters",
        "feature-closures",
        "feature-arrow-functions",
        "syntax-first-class-callable",
        "semantic-closure-binding",
        "feature-constructor-promotion",
        "semantic-visibility",
        "feature-asymmetric-visibility",
        "feature-property-hooks",
        "feature-readonly",
        "semantic-late-static-binding",
        "feature-abstract-final",
        "feature-interfaces",
        "feature-traits",
        "feature-enums",
        "feature-magic-methods",
        "semantic-clone-and-compare",
        "feature-new-in-initializers",
        "feature-override-attribute",
        "feature-anonymous-classes",
        # Errors, generators, fibers, attributes, namespaces, execution model
        "type-throwable-hierarchy",
        "feature-exceptions",
        "semantic-engine-errors-in-8-0",
        "feature-generators",
        "type-iterator-interfaces",
        "feature-fibers",
        "feature-attributes",
        "feature-namespaces",
        "feature-include-require",
        "concept-sapi",
        "concept-reference-counting-gc",
    }
)

# FEATURE-047: extensions, tools, and members (name -> extension).
EXPECTED_PACKAGES = frozenset(
    f"stdlib-{name}"
    for name in (
        "standard",
        "json",
        "date",
        "pcre",
        "spl",
        "pdo",
        "random",
        "mbstring",
        "filter",
        "hash",
        "uri",
    )
)
EXPECTED_TOOLS = frozenset({"tool-php-cli", "tool-php-ini", "tool-opcache"})
EXPECTED_MEMBERS = {
    **dict.fromkeys(
        (
            "str_contains",
            "str_starts_with",
            "str_ends_with",
            "strpos",
            "substr",
            "str_replace",
            "explode",
            "implode",
            "trim",
            "sprintf",
            "htmlspecialchars",
            "array_map",
            "array_filter",
            "array_reduce",
            "usort",
            "array_search",
            "in_array",
            "array_key_exists",
            "array_merge",
            "array_column",
            "array_is_list",
            "array_find",
            "array_first",
            "array_last",
            "count",
            "intdiv",
            "round",
            "unserialize",
            "password_hash",
            "password_verify",
            "file_get_contents",
            "file_put_contents",
            # FEATURE-053, from the taxonomy review.
            "set_error_handler",
            "parse_url",
            "ini_get",
        ),
        "stdlib-standard",
    ),
    **dict.fromkeys(
        ("json_encode", "json_decode", "json_validate", "JsonSerializable"),
        "stdlib-json",
    ),
    **dict.fromkeys(
        ("DateTimeImmutable", "DateTime", "DateInterval", "DateTimeZone"),
        "stdlib-date",
    ),
    **dict.fromkeys(
        (
            "preg_match",
            "preg_replace_callback",
            "preg_quote",
            "preg_replace",
            "preg_match_all",
            "preg_split",
        ),
        "stdlib-pcre",
    ),
    **dict.fromkeys(
        (
            "SplObjectStorage",
            "SplPriorityQueue",
            "spl_autoload_register",
            "LogicException",
            "RuntimeException",
        ),
        "stdlib-spl",
    ),
    **dict.fromkeys(("PDO", "PDOStatement"), "stdlib-pdo"),
    **dict.fromkeys(("Random\\Randomizer", "random_int"), "stdlib-random"),
    **dict.fromkeys(("mb_strlen", "mb_str_pad"), "stdlib-mbstring"),
    "filter_var": "stdlib-filter",
    "hash": "stdlib-hash",
    "hash_equals": "stdlib-hash",
    "Uri\\Rfc3986\\Uri": "stdlib-uri",
}
LAYER_3A_AREAS = ("standard_library", "apis", "toolchains")

# FEATURE-048: layer 3b, the ecosystem.
LAYER_3B_TOOLS = frozenset(
    {"tool-composer", "tool-phpunit", "tool-phpstan", "tool-psalm"}
)
LAYER_3B_COMPOSER = frozenset(
    {
        "concept-composer-json",
        "concept-composer-lock",
        "concept-composer-version-constraints",
        "concept-composer-autoload",
    }
)
LAYER_3B_PSRS = frozenset(
    f"concept-psr-{number}" for number in (1, 3, 4, 7, 11, 12, 15, 17, 18)
)
LAYER_3B_INTERFACE_PSRS = frozenset(
    f"concept-psr-{number}" for number in (3, 7, 11, 15, 17, 18)
)
# FEATURE-053: PSR-20 from the taxonomy review, cited like the layer 3b PSRs.
REVISION_PSRS = frozenset({"concept-psr-20"})
LAYER_3B = LAYER_3B_TOOLS | LAYER_3B_COMPOSER | LAYER_3B_PSRS | REVISION_PSRS
ECOSYSTEM_PUBLISHERS = {
    "https://getcomposer.org/": "Composer",
    "https://www.php-fig.org/": "PHP-FIG",
    "https://phpunit.de/": "PHPUnit",
    "https://docs.phpunit.de/": "PHPUnit",
    "https://phpstan.org/": "PHPStan",
    "https://psalm.dev/": "Psalm",
    "https://packagist.org/": "Packagist",
}
COMPOSER_OBSERVATION = "php-image-composer-2114"
# FEATURE-056: the security area. These entities teach from the OWASP Cheat
# Sheet Series, a secondary source, and are inferred (C-014).
OWASP_URL = "https://cheatsheetseries.owasp.org/"
OWASP_EVIDENCE = (
    "owasp-csrf-prevention",
    "owasp-authentication",
    "owasp-xss-prevention",
)
OWASP_ENTITIES = frozenset(
    {
        "concept-csrf",
        "concept-authentication-throttling",
        "concept-contextual-output-encoding",
    }
)
SECURITY_APIS = frozenset({"api-session-regenerate-id", "api-move-uploaded-file"})
# Security concepts whose behavior needs a request, a server, or time.
SECURITY_WITHOUT_EXAMPLES = frozenset(
    {
        "concept-session-security",
        "concept-file-uploads",
        "concept-keeping-current",
        "concept-production-error-reporting",
        "concept-authentication-throttling",
    }
)
# FEATURE-057: the debugging area. Xdebug facts a run can show rest on our
# own observation in the Xdebug test image and cite xdebug.org, which states
# no license (license null); step debugging cites xdebug.org alone.
XDEBUG_URL = "https://xdebug.org/docs/"
XDEBUG_OBSERVATION = "xdebug-image-353"
PHPDBG_OBSERVATION = "php-image-phpdbg-8514"
XDEBUG_NOTE = (
    "Xdebug 3.5 supports PHP 8.2 to 8.5; earlier Xdebug releases are not modeled."
)
XDEBUG_ENTITIES = frozenset(
    {
        "tool-xdebug",
        "concept-xdebug-modes",
        "concept-xdebug-develop-mode",
        "api-xdebug-info",
        "concept-xdebug-step-debugging",
    }
)
XDEBUG_EXAMPLE_TEST = "plugins/php/tests/test_php_xdebug_runs.py"
DEBUGGING_APIS = frozenset(
    {
        "api-debug-backtrace",
        "api-var-dump",
        "api-var-export",
        "api-print-r",
        "api-error-log",
        "api-assert",
        "api-register-shutdown-function",
        "api-error-get-last",
        "api-set-exception-handler",
        "api-xdebug-info",
    }
)
DEBUGGING_TOOLS = frozenset({"tool-phpdbg", "tool-xdebug"})
DEBUGGING_ENTITY_IDS = (
    DEBUGGING_APIS
    | DEBUGGING_TOOLS
    | XDEBUG_ENTITIES
    | {
        "semantic-exception-chaining",
        "concept-reading-stack-traces",
        "syntax-error-control-operator",
        "semantic-error-reporting-levels",
    }
)
DEBUGGING_WITHOUT_EXAMPLES = frozenset({"concept-xdebug-step-debugging"})
DEBUGGING_EXAMPLE_ATTRIBUTION = (
    "Written for OpenApprentice with AI assistance; pending review by "
    "ChrisJokinen (docs/reviews/php-debugging-knowledge-0.13.0.md)."
)
# FEATURE-059: the operations area. PHP-FPM and the bundled php.ini files
# also rest on our own observation in the FPM test image; the Composer
# entities cite getcomposer.org; FPM and pcntl examples run in the FPM image.
FPM_OBSERVATION = "php-fpm-image-8514"
FPM_EXAMPLE_TEST = "plugins/php/tests/test_php_fpm_runs.py"
# The bundled php.ini-production of PHP 8.3.0 and 8.4.0, from php-src: the
# basis of the 8.4 error_reporting change (FEATURE-059 final review).
PHP_SRC_URL = "https://github.com/php/php-src/blob/php-"
PHP_SRC_EVIDENCE = ("php-src-php-ini-production-830", "php-src-php-ini-production-840")
OPERATIONS_COMPOSER = frozenset(
    {
        "concept-composer-production-install",
        "concept-composer-autoloader-optimization",
        "concept-composer-platform-check",
    }
)
OPERATIONS_APIS = frozenset(
    {
        "api-fastcgi-finish-request",
        "api-opcache-get-status",
        "api-opcache-invalidate",
        "api-set-time-limit",
        "api-pcntl-signal",
        "api-pcntl-async-signals",
    }
)
OPERATIONS_TOOLS = frozenset({"tool-php-fpm"})
OPERATIONS_ENTITY_IDS = (
    OPERATIONS_APIS
    | OPERATIONS_TOOLS
    | OPERATIONS_COMPOSER
    | {
        "concept-fpm-process-manager",
        "concept-fpm-status-page",
        "concept-fpm-slow-log",
        "concept-opcache-production-settings",
        "feature-opcache-preloading",
        "concept-opcache-jit",
        "semantic-memory-limit",
        "semantic-request-size-limits",
        "concept-php-ini-production-files",
    }
)
OPERATIONS_WITHOUT_EXAMPLES = frozenset(
    {
        "concept-fpm-process-manager",
        "concept-fpm-status-page",
        "concept-fpm-slow-log",
        "concept-php-ini-production-files",
        "feature-opcache-preloading",
    }
)
FPM_EXAMPLES = frozenset(
    {"api-fastcgi-finish-request", "api-pcntl-signal", "api-pcntl-async-signals"}
)
OPERATIONS_EXAMPLE_ATTRIBUTION = (
    "Written for OpenApprentice with AI assistance; pending review by "
    "ChrisJokinen (docs/reviews/php-operations-knowledge-0.14.0.md)."
)
SECURITY_PREFIXES = (
    "concept-untrusted-input",
    "concept-sql-injection",
    "concept-filesystem-security",
    "concept-csrf",
    "concept-contextual-output-encoding",
    "api-session-regenerate-id",
    "api-move-uploaded-file",
)
SECURITY_EXAMPLE_ATTRIBUTION = (
    "Written for OpenApprentice with AI assistance; pending review by "
    "ChrisJokinen (docs/reviews/php-security-knowledge-0.12.0.md)."
)


def _api_id(name: str) -> str:
    return "api-" + name.lower().replace("_", "-").replace("\\", "-")


def _document() -> dict[str, object]:
    value = json.loads((PACKAGE / "knowledge" / "php.json").read_text("utf-8"))
    assert isinstance(value, dict)
    return value


def _model() -> LanguageKnowledge:
    return LanguageKnowledge.from_dict(_document())


def _evidence_urls() -> dict[str, str]:
    return {item.evidence_id: item.source_url for item in _model().evidence}


# AC-1


def test_ac1_package_validates() -> None:
    package = validate_package(PACKAGE)

    assert package.label == "php-content@0.14.0"
    assert "knowledge" in {item.kind for item in package.files}


def test_ac1_cli_validate_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["content", "validate", str(PACKAGE)]) == 0
    lines = capsys.readouterr().out.splitlines()

    assert lines[0].startswith("php-content@0.14.0 is valid")
    assert lines[1:] == [
        "php-8-5-competencies@1.5.0: engineering areas not covered: design, "
        "implementation, problem_solving."
    ]


def test_php_taxonomy_engineering_areas() -> None:
    document = taxonomy_document_from_dict(
        json.loads(
            (PACKAGE / "taxonomies" / "php-8-5-competencies-1.5.0.json").read_text(
                encoding="utf-8"
            )
        )
    )
    areas = {
        item.competency_id: item.engineering_area for item in document.competencies
    }

    assert areas["php-composer"] == EngineeringArea.MAINTENANCE
    assert areas["php-testing-and-static-analysis"] == EngineeringArea.TESTING
    assert areas["php-secure-development"] == EngineeringArea.SECURITY
    assert areas["php-debugging"] == EngineeringArea.DEBUGGING
    assert uncovered_engineering_areas(document) == (
        EngineeringArea.DESIGN,
        EngineeringArea.IMPLEMENTATION,
        EngineeringArea.PROBLEM_SOLVING,
    )


# AC-2


def test_ac2_php_loads_beside_go(tmp_path: Path) -> None:
    initialize_environment(tmp_path / "env")
    environment = LocalEnvironment(tmp_path / "env")
    install_package(environment, PACKAGE)

    store = JsonKnowledgeStore(environment)

    assert {"go", "php"} <= set(store.list_languages())
    assert store.get("php").language.name == "PHP"


def test_metadata_and_versions() -> None:
    model = _model()

    assert model.language.language_id == "php"
    assert model.language.metadata_version == "0.14.0"
    assert tuple(item.version_id for item in model.versions) == SNAPSHOTS
    assert "8.5" in model.language.current_versions
    assert model.version("8.5").support_status == "current"
    for version in model.versions:
        assert "php-supported-versions" in version.documentation_refs


# AC-3


def test_ac3_every_entity_has_each_snapshot_once() -> None:
    for entity in _model().entities:
        assert tuple(item.version_id for item in entity.versions) == SNAPSHOTS, (
            entity.entity_id
        )
        for record in entity.versions:
            assert record.evidence_refs, (entity.entity_id, record.version_id)


def test_ac3_entities_cite_php_net() -> None:
    urls = _evidence_urls()
    for entity in _model().entities:
        if entity.entity_id in LAYER_3B:
            continue
        refs = set(entity.evidence_refs)
        for record in entity.versions:
            refs.update(record.evidence_refs)
        assert refs, entity.entity_id
        for ref in refs:
            if entity.entity_id in OWASP_ENTITIES and urls[ref].startswith(OWASP_URL):
                continue
            if ref in (XDEBUG_OBSERVATION, PHPDBG_OBSERVATION, FPM_OBSERVATION):
                continue
            if ref in PHP_SRC_EVIDENCE:
                assert urls[ref].startswith(PHP_SRC_URL), ref
                continue
            if entity.entity_id in XDEBUG_ENTITIES:
                assert urls[ref].startswith(XDEBUG_URL), (entity.entity_id, ref)
                continue
            if entity.entity_id in OPERATIONS_COMPOSER:
                if ref == COMPOSER_OBSERVATION:
                    continue
                assert urls[ref].startswith("https://getcomposer.org/"), ref
                continue
            assert urls[ref].startswith("https://www.php.net/"), (entity.entity_id, ref)


def test_ac3_expected_entities_present() -> None:
    present = {entity.entity_id for entity in _model().entities}

    assert sorted(EXPECTED_ENTITIES - present) == []


def test_evidence_fields() -> None:
    evidence = _document()["evidence"]
    others = [
        item["evidence_id"]
        for item in evidence  # type: ignore[attr-defined]
        if item["source_type"] != "official_documentation"
    ]
    assert others == [
        "php-examples-8514",
        COMPOSER_OBSERVATION,
        *OWASP_EVIDENCE,
        XDEBUG_OBSERVATION,
        PHPDBG_OBSERVATION,
        FPM_OBSERVATION,
    ]
    for item in evidence:  # type: ignore[attr-defined]
        if item["evidence_id"] in (
            XDEBUG_OBSERVATION,
            PHPDBG_OBSERVATION,
            FPM_OBSERVATION,
        ):
            assert item["source_type"] == "toolchain_observation"
            assert item["publisher"] == "OpenApprentice contributors"
            assert item["license"] == "CC-BY-4.0"
            continue
        if str(item["source_url"]).startswith(XDEBUG_URL):
            assert item["source_type"] == "official_documentation"
            assert item["publisher"] == "Derick Rethans (xdebug.org)"
            assert item["license"] is None
            assert item["retrieved_at"] == "2026-12-28"
            continue
        if item["evidence_id"] in OWASP_EVIDENCE:
            assert item["source_type"] == "secondary_source"
            assert item["source_url"].startswith(OWASP_URL)
            assert item["publisher"] == "OWASP Foundation"
            assert item["license"] == "CC-BY-SA-4.0"
            assert item["retrieved_at"] == "2026-12-28"
            continue
        if item["source_type"] != "official_documentation":
            continue
        if item["evidence_id"] in PHP_SRC_EVIDENCE:
            assert item["source_url"].startswith(PHP_SRC_URL)
            assert item["publisher"] == "The PHP Group"
            assert item["license"] == "PHP-3.01"
            continue
        if item["source_url"].startswith(tuple(ECOSYSTEM_PUBLISHERS)):
            continue
        assert item["publisher"] == "The PHP Documentation Group"
        assert item["source_url"].startswith("https://www.php.net/")
        assert item["retrieved_at"]
        assert item["publication_date"] is None
        assert item["content_hash"] is None
        assert item["excerpt_reference"]
        assert item["verification_method"] == "Official source retrieved and inspected"
        assert item["verification_result"] == "passed"
        assert item["license"] == "CC-BY-3.0"


def test_l3_scope_reports_standard_library() -> None:
    areas = {area.area_id: area for area in _model().scope.areas}

    for area_id in LAYER_3A_AREAS:
        assert areas[area_id].status == "partially_represented", area_id


# FEATURE-047 AC-2


def _new_entities() -> list[KnowledgeEntity]:
    kinds = {EntityKind.LIBRARY_PACKAGE, EntityKind.API, EntityKind.TOOLCHAIN}
    return [
        entity
        for entity in _model().entities
        if entity.kind in kinds and entity.entity_id not in LAYER_3B
    ]


def test_l3_expected_entities_by_kind() -> None:
    model = _model()
    by_kind = {
        kind: {e.entity_id for e in model.entities if e.kind == kind}
        for kind in (EntityKind.LIBRARY_PACKAGE, EntityKind.API, EntityKind.TOOLCHAIN)
    }

    assert by_kind[EntityKind.LIBRARY_PACKAGE] == EXPECTED_PACKAGES
    assert (
        by_kind[EntityKind.TOOLCHAIN]
        == EXPECTED_TOOLS | LAYER_3B_TOOLS | DEBUGGING_TOOLS | OPERATIONS_TOOLS
    )
    assert by_kind[EntityKind.API] == {
        _api_id(name) for name in EXPECTED_MEMBERS
    } | set(SECURITY_APIS) | set(DEBUGGING_APIS) | set(OPERATIONS_APIS)


def test_l3_members_name_their_extension_and_signature() -> None:
    entities = {entity.entity_id: entity for entity in _model().entities}

    for name, package in EXPECTED_MEMBERS.items():
        entity = entities[_api_id(name)]
        assert entity.name == name
        assert entity.package_id == package, name
        assert entity.signature, name
        assert entity.signature.startswith(name + "(") or (
            " class " + name in " " + entity.signature
            or entity.signature == "interface " + name
            or entity.signature.startswith("interface " + name + " ")
        ), name
        assert entity.category == "standard_library", name
        assert entity.standard_library is True, name


def test_l3_packages_and_tools_fields() -> None:
    for entity in _new_entities():
        # Xdebug's runnable facts are our own observation (FEATURE-057).
        expected = "observed" if entity.entity_id in XDEBUG_ENTITIES else "documented"
        assert entity.assertion_status == expected, entity.entity_id
        if entity.kind == EntityKind.LIBRARY_PACKAGE:
            assert entity.category == "standard_library", entity.entity_id
            assert entity.standard_library is True, entity.entity_id
        if entity.kind == EntityKind.TOOLCHAIN:
            assert entity.category == "compiler_and_toolchain", entity.entity_id
            assert entity.tool_role, entity.entity_id


def test_l3_absent_states_name_the_adding_release() -> None:
    for entity in _new_entities():
        states = [record.state for record in entity.versions]
        for record in entity.versions:
            if record.state == "absent":
                assert record.notes, (entity.entity_id, record.version_id)
                assert record.notes.startswith("Not available before PHP 8."), (
                    entity.entity_id,
                    record.version_id,
                )
        if entity.entity_id in XDEBUG_ENTITIES:
            assert states[:2] == ["unknown", "unknown"], entity.entity_id
            assert "unknown" not in states[2:], entity.entity_id
        else:
            assert "unknown" not in states, entity.entity_id
        if "absent" in states:
            first = states.index("introduced")
            assert set(states[:first]) == {"absent"}, entity.entity_id


def test_l3_mbstring_note_says_not_enabled_by_default() -> None:
    entity = next(e for e in _model().entities if e.entity_id == "stdlib-mbstring")

    assert "not enabled by default" in entity.description


# FEATURE-047 AC-5


def test_l3_relationships_connect_new_entities() -> None:
    new_ids = (
        EXPECTED_PACKAGES
        | EXPECTED_TOOLS
        | {_api_id(name) for name in EXPECTED_MEMBERS}
    )
    touching = [
        item
        for item in _model().relationships
        if item.source_id in new_ids or item.target_id in new_ids
    ]

    assert len(touching) >= 15
    assert any(
        item.source_id in new_ids and item.target_id in EXPECTED_ENTITIES
        for item in touching
    )


# FEATURE-047 AC-4


def test_l3_no_examples_for_packages_and_tools() -> None:
    related = {item.related_entity for item in _model().examples}

    assert not related & (EXPECTED_PACKAGES | EXPECTED_TOOLS)


# FEATURE-046 AC-2


def _known_snapshots(entity_id: str) -> list[str]:
    return [
        str(snapshot["version_id"])
        for snapshot in _entity(entity_id)["versions"]  # type: ignore[attr-defined]
        if snapshot["state"] not in ("unknown", "removed", "absent")
    ]


def test_ac2_relationships_are_documented_dependencies() -> None:
    model = _model()
    entity_ids = {entity.entity_id for entity in model.entities}
    urls = _evidence_urls()

    assert len(model.relationships) >= 30
    for item in model.relationships:
        name = (item.source_id, item.relationship_type, item.target_id)
        assert item.basis == "technical_dependency", name
        # A link that OWASP states is inferred (C-014); every other is documented.
        owasp = any(urls[ref].startswith(OWASP_URL) for ref in item.evidence_refs)
        assert item.verification_status == ("inferred" if owasp else "documented"), name
        assert item.confidence is None, name
        assert item.explanation, name
        assert item.source_id in entity_ids, name
        assert item.target_id in entity_ids, name
        assert item.source_id != item.target_id, name
        assert item.evidence_refs, name
        hosts = ("https://www.php.net/",)
        if item.source_id in LAYER_3B or item.target_id in LAYER_3B:
            hosts = tuple(ECOSYSTEM_PUBLISHERS)
        if item.source_id in OWASP_ENTITIES:
            hosts = ("https://www.php.net/", OWASP_URL)
        if item.source_id in XDEBUG_ENTITIES:
            hosts = (XDEBUG_URL,)
        if item.source_id in OPERATIONS_COMPOSER:
            hosts = ("https://getcomposer.org/",)
        for ref in item.evidence_refs:
            assert urls[ref].startswith(hosts), (name, ref)


def test_ac2_relationship_versions_have_both_entities() -> None:
    for item in _model().relationships:
        source = _known_snapshots(item.source_id)
        both = [v for v in _known_snapshots(item.target_id) if v in source]
        assert both, item
        assert list(item.versions) == both, (item.source_id, item.target_id)


def test_ac2_relationships_are_unique() -> None:
    keys = [
        (item.source_id, item.relationship_type, item.target_id)
        for item in _model().relationships
    ]

    assert len(keys) == len(set(keys))


# FEATURE-046 AC-3

EXAMPLE_TEST = "plugins/php/tests/test_php_example_runs.py"
EXAMPLE_ATTRIBUTION = (
    "Written for OpenApprentice with AI assistance; pending review by "
    "ChrisJokinen (docs/reviews/php-knowledge-relationships-examples-0.2.0.md)."
)
STDLIB_EXAMPLE_ATTRIBUTION = (
    "Written for OpenApprentice with AI assistance; pending review by "
    "ChrisJokinen (docs/reviews/php-knowledge-stdlib-0.3.0.md)."
)
BASICS_EXAMPLE_ATTRIBUTION = (
    "Written for OpenApprentice with AI assistance; pending review by "
    "ChrisJokinen (docs/reviews/php-knowledge-basics-0.6.0.md)."
)
# FEATURE-053: examples written or rewritten in the taxonomy-review revision.
REVISION_EXAMPLE_ATTRIBUTION = (
    "Written for OpenApprentice with AI assistance; pending review by "
    "ChrisJokinen (docs/reviews/php-content-revision-0.9.0.md)."
)
REVISION_EXAMPLES = frozenset(
    {
        "semantic-bool-conversion",
        "semantic-array-comparison",
        "semantic-typed-properties",
        "api-set-error-handler",
        "api-datetimezone",
        "api-preg-quote",
        "api-preg-replace",
        "api-preg-match-all",
        "api-preg-split",
        "api-parse-url",
        "semantic-error-display-settings",
        "api-ini-get",
        "semantic-copy-on-write",
        "api-htmlspecialchars",
        "api-password-hash",
        "feature-closures",
        "semantic-numeric-strings",
        "feature-loops",
    }
)
# Examples about coercion run without strict_types.
COERCIVE_EXAMPLES = frozenset(
    {
        "semantic-type-juggling",
        "semantic-numeric-strings",
        "semantic-equality-identity",
        "semantic-array-key-coercion",
    }
)
NONDETERMINISTIC = (
    "time(",
    "date(",
    "gmdate(",
    "idate(",
    "getdate(",
    "localtime(",
    "mktime(",
    "gmmktime(",
    "strtotime(",
    "microtime(",
    "hrtime(",
    "rand(",
    "mt_rand(",
    "array_rand(",
    "srand(",
    "mt_srand(",
    "lcg_value(",
    "random_int(",
    "random_bytes(",
    "uniqid(",
    "http://",
    "https://",
)


def _output_block(code: str) -> list[str]:
    lines = code.rstrip("\n").split("\n")
    start = len(lines) - 1 - lines[::-1].index("// Output:")
    return lines[start + 1 :]


def test_ac3_every_entity_has_one_example() -> None:
    model = _model()

    without = {EntityKind.LIBRARY_PACKAGE, EntityKind.TOOLCHAIN}
    assert sorted(item.example_id for item in model.examples) == sorted(
        f"example-{entity.entity_id}"
        for entity in model.entities
        if entity.kind not in without
        and entity.entity_id not in LAYER_3B
        and entity.entity_id not in SECURITY_WITHOUT_EXAMPLES
        and entity.entity_id not in DEBUGGING_WITHOUT_EXAMPLES
        and entity.entity_id not in OPERATIONS_WITHOUT_EXAMPLES
    )
    for item in model.examples:
        assert item.example_id == f"example-{item.related_entity}"


def test_ac3_example_fields() -> None:
    model = _model()
    entity_refs = {entity.entity_id: entity.evidence_refs for entity in model.entities}
    urls = _evidence_urls()

    for item in model.examples:
        assert item.version_id == "8.5", item.example_id
        assert item.license == "CC-BY-4.0", item.example_id
        assert item.ownership == "OpenApprentice contributors", item.example_id
        if item.related_entity in OPERATIONS_ENTITY_IDS:
            attribution = OPERATIONS_EXAMPLE_ATTRIBUTION
        elif item.source_attribution == DEBUGGING_EXAMPLE_ATTRIBUTION:
            assert item.related_entity in DEBUGGING_ENTITY_IDS, item.example_id
            attribution = DEBUGGING_EXAMPLE_ATTRIBUTION
        elif item.related_entity.startswith(SECURITY_PREFIXES):
            attribution = SECURITY_EXAMPLE_ATTRIBUTION
        elif item.related_entity in REVISION_EXAMPLES:
            attribution = REVISION_EXAMPLE_ATTRIBUTION
        elif item.related_entity in EXPECTED_ENTITIES:
            attribution = EXAMPLE_ATTRIBUTION
        elif item.related_entity.startswith("api-"):
            attribution = STDLIB_EXAMPLE_ATTRIBUTION
        else:
            attribution = BASICS_EXAMPLE_ATTRIBUTION
        assert item.source_attribution == attribution, item.example_id
        assert item.verification_status == "passed", item.example_id
        if item.related_entity in XDEBUG_ENTITIES:
            assert item.test_reference == XDEBUG_EXAMPLE_TEST, item.example_id
            assert XDEBUG_OBSERVATION in item.evidence_refs, item.example_id
        elif item.related_entity in FPM_EXAMPLES:
            assert item.test_reference == FPM_EXAMPLE_TEST, item.example_id
            assert FPM_OBSERVATION in item.evidence_refs, item.example_id
        else:
            assert item.test_reference == EXAMPLE_TEST, item.example_id
            assert "php-examples-8514" in item.evidence_refs, item.example_id
        sources: tuple[str, ...] = ("https://www.php.net/",)
        if item.related_entity in OWASP_ENTITIES:
            sources = ("https://www.php.net/", OWASP_URL)
        if item.related_entity in XDEBUG_ENTITIES:
            sources = (XDEBUG_URL,)
        if item.related_entity in OPERATIONS_COMPOSER:
            sources = ("https://getcomposer.org/",)
        official = [
            ref
            for ref in item.evidence_refs
            if (urls.get(ref) or "").startswith(sources)
        ]
        assert set(official) & set(entity_refs[item.related_entity]), item.example_id


def test_ac3_example_code_shape() -> None:
    for item in _model().examples:
        assert item.code.startswith("<?php\n"), item.example_id
        strict = "declare(strict_types=1);" in item.code
        assert strict != (item.related_entity in COERCIVE_EXAMPLES), item.example_id
        block = _output_block(item.code)
        assert block, item.example_id
        for line in block:
            assert line == "//" or line.startswith("// "), (item.example_id, line)


def _uses(code: str, token: str) -> bool:
    """A banned call by its whole name (date( but not json_validate(), or a URL."""
    if not token.endswith("("):
        return token in code
    return re.search(r"(?<!\w)" + re.escape(token), code) is not None


def test_deterministic_check_matches_whole_function_names() -> None:
    assert _uses("echo date('Y');", "date(")
    assert _uses("echo \\date('Y');", "date(")
    assert not _uses("json_validate('[]');", "date(")
    assert not _uses("$x = mt_rand(1, 2);", "rand(")
    assert _uses("$x = mt_rand(1, 2);", "mt_rand(")
    assert _uses("see https://example.org", "https://")


# random_int's own example calls it, but prints only values that do not depend
# on the random result (FEATURE-047 builder calls).
DETERMINISTIC_USES = {
    ("example-api-random-int", "random_int("),
    # parse_url only splits the string; nothing is fetched.
    ("example-api-parse-url", "https://"),
    # The token is random, but the example prints only comparisons and its length.
    ("example-concept-csrf", "random_bytes("),
    # The URLs are only checked against an allow-list; nothing is fetched.
    ("example-concept-contextual-output-encoding", "https://"),
}


def test_ban_list_still_catches_time_and_random_functions() -> None:
    for call in ("gmdate('Y')", "array_rand($a)", "mktime(0)", "strtotime('now')"):
        assert any(_uses(call, token) for token in NONDETERMINISTIC), call


# Behavior shown in these examples is real but not stated by the cited page, so
# their purposes describe it as a note, not as a documented trap.
UNDOCUMENTED_TRAPS = frozenset(
    {
        "api-substr",
        "api-mb-str-pad",
        "api-explode",
        "api-array-find",
        "api-password-verify",
    }
)


def test_review_undocumented_behavior_is_not_called_a_trap() -> None:
    for entity_id in UNDOCUMENTED_TRAPS:
        purpose, _ = _example(entity_id)
        assert "Trap:" not in purpose, entity_id
        assert "Note:" in purpose, entity_id


def test_review_logic_exception_lists_subclasses_as_examples() -> None:
    entity = next(e for e in _model().entities if e.entity_id == "api-logicexception")

    assert "BadFunctionCallException" in entity.description
    assert "such as" in entity.description


def test_review_splobjectstorage_array_access_is_not_new_in_8_5() -> None:
    entity = next(e for e in _model().entities if e.entity_id == "api-splobjectstorage")

    assert "since PHP 8.5 it is used through array access" not in entity.description
    assert "deprecat" in entity.description


def test_ac3_examples_are_deterministic() -> None:
    for item in _model().examples:
        for token in NONDETERMINISTIC:
            if (item.example_id, token) in DETERMINISTIC_USES:
                continue
            assert not _uses(item.code, token), (item.example_id, token)


def test_random_int_example_prints_no_random_value() -> None:
    example = next(
        e for e in _model().examples if e.example_id == "example-api-random-int"
    )

    assert "var_dump($roll)" not in example.code
    assert "echo $roll" not in example.code


def test_ac3_purpose_and_behavior_present() -> None:
    for item in _model().examples:
        assert item.purpose.strip(), item.example_id
        assert item.expected_behavior.strip(), item.example_id


def test_ac3_examples_evidence_record() -> None:
    record = next(
        item for item in _model().evidence if item.evidence_id == "php-examples-8514"
    )

    assert record.source_type == "behavioral_verification"
    assert record.source_url is None
    assert record.publisher == "OpenApprentice contributors"
    assert record.applicable_version == "8.5"
    assert record.toolchain_version == "PHP 8.5.14"
    assert record.verification_result == "passed"
    assert record.license == "CC-BY-4.0"
    assert EXAMPLE_TEST in record.verification_method


# FEATURE-046 AC-5


def test_ac5_scope_reports_examples_and_relationships() -> None:
    areas = {area.area_id: area for area in _model().scope.areas}

    for area_id in (
        "examples",
        "behavioral_verification",
        "concepts_and_relationships",
    ):
        assert areas[area_id].status != "not_started", area_id
    assert "verify what they show" in areas["examples"].notes
    assert "verify what they show" in areas["behavioral_verification"].notes


# AC-4

LANDMARK_CHANGES = {
    ("feature-match", "8.0", "added"),
    ("feature-enums", "8.1", "added"),
    ("feature-fibers", "8.1", "added"),
    ("feature-readonly", "8.2", "modified"),
    ("feature-typed-class-constants", "8.3", "added"),
    ("feature-property-hooks", "8.4", "added"),
    ("syntax-pipe-operator", "8.5", "added"),
}


def test_ac4_changes_name_modeled_entities_and_versions() -> None:
    model = _model()
    entity_ids = {entity.entity_id for entity in model.entities}
    urls = _evidence_urls()

    assert model.changes
    for change in model.changes:
        assert change.affected_entity in entity_ids, change.change_id
        assert change.target_version in SNAPSHOTS, change.change_id
        assert change.previous_version is None, change.change_id
        assert change.evidence_refs, change.change_id
        for ref in change.evidence_refs:
            if ref in PHP_SRC_EVIDENCE:
                continue
            assert urls[ref].startswith("https://www.php.net/"), (change.change_id, ref)
        if change.affected_entity in EXPECTED_ENTITIES:
            for ref in change.evidence_refs:
                assert "/migration" in urls[ref], (change.change_id, ref)


def test_ac4_each_release_has_changes() -> None:
    targets = {change.target_version for change in _model().changes}

    assert targets == set(SNAPSHOTS)


def test_ac4_landmark_changes() -> None:
    triples = {
        (change.affected_entity, change.target_version, change.change_type)
        for change in _model().changes
    }

    assert sorted(LANDMARK_CHANGES - triples) == []


def test_ac4_introduced_states_match_added_changes() -> None:
    model = _model()
    added = {
        (change.affected_entity, change.target_version)
        for change in model.changes
        if change.change_type == "added"
    }
    introduced = {
        (entity.entity_id, record.version_id)
        for entity in model.entities
        for record in entity.versions
        if record.state == "introduced"
    }

    assert added == introduced


# Final review corrections (FEATURE-045)


def _change(change_id: str) -> dict[str, object]:
    for item in _document()["changes"]:  # type: ignore[union-attr]
        if item["change_id"] == change_id:
            return item  # type: ignore[no-any-return]
    raise AssertionError(change_id)


def _entity(entity_id: str) -> dict[str, object]:
    for item in _document()["entities"]:  # type: ignore[union-attr]
        if item["entity_id"] == entity_id:
            return item  # type: ignore[no-any-return]
    raise AssertionError(entity_id)


def test_review_php84_deprecation_is_the_null_default_exemption() -> None:
    change = _change("change-php84-default-variadic-parameters-deprecated")

    assert "= null" in str(change["description"])
    assert "8.0" in str(change["description"])


def test_review_php81_required_even_with_named_arguments() -> None:
    change = _change("change-php81-default-variadic-parameters-behavior-changed")

    assert "named arguments" in str(change["description"])


def test_review_php84_namespace_change_is_about_using_symbols() -> None:
    change = _change("change-php84-namespaces-modified")

    assert "use" in str(change["description"])
    assert "declared" not in str(change["description"])


def test_review_trait_precedence_is_for_methods() -> None:
    description = str(_entity("feature-traits")["description"])

    assert "Class methods override trait methods" in description
    assert "compatible" in description


def test_review_e_strict_removal_does_not_claim_code_fails() -> None:
    change = _change("change-php84-engine-errors-in-8-0-removed")

    assert "fails" not in str(change["compatibility_impact"])
    assert "previously deprecated" not in str(change["technical_impact"])


def test_review_attributes_name_the_comment_break() -> None:
    change = _change("change-php80-attributes-added")

    assert "#[" in str(change["compatibility_impact"])


def test_review_refcounting_does_not_claim_every_value() -> None:
    for entity_id in ("concept-reference-counting-gc", "semantic-copy-on-write"):
        description = str(_entity(entity_id)["description"])
        assert "Each value lives" not in description, entity_id
        assert "PHP 5" in description, entity_id


def test_review_readonly_initialization_reflects_8_4() -> None:
    description = str(_entity("feature-readonly")["description"])

    assert "8.4" in description


def test_review_scope_does_not_claim_every_change() -> None:
    areas = {area.area_id: area.notes for area in _model().scope.areas}

    assert "Each language change" not in str(areas["version_history"])


def test_review_named_argument_after_unpacking_recorded_once() -> None:
    mentions = [
        change.change_id
        for change in _model().changes
        if "named argument may follow" in change.description
    ]

    assert mentions == ["change-php81-named-arguments-modified"]


def _snapshot(entity_id: str, version_id: str) -> dict[str, object]:
    for snapshot in _entity(entity_id)["versions"]:  # type: ignore[attr-defined]
        if snapshot["version_id"] == version_id:
            return snapshot  # type: ignore[no-any-return]
    raise AssertionError((entity_id, version_id))


def test_review_php80_operator_errors_keep_array_union_and_string_bitwise() -> None:
    snapshot = _snapshot("semantic-type-juggling", "8.0")

    assert "array + array" in str(snapshot["notes"])
    assert "between two strings" in str(snapshot["notes"])
    assert "php-manual-bitwise" in snapshot["evidence_refs"]  # type: ignore[operator]


def test_review_union_coercion_names_the_numeric_string_exception() -> None:
    semantics = str(_entity("semantic-type-juggling")["semantics"])

    assert "member of the union" in semantics
    assert '"42.0"' in semantics


def test_review_namespace_names_resolve_through_imports_first() -> None:
    entity = _entity("feature-namespaces")

    assert "always refers" not in str(entity["description"])
    assert "if no import applies" in str(entity["description"])
    assert "use ArrayObject;" in str(entity["semantics"])
    assert "php-manual-namespaces-rules" in entity["evidence_refs"]  # type: ignore[operator]
    assert "php-manual-namespaces-importing" in entity["evidence_refs"]  # type: ignore[operator]


def test_review_php84_namespace_snapshot_is_about_using_symbols() -> None:
    notes = str(_snapshot("feature-namespaces", "8.4")["notes"])

    assert "use" in notes
    assert "declared" not in notes


def test_review_failed_require_throws_error() -> None:
    entity = _entity("feature-include-require")

    assert "fatal error" not in str(entity["description"])
    assert "Error exception" in str(entity["description"])
    assert "php-manual-require" in entity["evidence_refs"]  # type: ignore[operator]


def test_review_named_arguments_name_the_call_user_func_array_break() -> None:
    change = _change("change-php80-named-arguments-added")

    assert "call_user_func_array()" in str(change["compatibility_impact"])
    assert "call_user_func_array()" in str(change["migration_relevance"])
    assert "php-migration-80-incompatible" in change["evidence_refs"]  # type: ignore[operator]


def test_review_php85_closure_binding_already_failed() -> None:
    change = _change("change-php85-closure-binding-deprecated")

    assert "Still works" not in str(change["compatibility_impact"])
    assert "E_WARNING" in str(change["compatibility_impact"])
    assert "internal class" in str(change["description"])


def _relationship(source: str, kind: str, target: str) -> str:
    for item in _model().relationships:
        if (item.source_id, item.relationship_type, item.target_id) == (
            source,
            kind,
            target,
        ):
            return str(item.explanation)
    raise AssertionError((source, kind, target))


def _example(entity_id: str) -> tuple[str, str]:
    for item in _model().examples:
        if item.related_entity == entity_id:
            return item.purpose, item.expected_behavior
    raise AssertionError(entity_id)


def test_review_strict_types_relationship_names_int_for_float() -> None:
    text = _relationship("feature-strict-types", "related_to", "semantic-type-juggling")

    assert "int is accepted for float" in text


def test_review_string_key_spread_is_scoped_to_8_1() -> None:
    text = _relationship("syntax-spread-unpacking", "uses", "type-array")

    assert "Since PHP 8.1" in text


def test_review_float_key_truncation_names_the_deprecation() -> None:
    text = _relationship("type-array", "uses", "semantic-array-key-coercion")

    assert "deprecated" in text


def test_review_refcounting_relationships_name_the_php_5_3_page() -> None:
    for target in ("semantic-copy-on-write", "feature-references"):
        text = _relationship("concept-reference-counting-gc", "related_to", target)
        assert "PHP 5.3" in text, target


def test_review_readonly_trap_names_clone_exception() -> None:
    purpose, behavior = _example("feature-readonly")

    assert "__clone()" in purpose
    assert "8.3" in purpose


def test_review_readonly_trap_names_clone_with_exception() -> None:
    purpose, _ = _example("feature-readonly")
    example = next(
        e for e in _model().examples if e.related_entity == "feature-readonly"
    )

    assert "clone($obj, [" in purpose
    assert "PHP 8.5" in purpose
    assert "the one exception" not in purpose
    assert "php-manual-cloning" in example.evidence_refs


def test_review_attribute_trap_is_for_user_attributes() -> None:
    purpose, _ = _example("feature-attributes")

    assert "user-defined attribute" in purpose


def test_review_cast_trap_does_not_claim_casts_never_fail() -> None:
    purpose, _ = _example("semantic-type-juggling")

    assert "never fails" not in purpose


# Copilot review of PR #57 (php-content 0.3.1)


def _state(entity_id: str, version: str) -> tuple[str, str]:
    entity = next(e for e in _model().entities if e.entity_id == entity_id)
    record = next(r for r in entity.versions if r.version_id == version)
    return record.state, record.notes or ""


def test_copilot_json_decode_8_0_depth_throws_value_error() -> None:
    state, note = _state("api-json-decode", "8.0")

    assert state == "changed"
    assert "ValueError" in note


def test_copilot_pdostatement_names_emulated_prepares() -> None:
    entity = next(e for e in _model().entities if e.entity_id == "api-pdostatement")

    assert "emulat" in entity.description


def test_copilot_splobjectstorage_seekable_since_8_4() -> None:
    text = _relationship(
        "api-splobjectstorage", "implements", "type-iterator-interfaces"
    )

    assert "8.4" in text


def test_copilot_nodiscard_on_modify_is_a_behavior_change() -> None:
    kinds = {
        change.change_type
        for change in _model().changes
        if change.affected_entity == "api-datetimeimmutable"
        and change.target_version == "8.5"
    }

    assert kinds == {"behavior_changed"}


def test_copilot_usort_sorts_in_place_and_returns_true() -> None:
    purpose, behavior = _example("api-usort")

    assert "returns a list" not in purpose
    assert "in place" in purpose
    assert "true" in purpose


def test_copilot_intdiv_does_not_claim_slash_always_floats() -> None:
    purpose, _ = _example("api-intdiv")

    assert "which returns a float" not in purpose
    assert "6 / 2" in purpose or "evenly" in purpose


# FEATURE-048: layer 3b, Composer, PSRs, PHPUnit, and static analysis


def _layer_3b_entities() -> dict[str, KnowledgeEntity]:
    return {e.entity_id: e for e in _model().entities if e.entity_id in LAYER_3B}


def test_l3b_expected_entities_by_kind() -> None:
    entities = _layer_3b_entities()

    assert set(entities) == LAYER_3B
    for entity_id, entity in entities.items():
        assert entity.assertion_status == "documented", entity_id
        if entity_id in LAYER_3B_TOOLS:
            assert entity.kind == EntityKind.TOOLCHAIN, entity_id
            assert entity.category == "compiler_and_toolchain", entity_id
            assert entity.tool_role, entity_id
        else:
            assert entity.kind == EntityKind.CONCEPT, entity_id
            expected = (
                "abstraction"
                if entity_id in LAYER_3B_INTERFACE_PSRS | REVISION_PSRS
                else "program_organization"
            )
            assert entity.category == expected, entity_id


def test_l3b_psr_set_is_the_core_subset() -> None:
    psrs = {
        e.entity_id for e in _model().entities if e.entity_id.startswith("concept-psr-")
    }

    assert psrs == LAYER_3B_PSRS | REVISION_PSRS


def test_l3b_interface_psrs_name_package_and_interfaces() -> None:
    entities = _layer_3b_entities()

    # No PHP-FIG page names PSR-15's packages, so it names its namespace.
    for entity_id in LAYER_3B_INTERFACE_PSRS:
        description = entities[entity_id].description
        if entity_id == "concept-psr-15":
            assert "Psr\\Http\\Server" in description, entity_id
        else:
            assert "psr/" in description, entity_id
        assert "Interface" in description, entity_id


def test_l3b_psr_12_names_per_coding_style() -> None:
    assert "PER Coding Style" in _layer_3b_entities()["concept-psr-12"].description


def test_l3b_states_and_notes() -> None:
    changed = {
        (change.affected_entity, change.target_version) for change in _model().changes
    }
    for entity_id, entity in _layer_3b_entities().items():
        assert tuple(r.version_id for r in entity.versions) == SNAPSHOTS, entity_id
        for record in entity.versions:
            key = (entity_id, record.version_id)
            assert record.state in {"available", "unknown", "changed"}, key
            if record.state == "unknown":
                assert record.notes, key
                assert record.notes.startswith("Not stated in the"), key
            if record.state == "changed":
                assert key in changed, key
            if entity_id in LAYER_3B_TOOLS and record.state == "available":
                assert record.notes, key


def test_l3b_evidence_hosts_and_publishers() -> None:
    evidence = {item.evidence_id: item for item in _model().evidence}
    refs: set[str] = set()
    for entity in _layer_3b_entities().values():
        refs.update(entity.evidence_refs)
        for record in entity.versions:
            refs.update(record.evidence_refs)

    for ref in refs - {COMPOSER_OBSERVATION}:
        item = evidence[ref]
        assert item.source_type == "official_documentation", ref
        assert item.retrieved_at, ref
        hosts = [
            h for h in ECOSYSTEM_PUBLISHERS if (item.source_url or "").startswith(h)
        ]
        assert hosts, (ref, item.source_url)
        assert item.publisher == ECOSYSTEM_PUBLISHERS[hosts[0]], ref


def test_l3b_composer_observed_in_image() -> None:
    entity = _layer_3b_entities()["tool-composer"]
    evidence = {item.evidence_id: item for item in _model().evidence}

    assert COMPOSER_OBSERVATION in entity.evidence_refs
    assert evidence[COMPOSER_OBSERVATION].source_type == "toolchain_observation"
    assert evidence[COMPOSER_OBSERVATION].toolchain_version == "Composer 2.11.4"


def test_l3b_no_examples() -> None:
    related = {item.related_entity for item in _model().examples}

    assert not related & LAYER_3B


def test_l3b_relationships_connect_new_entities() -> None:
    touching = [
        item
        for item in _model().relationships
        if item.source_id in LAYER_3B or item.target_id in LAYER_3B
    ]
    edges = {(i.source_id, i.relationship_type, i.target_id) for i in touching}

    assert len(touching) >= 8
    assert any(
        item.source_id in LAYER_3B and item.target_id not in LAYER_3B
        for item in touching
    )
    assert ("concept-composer-autoload", "implements", "concept-psr-4") in edges
    assert ("concept-psr-17", "depends_on", "concept-psr-7") in edges
    assert ("concept-psr-12", "requires", "concept-psr-1") in edges


def test_l3b_scope_notes() -> None:
    areas = {area.area_id: area for area in _model().scope.areas}

    for name in ("Composer", "PHPUnit", "PHPStan", "Psalm"):
        assert name in areas["toolchains"].notes, name
    assert "PSR" in areas["concepts_and_relationships"].notes
    assert any("PSR-6" in area.notes for area in areas.values())
    for area in areas.values():
        assert "3b" not in area.notes, area.area_id


# FEATURE-048 final review


def test_final_psr_11_return_type_only_on_has() -> None:
    description = _layer_3b_entities()["concept-psr-11"].description

    assert "argument and return type declarations" not in description
    assert "has() only" in description


def test_final_phpunit_description_cites_a_page_that_describes_it() -> None:
    entity = _layer_3b_entities()["tool-phpunit"]

    assert "phpunit-doc-home" in entity.evidence_refs
    assert entity.description.startswith("The testing framework for PHP")
    assert "unit" not in (entity.tool_role or "").lower()


def test_final_psr_7_streams_are_not_immutable() -> None:
    description = _layer_3b_entities()["concept-psr-7"].description

    assert "StreamInterface does not model immutability" in description


# PR #59 Copilot review


def _notes(entity_id: str) -> dict[str, str]:
    return {
        r.version_id: r.notes or "" for r in _layer_3b_entities()[entity_id].versions
    }


def _version_refs(entity_id: str, version: str) -> list[str]:
    entity = _layer_3b_entities()[entity_id]
    return next(r.evidence_refs for r in entity.versions if r.version_id == version)


def test_copilot_59_psalm_states_are_exact() -> None:
    entity = _layer_3b_entities()["tool-psalm"]
    states = {r.version_id: r.state for r in entity.versions}

    assert states == {
        "8.0": "unknown",
        "8.1": "unknown",
        "8.2": "available",
        "8.3": "available",
        "8.4": "available",
        "8.5": "available",
    }
    for version in ("8.2", "8.3", "8.4", "8.5"):
        assert "Psalm 7 runs on 64-bit PHP 8.2 to 8.6" in _notes("tool-psalm")[version]
        assert "psalm-doc-psalm-7" in _version_refs("tool-psalm", version)
    assert "Docker image" in entity.description


def test_copilot_59_tool_notes_name_a_release() -> None:
    for version, note in _notes("tool-composer").items():
        assert "as documented on 2026-12-23" in note, version
        assert "2.2 long-term-support release" in note, version
    for version, note in _notes("tool-phpstan").items():
        assert "as documented on 2026-12-23" in note, version


def test_copilot_59_phpunit_notes_warn_about_newer_language_features() -> None:
    for version, note in _notes("tool-phpunit").items():
        assert "does not support language features" in note, version


def test_copilot_59_phpstan_turbo_names_platforms_and_debug_builds() -> None:
    for version, note in _notes("tool-phpstan").items():
        if version >= "8.2":
            assert "macOS" in note, version
            assert "debug builds" in note, version
            assert "phpstan-doc-turbo" in _version_refs("tool-phpstan", version)
        else:
            assert "Turbo" not in note, version


def test_copilot_59_composer_lock_missing_package_is_an_error() -> None:
    entity = _layer_3b_entities()["concept-composer-lock"]

    assert "Since Composer 2.5" in entity.description
    assert "makes install fail with an error" in entity.description
    assert "composer-doc-merge-conflicts" in entity.evidence_refs


def test_copilot_59_psr_11_container_need_not_wrap_other_exceptions() -> None:
    entity = _layer_3b_entities()["concept-psr-11"]

    assert "need not be wrapped" in entity.description
    assert "other container errors implement" not in entity.description
    assert "php-fig-psr-11-meta" in entity.evidence_refs


def test_copilot_59_psr_18_names_its_package() -> None:
    entity = _layer_3b_entities()["concept-psr-18"]

    assert "psr/http-client" in entity.description
    assert "php-fig-psr-18-meta" in entity.evidence_refs


# FEATURE-054: a release before an entity existed is absent, not unknown.


def test_absent_states_replace_known_absences() -> None:
    model = _model()
    unknown = sorted(
        (entity.entity_id, record.version_id)
        for entity in model.entities
        for record in entity.versions
        if record.state == "unknown"
    )
    absent = [
        record
        for entity in model.entities
        for record in entity.versions
        if record.state == "absent"
    ]

    # Psalm's support for 8.0 and 8.1 is a real gap in its documentation, and
    # Xdebug 3.5 does not support them; older Xdebug releases are not modeled.
    xdebug = [(item, version) for item in XDEBUG_ENTITIES for version in ("8.0", "8.1")]
    assert unknown == sorted([("tool-psalm", "8.0"), ("tool-psalm", "8.1"), *xdebug])
    for entity in model.entities:
        if entity.entity_id in XDEBUG_ENTITIES:
            for record in entity.versions[:2]:
                assert record.notes == XDEBUG_NOTE, entity.entity_id
    assert len(absent) == 63
    for record in absent:
        assert record.notes is not None
        assert record.notes.startswith("Not available before PHP 8.")
        assert record.evidence_refs


def test_absent_states_cite_the_migration_guide_of_the_adding_release() -> None:
    # An absent row cites the source its note names: the migration guide
    # of the release that added the entity, which its first row cites.
    model = _model()
    for entity in model.entities:
        rows = [record for record in entity.versions if record.state != "unknown"]
        first = next(record for record in rows if record.state != "absent")
        guides = {ref for ref in first.evidence_refs if ref.startswith("php-migration")}
        for record in rows:
            if record.state != "absent":
                continue
            assert record.notes is not None
            release = record.notes.removeprefix("Not available before PHP ")
            assert release.startswith(f"{first.version_id},"), entity.entity_id
            assert guides, entity.entity_id
            assert guides <= set(record.evidence_refs), (
                entity.entity_id,
                record.version_id,
            )
