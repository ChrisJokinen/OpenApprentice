"""phpdbg, bundled in the pinned image, stops at a breakpoint (FEATURE-057).

The observation behind tool-phpdbg: a command file sets a breakpoint, runs the
script, evaluates a local variable at the breakpoint, and continues, all
without a terminal, in the pinned PHP 8.5.14 image.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.language_intelligence.contract import (
    TestExecutionPlan,
    TestOutcome,
    TestRunSummary,
)
from open_apprentice.sandbox import ContainerSandbox
from open_apprentice_php.adapter import PHP_SANDBOX_IMAGES

pytestmark = pytest.mark.sandbox

SCRIPT = """<?php
function double(int $x): int {
    $y = $x * 2;
    return $y;
}
echo double(21), "\\n";
"""
COMMANDS = """set colors off
break /work/script.php:4
run
ev $y
continue
quit
"""


def test_phpdbg_breakpoint_session(sandbox: ContainerSandbox, tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "script.php").write_text(SCRIPT, encoding="utf-8")
    (project / "commands").write_text(COMMANDS, encoding="utf-8")
    seen: list[str] = []

    def summarize(output: str) -> TestRunSummary:
        seen.append(output)
        return TestRunSummary(
            status=TestOutcome.PASSED,
            exit_status=None,
            timed_out=False,
            packages=("phpdbg",),
            failed_tests=(),
            occurred_at=None,
            diagnostics="",
        )

    plan = TestExecutionPlan(
        method="phpdbg",
        image=PHP_SANDBOX_IMAGES[0],
        test_command=("sh", "-c", "phpdbg -q -e script.php < commands 2>&1"),
        test_environment={"HOME": "/tmp"},
    )
    run = sandbox.run(plan, project, summarize)

    assert run.status == VerificationStatus.PASSED, run.diagnostics
    # The first prompt is printed before "set colors off" takes effect.
    output = re.sub(r"\x1b\[[0-9;]*m", "", seen[0])
    assert "[Breakpoint #0 added at /work/script.php:4]" in output
    # Execution stops before line 4 runs, with $y already assigned.
    assert "[Breakpoint #0 at /work/script.php:4, hits: 1]\n>00004:" in output
    # "ev $y" prints 42 at the breakpoint; after "continue" the script's own
    # echo prints 42 and the script ends.
    assert "prompt> 42\nprompt> 42\n[Script ended normally]" in output, output
