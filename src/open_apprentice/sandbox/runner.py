"""Run a project's tests in a container, or unisolated by opt-in (ADR 0005).

Language-neutral: the language adapter supplies the image, commands,
environment, and output summary (Q-030). The guarantees each run relies on
are: no network for the test step; only the disposable project copy and the
dependency cache mounted, so the private record store and provider
credentials are never visible; only the plan's environment passed; the
Q-033 limits; and cleanup confirmed afterwards. Each is covered by the
guarantee tests (SECURITY-007); nothing here claims more.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
import tempfile
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.environment import utc_now
from open_apprentice.errors import ExternalCommandError, InvalidInputError
from open_apprentice.language_intelligence.contract import (
    SandboxImage,
    TestExecutionPlan,
    TestOutcome,
    TestRunSummary,
)
from open_apprentice.providers.process import (
    ProcessExecutor,
    ProcessRequest,
    ProcessResult,
    SubprocessExecutor,
)
from open_apprentice.sandbox.runtime import ROOTLESS_DOCKER_REFUSAL, ContainerRuntime

LABEL_KEY = "open-apprentice.sandbox"
WORK_MOUNT = "/work"
DEPS_MOUNT = "/deps"
# Left out of the disposable copy at every level (version control, private records).
EXCLUDED_FROM_COPY = (".git", ".apprentice")
_CONTROL_TIMEOUT_SECONDS = 30
_CONTROL_OUTPUT_LIMIT = 65_536
_PULL_TIMEOUT_SECONDS = 900
# `docker run` / `podman run` exit codes for failures of the runtime itself.
_RUNTIME_EXIT_CODES = {125, 126, 127}
_DIAGNOSTIC_LIMIT = 4000

Summarize = Callable[[str], TestRunSummary]


@dataclass(frozen=True)
class SandboxLimits:
    """Per-container limits (Q-033)."""

    cpus: int = 1
    memory_bytes: int = 1 << 30
    processes: int = 256
    wall_seconds: int = 120
    runner_timeout_seconds: int = 90
    output_limit_bytes: int = 4 * 1024 * 1024
    tmpfs_bytes: int = 512 << 20

    def describe(self) -> str:
        return (
            f"{self.cpus} CPU, {_size(self.memory_bytes)} memory without swap, "
            f"{self.processes} processes, {self.wall_seconds} s wall time"
        )


DEFAULT_LIMITS = SandboxLimits()


@dataclass(frozen=True)
class SandboxRun:
    """A finished run, ready to become a verification record."""

    status: VerificationStatus
    exit_status: int | None
    timed_out: bool
    resource_limited: bool
    summary: TestRunSummary | None
    diagnostics: str
    occurred_at: str
    isolation: str
    environment: str
    toolchain_version: str
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class _Step:
    result: ProcessResult
    oom_killed: bool


class ContainerSandbox:
    def __init__(
        self,
        runtime: ContainerRuntime,
        executor: ProcessExecutor | None = None,
        limits: SandboxLimits = DEFAULT_LIMITS,
        *,
        user: tuple[int, int] | None = None,
        temp_root: Path | None = None,
    ) -> None:
        self.runtime = runtime
        self.executor = executor or SubprocessExecutor()
        self.limits = limits
        self.user = user or (os.getuid(), os.getgid())
        self.temp_root = temp_root

    def image_present(self, image: SandboxImage) -> bool:
        result = self._control(("image", "inspect", image.pinned_reference))
        return result.exit_code == 0

    def pull(self, image: SandboxImage) -> None:
        result = self._control(
            ("pull", image.pinned_reference), timeout=_PULL_TIMEOUT_SECONDS
        )
        if result.exit_code != 0 or result.timed_out:
            raise ExternalCommandError(
                f"{self.runtime.name} could not pull {image.label}: "
                + _first_line(result.standard_error)
            )

    def container_arguments(
        self,
        *,
        name: str,
        label: str,
        image: SandboxImage,
        command: tuple[str, ...],
        environment: Mapping[str, str],
        work: Path,
        deps: Path,
        network: bool,
        work_writable: bool,
        deps_writable: bool,
    ) -> tuple[str, ...]:
        """The `run` arguments for one step; nothing else is mounted or passed."""
        for path in (work, deps):
            if "," in str(path):
                raise InvalidInputError(f"Sandbox path {path} must not contain ','.")
        uid, gid = self.user
        limits = self.limits
        arguments = [
            "run",
            "--pull",
            "never",
            "--name",
            name,
            "--label",
            label,
            "--cpus",
            str(limits.cpus),
            "--memory",
            f"{limits.memory_bytes}b",
            "--memory-swap",
            f"{limits.memory_bytes}b",
            "--pids-limit",
            str(limits.processes),
            "--read-only",
            "--tmpfs",
            f"/tmp:rw,exec,nosuid,nodev,size={limits.tmpfs_bytes}",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
        ]
        if self.runtime.name == "podman" and self.runtime.rootless:
            # Map the learner's uid into the container so the copy stays theirs.
            arguments += ["--userns", "keep-id"]
        arguments += ["--user", f"{uid}:{gid}"]
        if not network:
            arguments += ["--network", "none"]
        arguments += [
            "--mount",
            _bind(work, WORK_MOUNT, writable=work_writable),
            "--mount",
            _bind(deps, DEPS_MOUNT, writable=deps_writable),
            "--workdir",
            WORK_MOUNT,
        ]
        for key, value in sorted(environment.items()):
            arguments += ["--env", f"{key}={value}"]
        arguments += [image.pinned_reference, *command]
        return tuple(arguments)

    def run(
        self, plan: TestExecutionPlan, project_path: Path, summarize: Summarize
    ) -> SandboxRun:
        if self.runtime.name == "docker" and self.runtime.rootless:
            raise InvalidInputError(ROOTLESS_DOCKER_REFUSAL)
        if self.user[0] == 0:
            raise InvalidInputError(
                "The sandbox runs the tests as the invoking user, and that user is "
                "root; run apprentice as a regular user."
            )
        if not self.image_present(plan.image):
            raise InvalidInputError(
                f"The sandbox image {plan.image.label} is not present; pull it "
                "with `apprentice sandbox pull`."
            )
        run_id = uuid.uuid4().hex[:12]
        label = f"{LABEL_KEY}={run_id}"
        names: list[str] = []
        root = Path(
            tempfile.mkdtemp(prefix="open-apprentice-sandbox-", dir=self.temp_root)
        )
        try:
            work, deps = _disposable_copy(project_path, root)
            prepare_note: tuple[str, ...] = ()
            if plan.prepare_command is not None:
                name = f"open-apprentice-{run_id}-prepare"
                names.append(name)
                prepared = self._step(
                    name,
                    self.container_arguments(
                        name=name,
                        label=label,
                        image=plan.image,
                        command=plan.prepare_command,
                        environment=plan.prepare_environment,
                        work=work,
                        deps=deps,
                        network=True,
                        work_writable=False,
                        deps_writable=True,
                    ),
                )
                if prepared.result.exit_code != 0 or prepared.result.timed_out:
                    return self._finish(
                        plan,
                        status=VerificationStatus.INFRASTRUCTURE_FAILURE,
                        exit_status=prepared.result.exit_code,
                        diagnostics="Dependency preparation failed: "
                        + _output(prepared.result),
                    )
                prepare_note = (
                    "Dependencies were downloaded in a separate step with network; "
                    "the tests ran offline.",
                )
            name = f"open-apprentice-{run_id}-test"
            names.append(name)
            step = self._step(
                name,
                self.container_arguments(
                    name=name,
                    label=label,
                    image=plan.image,
                    command=plan.test_command,
                    environment=plan.test_environment,
                    work=work,
                    deps=deps,
                    network=False,
                    work_writable=True,
                    deps_writable=False,
                ),
            )
            return self._classify(plan, step, summarize, prepare_note)
        finally:
            self._clean_up(names, label, root)

    def _step(self, name: str, arguments: tuple[str, ...]) -> _Step:
        result = self.executor.run(
            ProcessRequest(
                executable=self.runtime.executable,
                arguments=arguments,
                working_directory=Path(tempfile.gettempdir()),
                timeout_seconds=self.limits.wall_seconds,
                output_limit_bytes=self.limits.output_limit_bytes,
            )
        )
        if result.timed_out or result.output_limit_exceeded:
            self._control(("kill", name))
        inspected = self._control(("inspect", "--format", "{{.State.OOMKilled}}", name))
        oom = inspected.exit_code == 0 and inspected.standard_output.strip() == "true"
        return _Step(result, oom)

    def _classify(
        self,
        plan: TestExecutionPlan,
        step: _Step,
        summarize: Summarize,
        notes: tuple[str, ...],
    ) -> SandboxRun:
        result = step.result
        exit_code = result.exit_code
        if result.timed_out:
            return self._finish(
                plan,
                status=VerificationStatus.TIMED_OUT,
                exit_status=None,
                timed_out=True,
                diagnostics=f"Stopped at the {self.limits.wall_seconds} s wall-time "
                "limit.",
                notes=notes,
            )
        if step.oom_killed or result.output_limit_exceeded:
            reason = (
                f"Stopped at the {_size(self.limits.memory_bytes)} memory limit."
                if step.oom_killed
                else f"Output exceeded {_size(self.limits.output_limit_bytes)}."
            )
            return self._finish(
                plan,
                status=VerificationStatus.RESOURCE_LIMITED,
                exit_status=exit_code,
                resource_limited=True,
                diagnostics=reason,
                notes=notes,
            )
        if exit_code in _RUNTIME_EXIT_CODES:
            return self._finish(
                plan,
                status=VerificationStatus.INFRASTRUCTURE_FAILURE,
                exit_status=exit_code,
                diagnostics=f"{self.runtime.name} could not run the container: "
                + _output(result),
                notes=notes,
            )
        return self._from_output(plan, result, summarize, notes)

    def _from_output(
        self,
        plan: TestExecutionPlan,
        result: ProcessResult,
        summarize: Summarize,
        notes: tuple[str, ...],
    ) -> SandboxRun:
        return _status_from_output(
            result,
            summarize,
            lambda **values: self._finish(plan, notes=notes, **values),
        )

    def _finish(
        self,
        plan: TestExecutionPlan,
        *,
        status: VerificationStatus,
        exit_status: int | None,
        diagnostics: str,
        timed_out: bool = False,
        resource_limited: bool = False,
        summary: TestRunSummary | None = None,
        notes: tuple[str, ...] = (),
    ) -> SandboxRun:
        uid, gid = self.user
        environment = (
            f"container: {self.runtime.describe()}; image {plan.image.label}; "
            f"network none for the tests; {self.limits.describe()}; read-only root "
            f"filesystem, all capabilities dropped, no-new-privileges, user "
            f"{uid}:{gid}; disposable copy of the project"
        )
        limitations = list(notes)
        if not self.runtime.rootless:
            limitations.append(
                f"{self.runtime.name} runs as root on the host (rootful); the "
                "container ran as a non-root user without capabilities."
            )
        return SandboxRun(
            status=status,
            exit_status=exit_status,
            timed_out=timed_out,
            resource_limited=resource_limited,
            summary=summary,
            diagnostics=diagnostics[:_DIAGNOSTIC_LIMIT],
            occurred_at=(summary.occurred_at if summary else None) or utc_now(),
            isolation="container",
            environment=environment,
            toolchain_version=plan.image.toolchain_version,
            limitations=tuple(limitations),
        )

    def _clean_up(self, names: list[str], label: str, root: Path) -> None:
        for name in names:
            self._control(("rm", "--force", name))
        _remove_tree(root)
        remaining = self._control(
            ("ps", "--all", "--quiet", "--filter", f"label={label}")
        )
        leftovers = remaining.standard_output.split()
        if remaining.exit_code != 0 or leftovers:
            raise ExternalCommandError(
                "Sandbox cleanup could not be confirmed: "
                + (
                    "container(s) " + ", ".join(leftovers) + " still exist"
                    if leftovers
                    else _first_line(remaining.standard_error)
                )
                + f". Remove them with `{self.runtime.name} rm --force`; nothing "
                "was recorded."
            )
        if root.exists():
            raise ExternalCommandError(
                f"Sandbox cleanup could not remove {root}; nothing was recorded."
            )

    def _control(
        self, arguments: tuple[str, ...], timeout: int = _CONTROL_TIMEOUT_SECONDS
    ) -> ProcessResult:
        return self.executor.run(
            ProcessRequest(
                executable=self.runtime.executable,
                arguments=arguments,
                working_directory=Path(tempfile.gettempdir()),
                timeout_seconds=timeout,
                output_limit_bytes=_CONTROL_OUTPUT_LIMIT,
            )
        )


class HostRunner:
    """The learner's opt-in unisolated run (ADR 0005): their own code only."""

    def __init__(
        self,
        executor: ProcessExecutor | None = None,
        limits: SandboxLimits = DEFAULT_LIMITS,
        *,
        temp_root: Path | None = None,
        which: Callable[[str], str | None] | None = None,
    ) -> None:
        self.executor = executor or SubprocessExecutor()
        self.limits = limits
        self.temp_root = temp_root
        self.which = which or shutil.which

    def run(
        self,
        plan: TestExecutionPlan,
        project_path: Path,
        summarize: Summarize,
        *,
        toolchain_version: str,
    ) -> SandboxRun:
        executable = self.which(plan.test_command[0])
        if executable is None:
            raise InvalidInputError(
                f"{plan.test_command[0]} is not on PATH, so the tests cannot run "
                "on this machine."
            )
        root = Path(
            tempfile.mkdtemp(prefix="open-apprentice-host-", dir=self.temp_root)
        )
        try:
            work, _ = _disposable_copy(project_path, root)
            result = self.executor.run(
                ProcessRequest(
                    executable=executable,
                    arguments=plan.test_command[1:],
                    working_directory=work,
                    timeout_seconds=self.limits.wall_seconds,
                    output_limit_bytes=self.limits.output_limit_bytes,
                    environment=dict(plan.host_environment),
                )
            )
        finally:
            _remove_tree(root)
        if root.exists():
            raise ExternalCommandError(
                f"Could not remove the disposable copy {root}; nothing was recorded."
            )

        def finish(
            *,
            status: VerificationStatus,
            exit_status: int | None,
            diagnostics: str,
            timed_out: bool = False,
            resource_limited: bool = False,
            summary: TestRunSummary | None = None,
        ) -> SandboxRun:
            return SandboxRun(
                status=status,
                exit_status=exit_status,
                timed_out=timed_out,
                resource_limited=resource_limited,
                summary=summary,
                diagnostics=diagnostics[:_DIAGNOSTIC_LIMIT],
                occurred_at=(summary.occurred_at if summary else None) or utc_now(),
                isolation="none",
                environment=(
                    "isolation: none; the learner's own machine at their request, "
                    f"{self.limits.wall_seconds} s wall time, disposable copy of "
                    "the project"
                ),
                toolchain_version=toolchain_version,
                limitations=(
                    "Unisolated by the learner's choice: the tests ran with network "
                    "access and the learner's own environment and files.",
                ),
            )

        if result.timed_out:
            return finish(
                status=VerificationStatus.TIMED_OUT,
                exit_status=None,
                timed_out=True,
                diagnostics=f"Stopped at the {self.limits.wall_seconds} s wall-time "
                "limit.",
            )
        if result.output_limit_exceeded:
            return finish(
                status=VerificationStatus.RESOURCE_LIMITED,
                exit_status=result.exit_code,
                resource_limited=True,
                diagnostics=f"Output exceeded {_size(self.limits.output_limit_bytes)}.",
            )
        return _status_from_output(result, summarize, finish)


