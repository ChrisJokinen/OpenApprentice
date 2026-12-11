"""The language-neutral sandbox, with a fake container runtime (FEATURE-021).

AC-3: the container arguments; AC-4: status from each kind of ending;
AC-5: cleanup. The real-runtime guarantee tests are in
tests/sandbox/test_guarantees.py.
"""

from __future__ import annotations

import json
import stat
import threading
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.errors import ExternalCommandError, InvalidInputError
from open_apprentice.language_intelligence.go import GoLanguageAdapter
from open_apprentice.providers.process import ProcessRequest, ProcessResult
from open_apprentice.sandbox import (
    ContainerRuntime,
    ContainerSandbox,
    HostRunner,
    detect_runtime,
)
from open_apprentice.sandbox.runner import _remove_tree

DOCKER = ContainerRuntime("docker", "/usr/bin/docker", "27.0.0", rootless=False)
PODMAN = ContainerRuntime("podman", "/usr/bin/podman", "5.0.0", rootless=True)
ADAPTER = GoLanguageAdapter()
EXECUTION_FAILURE = VerificationStatus.EXECUTION_FAILURE


def _ok(stdout: str = "", code: int | None = 0, **flags: bool) -> ProcessResult:
    return ProcessResult(stdout, "", code, 0.1, **flags)


def _json(*events: dict[str, object]) -> str:
    return "".join(json.dumps(item) + "\n" for item in events)


PASSING = _json(
    {"Action": "run", "Package": "p", "Test": "TestA"},
    {"Action": "pass", "Package": "p", "Test": "TestA"},
    {"Time": "2026-12-11T10:00:01Z", "Action": "pass", "Package": "p"},
)
FAILING = _json(
    {"Action": "run", "Package": "p", "Test": "TestA"},
    {"Action": "fail", "Package": "p", "Test": "TestA"},
    {"Action": "fail", "Package": "p"},
)
GO_TIMEOUT = _json(
    {"Action": "run", "Package": "p", "Test": "TestA"},
    {
        "Action": "output",
        "Package": "p",
        "Test": "TestA",
        "Output": "panic: test timed out after 1m30s\n",
    },
    {"Action": "fail", "Package": "p"},
)


@dataclass
class FakeRuntime:
    """Answers runtime commands; `run` results are scripted per step."""

    runs: dict[str, ProcessResult] = field(default_factory=dict)
    image_present: bool = True
    oom: bool = False
    leftovers: str = ""
    requests: list[ProcessRequest] = field(default_factory=list)
    seen_copies: list[Path] = field(default_factory=list)

    def run(
        self, request: ProcessRequest, cancellation_event: threading.Event | None = None
    ) -> ProcessResult:
        self.requests.append(request)
        command = request.arguments[0]
        if command == "image":
            return _ok(code=0 if self.image_present else 1)
        if command == "run":
            name = request.arguments[request.arguments.index("--name") + 1]
            mounts = [
                request.arguments[index + 1]
                for index, value in enumerate(request.arguments)
                if value == "--mount"
            ]
            work = Path(mounts[0].split("source=")[1].split(",")[0])
            self.seen_copies.append(work)
            assert (work / "go.mod").is_file()
            assert not (work / ".git").exists()
            assert not list(work.rglob(".apprentice"))
            return self.runs[name.rsplit("-", 1)[1]]
        if command == "inspect":
            return _ok("true\n" if self.oom else "false\n")
        if command == "ps":
            return _ok(self.leftovers)
        return _ok()

    def commands(self) -> list[tuple[str, ...]]:
        return [request.arguments for request in self.requests]

    def run_arguments(self, step: str) -> tuple[str, ...]:
        return next(
            arguments
            for arguments in self.commands()
            if arguments[0] == "run" and _name(arguments).endswith(step)
        )


def _name(arguments: tuple[str, ...]) -> str:
    return arguments[arguments.index("--name") + 1]


