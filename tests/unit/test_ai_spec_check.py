"""Tests for the .ai-spec structural check."""

from __future__ import annotations

import shutil
import subprocess
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts import check_ai_spec

TODAY = date(2026, 12, 8)


def _write(root: Path, relative: str, document: Any) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    text = document if isinstance(document, str) else yaml.safe_dump(document)
    path.write_text(text, encoding="utf-8")


def _rule(identifier: str) -> dict[str, Any]:
    return {
        "id": identifier,
        "title": "A rule",
        "severity": "high",
        "statement": "Something must hold.",
        "evidence": ["docs/CHARTER.md#principles"],
        "confidence": "authoritative",
    }


@pytest.fixture
def spec(tmp_path: Path) -> Path:
    """A minimal valid specification; each test breaks one thing."""
    _write(tmp_path, "docs/CHARTER.md", "# Charter\n\n## Principles\n\nText.\n")
    _write(tmp_path, "src/module.py", "")
    _write(tmp_path, "tests/test_module.py", "")
    _write(
        tmp_path,
        ".ai-spec/manifest.yaml",
        {
            "authoritative": {"charter": "docs/CHARTER.md"},
            "state": {"work": ".ai-spec/work/"},
        },
    )
    _write(
        tmp_path,
        ".ai-spec/rules/business/BUSINESS.yaml",
        {"rules": [_rule("BUSINESS-001")]},
    )
    _write(
        tmp_path,
        ".ai-spec/rules/security/SECURITY.yaml",
        {"rules": [_rule("SECURITY-001")]},
    )
    _write(
        tmp_path,
        ".ai-spec/rules/architecture/ARCHITECTURE.yaml",
        {"rules": [_rule("ARCH-001")]},
    )
    _write(
        tmp_path,
        ".ai-spec/questions/open.yaml",
        {
            "questions": [
                {
                    "id": "Q-001",
                    "blocking": True,
                    "question": "Which?",
                    "why": "Needed.",
                    "needed_from": "developer",
                    "blocks": ["WORK-001"],
                }
            ]
        },
    )
    _write(tmp_path, ".ai-spec/questions/resolved.yaml", {"questions": []})
    _write(tmp_path, ".ai-spec/evidence/conflicts.yaml", {"conflicts": []})
    _write(
        tmp_path,
        ".ai-spec/evidence/observed.yaml",
        {
            "facts": [
                {
                    "id": "F-001",
                    "statement": "Observed.",
                    "evidence": ["src/module.py"],
                    "confidence": "observed",
                }
            ]
        },
    )
    _write(
        tmp_path,
        ".ai-spec/features/index.yaml",
        {
            "features": [
                {
                    "id": "FEATURE-001",
                    "status": "delivered",
                    "applicable_rules": ["BUSINESS-001"],
                }
            ]
        },
    )
    _write(
        tmp_path,
        ".ai-spec/traceability/matrix.yaml",
        {
            "links": [
                {
                    "feature": "FEATURE-001",
                    "code": ["src/module.py"],
                    "tests": ["tests/test_module.py"],
                    "status": "delivered",
                }
            ]
        },
    )
    _write(
        tmp_path,
        ".ai-spec/work/backlog.yaml",
        {"items": [{"id": "WORK-001", "status": "proposed", "blocked_by": ["Q-001"]}]},
    )
    return tmp_path


def _update(root: Path, relative: str, change: Any) -> None:
    path = root / ".ai-spec" / relative
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(document)
    path.write_text(yaml.safe_dump(document), encoding="utf-8")


def _errors(root: Path) -> list[str]:
    return check_ai_spec.check(root, TODAY).errors


def test_repository_specification_passes() -> None:
    report = check_ai_spec.check()

    assert report.errors == []


def test_minimal_specification_passes(spec: Path) -> None:
    report = check_ai_spec.check(spec, TODAY)

    assert report.errors == []
    assert "Work items: 1 (1 blocked by open questions)" in report.summary


def test_missing_cited_heading_is_drift(spec: Path) -> None:
    (spec / "docs/CHARTER.md").write_text("# Charter\n\n## Renamed\n", encoding="utf-8")

    errors = _errors(spec)

    assert any(
        "cited heading does not exist: docs/CHARTER.md#principles" in e for e in errors
    )


def test_missing_cited_file_is_drift(spec: Path) -> None:
    (spec / "src/module.py").unlink()

    errors = _errors(spec)

    assert any("cited path does not exist: src/module.py" in e for e in errors)


