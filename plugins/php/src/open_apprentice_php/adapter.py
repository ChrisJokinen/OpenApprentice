"""The PHP language adapter: markers, toolchains, composer.json, and sources.

Installed as the open-apprentice-php distribution and found through the
``open_apprentice.languages`` entry point (ADR 0023); the core never imports
it. Discovery never runs a project file: every command runs from a fresh
temporary directory, php with ``-n`` so no php.ini is read, and Composer
with plugins and network disabled.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from open_apprentice.language_intelligence.contract import (
    CONTRACT_VERSION,
    AdapterCapability,
    InspectionReport,
    LanguageInspection,
    LanguageMarkers,
    ToolchainProbe,
)
from open_apprentice.language_intelligence.models import (
    Authority,
    DocumentationSource,
    SourceCategory,
)
from open_apprentice.providers.process import ProcessExecutor, SubprocessExecutor


class PhpLanguageAdapter:
    """Discover PHP without executing files from a project."""

    language_id = "php"
    display_name = "PHP"
    contract_version = CONTRACT_VERSION
    capabilities = frozenset(
        {
            AdapterCapability.IDENTIFICATION,
            AdapterCapability.TOOLCHAIN_DETECTION,
            AdapterCapability.PROJECT_INSPECTION,
            AdapterCapability.DOCUMENTATION_SOURCES,
        }
    )
    markers = LanguageMarkers(
        extensions=frozenset({".php"}),
        manifests=frozenset({"composer.json"}),
        manifest_evidence="Project contains a Composer composer.json manifest.",
        extension_evidence="Project contains PHP source files.",
    )
    probe = ToolchainProbe(
        executable="php",
        version_arguments=("-n", "--version"),
        version_pattern=r"PHP (\d+\.\d+\.\d+)",
    )

    def __init__(
        self,
        process_executor: ProcessExecutor | None = None,
        *,
        timeout_seconds: int = 20,
        output_limit_bytes: int = 256 * 1024,
    ) -> None:
        if not 1 <= timeout_seconds <= 60:
            raise ValueError("PHP discovery timeout must be between 1 and 60 seconds.")
        if not 1024 <= output_limit_bytes <= 1_048_576:
            raise ValueError("PHP output limit must be between 1 KiB and 1 MiB.")
        self.process_executor = process_executor or SubprocessExecutor()
        self.timeout_seconds = timeout_seconds
        self.output_limit_bytes = output_limit_bytes

    def discover(self, project_path: Path) -> LanguageInspection:
        raise NotImplementedError

    def report(
        self, inspection: LanguageInspection, observed_at: str
    ) -> InspectionReport:
        raise NotImplementedError

    def documentation_sources(self) -> tuple[DocumentationSource, ...]:
        return php_documentation_sources()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def php_documentation_sources() -> tuple[DocumentationSource, ...]:
    """Official PHP sources; PHP has no maintained formal specification."""
    verified_at = _now()
    manual = (
        "CC-BY-3.0",
        "The PHP Documentation Group",
        "Licensed CC BY 3.0 or later; attribute the PHP Documentation Group "
        "and link to the page.",
    )
    link_only = (
        None,
        "The PHP Group",
        "License terms are not asserted; cite by link and brief excerpt only.",
    )
    definitions = (
        (
            "php_manual",
            SourceCategory.DOCUMENTATION,
            "PHP Manual",
            "https://www.php.net/manual/en/",
            manual,
        ),
        (
            "php_language_reference",
            SourceCategory.REFERENCE,
            "PHP Manual: Language Reference",
            "https://www.php.net/manual/en/langref.php",
            manual,
        ),
        (
            "php_migration_guides",
            SourceCategory.MIGRATION_GUIDE,
            "PHP Manual: Migration guides (appendices)",
            "https://www.php.net/manual/en/appendices.php",
            manual,
        ),
        (
            "php_changelog",
            SourceCategory.RELEASE_NOTES,
            "PHP 8 ChangeLog",
            "https://www.php.net/ChangeLog-8.php",
            link_only,
        ),
        (
            "php_rfcs",
            SourceCategory.SUPPLEMENTARY,
            "PHP Request for Comments",
            "https://wiki.php.net/rfc",
            link_only,
        ),
    )
    return tuple(
        DocumentationSource(
            source_id=source_id,
            language_id="php",
            category=category,
            publisher=attribution,
            title=title,
            canonical_url=url,
            applicable_versions=(),
            publication_revision=None,
            retrieval_method="https",
            license=license_id,
            attribution=attribution,
            usage_restrictions=restriction,
            authority=Authority.OFFICIAL,
            last_verified_at=verified_at,
        )
        for source_id, category, title, url, (
            license_id,
            attribution,
            restriction,
        ) in definitions
    )
