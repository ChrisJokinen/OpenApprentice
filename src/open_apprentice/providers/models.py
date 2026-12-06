"""Typed provider request, response, discovery, and capability contracts."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from threading import Event
from typing import Protocol, TypeAlias

JsonValue: TypeAlias = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)


class CapabilityStatus(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"
    REQUIRES_CONFIGURATION = "requires_configuration"


class Capability(StrEnum):
    TEXT_INTERACTION = "text_interaction"
    STRUCTURED_OUTPUT = "structured_output"
    FILE_CONTEXT = "file_context"
    FILE_MODIFICATION = "file_modification"
    TOOL_EXECUTION = "tool_execution"
    SESSION_CONTINUATION = "session_continuation"
    NON_INTERACTIVE_EXECUTION = "non_interactive_execution"
    PERMISSION_CONTROLS = "permission_controls"
    CANCELLATION = "cancellation"
    USAGE_INFORMATION = "usage_information"


class AuthenticationStatus(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class OperationalStatus(StrEnum):
    OPERATIONAL = "operational"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class PermissionProfile(StrEnum):
    PROMPT_ONLY = "prompt_only"
    READ_ONLY = "read_only"
    WORKSPACE_WRITE = "workspace_write"
    TOOL_EXECUTION = "tool_execution"


class OutputFormat(StrEnum):
    TEXT = "text"
    JSON = "json"


class CompletionStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


class ProviderErrorKind(StrEnum):
    EXECUTABLE_NOT_FOUND = "executable_not_found"
    UNSUPPORTED_VERSION = "unsupported_version"
    AUTHENTICATION_UNAVAILABLE = "authentication_unavailable"
    PERMISSION_DENIED = "permission_denied"
    INVALID_REQUEST = "invalid_request"
    UNSUPPORTED_CAPABILITY = "unsupported_capability"
    PROCESS_FAILURE = "process_failure"
    TIMEOUT = "timeout"
    CANCELLATION = "cancellation"
    OUTPUT_LIMIT_EXCEEDED = "output_limit_exceeded"
    UNEXPECTED_RESPONSE = "unexpected_response"
    MALFORMED_STRUCTURED_OUTPUT = "malformed_structured_output"


@dataclass(frozen=True)
class ProviderMetadata:
    provider_id: str
    name: str
    executable: str


@dataclass(frozen=True)
class CapabilityReport:
    capability: Capability
    status: CapabilityStatus
    evidence: str
    source_url: str | None
    verified: bool
    limitations: str | None = None


@dataclass(frozen=True)
class ProviderDiscovery:
    provider_id: str
    installed: bool
    executable_available: bool
    compatible_version: bool
    executable_path: str | None
    version: str | None
    authentication_status: AuthenticationStatus
    operational_status: OperationalStatus
    capabilities: tuple[CapabilityReport, ...]
    diagnostic: str | None = None


@dataclass(frozen=True)
class ProviderError:
    kind: ProviderErrorKind
    message: str


@dataclass(frozen=True)
class ProviderConfiguration:
    provider_id: str
    executable: str
    timeout_seconds: int
    output_limit_bytes: int
    permission_profile: PermissionProfile


@dataclass(frozen=True)
class ProviderRequest:
    prompt: str
    working_directory: Path
    permission_profile: PermissionProfile
    output_format: OutputFormat = OutputFormat.TEXT
    output_schema: dict[str, JsonValue] | None = None
    context_files: tuple[Path, ...] = ()
    timeout_seconds: int | None = None
    session_id: str | None = None
    invocation_id: str | None = None


@dataclass(frozen=True)
class ProviderResponse:
    provider_id: str
    provider_version: str | None
    invocation_id: str
    session_id: str | None
    completion_status: CompletionStatus
    response_text: str
    structured_response: JsonValue | None
    standard_output: str
    standard_error: str
    exit_code: int | None
    duration_seconds: float
    capabilities: tuple[CapabilityReport, ...]
    error: ProviderError | None = None


class ProviderAdapter(Protocol):
    """Provider-independent operations exposed to the core application."""

    @property
    def metadata(self) -> ProviderMetadata: ...

    def supports_permission_profile(self, profile: PermissionProfile) -> bool: ...

    def discover(self, configuration: ProviderConfiguration) -> ProviderDiscovery: ...

    def invoke(
        self,
        request: ProviderRequest,
        configuration: ProviderConfiguration,
        cancellation_event: Event | None = None,
    ) -> ProviderResponse: ...
