"""Typed contracts for language discovery, provenance, and verification."""

from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass
from enum import StrEnum
from typing import TypeAlias


class DiscoveryStatus(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    FAILED = "failed"


class StageStatus(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"
    SKIPPED = "skipped"


class DetectionMethod(StrEnum):
    EXPLICIT = "explicit"
    REGISTRATION = "registration"
    PROJECT_MANIFEST = "project_manifest"
    FILE_EXTENSION = "file_extension"
    TOOLCHAIN = "toolchain"


class ToolCategory(StrEnum):
    COMPILER = "compiler"
    INTERPRETER = "interpreter"
    RUNTIME = "runtime"
    PACKAGE_MANAGER = "package_manager"
    BUILD_SYSTEM = "build_system"
    FORMATTER = "formatter"
    LINTER = "linter"
    STATIC_ANALYZER = "static_analyzer"
    DEBUGGER = "debugger"
    TEST_RUNNER = "test_runner"


class ToolStatus(StrEnum):
    NOT_INSTALLED = "not_installed"
    NOT_EXECUTABLE = "not_executable"
    VERSION_UNKNOWN = "version_unknown"
    AVAILABLE = "available"
    INCOMPATIBLE = "incompatible"
    FAILED = "failed"


class SourceCategory(StrEnum):
    SPECIFICATION = "formal_specification"
    REFERENCE = "official_reference"
    DOCUMENTATION = "official_documentation"
    STANDARD_LIBRARY = "standard_library"
    COMPILER = "compiler_documentation"
    RUNTIME = "runtime_documentation"
    RELEASE_NOTES = "release_notes"
    MIGRATION_GUIDE = "migration_guide"
    API = "official_api_documentation"
    TUTORIAL = "official_tutorial"
    SUPPLEMENTARY = "supplementary"


class Authority(StrEnum):
    OFFICIAL = "official"
    SECONDARY = "secondary"
    UNKNOWN = "unknown"


class RetrievalStatus(StrEnum):
    RETRIEVED = "retrieved"
    NOT_MODIFIED = "not_modified"
    CACHED = "cached"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class EvidenceType(StrEnum):
    OFFICIAL_SPECIFICATION = "official_specification"
    OFFICIAL_DOCUMENTATION = "official_documentation"
    TOOLCHAIN_OBSERVATION = "toolchain_observation"
    BEHAVIORAL_VERIFICATION = "behavioral_verification"
    SECONDARY_SOURCE = "secondary_source"
    AI_INFERENCE = "ai_inference"
    UNKNOWN = "unknown"


class VerificationStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class StageResult:
    stage_id: str
    status: StageStatus
    started_at: str
    completed_at: str
    detail: str


@dataclass(frozen=True)
class LanguageIdentity:
    language_id: str
    display_name: str
    detection_method: DetectionMethod
    evidence: tuple[str, ...]
    confidence: float
    detected_at: str


@dataclass(frozen=True)
class ToolchainRecord:
    tool_id: str
    name: str
    category: ToolCategory
    executable: str
    executable_path: str | None
    status: ToolStatus
    version: str | None
    version_method: str
    detected_at: str
    diagnostic: str | None = None


@dataclass(frozen=True)
class DocumentationSource:
    source_id: str
    language_id: str
    category: SourceCategory
    publisher: str
    title: str
    canonical_url: str
    applicable_versions: tuple[str, ...]
    publication_revision: str | None
    retrieval_method: str
    license: str | None
    attribution: str | None
    usage_restrictions: str | None
    authority: Authority
    last_verified_at: str


@dataclass(frozen=True)
class RetrievedSource:
    source_id: str
    requested_url: str
    canonical_url: str
    title: str
    publisher: str
    retrieved_at: str
    applicable_version: str | None
    publication_revision: str | None
    content_hash: str | None
    retrieval_status: RetrievalStatus
    license: str | None
    attribution: str | None
    usage_restrictions: str | None
    content_type: str | None
    excerpt: str | None
    diagnostic: str | None = None


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    evidence_type: EvidenceType
    description: str
    source_id: str | None
    source_url: str | None
    applicable_version: str | None
    observed_at: str
    confidence: float | None = None


@dataclass(frozen=True)
class Finding:
    claim: str
    evidence_type: EvidenceType
    evidence_ids: tuple[str, ...]
    applicable_version: str | None
    confidence: float | None
    detail: str | None = None


@dataclass(frozen=True)
class EvidenceConflict:
    description: str
    claims: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    applicable_versions: tuple[str, ...]


@dataclass(frozen=True)
class IntrospectionFinding:
    name: str
    value: str | None
    supported: bool
    method: str
    applicable_version: str | None
    evidence_id: str | None
    diagnostic: str | None = None


@dataclass(frozen=True)
class BehavioralVerification:
    verification_id: str
    claim: str
    language_id: str
    language_version: str | None
    toolchain_id: str | None
    fixture_id: str
    execution_method: str
    expected_result: str
    actual_result: str | None
    status: VerificationStatus
    output: str
    observed_at: str


JsonValue: TypeAlias = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)


@dataclass(frozen=True)
class DiscoveryResult:
    schema_version: int
    discovery_id: str
    language: LanguageIdentity
    status: DiscoveryStatus
    installed_versions: tuple[str, ...]
    project_declared_version: str | None
    toolchain_version: str | None
    toolchains: tuple[ToolchainRecord, ...]
    environment: dict[str, str | None]
    project: dict[str, JsonValue]
    documentation_sources: tuple[DocumentationSource, ...]
    retrieved_sources: tuple[RetrievedSource, ...]
    introspection: tuple[IntrospectionFinding, ...]
    behavioral_verifications: tuple[BehavioralVerification, ...]
    evidence: tuple[EvidenceRecord, ...]
    findings: tuple[Finding, ...]
    conflict_details: tuple[EvidenceConflict, ...]
    ai_analysis_references: tuple[dict[str, JsonValue], ...]
    stages: tuple[StageResult, ...]
    unresolved_questions: tuple[str, ...]
    conflicts: tuple[str, ...]
    started_at: str
    completed_at: str
    engine_version: str

    def to_dict(self) -> dict[str, JsonValue]:
        value = _json_value(self)
        assert isinstance(value, dict)
        return value


def _json_value(value: object) -> JsonValue:
    if isinstance(value, StrEnum):
        return value.value
    if is_dataclass(value):
        return {
            field.name: _json_value(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Unsupported discovery result value: {type(value).__name__}")
