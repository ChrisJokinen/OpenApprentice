"""The PHP knowledge examples' output check, without a sandbox (FEATURE-046)."""

from __future__ import annotations

import pytest
from php_examples import (
    MARKER,
    expected_output,
    normalize,
    parse_runs,
    summarize_examples,
)

from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.contract import TestOutcome


def _stream(*runs: tuple[str, int, str]) -> str:
    return "".join(
        f"{MARKER} {name} {code}\n{output}\n@@openapprentice-end\n"
        for name, code, output in runs
    )


def test_expected_output_reads_trailing_block() -> None:
    code = "<?php\necho 'a', PHP_EOL;\n// Output:\n// a\n//\n// b\n"

    assert expected_output(code) == "a\n\nb"


def test_expected_output_refuses_missing_block() -> None:
    with pytest.raises(ValueError):
        expected_output("<?php\necho 'a';\n")


def test_expected_output_refuses_code_after_block() -> None:
    with pytest.raises(ValueError):
        expected_output("<?php\n// Output:\n// a\necho 1;\n")


def test_expected_output_refuses_empty_block() -> None:
    with pytest.raises(ValueError):
        expected_output("<?php\necho '';\n// Output:\n")


def test_normalize_strips_diagnostic_location() -> None:
    output = (
        "x\n\nWarning: Undefined variable $y in /work/examples/a.php on line 3\nz\n"
    )

    assert normalize(output) == "x\nWarning: Undefined variable $y\nz"


def test_normalize_keeps_unstated_diagnostic() -> None:
    assert normalize("1\nDeprecated: d in /w/a.php on line 2\n") != normalize("1")


def test_normalize_keeps_unstated_leading_blank_line() -> None:
    assert normalize("\nhello\n") != normalize("hello")


def test_normalize_trims_trailing_whitespace() -> None:
    assert normalize("hello  \n\n") == "hello"


def test_parse_runs_reads_each_example() -> None:
    runs = parse_runs(_stream(("a", 0, "one\ntwo"), ("b", 255, "")))

    assert runs == {"a": (0, "one\ntwo"), "b": (255, "")}


def test_parse_runs_refuses_malformed_stream() -> None:
    with pytest.raises(InvalidInputError):
        parse_runs(f"{MARKER} a 0\nno end line\n")


def test_summary_passes_when_all_match() -> None:
    summary = summarize_examples({"a": "one", "b": "two"})(
        _stream(("a", 0, "one"), ("b", 0, "two\n"))
    )

    assert summary.status == TestOutcome.PASSED
    assert summary.packages == ("a", "b")
    assert summary.failed_tests == ()


def test_summary_fails_on_mismatch() -> None:
    summary = summarize_examples({"a": "one"})(_stream(("a", 0, "uno")))

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("a",)
    assert "-one" in summary.diagnostics
    assert "+uno" in summary.diagnostics


def test_summary_fails_on_nonzero_exit() -> None:
    summary = summarize_examples({"a": "one"})(_stream(("a", 255, "one")))

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("a",)
    assert "255" in summary.diagnostics


def test_summary_fails_on_missing_example() -> None:
    summary = summarize_examples({"a": "one", "b": "two"})(_stream(("a", 0, "one")))

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("b",)
