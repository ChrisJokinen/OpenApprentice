"""The language adapter contract, version 2 (ADR 0023, Q-030).

A language adapter is the only component that knows how one programming
language is identified, which toolchains it uses, how a project declares its
version, and where its authoritative documentation lives. Core code reads
adapters through the registry and never compares a language identifier to a
literal (ARCH-003).

Changing this contract requires a new ``CONTRACT_VERSION`` and a
compatibility decision. Version 2 adds the optional test-execution
capability (``TestExecutionAdapter``); version 1 adapters still load but may
not declare it.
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

CONTRACT_VERSION = 2
SUPPORTED_CONTRACT_VERSIONS = frozenset({1, CONTRACT_VERSION})
# The first contract version under which an adapter may declare test execution.
TEST_EXECUTION_CONTRACT_VERSION = 2


class AdapterCapability(StrEnum):
    """What an adapter declares it can do; anything else is refused."""

    IDENTIFICATION = "identification"
    TOOLCHAIN_DETECTION = "toolchain_detection"
    PROJECT_INSPECTION = "project_inspection"
    DOCUMENTATION_SOURCES = "documentation_sources"
    # Learner-code execution in the sandbox (Q-002, Q-030). Requires contract
    # version 2 and the TestExecutionAdapter methods.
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


@dataclass(frozen=True)
class SandboxImage:
    """A container image pinned by digest for one toolchain version (Q-032)."""

    repository: str
    tag: str
    digest: str
    toolchain_version: str

    @property
    def pinned_reference(self) -> str:
        """The digest reference a runtime pulls and runs; the tag is a label."""
        return f"{self.repository}@{self.digest}"

    @property
    def label(self) -> str:
        return f"{self.repository}:{self.tag}@{self.digest}"


@dataclass(frozen=True)
class TestExecutionPlan:
    """How to prepare dependencies and run a project's tests in the sandbox.

    ``prepare_command`` runs first, with network, and writes only to the
    dependency cache. ``test_command`` then runs offline. Paths in the
    environment refer to the container: the project copy is mounted at
    ``/work`` and the dependency cache at ``/deps``. ``host_environment`` is
    used instead when a learner opts in to running unisolated (ADR 0005).
    """

    __test__ = False  # not a pytest test class

    method: str
    image: SandboxImage
    test_command: tuple[str, ...]
    test_environment: Mapping[str, str]
    prepare_command: tuple[str, ...] | None = None
    prepare_environment: Mapping[str, str] = field(default_factory=dict)
    # Added to the learner's environment for an opt-in unisolated host run.
    host_environment: Mapping[str, str] = field(default_factory=dict)


class TestOutcome(StrEnum):
    """What a test runner's output says; the sandbox adds limits and failures."""

    __test__ = False  # not a pytest test class

    PASSED = "passed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    NOT_RUN = "not_run"


@dataclass(frozen=True)
class TestRunSummary:
    """A test runner's output, summarized by the adapter that understands it.

    The status comes only from the output, never from a value a person
    types.
    """

    __test__ = False  # not a pytest test class

    status: TestOutcome
    exit_status: int | None
    timed_out: bool
    packages: tuple[str, ...]
    failed_tests: tuple[str, ...]
    occurred_at: str | None
    diagnostics: str


@runtime_checkable
class TestExecutionAdapter(Protocol):
    """The test-execution capability, contract version 2 (Q-030)."""

    def sandbox_images(self) -> tuple[SandboxImage, ...]:
        """Every pinned image, newest toolchain first."""
        ...

    def test_execution_plan(
        self, language_version: str, project_path: Path, timeout_seconds: int
    ) -> TestExecutionPlan:
        """The plan for a version such as an assessment's; refuse unknown ones.

        ``timeout_seconds`` is the runner's own timeout, shorter than the
        container's wall time so a hung test is reported, not killed.
        """
        ...

    def summarize_test_output(self, output: str) -> TestRunSummary:
        """Summarize the runner's machine-readable output, or refuse it."""
        ...


@runtime_checkable
class LanguageAdapter(Protocol):
    """Contract versions 1 and 2. Discovery must not execute project files."""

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
