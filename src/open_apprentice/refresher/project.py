"""Read-only project analysis contracts; no language analyzer is registered yet."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol


class ProjectAnalysisStatus(StrEnum):
    UNSUPPORTED = "unsupported"
    PARTIAL = "partial"
    ANALYZED = "analyzed"


class ProjectEvidenceKind(StrEnum):
    STATIC_OBSERVATION = "static_observation"
    TOOL_DIAGNOSTIC = "tool_diagnostic"
    INFERENCE = "inference"


@dataclass(frozen=True)
class ProjectAnalysisRequest:
    language_id: str
    project_path: Path
    source_version: str
    target_version: str


@dataclass(frozen=True)
class ProjectCompatibilityFinding:
    finding_id: str
    evidence_kind: ProjectEvidenceKind
    summary: str
    related_change_ids: tuple[str, ...] = ()
    source_location: str | None = None


@dataclass(frozen=True)
class ProjectAnalysisReport:
    language_id: str
    source_version: str
    target_version: str
    status: ProjectAnalysisStatus
    read_only: bool
    execution_performed: bool
    files_examined: tuple[str, ...]
    findings: tuple[ProjectCompatibilityFinding, ...]
    limitations: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.read_only or self.execution_performed:
            raise ValueError(
                "Project analysis reports must be read-only and must not execute code."
            )


class ProjectCompatibilityAnalyzer(Protocol):
    """Language adapter contract for future deterministic read-only analysis."""

    def analyze_read_only(
        self, request: ProjectAnalysisRequest
    ) -> ProjectAnalysisReport: ...


class UnsupportedProjectCompatibilityAnalyzer:
    """Explicitly report unsupported analysis without inspecting the project."""

    def analyze_read_only(
        self, request: ProjectAnalysisRequest
    ) -> ProjectAnalysisReport:
        return ProjectAnalysisReport(
            language_id=request.language_id,
            source_version=request.source_version,
            target_version=request.target_version,
            status=ProjectAnalysisStatus.UNSUPPORTED,
            read_only=True,
            execution_performed=False,
            files_examined=(),
            findings=(),
            limitations=(
                f"No project compatibility analyzer is registered for "
                f"{request.language_id}; the project was not inspected.",
            ),
        )
