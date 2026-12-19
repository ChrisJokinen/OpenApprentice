"""Local content packages (FEATURE-036, ADR 0026)."""

from open_apprentice.content.packages import (
    MANIFEST,
    ContentFile,
    ContentPackage,
    ContentPackageError,
    InstalledContent,
    content_sources,
    install_package,
    installed_documents,
    installed_packages,
    remove_package,
    upgrade_package,
    validate_package,
    write_manifest,
)

__all__ = [
    "MANIFEST",
    "ContentFile",
    "ContentPackage",
    "ContentPackageError",
    "InstalledContent",
    "content_sources",
    "install_package",
    "installed_documents",
    "installed_packages",
    "remove_package",
    "upgrade_package",
    "validate_package",
    "write_manifest",
]
