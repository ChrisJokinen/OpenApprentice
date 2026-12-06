"""Adapters for GitHub Copilot CLI and Claude Code."""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
from pathlib import Path
from uuid import uuid4

import jsonschema

from open_apprentice.providers.models import (
    AuthenticationStatus,
    Capability,
    CapabilityReport,
    CapabilityStatus,
    CompletionStatus,
    JsonValue,
    OperationalStatus,
    OutputFormat,
    PermissionProfile,
    ProviderConfiguration,
    ProviderDiscovery,
    ProviderError,
    ProviderErrorKind,
    ProviderMetadata,
    ProviderRequest,
    ProviderResponse,
)
from open_apprentice.providers.process import (
    ProcessExecutor,
    ProcessRequest,
    ProcessResult,
    SubprocessExecutor,
)

COPILOT_PROGRAMMATIC_DOCS = (
    "https://docs.github.com/en/copilot/reference/"
    "copilot-cli-reference/cli-programmatic-reference"
)
COPILOT_PERMISSION_DOCS = (
    "https://docs.github.com/en/copilot/how-tos/copilot-cli/"
    "use-copilot-cli/allowing-tools"
)
CLAUDE_CLI_DOCS = "https://code.claude.com/docs/en/cli-reference"
CLAUDE_PERMISSION_DOCS = "https://code.claude.com/docs/en/permissions"
CLAUDE_AUTH_DOCS = "https://code.claude.com/docs/en/authentication"


