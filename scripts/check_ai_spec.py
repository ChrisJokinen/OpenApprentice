"""Check the structural integrity of the .ai-spec specification.

Deterministic: it reads .ai-spec/ and the files it cites, and reports real
counts. It fails on anything that would let the specification drift silently:
duplicate or dangling IDs, evidence locators whose file or Markdown heading no
longer exists, malformed questions, accepted divergences without a revisit
condition, and delivered features without a traceability row.

Run:  python scripts/check_ai_spec.py
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = ".ai-spec"

RULE_FILES = {
    "BUSINESS": "rules/business/BUSINESS.yaml",
    "SECURITY": "rules/security/SECURITY.yaml",
    "ARCH": "rules/architecture/ARCHITECTURE.yaml",
}
CONFIDENCE = {
    "authoritative",
    "confirmed",
    "observed",
    "inferred",
    "unknown",
    "conflicting",
}
SEVERITIES = {"critical", "high", "medium", "low"}
TRACE_STATUSES = {"planned", "partial", "implemented", "delivered"}
FEATURE_STATUSES = {"draft", "approved", "implemented", "delivered", "dropped"}
WORK_STATUSES = {"proposed", "ready", "in_progress", "done", "dropped"}
OUTCOMES = {"update-spec", "fix-code", "accept-divergence", "dismiss"}
CONFLICT_STATUSES = OUTCOMES | {"open", "resolved"}
REVISIT_KINDS = {"date", "record", "change", "external"}

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    summary: list[str] = field(default_factory=list)

    def error(self, where: str, message: str) -> None:
        self.errors.append(f"{where}: {message}")


def heading_anchors(markdown: str) -> set[str]:
    """Return GitHub-style anchors for the headings of a Markdown document."""
    anchors: set[str] = set()
    seen: Counter[str] = Counter()
    in_fence = False
    for line in markdown.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        match = None if in_fence else _HEADING.match(line)
        if match is None:
            continue
        slug = re.sub(r"[^\w\- ]", "", match.group(2).strip().lower())
        slug = slug.replace(" ", "-")
        anchors.add(slug if not seen[slug] else f"{slug}-{seen[slug]}")
        seen[slug] += 1
    return anchors


class SpecChecker:
    def __init__(self, root: Path, today: date) -> None:
        self.root = root
        self.spec = root / SPEC_DIR
        self.today = today
        self.report = Report()
        self.ids: dict[str, str] = {}
        self._anchor_cache: dict[Path, set[str]] = {}

    # --- helpers -----------------------------------------------------------

    def load(self, relative: str) -> Any:
        path = self.spec / relative
        where = f"{SPEC_DIR}/{relative}"
        try:
            document = yaml.safe_load(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.report.error(where, "file is missing")
        except (OSError, UnicodeError, yaml.YAMLError) as exc:
            self.report.error(where, f"cannot be read: {exc}")
        else:
            if isinstance(document, dict):
                return document
            # An empty or comment-only file loads as None; reject it rather
            # than letting callers skip it as if it had been reported.
            self.report.error(where, "must be a YAML mapping")
        return None

    def entries(self, document: Any, key: str, where: str) -> list[dict[str, Any]]:
        if document is None:
            return []
        values = document.get(key) if isinstance(document, dict) else None
        if not isinstance(values, list) or not all(
            isinstance(item, dict) for item in values
        ):
            self.report.error(where, f"`{key}` must be a list of mappings")
            return []
        return values

    def register(self, identifier: Any, prefix: str, where: str) -> str | None:
        if not isinstance(identifier, str) or not re.fullmatch(
            rf"{prefix}-\d{{3}}", identifier
        ):
            self.report.error(
                where, f"id {identifier!r} is not of the form {prefix}-###"
            )
            return None
        if identifier in self.ids:
            self.report.error(
                where, f"duplicate id {identifier} (first in {self.ids[identifier]})"
            )
            return None
        self.ids[identifier] = where
        return identifier

    def check_locator(self, locator: Any, where: str) -> None:
        if not isinstance(locator, str) or not locator:
            self.report.error(where, f"evidence locator {locator!r} is not a path")
            return
        path_text, _, fragment = locator.partition("#")
        path = self.root / path_text
        if not path.exists():
            self.report.error(where, f"cited path does not exist: {path_text}")
            return
        if fragment and path.suffix.lower() == ".md":
            if path not in self._anchor_cache:
                text = path.read_text(encoding="utf-8")
                self._anchor_cache[path] = heading_anchors(text)
            if fragment not in self._anchor_cache[path]:
                self.report.error(where, f"cited heading does not exist: {locator}")

    def check_locators(self, values: Any, where: str, *, required: bool) -> None:
        if values is None and not required:
            return
        if not isinstance(values, list) or (required and not values):
            self.report.error(where, "evidence must be a non-empty list of paths")
            return
        for value in values:
            self.check_locator(value, where)

    def check_refs(
        self, values: Any, prefixes: Iterable[str], where: str, field_name: str
    ) -> None:
        if values is None:
            return
        if not isinstance(values, list):
            self.report.error(where, f"`{field_name}` must be a list")
            return
        allowed = tuple(f"{prefix}-" for prefix in prefixes)
        for value in values:
            if not isinstance(value, str) or not value.startswith(allowed):
                self.report.error(where, f"`{field_name}` has an invalid id {value!r}")
            elif value not in self.ids:
                self.report.error(where, f"`{field_name}` names unknown id {value}")

    def check_revisit(self, values: Any, where: str) -> tuple[int, int]:
        """Validate revisit_when; return (due, external) condition counts."""
        if not isinstance(values, list) or not values:
            self.report.error(where, "`revisit_when` must be a non-empty list")
            return 0, 0
        due = external = 0
        for condition in values:
            kind = condition.get("kind") if isinstance(condition, dict) else None
            value = condition.get("value") if isinstance(condition, dict) else None
            if kind not in REVISIT_KINDS or not isinstance(value, str | date):
                self.report.error(where, f"invalid revisit condition {condition!r}")
                continue
            if kind == "date":
                try:
                    when = date.fromisoformat(str(value))
                except ValueError:
                    self.report.error(where, f"revisit date {value!r} is not ISO 8601")
                    continue
                due += when <= self.today
            elif kind == "record" and value not in self.ids:
                self.report.error(where, f"revisit record {value} does not exist")
            elif kind == "change":
                self.check_locator(value, where)
            elif kind == "external":
                external += 1
        return due, external

    # --- sections ----------------------------------------------------------

    def check_manifest(self) -> None:
        manifest = self.load("manifest.yaml")
        if not isinstance(manifest, dict):
            return
        for section in ("authoritative", "state"):
            paths = manifest.get(section)
            if not isinstance(paths, dict):
                self.report.error("manifest.yaml", f"`{section}` must be a mapping")
                continue
            for name, value in paths.items():
                self.check_locator(value, f"manifest.yaml {section}.{name}")

    def collect_ids(self) -> dict[str, Any]:
        """Register every id first, so references can point forwards."""
        documents: dict[str, Any] = {}
        sources = {
            "rules": [(prefix, path, "rules") for prefix, path in RULE_FILES.items()],
            "other": [
                ("Q", "questions/open.yaml", "questions"),
                ("Q", "questions/resolved.yaml", "questions"),
                ("C", "evidence/conflicts.yaml", "conflicts"),
                ("F", "evidence/observed.yaml", "facts"),
                ("WORK", "work/backlog.yaml", "items"),
                ("FEATURE", "features/index.yaml", "features"),
            ],
        }
        for prefix, path, key in sources["rules"] + sources["other"]:
            document = self.load(path)
            documents[path] = document
            for entry in self.entries(document, key, path):
                self.register(entry.get("id"), prefix, path)
        for feature_file in sorted((self.spec / "features").glob("FEATURE-*.yaml")):
            relative = f"features/{feature_file.name}"
            document = self.load(relative)
            documents[relative] = document
            if isinstance(document, dict):
                self.register(document.get("id"), "FEATURE", relative)
        return documents

    def check_rules(self, documents: dict[str, Any]) -> None:
        for prefix, path in RULE_FILES.items():
            counts: Counter[str] = Counter()
            for rule in self.entries(documents[path], "rules", path):
                where = f"{path} {rule.get('id')}"
                for name in ("title", "statement"):
                    if not isinstance(rule.get(name), str) or not rule[name].strip():
                        self.report.error(where, f"`{name}` is required")
                if rule.get("severity") not in SEVERITIES:
                    self.report.error(
                        where, f"severity must be one of {sorted(SEVERITIES)}"
                    )
                if rule.get("confidence") not in CONFIDENCE:
                    self.report.error(where, "confidence is missing or invalid")
                counts[str(rule.get("confidence"))] += 1
                self.check_locators(rule.get("evidence"), where, required=True)
            detail = ", ".join(f"{n} {c}" for c, n in sorted(counts.items()))
            self.report.summary.append(f"Rules {prefix}: {detail or 'none'}")

    def check_questions(self, documents: dict[str, Any]) -> None:
        open_path, resolved_path = "questions/open.yaml", "questions/resolved.yaml"
        blocking = 0
        for question in self.entries(documents[open_path], "questions", open_path):
            where = f"{open_path} {question.get('id')}"
            for name in ("question", "why", "needed_from"):
                if not question.get(name):
                    self.report.error(where, f"`{name}` is required")
            if not isinstance(question.get("blocking"), bool):
                self.report.error(where, "`blocking` must be true or false")
            elif question["blocking"]:
                blocking += 1
            elif not question.get("default_if_unanswered"):
                self.report.error(
                    where, "a non-blocking question needs `default_if_unanswered`"
                )
            self.check_refs(
                question.get("blocks"), ["WORK", "FEATURE"], where, "blocks"
            )
            self.check_locators(question.get("refs"), where, required=False)
        for question in self.entries(
            documents[resolved_path], "questions", resolved_path
        ):
            where = f"{resolved_path} {question.get('id')}"
            for name in ("question", "answer", "decided_by", "date"):
                if not question.get(name):
                    self.report.error(where, f"`{name}` is required")
        total = len(self.entries(documents[open_path], "questions", open_path))
        self.report.summary.append(
            f"Questions: {blocking} blocking, {total - blocking} non-blocking open"
        )

    def check_conflicts(self, documents: dict[str, Any]) -> tuple[int, int]:
        path = "evidence/conflicts.yaml"
        open_count = due = external = 0
        for conflict in self.entries(documents[path], "conflicts", path):
            where = f"{path} {conflict.get('id')}"
            status = conflict.get("status")
            if status not in CONFLICT_STATUSES:
                self.report.error(
                    where, f"status must be one of {sorted(CONFLICT_STATUSES)}"
                )
            if conflict.get("proposed_outcome") not in OUTCOMES | {None}:
                self.report.error(where, "proposed_outcome is not a drift outcome")
            if status not in ("resolved", "dismiss"):
                open_count += 1
            self.check_locators(conflict.get("evidence"), where, required=True)
            self.check_refs(
                [conflict["question"]] if conflict.get("question") else None,
                ["Q"],
                where,
                "question",
            )
            if status == "accept-divergence" or "revisit_when" in conflict:
                found_due, found_external = self.check_revisit(
                    conflict.get("revisit_when"), where
                )
                due += found_due
                external += found_external
        self.report.summary.append(f"Conflicts: {open_count} open")
        return due, external

    def check_facts(self, documents: dict[str, Any]) -> None:
        path = "evidence/observed.yaml"
        facts = self.entries(documents[path], "facts", path)
        for fact in facts:
            where = f"{path} {fact.get('id')}"
            if fact.get("confidence") not in CONFIDENCE:
                self.report.error(where, "confidence is missing or invalid")
            self.check_locators(fact.get("evidence"), where, required=True)
            self.check_refs(fact.get("relates_to"), RULE_FILES, where, "relates_to")
        self.report.summary.append(f"Observed facts: {len(facts)}")

    def check_features(self, documents: dict[str, Any]) -> dict[str, str]:
        statuses: dict[str, str] = {}
        open_questions = {
            entry.get("id")
            for entry in self.entries(
                documents["questions/open.yaml"], "questions", "questions/open.yaml"
            )
        }
        features: list[tuple[str, dict[str, Any]]] = [
            ("features/index.yaml", entry)
            for entry in self.entries(
                documents["features/index.yaml"], "features", "features/index.yaml"
            )
        ]
        features += [
            (path, document)
            for path, document in documents.items()
            if path.startswith("features/FEATURE-") and isinstance(document, dict)
        ]
        for path, feature in features:
            where = f"{path} {feature.get('id')}"
            status = feature.get("status")
            if status not in FEATURE_STATUSES:
                self.report.error(
                    where, f"status must be one of {sorted(FEATURE_STATUSES)}"
                )
            statuses[str(feature.get("id"))] = str(status)
            for name in ("specification", "decisions"):
                self.check_locators(feature.get(name), where, required=False)
            rules = feature.get("applicable_rules")
            if isinstance(rules, dict):
                rules = [rule for group in rules.values() for rule in group or []]
            self.check_refs(rules, RULE_FILES, where, "applicable_rules")
            blocking = feature.get("blocking_questions")
            self.check_refs(blocking, ["Q"], where, "blocking_questions")
            if status in {"approved", "implemented", "delivered"} and isinstance(
                blocking, list
            ):
                for question in set(blocking) & open_questions:
                    self.report.error(
                        where, f"is {status} but {question} is still open"
                    )
        counts = Counter(statuses.values())
        self.report.summary.append(
            "Features: " + ", ".join(f"{n} {s}" for s, n in sorted(counts.items()))
        )
        return statuses

    def check_traceability(self, statuses: dict[str, str]) -> None:
        path = "traceability/matrix.yaml"
        rows = self.entries(self.load(path), "links", path)
        traced: set[str] = set()
        for row in rows:
            where = f"{path} {row.get('feature')}"
            feature = row.get("feature")
            if feature not in statuses:
                self.report.error(where, "row names a feature that does not exist")
            else:
                traced.add(feature)
            if row.get("status") not in TRACE_STATUSES:
                self.report.error(
                    where, f"status must be one of {sorted(TRACE_STATUSES)}"
                )
            for name in ("code", "tests"):
                self.check_locators(row.get(name), where, required=True)
        needing_rows = {
            feature
            for feature, status in statuses.items()
            if status in {"implemented", "delivered"}
        }
        for feature in sorted(needing_rows - traced):
            self.report.error(path, f"{feature} is built but has no traceability row")
        self.report.summary.append(
            f"Traceability: {len(traced & needing_rows)}/{len(needing_rows)} "
            "built features traced"
        )

    def check_work(self, documents: dict[str, Any]) -> None:
        path = "work/backlog.yaml"
        items = self.entries(documents[path], "items", path)
        blocked = 0
        open_questions = {
            entry.get("id")
            for entry in self.entries(
                documents["questions/open.yaml"], "questions", "questions/open.yaml"
            )
        }
        for item in items:
            where = f"{path} {item.get('id')}"
            if item.get("status") not in WORK_STATUSES:
                self.report.error(
                    where, f"status must be one of {sorted(WORK_STATUSES)}"
                )
            self.check_refs(item.get("blocked_by"), ["Q"], where, "blocked_by")
            self.check_refs(item.get("depends_on"), ["WORK"], where, "depends_on")
            self.check_refs(item.get("rules"), RULE_FILES, where, "rules")
            blocked += bool(set(item.get("blocked_by") or []) & open_questions)
        self.report.summary.append(
            f"Work items: {len(items)} ({blocked} blocked by open questions)"
        )

    def run(self) -> Report:
        if not self.spec.is_dir():
            self.report.error(SPEC_DIR, "directory is missing")
            return self.report
        self.check_manifest()
        documents = self.collect_ids()
        self.check_rules(documents)
        self.check_questions(documents)
        due, external = self.check_conflicts(documents)
        self.check_facts(documents)
        statuses = self.check_features(documents)
        self.check_traceability(statuses)
        self.check_work(documents)
        self.report.summary.append(
            f"Revisit conditions: {due} due, {external} external (never auto-checked)"
        )
        return self.report


def check(root: Path = ROOT, today: date | None = None) -> Report:
    return SpecChecker(root, today or date.today()).run()


def main() -> int:
    report = check()
    print("AI specification health")
    for line in report.summary:
        print(f"  {line}")
    if report.errors:
        print(f"\n{len(report.errors)} structural error(s):")
        print("\n".join(f"  {error}" for error in report.errors))
        return 1
    print("\nStructural checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
