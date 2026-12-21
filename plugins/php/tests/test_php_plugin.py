"""The PHP adapter as an installed plugin: identity, sources, registration."""

from __future__ import annotations

from pathlib import Path

from open_apprentice.language_intelligence.contract import (
    CONTRACT_VERSION,
    AdapterCapability,
)
from open_apprentice.language_intelligence.identification import LanguageIdentifier
from open_apprentice.language_intelligence.models import (
    Authority,
    DetectionMethod,
    SourceCategory,
)
from open_apprentice.language_intelligence.registry import (
    AdapterOrigin,
    LanguageAdapterRegistry,
    installed_entry_points,
)
from open_apprentice_php.adapter import PhpLanguageAdapter

CAPABILITIES = {
    AdapterCapability.IDENTIFICATION,
    AdapterCapability.TOOLCHAIN_DETECTION,
    AdapterCapability.PROJECT_INSPECTION,
    AdapterCapability.DOCUMENTATION_SOURCES,
    AdapterCapability.TEST_EXECUTION,
}


def test_adapter_declares_contract_2_and_its_five_capabilities() -> None:
    adapter = PhpLanguageAdapter()

    assert (adapter.language_id, adapter.display_name) == ("php", "PHP")
    assert adapter.contract_version == CONTRACT_VERSION == 2
    assert adapter.capabilities == CAPABILITIES
    assert adapter.markers.manifests == frozenset({"composer.json"})
    assert adapter.markers.extensions == frozenset({".php"})


def test_installed_distribution_registers_php_as_third_party() -> None:
    registry = LanguageAdapterRegistry(entry_points=installed_entry_points())

    loaded = {item.language_id: item for item in registry.loaded()}

    assert registry.failures() == ()
    assert loaded["php"].distribution == "open-apprentice-php"
    assert loaded["php"].origin == AdapterOrigin.THIRD_PARTY
    assert set(loaded["php"].capabilities) == {item.value for item in CAPABILITIES}
    assert loaded["go"].origin == AdapterOrigin.BUILT_IN


def test_documentation_sources_carry_their_licenses() -> None:
    sources = {
        item.source_id: item for item in PhpLanguageAdapter().documentation_sources()
    }

    assert set(sources) == {
        "php_manual",
        "php_language_reference",
        "php_migration_guides",
        "php_changelog",
        "php_rfcs",
    }
    for source_id in ("php_manual", "php_language_reference", "php_migration_guides"):
        assert sources[source_id].license == "CC-BY-3.0"
        assert sources[source_id].attribution == "The PHP Documentation Group"
    for source_id in ("php_changelog", "php_rfcs"):
        assert sources[source_id].license is None
        assert sources[source_id].attribution == "The PHP Group"
        assert "link" in (sources[source_id].usage_restrictions or "")
    assert sources["php_language_reference"].category == SourceCategory.REFERENCE
    assert sources["php_migration_guides"].category == SourceCategory.MIGRATION_GUIDE
    assert sources["php_changelog"].category == SourceCategory.RELEASE_NOTES
    assert all(
        item.category != SourceCategory.SPECIFICATION for item in sources.values()
    )
    assert all(item.language_id == "php" for item in sources.values())
    assert all(item.canonical_url.startswith("https://") for item in sources.values())
    assert sources["php_manual"].authority == Authority.OFFICIAL


def _registry() -> LanguageAdapterRegistry:
    registry = LanguageAdapterRegistry()
    registry.register(PhpLanguageAdapter, distribution="open-apprentice-php")
    return registry


def test_composer_manifest_identifies_php(tmp_path: Path) -> None:
    (tmp_path / "composer.json").write_text("{}", encoding="utf-8")

    result = LanguageIdentifier(_registry()).identify(tmp_path)

    assert result.candidates[0].language_id == "php"
    assert result.candidates[0].detection_method == DetectionMethod.PROJECT_MANIFEST


def test_php_source_file_identifies_php(tmp_path: Path) -> None:
    (tmp_path / "index.php").write_text("<?php echo 1;\n", encoding="utf-8")

    result = LanguageIdentifier(_registry()).identify(tmp_path)

    assert result.candidates[0].language_id == "php"
    assert result.candidates[0].detection_method == DetectionMethod.FILE_EXTENSION