class CliProviderAdapter:
    """Shared safe process handling and normalized responses for provider CLIs."""

    metadata: ProviderMetadata
    version_pattern = re.compile(r"(\d+\.\d+\.\d+)")
    required_help_markers: tuple[str, ...] = ()

    def __init__(self, executor: ProcessExecutor | None = None) -> None:
        self.executor = executor or SubprocessExecutor()

    def discover(self, configuration: ProviderConfiguration) -> ProviderDiscovery:
        executable_path = resolve_executable(configuration.executable)
        if executable_path is None:
            return self._discovery(
                installed=False,
                executable_available=False,
                compatible_version=False,
                executable_path=None,
                version=None,
                authentication_status=AuthenticationStatus.UNKNOWN,
                diagnostic="Provider executable was not found.",
                help_text="",
            )

        version_result = self._probe(executable_path, ("--version",))
        help_result = self._probe(executable_path, ("--help",))
        version_output = ""
        if version_result is not None and version_result.exit_code == 0:
            version_output = (
                version_result.standard_output or version_result.standard_error
            ).strip()
        version_match = self.version_pattern.search(version_output)
        version = version_match.group(1) if version_match else None
        help_text = ""
        if help_result is not None and help_result.exit_code == 0:
            help_text = help_result.standard_output + help_result.standard_error

        compatible = bool(
            version
            and help_text
            and all(marker in help_text for marker in self.required_help_markers)
        )
        executable_available = bool(
            version_result is not None
            and version_result.exit_code == 0
            and help_result is not None
            and help_result.exit_code == 0
        )
        authentication_status = (
            self._authentication_status(executable_path, version)
            if executable_available and compatible
            else AuthenticationStatus.UNKNOWN
        )
        diagnostic = None
        if not executable_available:
            diagnostic = (
                "The executable could not complete its version and help checks."
            )
        elif not compatible:
            diagnostic = (
                "The detected CLI version does not expose the required interface."
            )
        return self._discovery(
            installed=True,
            executable_available=executable_available,
            compatible_version=compatible,
            executable_path=executable_path,
            version=version,
            authentication_status=authentication_status,
            diagnostic=diagnostic,
            help_text=help_text,
        )

    def invoke(
        self,
        request: ProviderRequest,
        configuration: ProviderConfiguration,
        cancellation_event: threading.Event | None = None,
    ) -> ProviderResponse:
        invocation_id = request.invocation_id or str(uuid4())
        discovery = self.discover(configuration)
        if not discovery.installed:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.EXECUTABLE_NOT_FOUND,
                "Provider executable was not found.",
            )
        if not discovery.executable_available:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.PROCESS_FAILURE,
                "Provider version or help check failed.",
            )
        if not discovery.compatible_version:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.UNSUPPORTED_VERSION,
                "The installed provider CLI does not expose the required interface.",
            )
        if discovery.authentication_status == AuthenticationStatus.UNAVAILABLE:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.AUTHENTICATION_UNAVAILABLE,
                "The provider CLI reports that authentication is unavailable.",
            )
        if request.session_id and not any(
            item.capability == Capability.SESSION_CONTINUATION
            and item.status == CapabilityStatus.SUPPORTED
            for item in discovery.capabilities
        ):
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.UNSUPPORTED_CAPABILITY,
                "The installed CLI does not advertise session continuation.",
            )
        structured_capability = next(
            (
                capability
                for capability in discovery.capabilities
                if capability.capability == Capability.STRUCTURED_OUTPUT
            ),
            None,
        )
        if request.output_format == OutputFormat.JSON and (
            structured_capability is None
            or structured_capability.status != CapabilityStatus.SUPPORTED
            or not self._supports_structured_output()
        ):
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.UNSUPPORTED_CAPABILITY,
                "This provider does not expose a documented structured "
                "response contract.",
            )
        if (
            request.output_schema is not None
            and request.output_format != OutputFormat.JSON
        ):
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.INVALID_REQUEST,
                "An output schema requires JSON output format.",
            )
        try:
            self._validate_request(request, configuration)
            arguments = self._arguments(request, configuration)
        except PermissionProfileDeniedError as exc:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.PERMISSION_DENIED,
                str(exc),
            )
        except ValueError as exc:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.INVALID_REQUEST,
                str(exc),
            )

        process_request = ProcessRequest(
            executable=discovery.executable_path or configuration.executable,
            arguments=arguments,
            working_directory=request.working_directory,
            timeout_seconds=request.timeout_seconds or configuration.timeout_seconds,
            output_limit_bytes=configuration.output_limit_bytes,
            standard_input=self._input_text(request),
        )
        try:
            result = self.executor.run(process_request, cancellation_event)
        except FileNotFoundError:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.EXECUTABLE_NOT_FOUND,
                "Provider executable could not be started.",
            )
        except PermissionError:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.PERMISSION_DENIED,
                "Permission was denied while starting the provider CLI.",
            )
        except OSError:
            return self._failure(
                request,
                configuration,
                discovery,
                invocation_id,
                ProviderErrorKind.PROCESS_FAILURE,
                "The provider CLI process could not be started.",
            )

        stdout = redact_environment_secrets(result.standard_output)
        stderr = redact_environment_secrets(result.standard_error)
        if result.timed_out:
            return self._process_failure(
                request,
                discovery,
                invocation_id,
                CompletionStatus.TIMED_OUT,
                ProviderErrorKind.TIMEOUT,
                "Provider invocation timed out.",
                stdout,
                stderr,
                result.exit_code,
                result.duration_seconds,
            )
        if result.cancelled:
            return self._process_failure(
                request,
                discovery,
                invocation_id,
                CompletionStatus.CANCELLED,
                ProviderErrorKind.CANCELLATION,
                "Provider invocation was cancelled.",
                stdout,
                stderr,
                result.exit_code,
                result.duration_seconds,
            )
        if result.output_limit_exceeded:
            return self._process_failure(
                request,
                discovery,
                invocation_id,
                CompletionStatus.FAILED,
                ProviderErrorKind.OUTPUT_LIMIT_EXCEEDED,
                "Provider output exceeded the configured limit.",
                stdout,
                stderr,
                result.exit_code,
                result.duration_seconds,
            )
        if result.exit_code != 0:
            return self._process_failure(
                request,
                discovery,
                invocation_id,
                CompletionStatus.FAILED,
                ProviderErrorKind.PROCESS_FAILURE,
                f"Provider CLI exited with status {result.exit_code}.",
                stdout,
                stderr,
                result.exit_code,
                result.duration_seconds,
            )

        try:
            response_text, session_id = self._extract_response(
                stdout, request.output_format, request.session_id
            )
            structured_response = (
                self._parse_structured_response(response_text, request.output_schema)
                if request.output_format == OutputFormat.JSON
                else None
            )
        except (
            json.JSONDecodeError,
            jsonschema.ValidationError,
            TypeError,
            ValueError,
        ):
            return self._process_failure(
                request,
                discovery,
                invocation_id,
                CompletionStatus.FAILED,
                (
                    ProviderErrorKind.MALFORMED_STRUCTURED_OUTPUT
                    if request.output_format == OutputFormat.JSON
                    else ProviderErrorKind.UNEXPECTED_RESPONSE
                ),
                "Provider returned an empty or malformed response.",
                stdout,
                stderr,
                result.exit_code,
                result.duration_seconds,
            )
        return ProviderResponse(
            provider_id=self.metadata.provider_id,
            provider_version=discovery.version,
            invocation_id=invocation_id,
            session_id=session_id,
            completion_status=CompletionStatus.SUCCEEDED,
            response_text=response_text,
            structured_response=structured_response,
            standard_output=stdout,
            standard_error=stderr,
            exit_code=result.exit_code,
            duration_seconds=result.duration_seconds,
            capabilities=discovery.capabilities,
        )

    def _probe(
        self, executable: str, arguments: tuple[str, ...]
    ) -> ProcessResult | None:
        try:
            return self.executor.run(
                ProcessRequest(
                    executable=executable,
                    arguments=arguments,
                    working_directory=Path.cwd(),
                    timeout_seconds=4,
                    output_limit_bytes=128_000,
                )
            )
        except (OSError, PermissionError):
            return None

    def _authentication_status(
        self, executable: str, version: str | None
    ) -> AuthenticationStatus:
        return AuthenticationStatus.UNKNOWN

    def _discovery(
        self,
        *,
        installed: bool,
        executable_available: bool,
        compatible_version: bool,
        executable_path: str | None,
        version: str | None,
        authentication_status: AuthenticationStatus,
        diagnostic: str | None,
        help_text: str,
    ) -> ProviderDiscovery:
        capabilities = self._capabilities(
            executable_available and compatible_version, version, help_text
        )
        operational_status = (
            OperationalStatus.UNAVAILABLE
            if not executable_available
            or not compatible_version
            or authentication_status == AuthenticationStatus.UNAVAILABLE
            else OperationalStatus.UNKNOWN
        )
        return ProviderDiscovery(
            provider_id=self.metadata.provider_id,
            installed=installed,
            executable_available=executable_available,
            compatible_version=compatible_version,
            executable_path=executable_path,
            version=version,
            authentication_status=authentication_status,
            operational_status=operational_status,
            capabilities=capabilities,
            diagnostic=diagnostic,
        )

    def _capabilities(
        self, runtime_verified: bool, version: str | None, help_text: str
    ) -> tuple[CapabilityReport, ...]:
        raise NotImplementedError

    def _validate_request(
        self, request: ProviderRequest, configuration: ProviderConfiguration
    ) -> None:
        if not request.prompt.strip():
            raise ValueError("Prompt must not be empty.")
        if (
            request.timeout_seconds is not None
            and not 1 <= request.timeout_seconds <= 3600
        ):
            raise ValueError("Timeout must be between 1 and 3600 seconds.")
        permission_levels = {
            PermissionProfile.PROMPT_ONLY: 0,
            PermissionProfile.READ_ONLY: 1,
            PermissionProfile.WORKSPACE_WRITE: 2,
            PermissionProfile.TOOL_EXECUTION: 3,
        }
        if (
            permission_levels[request.permission_profile]
            > permission_levels[configuration.permission_profile]
        ):
            raise PermissionProfileDeniedError(
                "Request permission profile exceeds the configured provider profile."
            )
        if request.permission_profile == PermissionProfile.TOOL_EXECUTION:
            raise PermissionProfileDeniedError(
                "Tool execution is disabled; provider CLI permission flags "
                "are not a sandbox."
            )
        if not self._supports_permission_profile(request.permission_profile):
            raise PermissionProfileDeniedError(
                f"Provider {self.metadata.provider_id!r} cannot enforce the "
                f"{request.permission_profile.value} permission profile."
            )
        if request.session_id and not self._supports_session_continuation():
            raise ValueError("This provider does not support session continuation.")
        if request.output_schema is not None:
            if request.output_format != OutputFormat.JSON:
                raise ValueError("An output schema requires JSON output format.")
            jsonschema.Draft202012Validator.check_schema(request.output_schema)
        workspace = request.working_directory.expanduser().resolve()
        if not workspace.is_dir():
            raise ValueError("Working directory must be an existing directory.")
        if (
            request.context_files
            and request.permission_profile == PermissionProfile.PROMPT_ONLY
        ):
            raise ValueError(
                "Context files require the read-only or workspace-write profile."
            )
        for context_file in request.context_files:
            candidate = context_file.expanduser()
            if candidate.is_symlink():
                raise ValueError("Context files cannot be symbolic links.")
            resolved = candidate.resolve()
            if not resolved.is_file() or not resolved.is_relative_to(workspace):
                raise ValueError(
                    "Context files must be regular files inside the workspace."
                )

    def _arguments(
        self, request: ProviderRequest, configuration: ProviderConfiguration
    ) -> tuple[str, ...]:
        raise NotImplementedError

    def _input_text(self, request: ProviderRequest) -> str:
        raise NotImplementedError

    def _extract_response(
        self,
        standard_output: str,
        output_format: OutputFormat,
        requested_session_id: str | None,
    ) -> tuple[str, str | None]:
        raise NotImplementedError

    @staticmethod
    def _parse_structured_response(
        response_text: str, output_schema: dict[str, JsonValue] | None
    ) -> JsonValue:
        value = json.loads(response_text)
        if (
            not isinstance(value, (dict, list, str, int, float, bool))
            and value is not None
        ):
            raise ValueError("Provider returned unsupported JSON data.")
        if output_schema is not None:
            jsonschema.Draft202012Validator.check_schema(output_schema)
            jsonschema.validate(value, output_schema)
        return value

    def _supports_structured_output(self) -> bool:
        return False

    def _supports_permission_profile(self, profile: PermissionProfile) -> bool:
        return profile != PermissionProfile.TOOL_EXECUTION

    def supports_permission_profile(self, profile: PermissionProfile) -> bool:
        return self._supports_permission_profile(profile)

    def _supports_session_continuation(self) -> bool:
        return False

    def _failure(
        self,
        request: ProviderRequest,
        configuration: ProviderConfiguration,
        discovery: ProviderDiscovery,
        invocation_id: str,
        error_kind: ProviderErrorKind,
        message: str,
    ) -> ProviderResponse:
        return ProviderResponse(
            provider_id=self.metadata.provider_id,
            provider_version=discovery.version,
            invocation_id=invocation_id,
            session_id=request.session_id,
            completion_status=CompletionStatus.FAILED,
            response_text="",
            structured_response=None,
            standard_output="",
            standard_error="",
            exit_code=None,
            duration_seconds=0.0,
            capabilities=discovery.capabilities,
            error=ProviderError(error_kind, message),
        )

    def _process_failure(
        self,
        request: ProviderRequest,
        discovery: ProviderDiscovery,
        invocation_id: str,
        status: CompletionStatus,
        error_kind: ProviderErrorKind,
        message: str,
        stdout: str,
        stderr: str,
        exit_code: int | None,
        duration: float,
    ) -> ProviderResponse:
        return ProviderResponse(
            provider_id=self.metadata.provider_id,
            provider_version=discovery.version,
            invocation_id=invocation_id,
            session_id=request.session_id,
            completion_status=status,
            response_text="",
            structured_response=None,
            standard_output=stdout,
            standard_error=stderr,
            exit_code=exit_code,
            duration_seconds=duration,
            capabilities=discovery.capabilities,
            error=ProviderError(error_kind, message),
        )


