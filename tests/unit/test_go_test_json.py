"""Deriving a verification status from `go test -json` output (FEATURE-020 AC-5)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from open_apprentice.assessment.gotest import parse_go_test_json
from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.errors import InvalidInputError

T0 = "2026-12-11T10:00:00.000000Z"
T1 = "2026-12-11T10:00:01.500000Z"


def _lines(*events: dict[str, object]) -> str:
    return "".join(json.dumps(event) + "\n" for event in events)


def _test(package: str, name: str, action: str) -> list[dict[str, object]]:
    return [
        {"Time": T0, "Action": "run", "Package": package, "Test": name},
        {"Time": T0, "Action": action, "Package": package, "Test": name},
    ]


def test_every_package_passing_is_passed() -> None:
    run = parse_go_test_json(
        _lines(
            {"Time": T0, "Action": "start", "Package": "example.com/a"},
            *_test("example.com/a", "TestOne", "pass"),
            {"Time": T1, "Action": "pass", "Package": "example.com/a", "Elapsed": 1},
            {
                "Time": T1,
                "Action": "skip",
                "Package": "example.com/a/doc",
                "Output": "?   \texample.com/a/doc\t[no test files]\n",
            },
        )
    )

    assert run.status == VerificationStatus.PASSED
    assert run.exit_status == 0
    assert run.packages == ("example.com/a", "example.com/a/doc")
    assert run.failed_tests == ()
    assert run.occurred_at == "2026-12-11T10:00:01.500000Z"
    assert not run.timed_out


def test_a_failing_test_is_failed_and_named() -> None:
    run = parse_go_test_json(
        _lines(
            *_test("example.com/a", "TestOne", "pass"),
            *_test("example.com/a", "TestTwo", "fail"),
            {"Time": T1, "Action": "fail", "Package": "example.com/a"},
        )
    )

    assert run.status == VerificationStatus.FAILED
    assert run.exit_status == 1
    assert run.failed_tests == ("example.com/a.TestTwo",)
    assert "TestTwo" in run.diagnostics


def test_a_build_failure_is_failed() -> None:
    run = parse_go_test_json(
        _lines(
            {
                "Action": "build-output",
                "ImportPath": "example.com/a [example.com/a.test]",
                "Output": "./a.go:3:1: syntax error\n",
            },
            {
                "Action": "build-fail",
                "ImportPath": "example.com/a [example.com/a.test]",
            },
            {
                "Time": T1,
                "Action": "fail",
                "Package": "example.com/a",
                "FailedBuild": "example.com/a [example.com/a.test]",
            },
        )
    )

    assert run.status == VerificationStatus.FAILED
    assert "syntax error" in run.diagnostics


def test_a_test_timeout_is_timed_out() -> None:
    run = parse_go_test_json(
        _lines(
            {
                "Time": T0,
                "Action": "run",
                "Package": "example.com/a",
                "Test": "TestSlow",
            },
            {
                "Time": T1,
                "Action": "output",
                "Package": "example.com/a",
                "Test": "TestSlow",
                "Output": "panic: test timed out after 10m0s\n",
            },
            {"Time": T1, "Action": "fail", "Package": "example.com/a"},
        )
    )

    assert run.status == VerificationStatus.TIMED_OUT
    assert run.timed_out


def test_only_packages_without_tests_is_not_run() -> None:
    run = parse_go_test_json(
        _lines({"Time": T0, "Action": "skip", "Package": "example.com/a"})
    )

    assert run.status == VerificationStatus.NOT_RUN
    assert run.exit_status is None


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "no package result"),
        ("ok  \texample.com/a\t0.002s\n", "not go test -json output"),
        (_lines({"Action": "run", "Package": "p", "Test": "T"}), "no package result"),
        ("[1, 2]\n", "not go test -json output"),
        (_lines({"Action": "pass", "Package": "p"}) * 2, "more than one result"),
    ],
    ids=["empty", "plain-output", "no-package-result", "not-an-event", "duplicate"],
)
def test_output_that_is_not_a_complete_go_test_json_run_is_refused(
    text: str, message: str
) -> None:
    with pytest.raises(InvalidInputError, match=message):
        parse_go_test_json(text)


FIXTURES = Path(__file__).parent / "fixtures" / "go_test_json"


@pytest.mark.parametrize(
    ("name", "status"),
    [
        ("pass", VerificationStatus.PASSED),
        ("fail", VerificationStatus.FAILED),
        ("broken", VerificationStatus.FAILED),
    ],
)
def test_real_go1_27_output(name: str, status: VerificationStatus) -> None:
    # Captured from go1.27.5 (`go test -json ./...`), times converted to UTC.
    run = parse_go_test_json((FIXTURES / f"{name}.jsonl").read_text(encoding="utf-8"))

    assert run.status == status
    assert run.packages == ("example.com/grading",)
    if name == "fail":
        assert run.failed_tests == ("example.com/grading.TestLetter",)
    if name == "broken":
        assert "syntax error" in run.diagnostics


def test_a_package_without_a_result_is_refused_even_if_another_passed() -> None:
    # A truncated multi-package run must not be recorded as passed.
    text = _lines(
        *_test("example.com/a", "TestOne", "pass"),
        {"Time": T1, "Action": "pass", "Package": "example.com/a"},
        *_test("example.com/b", "TestTwo", "fail"),
    )

    with pytest.raises(InvalidInputError, match="example.com/b"):
        parse_go_test_json(text)
