"""Command-line behavior tests using isolated local environments."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.environment import initialize_environment


@pytest.fixture(autouse=True)
def isolate_external_tool_detection(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(executable: str, arguments: list[str]) -> dict[str, object]:
        return {
            "available": False,
            "executable": executable,
            "version": None,
        }

    def report() -> dict[str, object]:
        return {
            "operating_system": "TestOS",
            "architecture": "test-arch",
            "python": "3.12.0",
            "python_supported": True,
            "framework_version": "0.1.0",
            "git": unavailable("git", ["--version"]),
            "copilot": unavailable("copilot", ["--version"]),
            "claude": unavailable("claude", ["--version"]),
            "go": unavailable("go", ["version"]),
        }

    monkeypatch.setattr("open_apprentice.environment.detect_command", unavailable)
    monkeypatch.setattr("open_apprentice.local.detect_environment", report)
    monkeypatch.setattr("open_apprentice.cli.environment.detect_environment", report)
    monkeypatch.setattr(
        "open_apprentice.local.LocalServices.provider_status",
        lambda _self: [
            {
                "id": provider_id,
                "name": name,
                "installed": False,
                "executable_available": False,
                "compatible_version": False,
                "version": None,
                "authentication_status": "unknown",
                "operational_status": "unavailable",
                "capabilities": [],
            }
            for provider_id, name in (
                ("copilot", "GitHub Copilot CLI"),
                ("claude", "Claude Code"),
            )
        ],
    )


def test_help_and_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as help_exit:
        main(["--help"])
    assert help_exit.value.code == 0
    assert "provider" in capsys.readouterr().out

    with pytest.raises(SystemExit) as version_exit:
        main(["--version"])
    assert version_exit.value.code == 0
    assert "0.1.0" in capsys.readouterr().out


def test_knowledge_cli_queries_versioned_go_model(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "unused-environment"

    assert main(["knowledge", "list", "--path", str(root)]) == 0
    assert "go: Go" in capsys.readouterr().out

    assert main(["knowledge", "validate", "go", "--path", str(root)]) == 0
    assert "Validated go:" in capsys.readouterr().out

    assert (
        main(
            [
                "knowledge",
                "feature",
                "go",
                "feature-generics",
                "--version",
                "go1.18",
                "--path",
                str(root),
            ]
        )
        == 0
    )
    feature = capsys.readouterr().out
    assert "State in go1.18: introduced" in feature
    assert "go-release-118" in feature

    assert (
        main(
            [
                "knowledge",
                "features",
                "go",
                "--version",
                "go1.18",
                "--path",
                str(root),
            ]
        )
        == 0
    )
    features = capsys.readouterr().out
    assert "feature-generics" in features
    # Absent from go1.18: printed as a known state (FEATURE-054).
    assert "feature-generic-methods: " in features
    assert "[absent]" in features
    assert "0 feature states unknown" in features

    assert (
        main(
            [
                "knowledge",
                "diff",
                "go",
                "go1.18",
                "go1.27",
                "--path",
                str(root),
            ]
        )
        == 0
    )
    diff = capsys.readouterr().out
    assert "feature-range-over-functions: added" in diff
    assert "feature-generic-methods: added" in diff
    # A recorded change replaces the bare state difference for its entity.
    assert "feature-generics: modified" in diff
    assert "feature-generics: introduced -> available" not in diff
    assert "type-type-parameter: introduced -> available" in diff


def test_noninteractive_init_requires_path(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["init"]) == 2
    assert "--path" in capsys.readouterr().err


def test_init_status_config_and_profile(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    assert main(["init", "--path", str(root)]) == 0
    output = capsys.readouterr().out
    assert "Initialized" in output
    assert (root / ".apprentice" / "student.yaml").exists()

    assert main(["--path", str(root), "status"]) == 0
    status = capsys.readouterr().out
    assert "Configuration: valid" in status
    assert "not configured" in status

    assert main(["config", "validate", "--path", str(root)]) == 0
    assert "valid" in capsys.readouterr().out

    assert main(["profile", "show", "--path", str(root)]) == 0
    assert "display_name: null" in capsys.readouterr().out


def test_agent_and_workflow_inspection_commands_are_metadata_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)

    assert main(["agent", "list", "--path", str(root)]) == 0
    agents = capsys.readouterr().out
    assert "general_assistant" in agents
    assert "coordinator" in agents

    assert main(["agent", "show", "review_assistant", "--path", str(root)]) == 0
    details = capsys.readouterr().out
    assert "Version: 1.0.0" in details
    assert "read_context" in details
    assert "file modification" in details

    assert main(["agent", "validate", "--path", str(root)]) == 0
    assert "Validated 6 agent definitions" in capsys.readouterr().out
    assert main(["workflow", "list", "--path", str(root)]) == 0
    assert "research_review" in capsys.readouterr().out
    assert main(["workflow", "validate", "--path", str(root)]) == 0
    assert "Validated 1 workflow definitions" in capsys.readouterr().out
    assert main(["agent", "history", "--path", str(root)]) == 0
    assert "No agent executions recorded" in capsys.readouterr().out


def test_provider_language_mode_and_session_commands(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)

    assert main(["provider", "select", "copilot", "--path", str(root)]) == 0
    assert "Selected provider" in capsys.readouterr().out
    assert main(["provider", "show", "--path", str(root)]) == 0
    assert "GitHub Copilot CLI" in capsys.readouterr().out
    assert main(["provider", "select", "none", "--path", str(root)]) == 0
    assert "Cleared provider" in capsys.readouterr().out

    assert (
        main(["language", "add", "go", "--version", "1.22", "--path", str(root)]) == 0
    )
    capsys.readouterr()
    assert main(["language", "list", "--path", str(root)]) == 0
    assert "go:" in capsys.readouterr().out

    assert main(["mode", "select", "learn_from_scratch", "--path", str(root)]) == 0
    capsys.readouterr()
    assert main(["start", "--path", str(root)]) == 0
    started = capsys.readouterr().out
    assert "Started session" in started
    assert "No course selected" in started
    assert main(["stop", "--interrupted", "--path", str(root)]) == 0
    assert "interrupted" in capsys.readouterr().out


def test_invalid_mode_and_session_prerequisites_return_actionable_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)

    with pytest.raises(SystemExit) as invalid_mode:
        main(["mode", "select", "beginner", "--path", str(root)])
    assert invalid_mode.value.code == 2
    assert "invalid choice" in capsys.readouterr().err
    assert main(["start", "--path", str(root)]) == 2
    assert "select a language" in capsys.readouterr().err


def test_doctor_and_progress_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)

    assert main(["doctor", "--path", str(root)]) == 0
    assert "Operating system:" in capsys.readouterr().out
    assert main(["progress", "--path", str(root)]) == 0
    progress = capsys.readouterr().out
    assert "Recorded sessions: 0" in progress
    assert "not yet available" in progress


def test_doctor_reports_system_even_without_an_environment(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = main(["doctor", "--path", str(tmp_path / "missing")])

    assert result == 1
    output = capsys.readouterr().out
    assert "Operating system:" in output
    assert "No initialized environment" in output


def test_status_reports_invalid_schema_and_config_validate_uses_exit_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    environment = initialize_environment(root)
    environment.config_path.write_text("schema_version: 99\n", encoding="utf-8")

    assert main(["status", "--path", str(root)]) == 1
    status = capsys.readouterr().out
    assert "Configuration: invalid" in status
    assert "unsupported" in status

    assert main(["config", "validate", "--path", str(root)]) == 4
    assert "unsupported" in capsys.readouterr().err


def test_config_export_redacts_secret_like_fields_and_refuses_overwrite(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    environment = initialize_environment(root)
    with environment.config_path.open("a", encoding="utf-8") as config_file:
        config_file.write("api_key: synthetic-secret\n")
    destination = tmp_path / "config-export.yaml"

    assert main(["config", "export", str(destination), "--path", str(root)]) == 0
    content = destination.read_text(encoding="utf-8")
    assert "[redacted]" in content
    assert "synthetic-secret" not in content
    assert main(["config", "export", str(destination), "--path", str(root)]) == 2
    assert "Refusing to overwrite" in capsys.readouterr().err


def test_workspace_can_be_changed_and_must_remain_separate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)
    external = tmp_path / "external-workspace"

    assert main(["workspace", "set", str(external), "--path", str(root)]) == 0
    assert external.is_dir()
    assert str(external) in capsys.readouterr().out
    assert main(["workspace", "show", "--path", str(root)]) == 0
    assert str(external) in capsys.readouterr().out

    inside_control = root / ".apprentice" / "workspace"
    assert main(["workspace", "set", str(inside_control), "--path", str(root)]) == 2
    assert "cannot contain or be inside" in capsys.readouterr().err


def test_course_cli_register_switch_and_remove_preserves_source(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)
    assert main(["language", "add", "go", "--path", str(root)]) == 0
    capsys.readouterr()

    course_dir = tmp_path / "go-course"
    course_dir.mkdir()
    manifest = course_dir / "course.yaml"
    manifest.write_text(
        "schema_version: 1\n"
        "id: go_basics\n"
        "name: Go basics\n"
        "language_id: go\n"
        "supported_versions: ['1.22']\n",
        encoding="utf-8",
    )

    assert main(["course", "add", str(course_dir), "--path", str(root)]) == 0
    assert "Registered course go_basics" in capsys.readouterr().out
    assert main(["course", "switch", "go_basics", "--path", str(root)]) == 0
    capsys.readouterr()
    assert main(["course", "show", "go_basics", "--path", str(root)]) == 0
    assert "supported_versions" in capsys.readouterr().out
    assert main(["course", "remove", "go_basics", "--yes", "--path", str(root)]) == 0
    assert manifest.exists()
    assert "preserved" in capsys.readouterr().out


def test_mode_list_and_session_record_export_refuse_overwrite(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    initialize_environment(root)
    assert main(["language", "add", "go", "--path", str(root)]) == 0
    capsys.readouterr()

    assert main(["mode", "list", "--path", str(root)]) == 0
    assert "learn_from_scratch" in capsys.readouterr().out
    assert main(["start", "--path", str(root)]) == 0
    capsys.readouterr()
    assert main(["stop", "--path", str(root)]) == 0
    capsys.readouterr()

    export_path = tmp_path / "sessions.json"
    assert main(["records", "export", str(export_path), "--path", str(root)]) == 0
    payload = json.loads(export_path.read_text(encoding="utf-8"))
    assert payload["sessions"][0]["status"] == "completed"
    assert main(["records", "export", str(export_path), "--path", str(root)]) == 2
    assert "Refusing to overwrite" in capsys.readouterr().err


def test_cli_reports_permission_errors_without_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def deny_write(*args: object, **kwargs: object) -> None:
        raise PermissionError("denied", "init")

    monkeypatch.setattr(
        "open_apprentice.cli.environment.initialize_environment", deny_write
    )

    assert main(["init", "--path", str(tmp_path / "learning")]) == 1
    output = capsys.readouterr().err
    assert "Permission denied" in output
    assert "Traceback" not in output


def test_existing_environment_file_is_not_overwritten(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "learning"
    environment = initialize_environment(root)
    original = environment.config_path.read_text(encoding="utf-8")

    assert main(["init", "--path", str(root)]) == 0

    assert environment.config_path.read_text(encoding="utf-8") == original
    assert "Resumed" in capsys.readouterr().out


def test_error_logging_excludes_paths_and_private_payloads(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "private-student-name"
    initialize_environment(root)

    assert main(["start", "--path", str(root)]) == 2
    capsys.readouterr()

    log = (root / ".apprentice" / "logs" / "apprentice.log").read_text(encoding="utf-8")
    assert "InvalidInputError" in log
    assert str(root) not in log
    assert "private-student-name" not in log