class _Finisher(Protocol):
    def __call__(
        self,
        *,
        status: VerificationStatus,
        exit_status: int | None,
        diagnostics: str,
        timed_out: bool = False,
        resource_limited: bool = False,
        summary: TestRunSummary | None = None,
    ) -> SandboxRun: ...


def _status_from_output(
    result: ProcessResult, summarize: Summarize, finish: _Finisher
) -> SandboxRun:
    """Status from the runner's output, checked against its exit code (ARCH-004)."""
    exit_code = result.exit_code
    try:
        summary = summarize(result.standard_output)
    except InvalidInputError as exc:
        return finish(
            status=VerificationStatus.EXECUTION_FAILURE,
            exit_status=exit_code,
            diagnostics=f"The test runner produced no usable result ({exc}) "
            + _output(result),
        )
    expected_exit = {TestOutcome.PASSED: 0, TestOutcome.FAILED: 1}.get(summary.status)
    if expected_exit is not None and (exit_code == 0) != (expected_exit == 0):
        return finish(
            status=VerificationStatus.EXECUTION_FAILURE,
            exit_status=exit_code,
            diagnostics=f"The test runner exited {exit_code} but its output reports "
            f"{summary.status.value}; the result is not trusted. "
            + summary.diagnostics,
            summary=summary,
        )
    if summary.status == TestOutcome.TIMED_OUT:
        return finish(
            status=VerificationStatus.TIMED_OUT,
            exit_status=None,
            timed_out=True,
            diagnostics=summary.diagnostics,
            summary=summary,
        )
    return finish(
        status=VerificationStatus(summary.status.value),
        exit_status=exit_code if summary.status != TestOutcome.NOT_RUN else None,
        diagnostics=summary.diagnostics,
        summary=summary,
    )


