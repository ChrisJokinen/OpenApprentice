"""Versioned local storage for validated language discovery results."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

from open_apprentice.environment import (
    LocalEnvironment,
    load_json,
    safe_child,
    write_json,
)
from open_apprentice.errors import ConfigurationError
from open_apprentice.language_intelligence.registry import (
    LanguageAdapterRegistry,
    language_registry,
)
from open_apprentice.local import mutation_lock


class DiscoveryCache:
    """Keep discovery evidence in the environment cache, separate from learner data.

    Each loaded language adapter has one namespace; other identifiers are refused.
    """

    def __init__(
        self,
        environment: LocalEnvironment,
        registry: LanguageAdapterRegistry | None = None,
    ) -> None:
        self.environment = environment
        self.registry = registry or language_registry()

    def load(self, language_id: str) -> dict[str, Any] | None:
        path = self._path(language_id)
        if not path.is_file():
            return None
        document = load_json(path, "language_discovery")
        validate_evidence_references(document)
        return document

    def save(self, language_id: str, result: Mapping[str, object]) -> None:
        path = self._path(language_id)
        validate_evidence_references(dict(result))
        with self._lock():
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            write_json(path, dict(result), "language_discovery")

    def invalidate(self, language_id: str) -> None:
        path = self._path(language_id)
        with self._lock():
            path.unlink(missing_ok=True)

    def _lock(self) -> AbstractContextManager[None]:
        # The lock every record store shares, so a migration never races a write.
        return mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        )

    def _path(self, language_id: str) -> Path:
        self.registry.get(language_id, "a discovery cache")
        return safe_child(
            self.environment.control,
            "cache",
            "language-intelligence",
            "discovery",
            f"{language_id}.json",
        )


def validate_evidence_references(document: dict[str, Any]) -> None:
    """Refuse discovery findings that cite missing or duplicate evidence."""
    evidence = document.get("evidence")
    findings = document.get("findings")
    conflicts = document.get("conflict_details")
    if not isinstance(evidence, list) or not isinstance(findings, list):
        raise ConfigurationError("Discovery cache is missing evidence records.")
    evidence_ids = [
        item.get("evidence_id")
        for item in evidence
        if isinstance(item, dict) and isinstance(item.get("evidence_id"), str)
    ]
    if len(evidence_ids) != len(set(evidence_ids)):
        raise ConfigurationError("Discovery cache contains duplicate evidence IDs.")
    available = set(evidence_ids)
    for collection in (findings, conflicts if isinstance(conflicts, list) else []):
        for item in collection:
            if not isinstance(item, dict):
                raise ConfigurationError(
                    "Discovery cache contains an invalid evidence link."
                )
            references = item.get("evidence_ids", [])
            if not isinstance(references, list) or any(
                reference not in available for reference in references
            ):
                raise ConfigurationError(
                    "Discovery cache contains an unresolved evidence reference."
                )
