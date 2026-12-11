"""Derive a verification status from `go test -json` output (FEATURE-020, Q-027).

The status always comes from the events in the file, never from a value the
user types. Reading a file does not prove which code it tested or that the
run was not altered; callers record the run as learner-run and unsandboxed.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.errors import InvalidInputError

_TERMINAL = {"pass", "fail", "skip"}
_TIMEOUT_MARKER = "panic: test timed out"
_DIAGNOSTIC_LIMIT = 4000
_FRACTION = re.compile(r"(\.\d+)")


@dataclass(frozen=True)
class GoTestRun:
    status: VerificationStatus
    exit_status: int | None
    timed_out: bool
    packages: tuple[str, ...]
    failed_tests: tuple[str, ...]
    occurred_at: str | None
    diagnostics: str


def parse_go_test_json(text: str) -> GoTestRun:
    """Summarize a complete `go test -json` run, or refuse it."""
    package_results: dict[str, str] = {}
    seen_packages: set[str] = set()
    failed_tests: list[str] = []
    failure_output: list[str] = []
    timed_out = False
    latest: datetime | None = None
    latest_text: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InvalidInputError(
                f"Line {number} is not go test -json output; run "
                "`go test -json ./...` and pass its standard output."
            ) from exc
        if not isinstance(event, dict) or not isinstance(event.get("Action"), str):
            raise InvalidInputError(
                f"Line {number} is not go test -json output: expected an event "
                "object with an Action."
            )
        action = event["Action"]
        package = event.get("Package")
        test = event.get("Test")
        output = event.get("Output")
        stamp = event.get("Time")
        if isinstance(stamp, str):
            parsed = _parse_time(stamp)
            if parsed is not None and (latest is None or parsed > latest):
                latest, latest_text = parsed, stamp
        if isinstance(output, str):
            if _TIMEOUT_MARKER in output:
                timed_out = True
            if action == "build-output" or (
                isinstance(test, str) and action == "output"
            ):
                failure_output.append(output)
        if isinstance(package, str):
            seen_packages.add(package)
        if action not in _TERMINAL or not isinstance(package, str):
            continue
        if isinstance(test, str) and test:
            if action == "fail":
                failed_tests.append(f"{package}.{test}")
            continue
        if package in package_results:
            raise InvalidInputError(
                f"Package {package} has more than one result; pass the output "
                "of a single go test run."
            )
        package_results[package] = action
    if not package_results:
        raise InvalidInputError(
            "The file has no package result; pass the complete output of "
            "`go test -json ./...`."
        )
    unfinished = sorted(seen_packages - set(package_results))
    if unfinished:
        # A truncated run must not pass on the packages that did finish.
        raise InvalidInputError(
            "The run looks incomplete: no package result for "
            + ", ".join(unfinished)
            + ". Pass the complete output of `go test -json ./...`."
        )

    results = set(package_results.values())
    if timed_out and "fail" in results:
        status, exit_status = VerificationStatus.TIMED_OUT, 1
    elif "fail" in results:
        status, exit_status = VerificationStatus.FAILED, 1
    elif "pass" in results:
        status, exit_status = VerificationStatus.PASSED, 0
    else:
        status, exit_status = VerificationStatus.NOT_RUN, None
    return GoTestRun(
        status=status,
        exit_status=exit_status,
        timed_out=status == VerificationStatus.TIMED_OUT,
        packages=tuple(sorted(package_results)),
        failed_tests=tuple(failed_tests),
        occurred_at=_iso_utc(latest) if latest is not None else latest_text,
        diagnostics=_diagnostics(package_results, failed_tests, failure_output, status),
    )


def _diagnostics(
    package_results: dict[str, str],
    failed_tests: list[str],
    failure_output: list[str],
    status: VerificationStatus,
) -> str:
    counts = {
        action: sum(1 for value in package_results.values() if value == action)
        for action in ("pass", "fail", "skip")
    }
    summary = (
        f"{counts['pass']} package(s) passed, {counts['fail']} failed, "
        f"{counts['skip']} without tests."
    )
    if failed_tests:
        summary += " Failing tests: " + ", ".join(failed_tests) + "."
    if status in {VerificationStatus.FAILED, VerificationStatus.TIMED_OUT}:
        detail = "".join(failure_output).strip()
        if detail:
            summary += "\n" + detail
    return summary[:_DIAGNOSTIC_LIMIT]


def _parse_time(value: str) -> datetime | None:
    # go test reports nanoseconds; datetime keeps at most microseconds.
    trimmed = _FRACTION.sub(lambda match: match.group(1)[:7], value)
    try:
        return datetime.fromisoformat(trimmed.replace("Z", "+00:00"))
    except ValueError:
        return None


def _iso_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
