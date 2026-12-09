"""The language adapter contract, version 1 (ADR 0023).

A language adapter is the only component that knows how one programming
language is identified, which toolchains it uses, how a project declares its
version, and where its authoritative documentation lives. Core code reads
adapters through the registry and never compares a language identifier to a
literal (ARCH-003).

Changing this contract requires a new ``CONTRACT_VERSION`` and a
compatibility decision.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Protocol, runtime_checkable

from open_apprentice.errors import UnsupportedCapabilityError
from open_apprentice.language_intelligence.models import (
    BehavioralVerification,
    DocumentationSource,
    EvidenceConflict,
    EvidenceRecord,
    Finding,
    IntrospectionFinding,
    ToolchainRecord,
)

CONTRACT_VERSION = 1
SUPPORTED_CONTRACT_VERSIONS = frozenset({CONTRACT_VERSION})


class AdapterCapability(StrEnum):
    """What an adapter declares it can do; anything else is refused."""

    IDENTIFICATION = "identification"
    TOOLCHAIN_DETECTION = "toolchain_detection"
    PROJECT_INSPECTION = "project_inspection"
    DOCUMENTATION_SOURCES = "documentation_sources"
    # Reserved for learner-code execution (Q-002, WORK-004); no adapter may
    # declare it under contract version 1.
    TEST_EXECUTION = "test_execution"


@dataclass(frozen=True)
class LanguageMarkers:
    """Files that identify a project in this language, read without running it."""

    extensions: frozenset[str]
    manifests: frozenset[str]
    manifest_evidence: str
    extension_evidence: str


@dataclass(frozen=True)
class ToolchainProbe:
    """The primary executable and how to read its version, for quick checks."""

    executable: str
    version_arguments: tuple[str, ...]
    version_pattern: str


@dataclass(frozen=True)
class LanguageInspection:
    """Language-neutral result of inspecting a project and its toolchains.

    ``declared_version`` is what the project manifest says, either an exact
    version or a version constraint, exactly as the adapter read it.
    """

    installed_version: str | None
    installed_versions: tuple[str, ...]
    environment: dict[str, str | None]
    project: dict[str, object]
    toolchains: tuple[ToolchainRecord, ...]
    introspection: tuple[IntrospectionFinding, ...]
    behavioral_verifications: tuple[BehavioralVerification, ...]
    conflicts: tuple[str, ...]
    unresolved_questions: tuple[str, ...]
    declared_version: str | None = None
    toolchain_ready: bool = False
    environment_complete: bool = False


@dataclass(frozen=True)
class InspectionReport:
    """Adapter-worded evidence about its toolchain and project declaration."""

    evidence: tuple[EvidenceRecord, ...] = ()
    findings: tuple[Finding, ...] = ()
    conflict_details: tuple[EvidenceConflict, ...] = ()
    stage_notes: Mapping[str, str] = field(default_factory=dict)


@runtime_checkable
class LanguageAdapter(Protocol):
    """Contract version 1. Implementations must not execute project files."""

    language_id: str
    display_name: str
    contract_version: int
    capabilities: frozenset[AdapterCapability]
    markers: LanguageMarkers
    probe: ToolchainProbe

    def discover(self, project_path: Path) -> LanguageInspection:
        """Inspect the project and every matching toolchain."""
        ...

    def report(
        self, inspection: LanguageInspection, observed_at: str
    ) -> InspectionReport:
        """Describe the inspection as evidence, findings, and stage notes."""
        ...

    def documentation_sources(self) -> tuple[DocumentationSource, ...]:
        """Authoritative sources; no network request is made."""
        ...


def require_capability(
    adapter: LanguageAdapter, capability: AdapterCapability, operation: str
) -> None:
    """Refuse an undeclared capability instead of reporting a partial result."""
    if capability not in adapter.capabilities:
        raise UnsupportedCapabilityError(adapter.language_id, operation)
