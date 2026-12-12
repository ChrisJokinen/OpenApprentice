"""A fake AI provider for CLI tests; nothing here makes a real request."""

from __future__ import annotations

import sys
import threading
from collections.abc import Callable

from open_apprentice.providers.models import (
    AuthenticationStatus,
    Capability,
    CapabilityReport,
    CapabilityStatus,
    CompletionStatus,
    OperationalStatus,
    PermissionProfile,
    ProviderConfiguration,
    ProviderDiscovery,
    ProviderMetadata,
    ProviderRequest,
    ProviderResponse,
)


class FakeClaude:
    """Stands in for the Claude Code adapter; records every request."""

    metadata = ProviderMetadata("claude", "Claude Code", "claude")

    def __init__(self, respond: Callable[[ProviderRequest], str]) -> None:
        self.respond = respond
        self.requests: list[ProviderRequest] = []
        supported = [
            CapabilityReport(c, CapabilityStatus.SUPPORTED, "fixture", None, True)
            for c in (Capability.TEXT_INTERACTION, Capability.PERMISSION_CONTROLS)
        ]
        self.discovery = ProviderDiscovery(
            provider_id="claude",
            installed=True,
            executable_available=True,
            compatible_version=True,
            executable_path=sys.executable,
            version="2.0.0",
            authentication_status=AuthenticationStatus.AVAILABLE,
            operational_status=OperationalStatus.UNKNOWN,
            capabilities=tuple(supported),
        )

    def supports_permission_profile(self, profile: PermissionProfile) -> bool:
        return profile == PermissionProfile.PROMPT_ONLY

    def discover(self, configuration: ProviderConfiguration) -> ProviderDiscovery:
        return self.discovery

    def invoke(
        self,
        request: ProviderRequest,
        configuration: ProviderConfiguration,
        cancellation_event: threading.Event | None = None,
    ) -> ProviderResponse:
        self.requests.append(request)
        return ProviderResponse(
            provider_id="claude",
            provider_version="2.0.0",
            invocation_id=request.invocation_id or "fixture",
            session_id=None,
            completion_status=CompletionStatus.SUCCEEDED,
            response_text=self.respond(request),
            structured_response=None,
            standard_output="",
            standard_error="",
            exit_code=0,
            duration_seconds=0.01,
            capabilities=self.discovery.capabilities,
            error=None,
        )