def _disposable_copy(project_path: Path, root: Path) -> tuple[Path, Path]:
    """Copy the project and make a cache dir.

    Links are kept as links. .git and any .apprentice environment directory
    are left out at every level, so private records never enter the copy.
    """
    if not project_path.is_dir():
        raise InvalidInputError(f"Project directory {project_path} does not exist.")
    work = root / "work"
    shutil.copytree(
        project_path,
        work,
        symlinks=True,
        ignore=shutil.ignore_patterns(*EXCLUDED_FROM_COPY),
    )
    deps = root / "deps"
    deps.mkdir()
    return work, deps


def _remove_tree(root: Path) -> None:
    """Remove the copy, including read-only directories such as a module cache."""

    def make_writable(function: Callable[..., object], path: str, _: object) -> None:
        # Never follow a link: learner code may leave one pointing at a host
        # file, and chmod would change that file. rmtree does not descend
        # into links, so every parent here is a real directory in the copy.
        for target in (os.path.dirname(path), path):
            try:
                mode = os.lstat(target).st_mode
                if stat.S_ISDIR(mode):
                    os.chmod(target, mode | stat.S_IWUSR | stat.S_IXUSR)
            except OSError:
                pass
        function(path)

    if not root.exists():
        return
    if sys.version_info >= (3, 12):
        shutil.rmtree(root, onexc=make_writable)
    else:  # pragma: no cover - Python 3.11
        shutil.rmtree(root, onerror=make_writable)


def _bind(source: Path, target: str, *, writable: bool) -> str:
    value = f"type=bind,source={source},target={target}"
    return value if writable else value + ",readonly"


def _size(value: int) -> str:
    if value % (1 << 30) == 0:
        return f"{value >> 30} GiB"
    return f"{value >> 20} MiB"


def _first_line(text: str) -> str:
    return (text.strip().splitlines() or ["no output"])[0]


def _output(result: ProcessResult) -> str:
    return (result.standard_error or result.standard_output).strip()[:_DIAGNOSTIC_LIMIT]
