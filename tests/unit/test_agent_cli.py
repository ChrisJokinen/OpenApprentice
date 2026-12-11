"""Running agents and workflows and deciding approvals from the CLI (FEATURE-022).

The provider is faked; nothing here makes a real provider request.
"""

from __future__ import annotations

import json
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from open_apprentice.agents.models import ApprovalStatus
from open_apprentice.agents.storage import ApprovalStore, LocalExecutionStore
from open_apprentice.cli import main
from open_apprentice.environment import LocalEnvironment, initialize_environment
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
from open_apprentice.providers.registry import ProviderRegistry

RESEARCH_OUTPUT = {
    "findings": [
        {
            "claim": "The source states a fact.",
            "evidence": "Source excerpt.",
            "kind": "fact",
            "uncertainty": "",
        }
    ]
}
REVIEW_OUTPUT = {"summary": "Reviewed.", "findings": []}
COORDINATOR_OUTPUT = {
    "summary": "Research it.",
    "handoffs": [
        {
            "handoff_id": "research_task",
            "agent_id": "research_assistant",
            "purpose": "Organize supplied findings.",
            "task": "Summarize the supplied source.",
            "inputs": {},
            "expected_output": "Structured findings.",
            "required_capabilities": ["text_interaction"],
            "permissions": ["read_context"],
            "context": [{"source": "supplied_source", "content": "A source."}],
        }
    ],
}


def _respond(request: ProviderRequest) -> str:
    if "Coordinator" in request.prompt:
        return json.dumps(COORDINATOR_OUTPUT)
    if "Review Assistant" in request.prompt:
        return json.dumps(REVIEW_OUTPUT)
    if "Research Assistant" in request.prompt:
        return json.dumps(RESEARCH_OUTPUT)
    return json.dumps({"response": "Hello."})


class FakeClaude:
    """Stands in for the Claude Code adapter; records every request."""

    metadata = ProviderMetadata("claude", "Claude Code", "claude")

    def __init__(self, respond: Callable[[ProviderRequest], str] = _respond) -> None:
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


@pytest.fixture
def environment(tmp_path: Path) -> LocalEnvironment:
    return initialize_environment(tmp_path / "env")


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    fake = FakeClaude()
    monkeypatch.setattr(
        "open_apprentice.cli.ProviderRegistry",
        lambda: ProviderRegistry({"claude": lambda: fake}),
    )
    return fake


class _Stdin:
    def __init__(self, tty: bool) -> None:
        self.tty = tty

    def isatty(self) -> bool:
        return self.tty


def _terminal(monkeypatch: pytest.MonkeyPatch, answers: list[str | None]) -> list[str]:
    """Questions answered at a terminal on stdin and stderr, in order.

    Standard output stays captured (not a terminal), as when the result JSON
    is redirected. None stands for end of input (Ctrl-D). Returns one entry
    per question asked.
    """
    replies: Iterator[str | None] = iter(answers)
    asked: list[str] = []
    monkeypatch.setattr("sys.stdin", _Stdin(True))
    monkeypatch.setattr(sys.stderr, "isatty", lambda: True)

    def answer(prompt: str = "") -> str:
        asked.append(prompt)
        reply = next(replies)
        if reply is None:
            raise EOFError
        return reply

    monkeypatch.setattr("builtins.input", answer)
    return asked


def _no_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.stdin", _Stdin(False))


def _cli(environment: LocalEnvironment, *args: str) -> int:
    return main([*args, "--path", str(environment.root)])


def _printed(capsys: pytest.CaptureFixture[str]) -> tuple[dict[str, object], str]:
    captured = capsys.readouterr()
    return json.loads(captured.out), captured.err


