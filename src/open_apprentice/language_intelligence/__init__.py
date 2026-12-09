"""Evidence-based language and toolchain discovery interfaces."""

from open_apprentice.language_intelligence.contract import (
    AdapterCapability,
    LanguageAdapter,
    LanguageInspection,
)
from open_apprentice.language_intelligence.engine import LanguageDiscoveryEngine
from open_apprentice.language_intelligence.go import GoLanguageAdapter
from open_apprentice.language_intelligence.models import DiscoveryResult
from open_apprentice.language_intelligence.registry import (
    LanguageAdapterRegistry,
    language_registry,
)

__all__ = [
    "AdapterCapability",
    "DiscoveryResult",
    "GoLanguageAdapter",
    "LanguageAdapter",
    "LanguageAdapterRegistry",
    "LanguageDiscoveryEngine",
    "LanguageInspection",
    "language_registry",
]
