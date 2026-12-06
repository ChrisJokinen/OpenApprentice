"""Contract and process tests using synthetic provider CLI results."""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import pytest

from open_apprentice.environment import initialize_environment
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.local import LocalServices
from open_apprentice.providers.adapters import ClaudeCodeAdapter, CopilotCliAdapter
from open_apprentice.providers.models import (
    AuthenticationStatus,
    Capability,
    CompletionStatus,
    OutputFormat,
    PermissionProfile,
    ProviderConfiguration,
    ProviderErrorKind,
    ProviderRequest,
)
from open_apprentice.providers.process import (
    ProcessRequest,
    ProcessResult,
    SubprocessExecutor,
)
from open_apprentice.providers.registry import ProviderRegistry


class FixtureExecutor:
    def __init__(
        self,
        provider_id: str,
        invocation_result: ProcessResult | None = None,
        *,
        authentication_output: str = '{"authMethod":"claude.ai"}',
        authentication_exit_code: int = 0,
    ) -> None:
        self.provider_id = provider_id
        self.invocation_result = invocation_result or ProcessResult(
            "fixture response", "", 0, 0.02
        )
        self.authentication_output = authentication_output
        self.authentication_exit_code = authentication_exit_code
        self.requests: list[ProcessRequest] = []

    def run(
        self,
        request: ProcessRequest,
        cancellation_event: threading.Event | None = None,
    ) -> ProcessResult:
        self.requests.append(request)
        if request.arguments == ("--version",):
            version = (
                "GitHub Copilot CLI 1.0.117\n"
                if self.provider_id == "copilot"
                else "2.1.300 (Claude Code)\n"
            )
            return ProcessResult(version, "", 0, 0.01)
        if request.arguments == ("--help",):
            help_output = (
                "--prompt --output-format text json --available-tools --deny-tool"
                if self.provider_id == "copilot"
                else "--print --output-format text json --tools --resume --json-schema"
            )
            return ProcessResult(help_output, "", 0, 0.01)
        if request.arguments == ("auth", "status"):
            return ProcessResult(
                self.authentication_output,
                "",
                self.authentication_exit_code,
                0.01,
            )
        return self.invocation_result


def _configuration(
    provider_id: str, permission: PermissionProfile = PermissionProfile.PROMPT_ONLY
) -> ProviderConfiguration:
    return ProviderConfiguration(
        provider_id=provider_id,
        executable=sys.executable,
        timeout_seconds=30,
        output_limit_bytes=4096,
        permission_profile=permission,
    )


def _request(
    tmp_path: Path,
    permission: PermissionProfile = PermissionProfile.PROMPT_ONLY,
    output_format: OutputFormat = OutputFormat.TEXT,
    **kwargs: object,
) -> ProviderRequest:
    return ProviderRequest(
        prompt="Summarize this project",
        working_directory=tmp_path,
        permission_profile=permission,
        output_format=output_format,
        **kwargs,
    )


@pytest.mark.parametrize(
    ("provider_id", "adapter_type"),
    [
        ("copilot", CopilotCliAdapter),
        ("claude", ClaudeCodeAdapter),
    ],
)
def test_registry_and_adapter_contract(
    tmp_path: Path,
    provider_id: str,
    adapter_type: type[CopilotCliAdapter] | type[ClaudeCodeAdapter],
) -> None:
    registry = ProviderRegistry()
    assert registry.identifiers() == ("claude", "copilot")
    assert registry.create(provider_id).metadata.provider_id == provider_id

    executor = FixtureExecutor(provider_id)
    adapter = adapter_type(executor)
    discovery = adapter.discover(_configuration(provider_id))
    assert discovery.installed
    assert discovery.executable_available
    assert discovery.compatible_version
    assert discovery.version is not None
    assert discovery.operational_status.value == "unknown"
    assert {item.capability for item in discovery.capabilities} >= {
        Capability.TEXT_INTERACTION,
        Capability.NON_INTERACTIVE_EXECUTION,
        Capability.PERMISSION_CONTROLS,
    }

    response = adapter.invoke(
        _request(tmp_path),
        _configuration(provider_id),
    )
    assert response.completion_status == CompletionStatus.SUCCEEDED
    assert response.response_text == "fixture response"
    assert response.exit_code == 0
    assert response.provider_id == provider_id