def _project(tmp_path: Path, requires: bool = False) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    (project / "go.mod").write_text(
        "module example.com/p\n\ngo 1.27\n"
        + ("require golang.org/x/text v0.20.0\n" if requires else ""),
        encoding="utf-8",
    )
    (project / ".git").mkdir()
    (project / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    for records in (project / ".apprentice", project / "nested" / ".apprentice"):
        records.mkdir(parents=True)
        (records / "student.yaml").write_text("private\n", encoding="utf-8")
    return project


def _run(
    tmp_path: Path,
    fake: FakeRuntime,
    runtime: ContainerRuntime = DOCKER,
    requires: bool = False,
    user: tuple[int, int] = (1000, 1000),
):  # type: ignore[no-untyped-def]
    project = _project(tmp_path, requires)
    plan = ADAPTER.test_execution_plan("go1.27", project, 90)
    sandbox = ContainerSandbox(runtime, fake, user=user, temp_root=tmp_path / "tmp")
    (tmp_path / "tmp").mkdir(exist_ok=True)
    return sandbox.run(plan, project, ADAPTER.summarize_test_output)


def test_the_test_container_is_offline_limited_and_hardened(tmp_path: Path) -> None:
    fake = FakeRuntime(runs={"test": _ok(PASSING)})
    _run(tmp_path, fake)

    arguments = fake.run_arguments("test")
    flat = " ".join(arguments)
    assert ("--network", "none") == arguments[
        arguments.index("--network") : arguments.index("--network") + 2
    ]
    for pair in [
        "--cpus 1",
        "--memory 1073741824b",
        "--memory-swap 1073741824b",
        "--pids-limit 256",
        "--cap-drop ALL",
        "--security-opt no-new-privileges",
        "--user 1000:1000",
        "--workdir /work",
        "--pull never",
    ]:
        assert pair in flat
    assert "--read-only" in arguments
    assert "--privileged" not in arguments
    mounts = [
        arguments[index + 1]
        for index, value in enumerate(arguments)
        if value in {"--mount", "--volume", "-v"}
    ]
    assert len(mounts) == 2
    assert mounts[0].endswith("target=/work")
    assert mounts[1].endswith("target=/deps,readonly")
    assert all(str(tmp_path / "tmp") in mount for mount in mounts)
    env = [arguments[i + 1] for i, value in enumerate(arguments) if value == "--env"]
    plan = ADAPTER.test_execution_plan("go1.27", tmp_path / "project", 90)
    assert sorted(env) == sorted(f"{k}={v}" for k, v in plan.test_environment.items())
    image_and_command = arguments[-6:]
    assert image_and_command == (
        plan.image.pinned_reference,
        "go",
        "test",
        "-json",
        "-timeout=90s",
        "./...",
    )


def test_the_copy_leaves_out_git_and_records_and_the_project_is_not_mounted(
    tmp_path: Path,
) -> None:
    fake = FakeRuntime(runs={"test": _ok(PASSING)})
    _run(tmp_path, fake)

    (copy,) = fake.seen_copies
    assert copy != tmp_path / "project"
    assert str(tmp_path / "project") not in " ".join(fake.run_arguments("test"))


def test_rootless_podman_keeps_the_learners_id(tmp_path: Path) -> None:
    fake = FakeRuntime(runs={"test": _ok(PASSING)})
    run = _run(tmp_path, fake, PODMAN)

    flat = " ".join(fake.run_arguments("test"))
    assert "--userns keep-id --user 1000:1000" in flat
    assert "podman 5.0.0 (rootless)" in run.environment
    assert not any("rootful" in item for item in run.limitations)


def test_prepare_runs_with_network_writing_only_the_cache(tmp_path: Path) -> None:
    fake = FakeRuntime(runs={"prepare": _ok(), "test": _ok(PASSING)})
    run = _run(tmp_path, fake, requires=True)

    prepare = fake.run_arguments("prepare")
    assert "--network" not in prepare
    assert prepare[-3:] == ("go", "mod", "download")
    mounts = [prepare[i + 1] for i, v in enumerate(prepare) if v == "--mount"]
    assert mounts[0].endswith("target=/work,readonly")
    assert mounts[1].endswith("target=/deps")
    assert "--network" in fake.run_arguments("test")
    assert run.status == VerificationStatus.PASSED
    assert any("separate step with network" in item for item in run.limitations)


@pytest.mark.parametrize(
    ("result", "oom", "requires", "status", "timed_out", "limited"),
    [
        (_ok(PASSING), False, False, VerificationStatus.PASSED, False, False),
        (_ok(FAILING, 1), False, False, VerificationStatus.FAILED, False, False),
        (_ok(GO_TIMEOUT, 1), False, False, VerificationStatus.TIMED_OUT, True, False),
        (
            _ok("", None, timed_out=True),
            False,
            False,
            VerificationStatus.TIMED_OUT,
            True,
            False,
        ),
        (_ok("", 137), True, False, VerificationStatus.RESOURCE_LIMITED, False, True),
        (
            _ok(PASSING, None, output_limit_exceeded=True),
            False,
            False,
            VerificationStatus.RESOURCE_LIMITED,
            False,
            True,
        ),
        (_ok(PASSING, 1), False, False, EXECUTION_FAILURE, False, False),
        (_ok(FAILING, 0), False, False, EXECUTION_FAILURE, False, False),
        (_ok("not json", 1), False, False, EXECUTION_FAILURE, False, False),
        (
            _ok("", 125),
            False,
            False,
            VerificationStatus.INFRASTRUCTURE_FAILURE,
            False,
            False,
        ),
    ],
    ids=[
        "passed",
        "failed",
        "go-test-timeout",
        "wall-time",
        "out-of-memory",
        "output-limit",
        "pass-with-nonzero-exit",
        "fail-with-zero-exit",
        "no-usable-output",
        "runtime-error",
    ],
)
def test_status_comes_from_output_and_container_state(
    tmp_path: Path,
    result: ProcessResult,
    oom: bool,
    requires: bool,
    status: VerificationStatus,
    timed_out: bool,
    limited: bool,
) -> None:
    fake = FakeRuntime(runs={"test": result}, oom=oom)
    run = _run(tmp_path, fake, requires=requires)

    assert run.status == status
    assert run.timed_out is timed_out
    assert run.resource_limited is limited
    assert run.isolation == "container"
    assert run.toolchain_version == "go1.27.5"


def test_a_failed_preparation_is_an_infrastructure_failure(tmp_path: Path) -> None:
    fake = FakeRuntime(runs={"prepare": _ok("", 1)})
    run = _run(tmp_path, fake, requires=True)

    assert run.status == VerificationStatus.INFRASTRUCTURE_FAILURE
    runs = [_name(args) for args in fake.commands() if args[0] == "run"]
    assert not any(name.endswith("test") for name in runs)


def test_a_timed_out_container_is_killed_and_every_run_is_cleaned_up(
    tmp_path: Path,
) -> None:
    fake = FakeRuntime(runs={"prepare": _ok(), "test": _ok("", None, timed_out=True)})
    _run(tmp_path, fake, requires=True)

    commands = fake.commands()
    names = [_name(args) for args in commands if args[0] == "run"]
    assert ("kill", names[1]) in commands
    for name in names:
        assert ("rm", "--force", name) in commands
    assert commands[-1][:4] == ("ps", "--all", "--quiet", "--filter")
    assert list((tmp_path / "tmp").iterdir()) == []


def test_a_remaining_container_fails_the_run(tmp_path: Path) -> None:
    fake = FakeRuntime(runs={"test": _ok(PASSING)}, leftovers="abc123\n")

    with pytest.raises(ExternalCommandError, match="abc123 still exist"):
        _run(tmp_path, fake)


def test_a_missing_image_is_refused_before_anything_runs(tmp_path: Path) -> None:
    fake = FakeRuntime(image_present=False)

    with pytest.raises(InvalidInputError, match="apprentice sandbox pull"):
        _run(tmp_path, fake)
    assert [args[0] for args in fake.commands()] == ["image"]


def test_running_as_root_is_refused_before_anything_runs(tmp_path: Path) -> None:
    fake = FakeRuntime(runs={"test": _ok(PASSING)})

    with pytest.raises(InvalidInputError, match="regular user"):
        _run(tmp_path, fake, user=(0, 0))
    assert fake.requests == []


def test_rootless_docker_is_refused_before_anything_runs(tmp_path: Path) -> None:
    fake = FakeRuntime(runs={"test": _ok(PASSING)})
    rootless = ContainerRuntime("docker", "/usr/bin/docker", "27.0.0", rootless=True)

    with pytest.raises(InvalidInputError, match="Rootless Docker is not supported"):
        _run(tmp_path, fake, rootless)
    assert fake.requests == []


def test_cleanup_does_not_follow_links_out_of_the_copy(tmp_path: Path) -> None:
    outside = tmp_path / "host-file"
    outside.write_text("host\n", encoding="utf-8")
    outside.chmod(0o400)
    root = tmp_path / "copy"
    locked = root / "work" / "locked"
    locked.mkdir(parents=True)
    # The link is the only entry, so its removal is the one that fails.
    (locked / "link").symlink_to(outside)
    locked.chmod(0o500)

    _remove_tree(root)

    assert not root.exists()
    assert stat.S_IMODE(outside.stat().st_mode) == 0o400


def test_rootful_runtimes_are_recorded_as_such(tmp_path: Path) -> None:
    run = _run(tmp_path, FakeRuntime(runs={"test": _ok(PASSING)}))

    assert "docker 27.0.0 (rootful)" in run.environment
    assert "network none for the tests" in run.environment
    assert any("rootful" in item for item in run.limitations)


def test_the_unisolated_run_uses_a_copy_and_says_so(tmp_path: Path) -> None:
    project = _project(tmp_path)
    seen: list[ProcessRequest] = []

    class Host:
        def run(
            self, request: ProcessRequest, cancellation_event: object = None
        ) -> ProcessResult:
            seen.append(request)
            assert (request.working_directory / "go.mod").is_file()
            return _ok(PASSING)

    (tmp_path / "tmp").mkdir()
    runner = HostRunner(
        Host(), temp_root=tmp_path / "tmp", which=lambda name: f"/x/{name}"
    )
    plan = ADAPTER.test_execution_plan("go1.27", project, 90)
    run = runner.run(
        plan, project, ADAPTER.summarize_test_output, toolchain_version="go1.27.5"
    )

    (request,) = seen
    assert request.working_directory != project
    assert request.environment == {"GOTOOLCHAIN": "local", "GOFLAGS": "-mod=readonly"}
    assert run.status == VerificationStatus.PASSED
    assert run.isolation == "none"
    assert "network access" in run.limitations[0]
    assert list((tmp_path / "tmp").iterdir()) == []


@dataclass
class InfoRuntime:
    outputs: dict[str, ProcessResult]

    def run(
        self, request: ProcessRequest, cancellation_event: object = None
    ) -> ProcessResult:
        return self.outputs[Path(request.executable).name]


def test_podman_is_preferred_and_rootless_is_read_from_info() -> None:
    podman_info = {
        "host": {"security": {"rootless": True}},
        "version": {"Version": "5.0"},
    }
    found = detect_runtime(
        InfoRuntime({"podman": _ok(json.dumps(podman_info))}),
        which=lambda name: f"/usr/bin/{name}",
    )

    assert found.runtime == ContainerRuntime("podman", "/usr/bin/podman", "5.0", True)


def test_an_unusable_runtime_falls_through_to_the_next() -> None:
    docker_info = {"ServerVersion": "27.0", "SecurityOptions": ["name=seccomp"]}
    found = detect_runtime(
        InfoRuntime(
            {
                "podman": ProcessResult("", "cannot connect\n", 125, 0.1),
                "docker": _ok(json.dumps(docker_info)),
            }
        ),
        which=lambda name: f"/usr/bin/{name}",
    )

    assert found.runtime == ContainerRuntime("docker", "/usr/bin/docker", "27.0", False)
    assert found.notes == ("podman is installed but not usable: cannot connect",)


def test_rootless_docker_is_not_a_usable_runtime() -> None:
    docker_info = {"ServerVersion": "27.0", "SecurityOptions": ["name=rootless"]}
    found = detect_runtime(
        InfoRuntime({"docker": _ok(json.dumps(docker_info))}),
        which=lambda name: f"/usr/bin/{name}" if name == "docker" else None,
    )

    assert found.runtime is None
    assert "docker 27.0 is rootless" in found.notes[1]
    assert "use Podman or rootful Docker" in found.notes[1]


def test_no_runtime_is_reported_with_reasons() -> None:
    found = detect_runtime(InfoRuntime({}), which=lambda name: None)

    assert found.runtime is None
    assert found.notes == ("podman is not installed.", "docker is not installed.")