def test_dangling_rule_reference_is_reported(spec: Path) -> None:
    _update(
        spec,
        "work/backlog.yaml",
        lambda d: d["items"][0].update(rules=["BUSINESS-999"]),
    )

    errors = _errors(spec)

    assert any("names unknown id BUSINESS-999" in e for e in errors)


def test_duplicate_id_is_reported(spec: Path) -> None:
    _update(
        spec,
        "rules/security/SECURITY.yaml",
        lambda d: d["rules"].append(_rule("SECURITY-001")),
    )

    errors = _errors(spec)

    assert any("duplicate id SECURITY-001" in e for e in errors)


def test_non_blocking_question_needs_a_default(spec: Path) -> None:
    _update(
        spec,
        "questions/open.yaml",
        lambda d: d["questions"][0].update(blocking=False),
    )

    errors = _errors(spec)

    assert any("needs `default_if_unanswered`" in e for e in errors)


def test_accepted_divergence_needs_revisit_condition(spec: Path) -> None:
    conflict = {
        "id": "C-001",
        "status": "accept-divergence",
        "evidence": ["src/module.py"],
    }
    _update(spec, "evidence/conflicts.yaml", lambda d: d["conflicts"].append(conflict))

    errors = _errors(spec)

    assert any("`revisit_when` must be a non-empty list" in e for e in errors)


def test_past_revisit_date_is_reported_due(spec: Path) -> None:
    conflict = {
        "id": "C-001",
        "status": "accept-divergence",
        "evidence": ["src/module.py"],
        "revisit_when": [
            {"kind": "date", "value": "2026-01-01"},
            {"kind": "external", "value": "a second provider is approved"},
        ],
    }
    _update(spec, "evidence/conflicts.yaml", lambda d: d["conflicts"].append(conflict))

    report = check_ai_spec.check(spec, TODAY)

    assert report.errors == []
    assert (
        "Revisit conditions: 1 due, 1 external (never auto-checked)" in report.summary
    )


def test_delivered_feature_needs_traceability_row(spec: Path) -> None:
    _update(spec, "traceability/matrix.yaml", lambda d: d.update(links=[]))

    errors = _errors(spec)

    assert any("FEATURE-001 is built but has no traceability row" in e for e in errors)


def test_approved_feature_cannot_have_open_blocking_question(spec: Path) -> None:
    feature = {
        "id": "FEATURE-002",
        "status": "approved",
        "blocking_questions": ["Q-001"],
    }
    _write(spec, ".ai-spec/features/FEATURE-002.yaml", feature)

    errors = _errors(spec)

    assert any("is approved but Q-001 is still open" in e for e in errors)


def test_heading_anchors_follow_github_slugs() -> None:
    markdown = (
        "# Title\n## 2.1 Local-first\n## Privacy, feedback, and telemetry\n"
        "```text\n# not a heading\n```\n## Title\n"
    )

    anchors = check_ai_spec.heading_anchors(markdown)

    assert anchors == {
        "title",
        "21-local-first",
        "privacy-feedback-and-telemetry",
        "title-1",
    }


@pytest.mark.parametrize(
    "relative",
    [
        "manifest.yaml",
        "evidence/observed.yaml",
        "rules/business/BUSINESS.yaml",
        "work/backlog.yaml",
    ],
)
@pytest.mark.parametrize(
    "content",
    ["", "# only a comment\n", "- a list\n"],
    ids=["empty", "comment", "list"],
)
def test_non_mapping_document_is_reported(
    spec: Path, relative: str, content: str
) -> None:
    (spec / ".ai-spec" / relative).write_text(content, encoding="utf-8")

    errors = _errors(spec)

    assert any(relative in e and "must be a YAML mapping" in e for e in errors), errors


def test_no_specification_file_is_gitignored() -> None:
    """Every file under .ai-spec/ must be committable; CI never sees ignored ones."""
    root = Path(check_ai_spec.__file__).resolve().parents[1]
    git = shutil.which("git")
    if git is None or not (root / ".git").exists():
        pytest.skip("not a git checkout")
    files = [
        str(p.relative_to(root)) for p in (root / ".ai-spec").rglob("*") if p.is_file()
    ]
    result = subprocess.run(
        [git, "check-ignore", "--no-index", *files],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.stdout.splitlines() == []
