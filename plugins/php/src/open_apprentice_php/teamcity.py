"""Summarize PHPUnit's TeamCity output (FEATURE-044).

PHPUnit prints TeamCity service messages beside its normal output, one per
line, as tests run, so a run stopped by the timeout still shows what
finished. The status comes only from those lines (ARCH-004): a stream that
ends inside a suite is refused unless the sandbox's timeout marker follows.
"""

from __future__ import annotations

import re

from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.contract import TestOutcome, TestRunSummary

# Printed by the test command's wrapper when `timeout` stops PHPUnit.
TIMED_OUT_MARKER = "##open-apprentice[timedOut]"
NO_TESTS_LINE = "No tests executed!"

_MESSAGE = re.compile(r"^##teamcity\[(\w+)((?:\s+\w+='(?:[^'|]|\|.)*')*)\s*\]\s*$")
_ATTRIBUTE = re.compile(r"(\w+)='((?:[^'|]|\|.)*)'")
_ESCAPE = re.compile(r"\|(0x[0-9a-fA-F]{4}|.)")
_ESCAPES = {"'": "'", "n": "\n", "r": "\r", "|": "|", "[": "[", "]": "]"}
_DIAGNOSTIC_LIMIT = 4000
_KEPT_LINES = 40


def summarize_teamcity(output: str) -> TestRunSummary:
    """Summarize one complete PHPUnit run, or refuse output that is not one."""
    depth = 0
    suites_started = 0
    tests_started = 0
    classes: list[str] = []
    failed: list[str] = []
    failures: list[str] = []
    other_lines: list[str] = []
    locations: dict[str, str] = {}
    suites: list[str] = []
    timed_out = False
    # Lines end at LF only: splitlines() would also split at characters such
    # as U+2028 inside a message, losing the testFailed event they belong to.
    for line in output.split("\n"):
        stripped = line.strip()
        if stripped == TIMED_OUT_MARKER:
            timed_out = True
            continue
        match = _MESSAGE.match(stripped)
        if match is None:
            if stripped:
                other_lines.append(stripped)
            continue
        name, attributes = match.group(1), _attributes(match.group(2))
        if name == "testSuiteStarted":
            depth += 1
            suites_started += 1
            suite = attributes.get("name", "")
            suites.append(suite)
            location = _location(attributes)
            if location is not None and "::" not in location:
                classes.append(location)
        elif name == "testSuiteFinished":
            depth -= 1
            if suites:
                suites.pop()
        elif name == "testStarted":
            tests_started += 1
            test = attributes.get("name", "")
            location = _location(attributes)
            suite = suites[-1] if suites else ""
            locations[test] = location or f"{suite}::{test}"
        elif name == "testFailed":
            test = attributes.get("name", "")
            suite = suites[-1] if suites else ""
            failed.append(locations.get(test, f"{suite}::{test}"))
            message = attributes.get("message", "")
            details = attributes.get("details", "").strip()
            failures.append(
                f"{failed[-1]}: {message}" + (f"\n{details}" if details else "")
            )
    packages = tuple(dict.fromkeys(classes))
    if timed_out:
        return _summary(
            TestOutcome.TIMED_OUT,
            packages,
            (),
            "PHPUnit was stopped by the test timeout.",
            other_lines,
            timed_out=True,
        )
    if suites_started == 0:
        if NO_TESTS_LINE in other_lines:
            return _summary(TestOutcome.NOT_RUN, (), (), NO_TESTS_LINE, [])
        raise InvalidInputError(
            "PHPUnit printed no TeamCity test results. " + _tail(other_lines)
        )
    if depth != 0:
        raise InvalidInputError(
            "PHPUnit's output ended before its test suites finished. "
            + _tail(other_lines)
        )
    if tests_started == 0:
        return _summary(TestOutcome.NOT_RUN, packages, (), NO_TESTS_LINE, [])
    if failed:
        return _summary(
            TestOutcome.FAILED,
            packages,
            tuple(failed),
            "\n\n".join(failures),
            [],
        )
    return _summary(TestOutcome.PASSED, packages, (), "", [])


def _summary(
    status: TestOutcome,
    packages: tuple[str, ...],
    failed: tuple[str, ...],
    diagnostics: str,
    other_lines: list[str],
    *,
    timed_out: bool = False,
) -> TestRunSummary:
    text = diagnostics
    if other_lines:
        text = f"{text} {_tail(other_lines)}".strip()
    return TestRunSummary(
        status=status,
        exit_status=None,
        timed_out=timed_out,
        packages=packages,
        failed_tests=failed,
        # TeamCity lines carry no timestamp; the runner records the time.
        occurred_at=None,
        diagnostics=text[:_DIAGNOSTIC_LIMIT],
    )


def _attributes(text: str) -> dict[str, str]:
    return {key: _unescape(value) for key, value in _ATTRIBUTE.findall(text)}


def _unescape(value: str) -> str:
    def replace(match: re.Match[str]) -> str:
        code = match.group(1)
        if code.startswith("0x") and len(code) == 6:
            return chr(int(code[2:], 16))
        return _ESCAPES.get(code, code)

    return _ESCAPE.sub(replace, value)


def _location(attributes: dict[str, str]) -> str | None:
    """The PHP name after the file in a php_qn:// hint, such as Tests\\X::test."""
    hint = attributes.get("locationHint", "")
    if not hint.startswith("php_qn://") or "::" not in hint:
        return None
    return hint.split("::", 1)[1].lstrip("\\")


def _tail(lines: list[str]) -> str:
    return "\n".join(lines[-_KEPT_LINES:])
