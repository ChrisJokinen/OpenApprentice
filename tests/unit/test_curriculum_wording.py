"""Generated objective wording (FEATURE-031).

The 0.1.0 review found internal jargon, "its" for plural names, and bare
names such as "Identify Array" in the generator's outcome templates
(docs/reviews/go-go1-27-curriculum-0.1.0.md).
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

import pytest

from open_apprentice.curriculum import GenerationRequest, generate_curriculum
from open_apprentice.curriculum.generation import validate_curriculum
from open_apprentice.curriculum.models import Curriculum
from open_apprentice.knowledge.store import JsonKnowledgeStore

JARGON = ("knowledge entit", "knowledge model", "represented in")


@pytest.fixture(scope="module")
def curriculum() -> Curriculum:
    return generate_curriculum(
        JsonKnowledgeStore().get("go"),
        GenerationRequest("go", "go1.27"),
        created_at=datetime(2026, 12, 16, tzinfo=UTC),
    )


def outcome(curriculum: Curriculum, entity_id: str) -> str:
    return next(
        item.outcome
        for item in curriculum.objectives
        if item.objective_id == f"objective-{entity_id}"
    )


def test_ac1_outcomes_use_no_internal_jargon(curriculum: Curriculum) -> None:
    for item in curriculum.objectives:
        lowered = item.outcome.casefold()
        assert not any(term in lowered for term in JARGON), item.outcome


def test_ac2_prose_names_read_as_common_nouns(curriculum: Curriculum) -> None:
    assert outcome(curriculum, "type-array") == (
        "Declare and use arrays in Go code and explain their documented behavior."
    )
    assert outcome(curriculum, "type-basic") == (
        "Declare and use basic types in Go code and explain their documented behavior."
    )
    assert outcome(curriculum, "syntax-control-statements") == (
        "Write control statements in Go source and explain the role of each part."
    )
    assert outcome(curriculum, "concept-abstraction") == (
        "Explain abstraction as a general programming idea and show how Go code "
        "expresses it."
    )
    assert outcome(curriculum, "feature-channels-select") == (
        "Write Go code that uses channels and select and explain the documented "
        "behavior it relies on."
    )
    assert outcome(curriculum, "semantic-variable-scope") == (
        "Explain the documented Go rule for declaration scope using an example."
    )
    # Names that start in lower case are code identifiers and keep their spelling.
    assert outcome(curriculum, "tool-gofmt") == (
        "Use gofmt on a Go module and explain what the tool does, as documented."
    )
    assert outcome(curriculum, "stdlib-fmt").startswith(
        "Describe the documented role of fmt "
    )
    for item in curriculum.objectives:
        # No capitalized name in mid-sentence ("Identify Array").
        assert not re.search(r"\b(Identify|uses|use) [A-Z][a-z]", item.outcome)
        assert " its " not in item.outcome, item.outcome


def test_ac3_outcomes_stay_distinct_and_observable(curriculum: Curriculum) -> None:
    report = validate_curriculum(curriculum, JsonKnowledgeStore().get("go"))
    assert not report.errors
    assert not [
        item
        for item in report.warnings
        if "duplicates an outcome" in item or "observable outcome" in item
    ]