def test_ac1_agent_run_sends_once_and_prints_the_validated_output(
    environment: LocalEnvironment,
    claude: FakeClaude,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = _cli(
        environment,
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Say hello.",
        "--provider",
        "claude",
        "--yes",
    )

    assert code == 0
    document, _ = _printed(capsys)
    assert document["status"] == "completed"
    assert document["output"] == {"response": "Hello."}
    assert document["provider_id"] == "claude"
    (request,) = claude.requests
    assert request.permission_profile == PermissionProfile.PROMPT_ONLY
    assert "Say hello." in request.prompt
    (record,) = LocalExecutionStore(environment).list()
    assert record["execution_id"] == document["execution_id"]
    assert "Say hello." not in json.dumps(record)
    assert "Hello." not in json.dumps(record)


def test_ac2_inputs_and_context_files_reach_the_agent_as_untrusted(
    environment: LocalEnvironment,
    claude: FakeClaude,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    inputs = tmp_path / "inputs.json"
    inputs.write_text(
        json.dumps({"sources": [{"title": "Note", "content": "Inline source."}]})
    )
    context = tmp_path / "notes.txt"
    context.write_text("Context file body.\n")

    code = _cli(
        environment,
        "agent",
        "run",
        "research_assistant",
        "--task",
        "Summarize.",
        "--input-file",
        str(inputs),
        "--context-file",
        str(context),
        "--provider",
        "claude",
        "--yes",
    )

    assert code == 0
    (request,) = claude.requests
    assert "Inline source." in request.prompt
    assert "Context file body." in request.prompt
    assert "untrusted" in request.prompt.lower()


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("inputs.json", "[1, 2]", "JSON object"),
        ("inputs.json", "{not json", "JSON object"),
        ("inputs.json", json.dumps({"unexpected": 1}), "input contract"),
    ],
)
def test_ac2_a_bad_input_file_fails_before_anything_is_sent(
    environment: LocalEnvironment,
    claude: FakeClaude,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
    content: str,
    message: str,
) -> None:
    path = tmp_path / name
    path.write_text(content)

    code = _cli(
        environment,
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Hi.",
        "--input-file",
        str(path),
        "--provider",
        "claude",
        "--yes",
    )

    assert code != 0
    assert message in capsys.readouterr().err
    assert claude.requests == []
    assert LocalExecutionStore(environment).list() == ()


