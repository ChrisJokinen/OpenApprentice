"""Running an assessment's tests from the CLI (FEATURE-021 AC-7, AC-8, AC-9).

The container runtime and host processes are faked; the real-runtime
guarantees are tested in tests/sandbox/test_guarantees.py.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from open_apprentice.assessment import LocalAssessmentStore
from open_apprentice.assessment.catalog import bundled_assessment
from open_apprentice.assessment.models import (
    AssessmentInstance,
    EvidenceKind,
    EvidenceReliability,
    VerificationStatus,
)
from open_apprentice.cli import main
from open_apprentice.competency.store import LocalCompetencyStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.language_intelligence.go import GO_SANDBOX_IMAGES
from open_apprentice.providers.process import ProcessRequest, ProcessResult
from open_apprentice.sandbox import ContainerRuntime, RuntimeDetection

GO_TAXONOMY = "go-go1-27-competencies"
CONTROL_FLOW = "go-control-flow-practical"
# The approved pilot version; later revisions may still await review (Q-023).
PILOT_VERSION = "1.0.0"
DOCKER = ContainerRuntime("docker", "/usr/bin/docker", "27.0.0", rootless=False)
IMAGE = GO_SANDBOX_IMAGES[0]
PASSING = "".join(
    json.dumps(event) + "\n"
    for event in [
        {"Action": "run", "Package": "example.com/grading", "Test": "TestLetter"},
        {"Action": "pass", "Package": "example.com/grading", "Test": "TestLetter"},
        {
            "Time": "2026-12-11T10:00:01Z",
            "Action": "pass",
            "Package": "example.com/grading",
        },
    ]
)


class FakeProcesses:
    """A container runtime and host toolchain that record every request."""

    def __init__(self, *, image_present: bool = True) -> None:
        self.image_present = image_present
        self.requests: list[ProcessRequest] = []

    def run(
        self, request: ProcessRequest, cancellation_event: threading.Event | None = None
    ) -> ProcessResult:
        self.requests.append(request)
        arguments = request.arguments
        if request.executable.endswith("go"):
            if arguments == ("version",):
                return ProcessResult("go version go1.27.5 linux/amd64\n", "", 0, 0.1)
            return ProcessResult(PASSING, "", 0, 0.1)
        if arguments[0] == "image":
            return ProcessResult("", "", 0 if self.image_present else 1, 0.1)
        if arguments[0] == "run":
            return ProcessResult(PASSING, "", 0, 0.1)
        if arguments[0] == "inspect":
            return ProcessResult("false\n", "", 0, 0.1)
        return ProcessResult("", "", 0, 0.1)

    def commands(self) -> list[tuple[str, ...]]:
        return [request.arguments for request in self.requests]


@pytest.fixture
def environment(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> LocalEnvironment:
    root = tmp_path / "env"
    initialize_environment(root)
    assert (
        main(
            [
                "student",
                "profile",
                "init",
                "--taxonomy",
                GO_TAXONOMY,
                "--path",
                str(root),
            ]
        )
        == 0
    )
    capsys.readouterr()
    return LocalEnvironment(root)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    path = tmp_path / "grading"
    path.mkdir()
    (path / "go.mod").write_text("module example.com/grading\n\ngo 1.27\n")
    (path / "grading.go").write_text("package grading\n")
    return path


def _fake(
    monkeypatch: pytest.MonkeyPatch,
    runtime: ContainerRuntime | None,
    processes: FakeProcesses | None = None,
) -> FakeProcesses:
    processes = processes or FakeProcesses()
    notes = () if runtime else ("podman is not installed.", "docker is not installed.")
    detection = RuntimeDetection(runtime, notes)
    for module in ("open_apprentice.cli.sandbox", "open_apprentice.cli.assessments"):
        monkeypatch.setattr(f"{module}.detect_runtime", lambda: detection)
    monkeypatch.setattr(
        "open_apprentice.assessment.execution.SubprocessExecutor", lambda: processes
    )
    monkeypatch.setattr(
        "open_apprentice.sandbox.runner.SubprocessExecutor", lambda: processes
    )
    monkeypatch.setattr(
        "open_apprentice.sandbox.runner.shutil.which", lambda name: f"/usr/bin/{name}"
    )
    return processes


def _start(environment: LocalEnvironment) -> AssessmentInstance:
    profile = LocalCompetencyStore(environment).load()
    assert profile is not None
    store = LocalAssessmentStore(environment)
    assessment = bundled_assessment(CONTROL_FLOW, PILOT_VERSION)
    store.save_assessment(assessment)
    store.publish_assessment(assessment.assessment_id, assessment.version, profile)
    return store.start(
        assessment.assessment_id,
        assessment.version,
        profile,
        environment_description="test environment",
        language_version="go1.27",
    )


def _run(environment: LocalEnvironment, *args: str) -> int:
    return main(
        ["assessment", "verification", "run", *args, "--path", str(environment.root)]
    )


def _attempt(environment: LocalEnvironment, instance: AssessmentInstance):  # type: ignore[no-untyped-def]
    return (
        LocalAssessmentStore(environment)
        .get_instance(instance.instance_id)
        .current_attempt
    )


def test_ac7_the_sandbox_run_is_recorded_with_its_isolation(
    environment: LocalEnvironment,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    processes = _fake(monkeypatch, DOCKER)
    instance = _start(environment)

    code = _run(
        environment,
        instance.instance_id,
        "--requirement",
        "go-test",
        "--project",
        str(project),
    )

    assert code == 0
    out = capsys.readouterr().out
    assert "Recorded go-test-1: passed." in out
    assert "rootful" in out
    attempt = _attempt(environment, instance)
    (result,) = attempt.verifications
    assert result.status == VerificationStatus.PASSED
    assert result.isolation == "container"
    assert result.method == "go test"
    assert result.toolchain_version == "go1.27.5"
    assert result.verifier_id == "apprentice sandbox (docker)"
    assert IMAGE.digest in result.environment
    assert "docker 27.0.0 (rootful)" in result.environment
    assert "1 CPU, 1 GiB memory without swap, 256 processes, 120 s" in (
        result.environment
    )
    assert result.input_references == (str(project), "example.com/grading")
    evidence = [
        item for item in attempt.evidence if item.evidence_id in result.evidence_ids
    ]
    assert evidence
    assert all(item.kind == EvidenceKind.TEST_RESULT for item in evidence)
    assert all(
        item.reliability == EvidenceReliability.DETERMINISTIC_MACHINE
        for item in evidence
    )
    assert all(item.assistance_level is None for item in evidence)
    test_run = next(args for args in processes.commands() if args[0] == "run")
    assert ("--network", "none") == test_run[
        test_run.index("--network") : test_run.index("--network") + 2
    ]
    assert str(project) not in " ".join(test_run)


def test_ac7_a_requirement_with_another_method_is_refused(
    environment: LocalEnvironment,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    processes = _fake(monkeypatch, DOCKER)
    instance = _start(environment)

    code = _run(
        environment,
        instance.instance_id,
        "--requirement",
        "go-vet",
        "--project",
        str(project),
    )

    assert code != 0
    assert "'go vet'" in capsys.readouterr().err
    assert _attempt(environment, instance).verifications == ()
    assert processes.requests == []


def test_ac7_a_missing_image_says_how_to_pull_it(
    environment: LocalEnvironment,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _fake(monkeypatch, DOCKER, FakeProcesses(image_present=False))
    instance = _start(environment)

    code = _run(
        environment,
        instance.instance_id,
        "--requirement",
        "go-test",
        "--project",
        str(project),
    )

    assert code != 0
    assert "apprentice sandbox pull" in capsys.readouterr().err
    assert _attempt(environment, instance).verifications == ()


def test_ac8_without_a_runtime_the_learner_must_opt_in(
    environment: LocalEnvironment,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    processes = _fake(monkeypatch, None)
    instance = _start(environment)
    args = (instance.instance_id, "--requirement", "go-test", "--project", str(project))

    assert _run(environment, *args) != 0
    assert "--unisolated" in capsys.readouterr().err
    assert processes.requests == []

    assert _run(environment, *args, "--unisolated") == 0
    out = capsys.readouterr().out
    assert "Unisolated by the learner's choice" in out
    (result,) = _attempt(environment, instance).verifications
    assert result.isolation == "none"
    assert result.status == VerificationStatus.PASSED
    assert result.toolchain_version == "go1.27.5"
    assert "network access" in result.limitations[0]
    test_request = processes.requests[-1]
    assert test_request.arguments == ("test", "-json", "-timeout=90s", "./...")
    assert test_request.working_directory != project
    # The version is probed with the environment the tests run in, so an
    # automatic toolchain switch cannot make the record name another version.
    probe = next(r for r in processes.requests if r.arguments == ("version",))
    assert probe.environment is not None
    assert probe.environment["GOTOOLCHAIN"] == "local"


def test_ac7_a_project_inside_the_records_directory_is_refused(
    environment: LocalEnvironment,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    processes = _fake(monkeypatch, DOCKER)
    instance = _start(environment)
    inside = environment.control / "assessments"

    code = _run(
        environment,
        instance.instance_id,
        "--requirement",
        "go-test",
        "--project",
        str(inside),
    )

    assert code != 0
    assert "private records" in capsys.readouterr().err
    assert processes.requests == []


def test_ac8_unisolated_is_refused_when_a_runtime_is_usable(
    environment: LocalEnvironment,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    processes = _fake(monkeypatch, DOCKER)
    instance = _start(environment)

    code = _run(
        environment,
        instance.instance_id,
        "--requirement",
        "go-test",
        "--project",
        str(project),
        "--unisolated",
    )

    assert code != 0
    assert "only for machines without a container runtime" in capsys.readouterr().err
    assert processes.requests == []
    assert _attempt(environment, instance).verifications == ()


def test_ac9_sandbox_status_and_pull(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    processes = _fake(monkeypatch, DOCKER, FakeProcesses(image_present=False))

    assert main(["sandbox", "status"]) == 0
    out = capsys.readouterr().out
    assert "Runtime: docker 27.0.0 (rootful)" in out
    assert "Limits: 1 CPU, 1 GiB memory without swap, 256 processes, 120 s" in out
    assert f"go go1.27.5: {IMAGE.label} (not present)" in out

    assert main(["sandbox", "pull", "go"]) == 0
    assert ("pull", IMAGE.pinned_reference) in processes.commands()
    assert f"Pulled {IMAGE.label}" in capsys.readouterr().out


def test_ac9_status_without_a_runtime_explains_why(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _fake(monkeypatch, None)

    assert main(["sandbox", "status"]) == 0
    out = capsys.readouterr().out
    assert "Runtime: none usable" in out
    assert "docker is not installed." in out
    assert "(unknown)" in out
    assert main(["sandbox", "pull", "go"]) != 0