class CopilotCliAdapter(CliProviderAdapter):
    metadata = ProviderMetadata("copilot", "GitHub Copilot CLI", "copilot")
    required_help_markers = ("--prompt", "--output-format", "--available-tools")

    def _capabilities(
        self, runtime_verified: bool, version: str | None, help_text: str
    ) -> tuple[CapabilityReport, ...]:
        text_available = runtime_verified and "--prompt" in help_text
        permissions_available = (
            runtime_verified
            and "--available-tools" in help_text
            and "--deny-tool" in help_text
        )
        return (
            _report(
                Capability.TEXT_INTERACTION,
                _supported(text_available),
                "The CLI documents both --prompt and piped prompt input.",
                COPILOT_PROGRAMMATIC_DOCS,
                text_available,
            ),
            _report(
                Capability.STRUCTURED_OUTPUT,
                CapabilityStatus.UNSUPPORTED,
                "The CLI documents JSONL output, but does not document a stable "
                "assistant-response schema for normalization.",
                COPILOT_PROGRAMMATIC_DOCS,
                False,
                "Structured model output is not exposed until the response "
                "schema is documented.",
            ),
            _report(
                Capability.FILE_CONTEXT,
                (
                    CapabilityStatus.REQUIRES_CONFIGURATION
                    if permissions_available
                    else CapabilityStatus.UNKNOWN
                ),
                "File tools are enabled only by the read-only or "
                "workspace-write profile.",
                COPILOT_PERMISSION_DOCS,
                permissions_available,
            ),
            _report(
                Capability.FILE_MODIFICATION,
                (
                    CapabilityStatus.REQUIRES_CONFIGURATION
                    if permissions_available
                    else CapabilityStatus.UNKNOWN
                ),
                "Workspace file editing is permitted only by the "
                "workspace-write profile.",
                COPILOT_PERMISSION_DOCS,
                permissions_available,
                "No shell or network tools are enabled; this is not a sandbox.",
            ),
            _report(
                Capability.TOOL_EXECUTION,
                CapabilityStatus.UNSUPPORTED,
                "OpenApprentice does not expose command or tool execution.",
                COPILOT_PERMISSION_DOCS,
                True,
                "Provider shell tools are intentionally not enabled by this adapter.",
            ),
            _report(
                Capability.SESSION_CONTINUATION,
                CapabilityStatus.UNSUPPORTED,
                "The documented prompt mode cannot be combined with "
                "--resume/--continue.",
                COPILOT_PROGRAMMATIC_DOCS,
                True,
            ),
            _report(
                Capability.NON_INTERACTIVE_EXECUTION,
                _supported(text_available),
                "The documented --prompt mode exits after completion.",
                COPILOT_PROGRAMMATIC_DOCS,
                text_available,
            ),
            _report(
                Capability.PERMISSION_CONTROLS,
                _supported(permissions_available),
                "The CLI documents available-tool and deny-tool controls.",
                COPILOT_PERMISSION_DOCS,
                permissions_available,
                "CLI permissions do not provide OS-level isolation.",
            ),
            _report(
                Capability.CANCELLATION,
                CapabilityStatus.SUPPORTED,
                "The shared process runner can terminate the provider process.",
                COPILOT_PROGRAMMATIC_DOCS,
                True,
                "Process-tree termination is platform-dependent.",
            ),
            _report(
                Capability.USAGE_INFORMATION,
                CapabilityStatus.UNSUPPORTED,
                "The CLI offers optional usage output; OpenApprentice does "
                "not request or normalize it.",
                COPILOT_PROGRAMMATIC_DOCS,
                True,
                "Usage information is not exposed by this adapter.",
            ),
        )

    def _arguments(
        self, request: ProviderRequest, configuration: ProviderConfiguration
    ) -> tuple[str, ...]:
        tools: tuple[str, ...]
        if request.permission_profile == PermissionProfile.PROMPT_ONLY:
            tools = ()
        elif request.permission_profile == PermissionProfile.READ_ONLY:
            tools = ("view", "grep", "glob")
        else:
            tools = ("view", "grep", "glob", "edit", "write")
        arguments = [
            "-C",
            str(request.working_directory.resolve()),
            "--no-auto-update",
            "--no-ask-user",
            "--no-color",
            "--disable-builtin-mcps",
            "--disallow-temp-dir",
            "--output-format",
            request.output_format.value,
            "--available-tools",
            *tools,
        ]
        arguments.extend(
            (
                "--deny-tool=shell",
                "--deny-tool=url",
                "--deny-tool=memory",
            )
        )
        if request.permission_profile in {
            PermissionProfile.PROMPT_ONLY,
            PermissionProfile.READ_ONLY,
        }:
            arguments.append("--deny-tool=write")
        elif request.permission_profile == PermissionProfile.WORKSPACE_WRITE:
            arguments.append("--allow-tool=write")
        return tuple(arguments)

    def _input_text(self, request: ProviderRequest) -> str:
        if not request.context_files:
            return request.prompt
        references = "\n".join(
            f"@{path.expanduser().resolve()}" for path in request.context_files
        )
        return f"{request.prompt}\n\nPermitted context files:\n{references}"

    def _extract_response(
        self,
        standard_output: str,
        output_format: OutputFormat,
        requested_session_id: str | None,
    ) -> tuple[str, str | None]:
        if output_format == OutputFormat.TEXT:
            response_text = standard_output.strip()
            if not response_text:
                raise ValueError("Provider returned an empty response.")
            return response_text, None
        raise ValueError(
            "Copilot CLI JSONL does not document a stable response schema."
        )