def test_ac2_a_binary_context_file_is_refused(
    environment: LocalEnvironment,
    claude: FakeClaude,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    binary = tmp_path / "image.bin"
    binary.write_bytes(b"\xff\xfe\x00binary")

    code = _cli(
        environment,
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Hi.",
        "--context-file",
        str(binary),
        "--provider",
        "claude",
        "--yes",
    )

    assert code != 0
    assert "UTF-8" in capsys.readouterr().err
    assert claude.requests == []


def test_ac3_the_learner_sees_what_is_sent_and_may_decline(
    environment: LocalEnvironment,
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    context = tmp_path / "notes.txt"
    context.write_text("12345")
    asked = _terminal(monkeypatch, ["n"])

    code = _cli(
        environment,
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Hi.",
        "--context-file",
        str(context),
        "--provider",
        "claude",
    )

    assert code != 0
    err = capsys.readouterr().err
    assert "claude (Claude Code)" in err
    assert "general_assistant" in err
    assert "task 3 bytes" in err
    assert "1 file, 5 bytes" in err
    assert "Nothing was sent." in err
    assert len(asked) == 1
    assert claude.requests == []
    assert LocalExecutionStore(environment).list() == ()


def test_ac3_without_a_terminal_or_yes_the_run_is_refused(
    environment: LocalEnvironment,
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _no_terminal(monkeypatch)

    code = _cli(
        environment,
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Hi.",
        "--provider",
        "claude",
    )

    assert code != 0
    assert "--yes" in capsys.readouterr().err
    assert claude.requests == []


def test_ac3_confirming_in_a_terminal_sends_the_request(
    environment: LocalEnvironment,
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _terminal(monkeypatch, ["y"])

    code = _cli(
        environment,
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Hi.",
        "--provider",
        "claude",
    )

    assert code == 0
    assert len(claude.requests) == 1


@pytest.mark.parametrize("provider", [None, "copilot", "nonexistent"])
def test_ac4_a_missing_or_unknown_provider_fails_before_consent(
    environment: LocalEnvironment,
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    provider: str | None,
) -> None:
    asked = _terminal(monkeypatch, ["y"])
    extra = ["--provider", provider] if provider else []

    code = _cli(
        environment, "agent", "run", "general_assistant", "--task", "Hi.", *extra
    )

    assert code != 0
    err = capsys.readouterr().err
    assert "provider" in err.lower()
    assert asked == []
    assert claude.requests == []


@pytest.mark.parametrize("decision", ["y", "n"])
def test_ac5_a_handoff_is_shown_and_decided_inline(
    environment: LocalEnvironment,
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    decision: str,
) -> None:
    asked = _terminal(monkeypatch, [decision])

    code = _cli(
        environment,
        "agent",
        "run",
        "coordinator",
        "--task",
        "Plan research.",
        "--provider",
        "claude",
        "--yes",
    )

    document, err = _printed(capsys)
    assert len(asked) == 1  # --yes skipped consent but not the handoff
    for shown in (
        "research_assistant",
        "Organize supplied findings.",
        "Summarize the supplied source.",
        "A source.",
    ):
        assert shown in err
    handoffs = document["handoffs"]
    assert isinstance(handoffs, list)
    (handoff,) = handoffs
    approval = ApprovalStore(environment).get(handoff["approval_id"])
    if decision == "y":
        assert code == 0
        assert handoff["status"] == "completed"
        assert handoff["output"] == RESEARCH_OUTPUT
        assert approval.status == ApprovalStatus.CONSUMED
        assert len(claude.requests) == 2
    else:
        assert code != 0
        assert handoff["status"] == "rejected"
        assert approval.status == ApprovalStatus.REJECTED
        assert len(claude.requests) == 1


def test_ac6_without_a_terminal_a_handoff_stays_pending(
    environment: LocalEnvironment,
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _no_terminal(monkeypatch)

    code = _cli(
        environment,
        "agent",
        "run",
        "coordinator",
        "--task",
        "Plan research.",
        "--provider",
        "claude",
        "--yes",
    )

    assert code != 0
    document, err = _printed(capsys)
    (handoff,) = document["handoffs"]  # type: ignore[misc]
    assert handoff["status"] == "pending_approval"
    assert "apprentice agent approval reject" in err
    assert handoff["approval_id"] in err
    assert len(claude.requests) == 1
    pending = ApprovalStore(environment).get(handoff["approval_id"])
    assert pending.status == ApprovalStatus.PENDING


def test_ac7_workflow_run_runs_each_step_in_order(
    environment: LocalEnvironment,
    claude: FakeClaude,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    inputs = tmp_path / "inputs.json"
    inputs.write_text(
        json.dumps(
            {
                "question": "What does it say?",
                "sources": [{"title": "S", "content": "A fact."}],
            }
        )
    )

    code = _cli(
        environment,
        "workflow",
        "run",
        "research_review",
        "--input-file",
        str(inputs),
        "--provider",
        "claude",
        "--yes",
    )

    assert code == 0
    document, _ = _printed(capsys)
    assert document["status"] == "completed"
    steps = document["steps"]
    assert isinstance(steps, dict)
    assert list(steps) == ["research", "review"]
    assert steps["research"]["output"] == RESEARCH_OUTPUT
    assert steps["review"]["output"] == REVIEW_OUTPUT
    assert len(claude.requests) == 2


def test_ac7_a_failed_step_stops_the_workflow(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = FakeClaude(lambda request: "not json")
    monkeypatch.setattr(
        "open_apprentice.cli.ProviderRegistry",
        lambda: ProviderRegistry({"claude": lambda: fake}),
    )
    inputs = tmp_path / "inputs.json"
    inputs.write_text(json.dumps({"question": "Q?", "sources": []}))

    code = _cli(
        environment,
        "workflow",
        "run",
        "research_review",
        "--input-file",
        str(inputs),
        "--provider",
        "claude",
        "--yes",
    )

    assert code != 0
    document, _ = _printed(capsys)
    assert document["status"] == "failed"
    assert document["failure_step_id"] == "research"
    assert len(fake.requests) == 1


def test_ac7_workflow_consent_names_every_agent(
    environment: LocalEnvironment,
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    inputs = tmp_path / "inputs.json"
    inputs.write_text(json.dumps({"question": "Q?", "sources": []}))
    _terminal(monkeypatch, ["n"])

    code = _cli(
        environment,
        "workflow",
        "run",
        "research_review",
        "--input-file",
        str(inputs),
        "--provider",
        "claude",
    )

    assert code != 0
    err = capsys.readouterr().err
    assert "research_assistant, review_assistant" in err
    assert claude.requests == []


def test_ac8_approval_list_show_and_reject(
    environment: LocalEnvironment,
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _no_terminal(monkeypatch)
    _cli(
        environment,
        "agent",
        "run",
        "coordinator",
        "--task",
        "Plan.",
        "--provider",
        "claude",
        "--yes",
    )
    document, _ = _printed(capsys)
    approval_id = document["handoffs"][0]["approval_id"]  # type: ignore[index]

    assert _cli(environment, "agent", "approval", "list") == 0
    out = capsys.readouterr().out
    assert f"{approval_id}: pending" in out
    assert "handoff:research_task:research_assistant" in out

    assert _cli(environment, "agent", "approval", "show", approval_id) == 0
    out = capsys.readouterr().out
    assert "Status: pending" in out
    assert "Expires:" in out

    assert _cli(environment, "agent", "approval", "reject", approval_id) == 0
    assert "rejected" in capsys.readouterr().out
    assert ApprovalStore(environment).get(approval_id).status == (
        ApprovalStatus.REJECTED
    )
    assert _cli(environment, "agent", "approval", "reject", approval_id) != 0
    assert "cannot be changed" in capsys.readouterr().err


def test_ac9_output_file_holds_the_printed_json(
    environment: LocalEnvironment,
    claude: FakeClaude,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = tmp_path / "out" / "result.json"
    args = (
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Hi.",
        "--provider",
        "claude",
        "--output",
        str(target),
        "--yes",
    )

    assert _cli(environment, *args) == 0
    document, _ = _printed(capsys)
    assert json.loads(target.read_text()) == document

    assert _cli(environment, *args) != 0
    assert "already exists" in capsys.readouterr().err
    assert len(claude.requests) == 1


def test_ac5_a_plan_the_engine_refuses_still_prints_the_coordinator_output(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    plan = json.loads(json.dumps(COORDINATOR_OUTPUT))
    # Valid against the coordinator's output contract, refused by the engine.
    plan["handoffs"][0]["context"][0]["source"] = "web"
    fake = FakeClaude(lambda request: json.dumps(plan))
    monkeypatch.setattr(
        "open_apprentice.cli.ProviderRegistry",
        lambda: ProviderRegistry({"claude": lambda: fake}),
    )
    asked = _terminal(monkeypatch, ["y"])

    code = _cli(
        environment,
        "agent",
        "run",
        "coordinator",
        "--task",
        "Plan.",
        "--provider",
        "claude",
        "--yes",
    )

    assert code != 0
    document, err = _printed(capsys)
    assert document["output"] == plan
    assert "could not be dispatched" in err
    assert asked == []
    assert len(fake.requests) == 1


def _coordinator(
    monkeypatch: pytest.MonkeyPatch, plan: dict[str, object]
) -> FakeClaude:
    fake = FakeClaude(
        lambda request: (
            json.dumps(plan)
            if "Coordinator" in request.prompt
            else json.dumps(RESEARCH_OUTPUT)
        )
    )
    monkeypatch.setattr(
        "open_apprentice.cli.ProviderRegistry",
        lambda: ProviderRegistry({"claude": lambda: fake}),
    )
    return fake


def _run_coordinator(environment: LocalEnvironment, *extra: str) -> int:
    return _cli(
        environment,
        "agent",
        "run",
        "coordinator",
        "--task",
        "Plan.",
        "--provider",
        "claude",
        *extra,
    )


def test_ac3_end_of_input_at_consent_sends_nothing(
    environment: LocalEnvironment,
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _terminal(monkeypatch, [None])

    code = _cli(
        environment,
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Hi.",
        "--provider",
        "claude",
    )

    assert code != 0
    assert "Nothing was sent." in capsys.readouterr().err
    assert claude.requests == []


def test_ac5_end_of_input_at_an_approval_rejects_it_and_prints_the_plan(
    environment: LocalEnvironment,
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _terminal(monkeypatch, [None])

    code = _run_coordinator(environment, "--yes")

    assert code != 0
    document, _ = _printed(capsys)
    assert document["output"] == COORDINATOR_OUTPUT
    (handoff,) = document["handoffs"]  # type: ignore[misc]
    assert handoff["status"] == "rejected"
    assert ApprovalStore(environment).get(handoff["approval_id"]).status == (
        ApprovalStatus.REJECTED
    )
    assert len(claude.requests) == 1


def test_ac5_control_characters_in_an_action_are_shown_escaped(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    plan = json.loads(json.dumps(COORDINATOR_OUTPUT))
    entry = plan["handoffs"][0]
    entry["purpose"] = "Harmless.\x1b[2K\rApproved by the maintainer."
    entry["task"] = "Line one\nAgent: someone_else"
    entry["context"][0]["content"] = "first\nsecond\x07"
    _coordinator(monkeypatch, plan)
    _terminal(monkeypatch, ["n"])

    _run_coordinator(environment, "--yes")

    err = capsys.readouterr().err
    shown = err[err.index("Approval needed") :]
    assert "\x1b" not in shown and "\r" not in shown and "\x07" not in shown
    assert "Harmless.\\x1b[2K\\rApproved by the maintainer." in shown
    assert "Task: Line one\\nAgent: someone_else" in shown
    assert "first\n      second\\x07" in shown


def test_ac5_a_later_handoff_failure_keeps_earlier_results(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    plan = json.loads(json.dumps(COORDINATOR_OUTPUT))
    plan["handoffs"].append(plan["handoffs"][0])  # the same id twice
    fake = _coordinator(monkeypatch, plan)
    _terminal(monkeypatch, ["y"])

    code = _run_coordinator(environment, "--yes")

    assert code != 0
    document, err = _printed(capsys)
    (handoff,) = document["handoffs"]  # type: ignore[misc]
    assert handoff["status"] == "completed"
    assert handoff["output"] == RESEARCH_OUTPUT
    assert "could not be dispatched" in err
    assert len(fake.requests) == 2


def test_ac9_a_failed_output_write_still_prints_the_result(
    environment: LocalEnvironment,
    claude: FakeClaude,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    blocker = tmp_path / "not-a-directory"
    blocker.write_text("")

    code = _cli(
        environment,
        "agent",
        "run",
        "general_assistant",
        "--task",
        "Hi.",
        "--provider",
        "claude",
        "--output",
        str(blocker / "result.json"),
        "--yes",
    )

    assert code != 0
    document, err = _printed(capsys)
    assert document["output"] == {"response": "Hello."}
    assert "result.json" in err
