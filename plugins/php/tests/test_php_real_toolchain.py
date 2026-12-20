"""Discovery against a real php (FEATURE-042 AC-7).

Skipped without php on PATH, unless OPEN_APPRENTICE_REQUIRE_PHP=1, as in CI,
where a missing php fails instead.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

import pytest

from open_apprentice.language_intelligence.models import ToolStatus, VerificationStatus
from open_apprentice_php.adapter import PhpLanguageAdapter


@pytest.fixture
def real_php() -> str:
    found = shutil.which("php")
    if found is None:
        if os.environ.get("OPEN_APPRENTICE_REQUIRE_PHP") == "1":
            pytest.fail("php is required on PATH (OPEN_APPRENTICE_REQUIRE_PHP=1).")
        pytest.skip("php is not installed")
    return found


def test_real_php_is_inspected(real_php: str, tmp_path: Path) -> None:
    (tmp_path / "composer.json").write_text(
        json.dumps({"require": {"php": ">=5.6"}}), encoding="utf-8"
    )

    inspection = PhpLanguageAdapter().discover(tmp_path)
    tools = {tool.tool_id: tool for tool in inspection.toolchains}

    assert inspection.installed_version is not None
    assert re.fullmatch(r"\d+\.\d+\.\d+", inspection.installed_version)
    assert tools["php"].status == ToolStatus.AVAILABLE
    assert tools["php"].executable_path == real_php
    # Distribution builds add a suffix, such as 8.1.2-1ubuntu2.19.
    assert str(inspection.environment["PHP_VERSION"]).startswith(
        inspection.installed_version
    )
    assert inspection.environment["PHP_INT_SIZE"] in {"4", "8"}
    (verification,) = inspection.behavioral_verifications
    assert verification.status == VerificationStatus.PASSED, verification.output
    assert inspection.conflicts == ()
    if shutil.which("composer"):
        assert tools["composer"].status == ToolStatus.AVAILABLE, tools["composer"]