class ClaudeCodeAdapter(CliProviderAdapter):
    metadata = ProviderMetadata("claude", "Claude Code", "claude")
    required_help_markers = ("--print", "--output-format", "--tools")
    auth_status_minimum_version = (2, 1, 268)

    def _authentication_status(
        self, executable: str, version: str | None
    ) -> AuthenticationStatus:
        parsed_version = _version_tuple(version)
        if parsed_version is None or parsed_version < self.auth_status_minimum_version:
            return AuthenticationStatus.UNKNOWN
        result = self._probe(executable, ("auth", "status"))
        if result is None:
            return AuthenticationStatus.UNKNOWN
        if result.exit_code == 1:
            return AuthenticationStatus.UNAVAILABLE
        if result.exit_code != 0:
            return AuthenticationStatus.UNKNOWN
        try:
            payload = json.loads(result.standard_output)
        except json.JSONDecodeError:
            return AuthenticationStatus.UNKNOWN
        if not isinstance(payload, dict) or not isinstance(
            payload.get("authMethod"), str
        ):
            return AuthenticationStatus.UNKNOWN
        return (
            AuthenticationStatus.UNAVAILABLE
            if payload["authMethod"] == "none"
            else AuthenticationStatus.AVAILABLE
        )

    def _capabilities(
        self, runtime_verified: bool, version: str | None, help_text: str
    ) -> tuple[CapabilityReport, ...]:
        text_available = runtime_verified and "--print" in help_text
        structured_available = (
            runtime_verified
            and "--output-format" in help_text
            and "json" in help_text.lower()
            and "--json-schema" in help_text
        )
        permissions_available = runtime_verified and "--tools" in help_text
        session_available = runtime_verified and "--resume" in help_text
        return (
            _report(
                Capability.TEXT_INTERACTION,
                _supported(text_available),
                "Documented print mode accepts a prompt and returns a final response.",
                CLAUDE_CLI_DOCS,
                text_available,
            ),
            _report(
                Capability.STRUCTURED_OUTPUT,
                _supported(structured_available),
                "The CLI documents JSON output and JSON Schema-validated "
                "structured output.",
                "https://code.claude.com/docs/en/headless",
                structured_available,
            ),
            _report(
                Capability.FILE_CONTEXT,
                (
                    CapabilityStatus.REQUIRES_CONFIGURATION
                    if permissions_available
                    else CapabilityStatus.UNKNOWN
                ),
                "Read tools are enabled only with the read-only profile.",
                CLAUDE_PERMISSION_DOCS,
                permissions_available,
            ),
            _report(
                Capability.FILE_MODIFICATION,
                CapabilityStatus.UNSUPPORTED,
                "The adapter cannot verify that CLI file-edit permissions are scoped "
                "to the configured workspace.",
                CLAUDE_PERMISSION_DOCS,
                True,
                "Workspace-write requests are rejected until path-scoped "
                "controls are verified.",
            ),
            _report(
                Capability.TOOL_EXECUTION,
                CapabilityStatus.UNSUPPORTED,
                "OpenApprentice does not expose command or tool execution.",
                CLAUDE_PERMISSION_DOCS,
                True,
                "Provider shell tools are intentionally not enabled by this adapter.",
            ),
            _report(
                Capability.SESSION_CONTINUATION,
                _supported(session_available),
                "The CLI documents --resume with print-mode invocations.",
                CLAUDE_CLI_DOCS,
                session_available,
            ),
            _report(
                Capability.NON_INTERACTIVE_EXECUTION,
                _supported(text_available),
                "The documented --print mode runs non-interactively.",
                CLAUDE_CLI_DOCS,
                text_available,
            ),
            _report(
                Capability.PERMISSION_CONTROLS,
                _supported(permissions_available),
                "The CLI documents --tools and permission modes.",
                CLAUDE_PERMISSION_DOCS,
                permissions_available,
                "CLI permissions do not provide OS-level isolation.",
            ),
            _report(
                Capability.CANCELLATION,
                CapabilityStatus.SUPPORTED,
                "The shared process runner can terminate the provider process.",
                CLAUDE_CLI_DOCS,
                True,
                "Process-tree termination is platform-dependent.",
            ),
            _report(
                Capability.USAGE_INFORMATION,
                CapabilityStatus.UNKNOWN,
                "OpenApprentice does not request or normalize usage information.",
                CLAUDE_CLI_DOCS,
                False,
            ),
        )

    def _arguments(
        self, request: ProviderRequest, configuration: ProviderConfiguration
    ) -> tuple[str, ...]:
        if request.permission_profile == PermissionProfile.PROMPT_ONLY:
            tools = ""
        elif request.permission_profile == PermissionProfile.READ_ONLY:
            tools = "Read,Glob,Grep"
        else:
            tools = "Read,Glob,Grep"
        arguments = [
            "--print",
            "--output-format",
            request.output_format.value,
            "--permission-mode",
            "dontAsk",
            "--tools",
            tools,
            "--disallowedTools",
            "mcp__*",
        ]
        if request.session_id:
            arguments.extend(("--resume", request.session_id))
        if request.output_schema is not None:
            arguments.extend(
                (
                    "--json-schema",
                    json.dumps(request.output_schema, separators=(",", ":")),
                )
            )
        return tuple(arguments)

    def _input_text(self, request: ProviderRequest) -> str:
        if not request.context_files:
            return request.prompt
        references = "\n".join(
            str(path.expanduser().resolve()) for path in request.context_files
        )
        return f"{request.prompt}\n\nPermitted context files:\n{references}"

    def _extract_response(
        self,
        standard_output: str,
        output_format: OutputFormat,
        requested_session_id: str | None,
    ) -> tuple[str, str | None]:
        if output_format == OutputFormat.TEXT:
            response_text = standard_output.strip()
            if not response_text:
                raise ValueError("Provider returned an empty response.")
            return response_text, requested_session_id
        payload = json.loads(standard_output)
        if not isinstance(payload, dict):
            raise TypeError("Expected a JSON object from Claude Code.")
        if payload.get("is_error") is True:
            raise ValueError("Claude Code returned an error result.")
        structured_output = payload.get("structured_output")
        if structured_output is not None:
            normalized_response_text = json.dumps(structured_output, ensure_ascii=False)
        else:
            result_text = payload.get("result")
            if not isinstance(result_text, str):
                raise TypeError("Claude Code JSON result did not contain text.")
            normalized_response_text = result_text
        if not normalized_response_text.strip():
            raise ValueError("Claude Code JSON result did not contain response text.")
        returned_session_id = payload.get("session_id")
        if returned_session_id is not None and not isinstance(returned_session_id, str):
            raise TypeError("Claude Code returned an invalid session identifier.")
        if isinstance(returned_session_id, str) and returned_session_id:
            return normalized_response_text.strip(), returned_session_id
        return normalized_response_text.strip(), requested_session_id

    def _supports_session_continuation(self) -> bool:
        return True

    def _supports_structured_output(self) -> bool:
        return True

    def _supports_permission_profile(self, profile: PermissionProfile) -> bool:
        return (
            profile != PermissionProfile.WORKSPACE_WRITE
            and super()._supports_permission_profile(profile)
        )


