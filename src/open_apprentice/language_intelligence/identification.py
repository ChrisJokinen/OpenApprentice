"""Conservative project-language identification without running project code."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from open_apprentice.language_intelligence.contract import AdapterCapability
from open_apprentice.language_intelligence.go import (  # compatibility re-export
    parse_go_module as parse_go_module,
)
from open_apprentice.language_intelligence.models import DetectionMethod
from open_apprentice.language_intelligence.registry import (
    LanguageAdapterRegistry,
    language_registry,
)

MAX_MANIFEST_BYTES = 1_048_576


@dataclass(frozen=True)
class IdentificationCandidate:
    language_id: str
    display_name: str
    detection_method: DetectionMethod
    evidence: tuple[str, ...]
    confidence: float


@dataclass(frozen=True)
class IdentificationResult:
    candidates: tuple[IdentificationCandidate, ...]
    ambiguous: bool
    conflicts: tuple[str, ...]


class LanguageIdentifier:
    """Uses explicit choice, registrations, known manifests, then file suffixes.

    Markers come from the loaded language adapters, so a new adapter is
    identified without any change here.
    """

    def __init__(self, registry: LanguageAdapterRegistry | None = None) -> None:
        self.registry = registry or language_registry()

    def identify(
        self,
        project_path: Path,
        *,
        explicit_language_id: str | None = None,
        registered_language_ids: tuple[str, ...] = (),
    ) -> IdentificationResult:
        if explicit_language_id is not None:
            adapter = next(
                (
                    item
                    for item in self.registry.adapters()
                    if item.language_id == explicit_language_id
                ),
                None,
            )
            if adapter is None:
                return IdentificationResult((), False, ())
            # An explicit choice is the user's, not identification; markers add
            # evidence only when the adapter declares identification.
            explicit_evidence = [f"Explicit selection: {explicit_language_id}."]
            manifest = (
                next(
                    (
                        name
                        for name in sorted(adapter.markers.manifests)
                        if self._has_manifest(project_path, name)
                    ),
                    None,
                )
                if AdapterCapability.IDENTIFICATION in adapter.capabilities
                else None
            )
            if manifest is not None:
                explicit_evidence.append(f"Project contains {manifest}.")
            return IdentificationResult(
                (
                    IdentificationCandidate(
                        explicit_language_id,
                        adapter.display_name,
                        DetectionMethod.EXPLICIT,
                        tuple(explicit_evidence),
                        1.0,
                    ),
                ),
                False,
                (),
            )

        adapters = {
            item.language_id: item
            for item in self.registry.adapters()
            if AdapterCapability.IDENTIFICATION in item.capabilities
        }
        manifests: set[str] = set()
        extensions: set[str] = set()
        if project_path.is_dir():
            try:
                for entry in project_path.iterdir():
                    if entry.is_symlink():
                        continue
                    if not entry.is_file():
                        continue
                    for language_id, adapter in adapters.items():
                        if entry.name in adapter.markers.manifests:
                            manifests.add(language_id)
                        elif entry.suffix in adapter.markers.extensions:
                            extensions.add(language_id)
            except OSError:
                return IdentificationResult((), False, ())

        candidates: list[IdentificationCandidate] = []
        conflicts: list[str] = []
        for language_id, adapter in sorted(adapters.items()):
            evidence: list[str] = []
            if language_id in registered_language_ids:
                evidence.append("Language is already registered.")
            if language_id in manifests:
                evidence.append(adapter.markers.manifest_evidence)
            if language_id in extensions:
                evidence.append(adapter.markers.extension_evidence)
            if not evidence:
                continue
            method = (
                DetectionMethod.PROJECT_MANIFEST
                if language_id in manifests
                else DetectionMethod.REGISTRATION
                if language_id in registered_language_ids
                else DetectionMethod.FILE_EXTENSION
            )
            confidence = 0.99 if language_id in manifests else 0.75
            candidates.append(
                IdentificationCandidate(
                    language_id,
                    adapter.display_name,
                    method,
                    tuple(evidence),
                    confidence,
                )
            )
        if len(candidates) > 1:
            conflicts.append(
                "Project indicators support multiple languages; explicit selection "
                "is required."
            )
        return IdentificationResult(
            tuple(candidates), len(candidates) > 1, tuple(conflicts)
        )

    @staticmethod
    def _has_manifest(project_path: Path, name: str) -> bool:
        manifest = project_path / name
        if not manifest.is_file() or manifest.is_symlink():
            return False
        try:
            return manifest.stat().st_size <= MAX_MANIFEST_BYTES
        except OSError:
            return False
