"""The real-sandbox fixture shared by the PHP plugin's sandbox tests."""

from __future__ import annotations

import os
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from sandbox_support import IMAGE, control, unavailable

from open_apprentice.sandbox import ContainerSandbox, detect_runtime
from open_apprentice.sandbox.runner import LABEL_KEY


@pytest.fixture(params=["docker", "podman"])
def sandbox(
    request: pytest.FixtureRequest, tmp_path: Path
) -> Iterator[ContainerSandbox]:
    name = request.param
    found = detect_runtime(
        which=lambda item: shutil.which(item) if item == name else None
    )
    if found.runtime is None:
        unavailable(name, "; ".join(n for n in found.notes if n.startswith(name)))
    assert found.runtime is not None
    temp_root = Path(
        os.environ.get("OPEN_APPRENTICE_SANDBOX_TEMP", tmp_path / "copies")
    )
    temp_root.mkdir(parents=True, exist_ok=True)
    made = ContainerSandbox(found.runtime, temp_root=temp_root)
    if not made.image_present(IMAGE):
        unavailable(name, f"the pinned image {IMAGE.label} is not present")
    before = set(temp_root.iterdir())
    yield made
    assert set(temp_root.iterdir()) == before
    listed = control(
        found.runtime.executable,
        "ps",
        "--all",
        "--quiet",
        "--filter",
        f"label={LABEL_KEY}",
        timeout=30,
    )
    assert listed.strip() == ""
