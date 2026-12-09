"""Explicit provider adapter registration and local provider configuration."""

from __future__ import annotations

import functools
import re
from collections.abc import Callable
from typing import Any

from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.providers.adapters import (
    ClaudeCodeAdapter,
    CopilotCliAdapter,
    resolve_executable,
)
from open_apprentice.providers.models import (
    PermissionProfile,
    ProviderAdapter,
    ProviderConfiguration,
    ProviderMetadata,
)

DEFAULT_TIMEOUT_SECONDS = 120
DEFAULT_OUTPUT_LIMIT_BYTES = 1_048_576
DEFAULT_PERMISSION_PROFILE = PermissionProfile.PROMPT_ONLY
MIN_OUTPUT_LIMIT_BYTES = 1_024
MAX_OUTPUT_LIMIT_BYTES = 10_485_760


class ProviderRegistry:
    """Small in-tree registry of provider IDs and adapter factories."""

    def __init__(
        self,
        factories: dict[str, Callable[[], ProviderAdapter]] | None = None,
    ) -> None:
        self._factories: dict[str, Callable[[], ProviderAdapter]] = (
            factories
            if factories is not None
            else {"copilot": CopilotCliAdapter, "claude": ClaudeCodeAdapter}
        )

    def identifiers(self) -> tuple[str, ...]:
        return tuple(sorted(self._factories))

    def metadata(self) -> tuple[ProviderMetadata, ...]:
        return tuple(
            self.create(provider_id).metadata for provider_id in self.identifiers()
        )

    def registered_metadata(self) -> tuple[ProviderMetadata, ...]:
        """Metadata in registration order, as written to a new providers.yaml."""
        return tuple(
            self.create(provider_id).metadata for provider_id in self._factories
        )

    def get(self, provider_id: str) -> ProviderAdapter:
        factory = self._factories.get(provider_id)
        if factory is None:
            raise InvalidInputError(f"Unknown provider {provider_id!r}.")
        return factory()

    def create(self, provider_id: str) -> ProviderAdapter:
        return self.get(provider_id)

    def register(
        self, provider_id: str, factory: Callable[[], ProviderAdapter]
    ) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", provider_id):
            raise InvalidInputError(
                "Provider IDs must be stable lowercase identifiers."
            )
        if provider_id in self._factories:
            raise InvalidInputError(f"Provider {provider_id!r} is already registered.")
        self._factories[provider_id] = factory


@functools.cache
def provider_registry() -> ProviderRegistry:
    """The process-wide registry that detection, doctor, and configuration read.

    A provider registered here is detected and reported with no other change.
    """
    return ProviderRegistry()


def provider_configuration(
    document: dict[str, Any], provider_id: str
) -> ProviderConfiguration:
    registry = provider_registry()
    adapter = registry.get(provider_id)
    entry = next(
        (
            provider
            for provider in document.get("providers", [])
            if provider.get("id") == provider_id
        ),
        None,
    )
    if entry is None:
        raise ConfigurationError(f"Provider {provider_id!r} is not registered.")
    profile = PermissionProfile(
        entry.get(
            "permission_profile",
            document.get("default_permission_profile", DEFAULT_PERMISSION_PROFILE),
        )
    )
    return ProviderConfiguration(
        provider_id=provider_id,
        executable=str(entry.get("executable_override") or adapter.metadata.executable),
        timeout_seconds=int(
            entry.get(
                "timeout_seconds",
                document.get("default_timeout_seconds", DEFAULT_TIMEOUT_SECONDS),
            )
        ),
        output_limit_bytes=int(
            entry.get(
                "output_limit_bytes",
                document.get("output_limit_bytes", DEFAULT_OUTPUT_LIMIT_BYTES),
            )
        ),
        permission_profile=profile,
    )


def validate_provider_configuration(document: dict[str, Any]) -> None:
    registry = provider_registry()
    entries = document.get("providers", [])
    identifiers = [entry.get("id") for entry in entries]
    if len(identifiers) != len(set(identifiers)):
        raise ConfigurationError("Provider registry contains duplicate IDs.")
    unknown_ids = sorted(
        provider_id
        for provider_id in identifiers
        if provider_id not in registry.identifiers()
    )
    if unknown_ids:
        raise ConfigurationError(
            f"Unknown provider ID(s): {', '.join(str(item) for item in unknown_ids)}."
        )
    selected = document.get("selected_provider")
    if selected is not None and selected not in registry.identifiers():
        raise ConfigurationError(f"Unknown selected provider {selected!r}.")
    settings_to_validate = [
        document.get("default_permission_profile", DEFAULT_PERMISSION_PROFILE),
        *(
            entry.get("permission_profile")
            for entry in entries
            if "permission_profile" in entry
        ),
    ]
    for profile_value in settings_to_validate:
        try:
            profile = PermissionProfile(profile_value)
        except ValueError as exc:
            raise ConfigurationError(
                f"Unsupported provider permission profile {profile_value!r}."
            ) from exc
        if profile == PermissionProfile.TOOL_EXECUTION:
            raise ConfigurationError(
                "The tool_execution permission profile is unavailable; provider CLI "
                "permissions are not a sandbox."
            )

    for entry in entries:
        provider_id = str(entry["id"])
        configured = provider_configuration(document, provider_id)
        if not registry.get(provider_id).supports_permission_profile(
            configured.permission_profile
        ):
            raise ConfigurationError(
                f"Provider {provider_id!r} cannot enforce the configured "
                f"{configured.permission_profile.value} permission profile."
            )
        override = entry.get("executable_override")
        if override is not None and (
            not isinstance(override, str)
            or not override.strip()
            or resolve_executable(override) is None
        ):
            raise ConfigurationError(
                f"Invalid executable override for provider {entry.get('id')!r}."
            )
        output_limit = entry.get("output_limit_bytes")
        if output_limit is not None and not (
            MIN_OUTPUT_LIMIT_BYTES <= output_limit <= MAX_OUTPUT_LIMIT_BYTES
        ):
            raise ConfigurationError(
                f"Invalid output limit for provider {entry.get('id')!r}."
            )
        timeout = entry.get("timeout_seconds")
        if timeout is not None and not 1 <= timeout <= 3600:
            raise ConfigurationError(
                f"Invalid timeout for provider {entry.get('id')!r}."
            )
    if (
        not 1
        <= document.get("default_timeout_seconds", DEFAULT_TIMEOUT_SECONDS)
        <= 3600
    ):
        raise ConfigurationError(
            "Default provider timeout must be between 1 and 3600 seconds."
        )
    output_limit = document.get("output_limit_bytes", DEFAULT_OUTPUT_LIMIT_BYTES)
    if not MIN_OUTPUT_LIMIT_BYTES <= output_limit <= MAX_OUTPUT_LIMIT_BYTES:
        raise ConfigurationError(
            f"Provider output limit must be between {MIN_OUTPUT_LIMIT_BYTES} "
            f"and {MAX_OUTPUT_LIMIT_BYTES} bytes."
        )
