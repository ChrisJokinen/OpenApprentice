"""Run the PHP knowledge examples and compare their output (FEATURE-046).

Each example is a complete PHP file whose trailing ``// Output:`` comment
states exactly what it prints. One sandbox run executes every example with
the php CLI. Diagnostics are compared without their file path and line
number, so an expected output reads ``Warning: Undefined variable $x``.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import KnowledgeExample
from open_apprentice.language_intelligence.contract import (
    TestExecutionPlan,
    TestOutcome,
    TestRunSummary,
)
from open_apprentice_php.adapter import PHP_SANDBOX_IMAGES

MARKER = "@@openapprentice-example"
END = "@@openapprentice-end"
OUTPUT_LINE = "// Output:"


def runner_script(php_options: str = "") -> str:
    """The runner script; php_options, such as "-d xdebug.mode=develop", go first.

    It runs from /work. Every example runs even if an earlier one fails, and the
    script exits 0 once all have run: the comparison decides the result.
    """
    if php_options:
        php_options += " "
    return f"""\
set -u
for file in examples/*.php; do
    name=$(basename "$file" .php)
    php {php_options}-d display_errors=1 -d log_errors=0 -d html_errors=0 \\
        -d error_reporting=-1 "$file" > /tmp/out 2>&1
    code=$?
    printf '%s %s %s\\n' '{MARKER}' "$name" "$code"
    cat /tmp/out
    printf '\\n%s\\n' '{END}'
done
"""


RUNNER = runner_script()

_DIAGNOSTIC = re.compile(
    r"^((?:PHP )?(?:Fatal error|Warning|Notice|Deprecated): .*) in \S+ on line \d+$"
)


def expected_output(code: str) -> str:
    """The output an example's trailing ``// Output:`` block states."""
    lines = code.rstrip("\n").split("\n")
    try:
        start = len(lines) - 1 - lines[::-1].index(OUTPUT_LINE)
    except ValueError:
        raise ValueError("the example has no // Output: line") from None
    block = lines[start + 1 :]
    if not block:
        raise ValueError("the // Output: block is empty")
    stated = []
    for line in block:
        if line == "//":
            stated.append("")
        elif line.startswith("// "):
            stated.append(line[3:])
        else:
            raise ValueError(f"line after // Output: is not a comment: {line!r}")
    return "\n".join(stated)


def normalize(output: str) -> str:
    """Output as compared: diagnostics without location, trailing whitespace trimmed."""
    lines = [line.rstrip() for line in output.split("\n")]
    kept: list[str] = []
    for line in lines:
        match = _DIAGNOSTIC.match(line)
        if match:
            if kept and kept[-1] == "":
                kept.pop()  # PHP prints a blank line before a diagnostic
            kept.append(match.group(1))
        else:
            kept.append(line)
    return "\n".join(kept).rstrip("\n")


def parse_runs(output: str) -> dict[str, tuple[int, str]]:
    """Each example's exit code and output, from the runner's stream."""
    runs: dict[str, tuple[int, str]] = {}
    rest = output
    while rest.strip():
        header, newline, rest = rest.partition("\n")
        parts = header.split(" ")
        if not newline or len(parts) != 3 or parts[0] != MARKER:
            raise InvalidInputError(f"unexpected runner output: {header!r}")
        body, found, rest = rest.partition(f"\n{END}\n")
        if not found:
            raise InvalidInputError(f"example {parts[1]} has no end line")
        try:
            code = int(parts[2])
        except ValueError:
            raise InvalidInputError(f"bad exit code in {header!r}") from None
        runs[parts[1]] = (code, body)
    return runs


def summarize_examples(
    expected: Mapping[str, str],
) -> Callable[[str], TestRunSummary]:
    """A summarizer comparing each example's output with its stated output."""

    def summarize(output: str) -> TestRunSummary:
        runs = parse_runs(output)
        failed: list[str] = []
        notes: list[str] = []
        for name in sorted(set(expected) | set(runs)):
            if name not in runs:
                failed.append(name)
                notes.append(f"{name}: did not run")
                continue
            if name not in expected:
                failed.append(name)
                notes.append(f"{name}: ran but is not an expected example")
                continue
            code, body = runs[name]
            want, got = normalize(expected[name]), normalize(body)
            if code != 0 or want != got:
                failed.append(name)
                diff = "\n".join(
                    difflib.unified_diff(
                        want.split("\n"),
                        got.split("\n"),
                        "expected",
                        "printed",
                        lineterm="",
                    )
                )
                notes.append(f"{name}: exit {code}\n{diff}")
        return TestRunSummary(
            status=TestOutcome.FAILED if failed else TestOutcome.PASSED,
            exit_status=None,
            timed_out=False,
            packages=tuple(sorted(runs)),
            failed_tests=tuple(failed),
            occurred_at=None,
            diagnostics="\n\n".join(notes),
        )

    return summarize


def write_examples(root: Path, examples: Iterable[KnowledgeExample]) -> dict[str, str]:
    """Write each example to root/examples/<entity>.php; return expected outputs."""
    directory = root / "examples"
    directory.mkdir(parents=True, exist_ok=True)
    expected: dict[str, str] = {}
    for example in examples:
        (directory / f"{example.related_entity}.php").write_text(
            example.code, encoding="utf-8"
        )
        expected[example.related_entity] = expected_output(example.code)
    return expected


def examples_plan() -> TestExecutionPlan:
    """Run every written example with the php CLI in the pinned image."""
    return TestExecutionPlan(
        method="php examples",
        image=PHP_SANDBOX_IMAGES[0],
        test_command=("sh", "-c", RUNNER),
        test_environment={"HOME": "/tmp"},
    )
