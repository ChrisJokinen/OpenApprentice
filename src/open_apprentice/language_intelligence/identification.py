"""Conservative project-language identification without running project code."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from open_apprentice.language_intelligence.models import DetectionMethod

MAX_MANIFEST_BYTES = 1_048_576
LANGUAGE_MARKERS = {
    "go": {
        "display_name": "Go",
        "extensions": {".go"},
        "manifests": {"go.mod", "go.work"},
    }
}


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
    """Uses explicit choice, registrations, known manifests, then file suffixes."""

    def identify(
        self,
        project_path: Path,
        *,
        explicit_language_id: str | None = None,
        registered_language_ids: tuple[str, ...] = (),
    ) -> IdentificationResult:
        if explicit_language_id is not None:
            marker = LANGUAGE_MARKERS.get(explicit_language_id)
            if marker is None:
                return IdentificationResult((), False, ())
            explicit_evidence = [f"Explicit selection: {explicit_language_id}."]
            if self._has_manifest(project_path, "go.mod"):
                explicit_evidence.append("Project contains go.mod.")
            return IdentificationResult(
                (
                    IdentificationCandidate(
                        explicit_language_id,
                        str(marker["display_name"]),
                        DetectionMethod.EXPLICIT,
                        tuple(explicit_evidence),
                        1.0,
                    ),
                ),
                False,
                (),
            )

        manifests: set[str] = set()
        extensions: set[str] = set()
        if project_path.is_dir():
            try:
                for entry in project_path.iterdir():
                    if entry.is_symlink():
                        continue
                    if entry.is_file():
                        if entry.name in {"go.mod", "go.work"}:
                            manifests.add("go")
                        elif entry.suffix == ".go":
                            extensions.add("go")
            except OSError:
                return IdentificationResult((), False, ())

        candidates: list[IdentificationCandidate] = []
        conflicts: list[str] = []
        for language_id, marker in LANGUAGE_MARKERS.items():
            evidence: list[str] = []
            if language_id in registered_language_ids:
                evidence.append("Language is already registered.")
            if language_id in manifests:
                evidence.append(
                    "Project contains an official Go module/workspace manifest."
                )
            if language_id in extensions:
                evidence.append("Project contains Go source files.")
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
                    str(marker["display_name"]),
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


def parse_go_module(project_path: Path) -> dict[str, object]:
    """Read only the declarative module/version lines from a bounded go.mod."""
    manifest = project_path / "go.mod"
    if not manifest.is_file() or manifest.is_symlink():
        return {"manifest_found": False, "module_path": None, "go_version": None}
    try:
        if manifest.stat().st_size > MAX_MANIFEST_BYTES:
            return {
                "manifest_found": True,
                "module_path": None,
                "go_version": None,
                "diagnostic": "go.mod exceeds the 1 MiB inspection limit.",
            }
        content = manifest.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return {
            "manifest_found": True,
            "module_path": None,
            "go_version": None,
            "diagnostic": f"go.mod could not be read: {exc}",
        }
    lines = [line.split("//", maxsplit=1)[0].strip() for line in content.splitlines()]
    module_match = next(
        (
            re.fullmatch(r"module\s+(\S+)", line)
            for line in lines
            if line.startswith("module ")
        ),
        None,
    )
    version_match = next(
        (
            re.fullmatch(r"go\s+([0-9]+(?:\.[0-9]+){1,2})", line)
            for line in lines
            if line.startswith("go ")
        ),
        None,
    )
    toolchain_match = next(
        (
            re.fullmatch(r"toolchain\s+(go[0-9][^\s]*)", line)
            for line in lines
            if line.startswith("toolchain ")
        ),
        None,
    )
    return {
        "manifest_found": True,
        "module_path": module_match.group(1) if module_match else None,
        "go_version": version_match.group(1) if version_match else None,
        "toolchain_directive": toolchain_match.group(1) if toolchain_match else None,
    }