def test_unknown_provider_is_rejected() -> None:
    with pytest.raises(InvalidInputError, match="Unknown provider"):
        ProviderRegistry().get("unknown")


@pytest.mark.parametrize(
    ("provider_id", "adapter_type", "expected_flags"),
    [
        (
            "copilot",
            CopilotCliAdapter,
            ("--available-tools", "view", "grep", "glob"),
        ),
        ("claude", ClaudeCodeAdapter, ("--tools", "Read,Glob,Grep")),
    ],
)
def test_read_only_profile_disables_write_and_command_tools(
    tmp_path: Path,
    provider_id: str,
    adapter_type: type[CopilotCliAdapter] | type[ClaudeCodeAdapter],
    expected_flags: tuple[str, ...],
) -> None:
    executor = FixtureExecutor(provider_id)
    adapter = adapter_type(executor)
    request = _request(tmp_path, PermissionProfile.READ_ONLY)
    config = _configuration(provider_id, PermissionProfile.READ_ONLY)

    response = adapter.invoke(request, config)

    assert response.completion_status == CompletionStatus.SUCCEEDED
    arguments = executor.requests[-1].arguments
    for flag in expected_flags:
        assert flag in arguments
    if provider_id == "copilot":
        assert "--deny-tool=shell" in arguments
    else:
        assert not any("Bash" in argument for argument in arguments)


@pytest.mark.parametrize(
    ("provider_id", "adapter_type", "expected_status"),
    [
        ("copilot", CopilotCliAdapter, CompletionStatus.SUCCEEDED),
        ("claude", ClaudeCodeAdapter, CompletionStatus.FAILED),
    ],
)
def test_workspace_write_profile_does_not_enable_shell(
    tmp_path: Path,
    provider_id: str,
    adapter_type: type[CopilotCliAdapter] | type[ClaudeCodeAdapter],
    expected_status: CompletionStatus,
) -> None:
    executor = FixtureExecutor(provider_id)
    adapter = adapter_type(executor)
    response = adapter.invoke(
        _request(tmp_path, PermissionProfile.WORKSPACE_WRITE),
        _configuration(provider_id, PermissionProfile.WORKSPACE_WRITE),
    )

    assert response.completion_status == expected_status
    if provider_id == "claude":
        assert response.error is not None
        assert response.error.kind == ProviderErrorKind.PERMISSION_DENIED
        assert not any(
            request.arguments[-1] == "Summarize this project"
            for request in executor.requests
        )
        return
    arguments = executor.requests[-1].arguments
    assert not any(
        value in {"bash", "shell", "Bash"} or value.startswith("--allow-all")
        for value in arguments
    )


@pytest.mark.parametrize(
    ("provider_id", "adapter_type"),
    [("copilot", CopilotCliAdapter), ("claude", ClaudeCodeAdapter)],
)
def test_nonzero_process_status_fails_even_with_output(
    tmp_path: Path,
    provider_id: str,
    adapter_type: type[CopilotCliAdapter] | type[ClaudeCodeAdapter],
) -> None:
    executor = FixtureExecutor(
        provider_id,
        ProcessResult("looks successful", "provider failed", 9, 0.2),
    )
    response = adapter_type(executor).invoke(
        _request(tmp_path), _configuration(provider_id)
    )

    assert response.completion_status == CompletionStatus.FAILED
    assert response.exit_code == 9
    assert response.standard_error == "provider failed"
    assert response.error is not None
    assert response.error.kind == ProviderErrorKind.PROCESS_FAILURE


@pytest.mark.parametrize(
    ("provider_id", "adapter_type"),
    [("copilot", CopilotCliAdapter), ("claude", ClaudeCodeAdapter)],
)
@pytest.mark.parametrize(
    ("result", "kind", "status"),
    [
        (
            ProcessResult("", "", 0, 2.0, timed_out=True),
            ProviderErrorKind.TIMEOUT,
            CompletionStatus.TIMED_OUT,
        ),
        (
            ProcessResult("", "", -15, 0.1, cancelled=True),
            ProviderErrorKind.CANCELLATION,
            CompletionStatus.CANCELLED,
        ),
        (
            ProcessResult("x" * 4096, "", -15, 0.1, output_limit_exceeded=True),
            ProviderErrorKind.OUTPUT_LIMIT_EXCEEDED,
            CompletionStatus.FAILED,
        ),
    ],
)
def test_process_failures_are_classified(
    tmp_path: Path,
    provider_id: str,
    adapter_type: type[CopilotCliAdapter] | type[ClaudeCodeAdapter],
    result: ProcessResult,
    kind: ProviderErrorKind,
    status: CompletionStatus,
) -> None:
    response = adapter_type(FixtureExecutor(provider_id, result)).invoke(
        _request(tmp_path), _configuration(provider_id)
    )

    assert response.completion_status == status
    assert response.error is not None
    assert response.error.kind == kind