def resolve_executable(executable: str) -> str | None:
    candidate = Path(executable).expanduser()
    if (
        candidate.is_absolute()
        or os.sep in executable
        or (os.altsep is not None and os.altsep in executable)
    ):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate.resolve())
        return None
    return shutil.which(executable)


def redact_environment_secrets(value: str) -> str:
    secret_values = sorted(
        (
            secret
            for name, secret in os.environ.items()
            if re.search(r"(token|secret|password|api.?key|credential)", name, re.I)
            and len(secret) >= 8
        ),
        key=len,
        reverse=True,
    )
    for secret in secret_values:
        value = value.replace(secret, "[redacted]")
    return value


def _report(
    capability: Capability,
    status: CapabilityStatus,
    evidence: str,
    source_url: str,
    verified: bool,
    limitations: str | None = None,
) -> CapabilityReport:
    return CapabilityReport(
        capability=capability,
        status=status,
        evidence=evidence,
        source_url=source_url,
        verified=verified,
        limitations=limitations,
    )


def _supported(available: bool) -> CapabilityStatus:
    return CapabilityStatus.SUPPORTED if available else CapabilityStatus.UNKNOWN


def _version_tuple(version: str | None) -> tuple[int, ...] | None:
    if version is None:
        return None
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", version)
    if match is None:
        return None
    return tuple(int(part) for part in match.groups())


class PermissionProfileDeniedError(ValueError):
    """The provider cannot enforce a requested permission profile."""
