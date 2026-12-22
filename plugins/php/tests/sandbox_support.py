"""Shared helpers for the PHP plugin's sandbox tests.

Without a runtime or the pinned image the tests are skipped, unless
OPEN_APPRENTICE_REQUIRE_SANDBOX names the runtime, in which case a missing
one fails.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from open_apprentice.providers.process import ProcessRequest, SubprocessExecutor
from open_apprentice_php.adapter import PHP_SANDBOX_IMAGES

IMAGE = PHP_SANDBOX_IMAGES[0]
REQUIRED = {
    item.strip()
    for item in os.environ.get("OPEN_APPRENTICE_REQUIRE_SANDBOX", "").split(",")
    if item.strip()
}


def unavailable(name: str, reason: str) -> None:
    if name in REQUIRED:
        pytest.fail(f"{name} is required for the PHP sandbox tests: {reason}")
    pytest.skip(f"{name}: {reason}")


def control(executable: str, *arguments: str, timeout: int = 600) -> str:
    result = SubprocessExecutor().run(
        ProcessRequest(
            executable=executable,
            arguments=arguments,
            working_directory=Path.cwd(),
            timeout_seconds=timeout,
            output_limit_bytes=1 << 20,
        )
    )
    assert result.exit_code == 0, result.standard_error
    return result.standard_output
