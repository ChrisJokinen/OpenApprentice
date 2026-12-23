"""The PHP api signature check, without a sandbox (FEATURE-047)."""

from __future__ import annotations

from pathlib import Path

import pytest
from php_signatures import (
    END,
    MARKER,
    parse_signatures,
    summarize_signatures,
    write_names,
)

from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.contract import TestOutcome


def _stream(*lines: tuple[str, str], end: bool = True) -> str:
    body = "".join(f"{MARKER} {name}\t{signature}\n" for name, signature in lines)
    return body + (f"{END}\n" if end else "")


def test_parse_reads_each_signature() -> None:
    output = _stream(("strpos", "strpos(string $h): int"), ("PDO", "class PDO"))

    assert parse_signatures(output) == {
        "strpos": "strpos(string $h): int",
        "PDO": "class PDO",
    }


def test_parse_refuses_other_lines() -> None:
    with pytest.raises(InvalidInputError):
        parse_signatures("Warning: something\n" + _stream(("a", "a(): int")))


def test_parse_refuses_missing_end_line() -> None:
    with pytest.raises(InvalidInputError):
        parse_signatures(_stream(("a", "a(): int"), end=False))


def test_summarize_passes_when_all_equal() -> None:
    summary = summarize_signatures({"a": "a(): int"})(_stream(("a", "a(): int")))

    assert summary.status == TestOutcome.PASSED
    assert summary.packages == ("a",)


def test_summarize_fails_on_mismatch() -> None:
    summary = summarize_signatures({"a": "a(): int"})(_stream(("a", "a(): bool")))

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("a",)
    assert "want a(): int, got a(): bool" in summary.diagnostics


def test_summarize_fails_on_missing_name() -> None:
    summary = summarize_signatures({"a": "a(): int", "b": "b(): int"})(
        _stream(("a", "a(): int"))
    )

    assert summary.status == TestOutcome.FAILED
    assert summary.failed_tests == ("b",)


def test_summarize_fails_on_member_missing_in_image() -> None:
    summary = summarize_signatures({"a": "a(): int"})(_stream(("a", "<missing>")))

    assert summary.status == TestOutcome.FAILED


def test_summarize_fails_without_end_line() -> None:
    summary = summarize_signatures({"a": "a(): int"})(
        _stream(("a", "a(): int"), end=False)
    )

    assert summary.status == TestOutcome.FAILED


def test_write_names_escapes_namespaced_names(tmp_path: Path) -> None:
    write_names(tmp_path, [("class", "Random\\Randomizer"), ("function", "strpos")])

    script = (tmp_path / "signatures.php").read_text("utf-8")
    assert script.startswith("<?php")
    assert "['class', 'Random\\\\Randomizer']" in script
    assert "['function', 'strpos']" in script
