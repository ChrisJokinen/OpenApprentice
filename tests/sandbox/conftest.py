"""Shared fixture for the sandbox tests: a real runtime with the pinned image.

Without a runtime or the image the tests are skipped, unless
OPEN_APPRENTICE_REQUIRE_SANDBOX names the runtimes that must be tested (for
example "docker,podman"), in which case a missing one fails.
OPEN_APPRENTICE_SANDBOX_TEMP sets where disposable copies are made.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from open_apprentice.language_intelligence.go import GoLanguageAdapter
from open_apprentice.providers.process import ProcessRequest, SubprocessExecutor
from open_apprentice.sandbox import (
    DEFAULT_LIMITS,
    ContainerSandbox,
    SandboxLimits,
    detect_runtime,
)
from open_apprentice.sandbox.runner import LABEL_KEY

ADAPTER = GoLanguageAdapter()
REQUIRED = {
    item.strip()
    for item in os.environ.get("OPEN_APPRENTICE_REQUIRE_SANDBOX", "").split(",")
    if item.strip()
}


def _unavailable(name: str, reason: str) -> None:
    if name in REQUIRED:
        pytest.fail(f"{name} is required for the sandbox guarantee tests: {reason}")
    pytest.skip(f"{name}: {reason}")


@pytest.fixture(params=["docker", "podman"])
def sandbox_factory(request: pytest.FixtureRequest, tmp_path: Path):  # type: ignore[no-untyped-def]
    name = request.param
    found = detect_runtime(
        which=lambda item: shutil.which(item) if item == name else None
    )
    if found.runtime is None:
        _unavailable(name, "; ".join(n for n in found.notes if n.startswith(name)))
    runtime = found.runtime
    temp_root = Path(
        os.environ.get("OPEN_APPRENTICE_SANDBOX_TEMP", tmp_path / "copies")
    )
    temp_root.mkdir(parents=True, exist_ok=True)
    before = set(temp_root.iterdir())

    def make(limits: SandboxLimits = DEFAULT_LIMITS) -> ContainerSandbox:
        return ContainerSandbox(runtime, limits=limits, temp_root=temp_root)

    if not make().image_present(ADAPTER.sandbox_images()[0]):
        _unavailable(name, "the pinned golang image is not present")
    yield make
    # Cleanup is confirmed by every run; check nothing else was left behind.
    assert set(temp_root.iterdir()) == before
    listed = SubprocessExecutor().run(
        ProcessRequest(
            executable=runtime.executable,
            arguments=("ps", "--all", "--quiet", "--filter", f"label={LABEL_KEY}"),
            working_directory=Path.cwd(),
            timeout_seconds=30,
            output_limit_bytes=65_536,
        )
    )
    assert listed.exit_code == 0
    assert listed.standard_output.strip() == ""