def test_structured_response_is_extracted_and_normalized(
    tmp_path: Path,
) -> None:
    output = (
        '{"type":"result","subtype":"success","result":"{\\"answer\\":42}",'
        '"session_id":"session-1","is_error":false}'
    )
    output_schema = {
        "type": "object",
        "required": ["answer"],
        "properties": {"answer": {"type": "integer"}},
        "additionalProperties": False,
    }
    executor = FixtureExecutor("claude", ProcessResult(output, "", 0, 0.1))
    response = ClaudeCodeAdapter(executor).invoke(
        _request(
            tmp_path,
            output_format=OutputFormat.JSON,
            output_schema=output_schema,
        ),
        _configuration("claude"),
    )

    assert response.completion_status == CompletionStatus.SUCCEEDED
    assert response.response_text == '{"answer":42}'
    assert response.structured_response == {"answer": 42}
    assert response.session_id == "session-1"
    arguments = executor.requests[-1].arguments
    assert "--json-schema" in arguments
    assert json.dumps(output_schema, separators=(",", ":")) in arguments


def test_empty_and_malformed_structured_responses_fail(
    tmp_path: Path,
) -> None:
    copilot_executor = FixtureExecutor("copilot")
    copilot = CopilotCliAdapter(copilot_executor).invoke(
        _request(tmp_path, output_format=OutputFormat.JSON),
        _configuration("copilot"),
    )
    assert copilot.completion_status == CompletionStatus.FAILED
    assert copilot.error is not None
    assert copilot.error.kind == ProviderErrorKind.UNSUPPORTED_CAPABILITY
    assert len(copilot_executor.requests) == 2

    empty_executor = FixtureExecutor(
        "claude",
        ProcessResult(
            '{"type":"result","result":"","session_id":"id","is_error":false}',
            "",
            0,
            0.1,
        ),
    )
    empty = ClaudeCodeAdapter(empty_executor).invoke(
        _request(tmp_path, output_format=OutputFormat.JSON),
        _configuration("claude"),
    )
    assert empty.completion_status == CompletionStatus.FAILED
    assert empty.error is not None
    assert empty.error.kind == ProviderErrorKind.MALFORMED_STRUCTURED_OUTPUT

    malformed_output = '{"result":"not-json","session_id":"id","is_error":false}'
    malformed_executor = FixtureExecutor(
        "claude", ProcessResult(malformed_output, "", 0, 0.1)
    )
    malformed = ClaudeCodeAdapter(malformed_executor).invoke(
        _request(tmp_path, output_format=OutputFormat.JSON),
        _configuration("claude"),
    )
    assert malformed.completion_status == CompletionStatus.FAILED
    assert malformed.error is not None
    assert malformed.error.kind == ProviderErrorKind.MALFORMED_STRUCTURED_OUTPUT


@pytest.mark.parametrize(
    ("provider_id", "adapter_type"),
    [("copilot", CopilotCliAdapter), ("claude", ClaudeCodeAdapter)],
)
def test_provider_prompt_uses_stdin_and_is_not_logged(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    provider_id: str,
    adapter_type: type[CopilotCliAdapter] | type[ClaudeCodeAdapter],
) -> None:
    executor = FixtureExecutor(provider_id)
    prompt = "private source and prompt text"
    request = ProviderRequest(
        prompt=prompt,
        working_directory=tmp_path,
        permission_profile=PermissionProfile.PROMPT_ONLY,
    )

    adapter_type(executor).invoke(request, _configuration(provider_id))

    invocation = executor.requests[-1]
    assert prompt == invocation.standard_input
    assert prompt not in invocation.arguments
    assert prompt not in caplog.text


