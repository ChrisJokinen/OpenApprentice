"""PHPUnit TeamCity output is summarized from real captured runs (FEATURE-044)."""

from __future__ import annotations

from pathlib import Path

import pytest

from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.contract import TestOutcome
from open_apprentice_php.teamcity import TIMED_OUT_MARKER, summarize_teamcity

FIXTURES = Path(__file__).parent / "fixtures" / "teamcity"


def _fixture(name: str) -> str:
    return (FIXTURES / f"{name}.txt").read_text(encoding="utf-8")


def test_passing_run_is_passed() -> None:
    summary = summarize_teamcity(_fixture("passed"))

    assert summary.status == TestOutcome.PASSED
    assert summary.failed_tests == ()
    assert summary.packages == ("Tests\\PassingTest",)
    assert summary.exit_status is None
    assert summary.occurred_at is None
    assert not summary.timed_out


def test_failing_run_names_the_failed_test_and_its_message() -> None:
    summary = summarize_teamcity(_fixture("failed"))

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("Tests\\FailingTest::testFails",)
    assert "Failed asserting that two strings are identical." in summary.diagnostics


def test_an_error_is_a_failed_test() -> None:
    summary = summarize_teamcity(_fixture("errored"))

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("Tests\\ErroringTest::testThrows",)
    assert "RuntimeException: boom" in summary.diagnostics


def test_a_failing_data_set_is_named() -> None:
    summary = summarize_teamcity(_fixture("data_provider"))

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("Tests\\ProviderTest::testSame with data set #1",)
    assert summary.packages == ("Tests\\ProviderTest",)


def test_skipped_tests_are_not_failures() -> None:
    summary = summarize_teamcity(_fixture("skipped"))

    assert summary.status == TestOutcome.PASSED
    assert summary.failed_tests == ()


def test_a_whole_suite_lists_every_class_and_failure() -> None:
    summary = summarize_teamcity(_fixture("whole_suite"))

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == (
        "Tests\\ErroringTest::testThrows",
        "Tests\\FailingTest::testFails",
        "Tests\\ProviderTest::testSame with data set #1",
    )
    assert summary.packages == (
        "Tests\\ErroringTest",
        "Tests\\FailingTest",
        "Tests\\PassingTest",
        "Tests\\ProviderTest",
        "Tests\\SkippedTest",
    )


def test_no_tests_is_not_run() -> None:
    summary = summarize_teamcity(_fixture("no_tests"))

    assert summary.status == TestOutcome.NOT_RUN
    assert summary.failed_tests == ()


def test_a_run_stopped_by_the_timeout_is_timed_out() -> None:
    lines = _fixture("failed").splitlines()
    started = next(i for i, line in enumerate(lines) if "testStarted" in line)
    output = "\n".join([*lines[: started + 2], TIMED_OUT_MARKER, ""])

    summary = summarize_teamcity(output)

    assert summary.status == TestOutcome.TIMED_OUT
    assert summary.timed_out
    assert summary.failed_tests == ()


def test_a_premature_exit_is_refused() -> None:
    with pytest.raises(InvalidInputError, match="ended before"):
        summarize_teamcity(_fixture("premature_exit"))


@pytest.mark.parametrize(
    "output", ["", "Fatal error: Uncaught Error\n", "OK (2 tests, 2 assertions)\n"]
)
def test_output_without_a_result_is_refused(output: str) -> None:
    with pytest.raises(InvalidInputError):
        summarize_teamcity(output)


def test_teamcity_escapes_are_decoded() -> None:
    output = (
        "##teamcity[testCount count='1' flowId='1']\n"
        "##teamcity[testSuiteStarted name='T' flowId='1']\n"
        "##teamcity[testStarted name='it|'s |[x|] a||b' flowId='1']\n"
        "##teamcity[testFailed name='it|'s |[x|] a||b' message='line|nnext"
        " |0x00e9' flowId='1']\n"
        "##teamcity[testFinished name='it|'s |[x|] a||b' flowId='1']\n"
        "##teamcity[testSuiteFinished name='T' flowId='1']\n"
    )

    summary = summarize_teamcity(output)

    assert summary.failed_tests == ("T::it's [x] a|b",)
    assert "line\nnext é" in summary.diagnostics


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\x85", "\x0c", "\x1e"])
def test_a_unicode_line_separator_in_a_message_keeps_the_failure(
    separator: str,
) -> None:
    output = _fixture("failed").replace("identical.", f"identical.{separator}more")

    summary = summarize_teamcity(output)

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("Tests\\FailingTest::testFails",)
