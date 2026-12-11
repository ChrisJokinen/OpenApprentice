"""Find a container runtime and whether it is rootless (ADR 0005, Q-031)."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from open_apprentice.providers.process import (
    ProcessExecutor,
    ProcessRequest,
    SubprocessExecutor,
)

# Podman first: it runs rootless by default.
RUNTIME_NAMES = ("podman", "docker")
_INFO_TIMEOUT_SECONDS = 20
_INFO_OUTPUT_LIMIT = 1_048_576
# Rootless Docker maps the host user to container root, so the sandbox's
# non-root user could not write its mounts or clean up after itself.
ROOTLESS_DOCKER_REFUSAL = (
    "Rootless Docker is not supported by the sandbox; use Podman or rootful Docker."
)


@dataclass(frozen=True)
class ContainerRuntime:
    name: str
    executable: str
    version: str
    rootless: bool

    def describe(self) -> str:
        mode = "rootless" if self.rootless else "rootful"
        return f"{self.name} {self.version} ({mode})"


@dataclass(frozen=True)
class RuntimeDetection:
    runtime: ContainerRuntime | None
    notes: tuple[str, ...]


def detect_runtime(
    executor: ProcessExecutor | None = None,
    which: Callable[[str], str | None] = shutil.which,
) -> RuntimeDetection:
    """The first usable runtime, with a note for each one that was not usable."""
    executor = executor or SubprocessExecutor()
    notes: list[str] = []
    for name in RUNTIME_NAMES:
        executable = which(name)
        if executable is None:
            notes.append(f"{name} is not installed.")
            continue
        try:
            result = executor.run(
                ProcessRequest(
                    executable=executable,
                    arguments=("info", "--format", "{{json .}}"),
                    working_directory=Path.cwd(),
                    timeout_seconds=_INFO_TIMEOUT_SECONDS,
                    output_limit_bytes=_INFO_OUTPUT_LIMIT,
                )
            )
        except OSError as exc:
            notes.append(f"{name} could not be started: {exc}.")
            continue
        if result.exit_code != 0 or result.timed_out:
            reason = (result.standard_error.strip().splitlines() or ["no output"])[0]
            notes.append(f"{name} is installed but not usable: {reason}")
            continue
        try:
            info = json.loads(result.standard_output)
        except json.JSONDecodeError:
            notes.append(f"{name} info output was not JSON.")
            continue
        if not isinstance(info, dict):
            notes.append(f"{name} info output was not an object.")
            continue
        version, rootless = _read_info(name, info)
        if name == "docker" and rootless:
            notes.append(f"docker {version} is rootless. {ROOTLESS_DOCKER_REFUSAL}")
            continue
        return RuntimeDetection(
            ContainerRuntime(name, executable, version, rootless), tuple(notes)
        )
    return RuntimeDetection(None, tuple(notes))


def _read_info(name: str, info: dict[str, object]) -> tuple[str, bool]:
    if name == "podman":
        host = info.get("host")
        security = host.get("security") if isinstance(host, dict) else None
        rootless = isinstance(security, dict) and security.get("rootless") is True
        version_block = info.get("version")
        version = (
            version_block.get("Version") if isinstance(version_block, dict) else None
        )
        return (version if isinstance(version, str) else "unknown"), rootless
    options = info.get("SecurityOptions")
    rootless = isinstance(options, list) and any(
        isinstance(item, str) and "name=rootless" in item for item in options
    )
    version = info.get("ServerVersion")
    return (version if isinstance(version, str) else "unknown"), rootless