def test_context_files_are_limited_to_regular_workspace_files(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    source = workspace / "example.py"
    source.write_text("print('synthetic')", encoding="utf-8")
    outside = tmp_path / "outside.py"
    outside.write_text("pass", encoding="utf-8")
    adapter = CopilotCliAdapter(FixtureExecutor("copilot"))
    request = _request(
        workspace,
        PermissionProfile.READ_ONLY,
        context_files=(source,),
    )
    assert (
        adapter.invoke(
            request, _configuration("copilot", PermissionProfile.READ_ONLY)
        ).completion_status
        == CompletionStatus.SUCCEEDED
    )

    invalid_request = _request(
        workspace,
        PermissionProfile.READ_ONLY,
        context_files=(outside,),
    )
    invalid = adapter.invoke(
        invalid_request,
        _configuration("copilot", PermissionProfile.READ_ONLY),
    )
    assert invalid.error is not None
    assert invalid.error.kind == ProviderErrorKind.INVALID_REQUEST


def test_tool_execution_profile_is_rejected() -> None:
    with pytest.raises(ConfigurationError, match="not a sandbox"):
        from open_apprentice.providers.registry import validate_provider_configuration

        validate_provider_configuration(
            {
                "providers": [
                    {"id": "copilot", "executable": "copilot"},
                    {"id": "claude", "executable": "claude"},
                ],
                "default_permission_profile": "tool_execution",
            }
        )


def test_claude_authentication_status_is_reported_without_reading_credentials() -> None:
    authenticated = ClaudeCodeAdapter(FixtureExecutor("claude")).discover(
        _configuration("claude")
    )
    assert authenticated.authentication_status == AuthenticationStatus.AVAILABLE

    unauthenticated = ClaudeCodeAdapter(
        FixtureExecutor("claude", authentication_exit_code=1)
    ).discover(_configuration("claude"))
    assert unauthenticated.authentication_status == AuthenticationStatus.UNAVAILABLE


def test_copilot_authentication_is_unknown_without_supported_status_command() -> None:
    executor = FixtureExecutor("copilot")
    discovery = CopilotCliAdapter(executor).discover(_configuration("copilot"))
    assert discovery.authentication_status == AuthenticationStatus.UNKNOWN
    assert not any(
        request.arguments[:2] == ("auth", "status") for request in executor.requests
    )


def test_missing_and_incompatible_provider_executables_are_distinct(
    tmp_path: Path,
) -> None:
    missing = CopilotCliAdapter(FixtureExecutor("copilot")).discover(
        ProviderConfiguration(
            "copilot",
            str(tmp_path / "not-installed"),
            30,
            4096,
            PermissionProfile.PROMPT_ONLY,
        )
    )
    assert not missing.installed
    assert not missing.executable_available

    incompatible_executor = FixtureExecutor("copilot")
    incompatible_executor.run = lambda request, cancellation_event=None: (
        ProcessResult("GitHub Copilot CLI 0.0.1", "", 0, 0.01)
        if request.arguments == ("--version",)
        else ProcessResult("unrelated help text", "", 0, 0.01)
    )
    incompatible = CopilotCliAdapter(incompatible_executor).discover(
        _configuration("copilot")
    )
    assert incompatible.installed
    assert incompatible.executable_available
    assert not incompatible.compatible_version
    assert incompatible.operational_status.value == "unavailable"


def test_provider_configuration_validation_and_unknown_provider(
    tmp_path: Path,
) -> None:
    services = LocalServices(initialize_environment(tmp_path / "learning"))
    providers = services.providers()
    services.validate_all()

    providers["providers"][0]["executable_override"] = str(tmp_path / "missing")
    services.save_providers(providers)
    with pytest.raises(ConfigurationError, match="executable override"):
        services.validate_all()

    providers = services.providers()
    providers["providers"].append(
        {"id": "mystery", "name": "Mystery", "executable": "mystery"}
    )
    providers["providers"][0].pop("executable_override", None)
    services.save_providers(providers)
    with pytest.raises(ConfigurationError, match="Unknown provider"):
        services.validate_all()


def test_provider_configuration_rejects_bad_timeout_and_limit(tmp_path: Path) -> None:
    services = LocalServices(initialize_environment(tmp_path / "learning"))
    providers = services.providers()
    providers["default_timeout_seconds"] = 0
    with pytest.raises(ConfigurationError, match="timeout"):
        services.save_providers(providers)

    providers["default_timeout_seconds"] = 30
    providers["output_limit_bytes"] = 11_000_000
    with pytest.raises(ConfigurationError, match="output_limit_bytes"):
        services.save_providers(providers)


def test_claude_workspace_write_is_rejected_by_configuration(
    tmp_path: Path,
) -> None:
    services = LocalServices(initialize_environment(tmp_path / "learning"))
    providers = services.providers()
    providers["providers"][1]["permission_profile"] = "workspace_write"

    with pytest.raises(ConfigurationError, match="cannot enforce"):
        from open_apprentice.providers.registry import validate_provider_configuration

        validate_provider_configuration(providers)


def test_provider_response_redacts_known_secret_environment_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "synthetic-token-value"
    monkeypatch.setenv("TEST_PROVIDER_TOKEN", secret)
    executor = FixtureExecutor(
        "copilot",
        ProcessResult(f"provider echoed {secret}", "", 0, 0.1),
    )
    response = CopilotCliAdapter(executor).invoke(
        _request(tmp_path), _configuration("copilot")
    )

    assert secret not in response.standard_output
    assert "[redacted]" in response.standard_output


def test_subprocess_executor_limits_output_and_captures_standard_error(
    tmp_path: Path,
) -> None:
    result = SubprocessExecutor().run(
        ProcessRequest(
            executable=sys.executable,
            arguments=(
                "-c",
                "import sys; sys.stdout.write('x' * 20000); "
                "sys.stderr.write('diagnostic')",
            ),
            working_directory=tmp_path,
            timeout_seconds=5,
            output_limit_bytes=4096,
        )
    )

    assert result.output_limit_exceeded
    assert (
        len(result.standard_output.encode()) + len(result.standard_error.encode())
        <= 4096
    )


def test_subprocess_executor_sends_input_without_command_line_arguments(
    tmp_path: Path,
) -> None:
    prompt = "private prompt supplied over stdin"
    result = SubprocessExecutor().run(
        ProcessRequest(
            executable=sys.executable,
            arguments=("-c", "import sys; sys.stdout.write(sys.stdin.read())"),
            working_directory=tmp_path,
            timeout_seconds=5,
            output_limit_bytes=4096,
            standard_input=prompt,
        )
    )

    assert result.exit_code == 0
    assert result.standard_output == prompt


def test_subprocess_executor_timeout_and_cancellation(tmp_path: Path) -> None:
    executor = SubprocessExecutor()
    timeout_result = executor.run(
        ProcessRequest(
            executable=sys.executable,
            arguments=("-c", "import time; time.sleep(5)"),
            working_directory=tmp_path,
            timeout_seconds=1,
            output_limit_bytes=4096,
        )
    )
    assert timeout_result.timed_out

    cancellation = threading.Event()
    threading.Timer(0.1, cancellation.set).start()
    started = time.monotonic()
    cancelled_result = executor.run(
        ProcessRequest(
            executable=sys.executable,
            arguments=("-c", "import time; time.sleep(5)"),
            working_directory=tmp_path,
            timeout_seconds=5,
            output_limit_bytes=4096,
        ),
        cancellation,
    )
    assert cancelled_result.cancelled
    assert time.monotonic() - started < 3


def test_claude_session_resume_and_copilot_session_rejection(
    tmp_path: Path,
) -> None:
    claude_executor = FixtureExecutor(
        "claude",
        ProcessResult(
            json.dumps(
                {
                    "type": "result",
                    "subtype": "success",
                    "result": "continued",
                    "session_id": "session-1",
                    "is_error": False,
                }
            ),
            "",
            0,
            0.1,
        ),
    )
    resumed = ClaudeCodeAdapter(claude_executor).invoke(
        ProviderRequest(
            "Continue safely",
            tmp_path,
            PermissionProfile.PROMPT_ONLY,
            session_id="session-1",
        ),
        _configuration("claude"),
    )
    assert resumed.completion_status == CompletionStatus.SUCCEEDED
    assert "--resume" in claude_executor.requests[-1].arguments

    copilot = CopilotCliAdapter(FixtureExecutor("copilot")).invoke(
        ProviderRequest(
            "Continue safely",
            tmp_path,
            PermissionProfile.PROMPT_ONLY,
            session_id="session-1",
        ),
        _configuration("copilot"),
    )
    assert copilot.error is not None
    assert copilot.error.kind == ProviderErrorKind.UNSUPPORTED_CAPABILITY
