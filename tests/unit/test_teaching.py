"""The language-neutral teaching layer for the Instructor and Test Evaluator.

FEATURE-023: building requests from local records, the no-code check
(Q-039), the assistance level (Q-038), and validating drafted findings
(Q-040). No provider is involved.
"""

from __future__ import annotations

import pytest

from open_apprentice.agents.models import AgentPermission
from open_apprentice.agents.registry import AgentRegistry
from open_apprentice.teaching.code_check import code_in_reply

PROSE = [
    "Think about what a for loop with a range clause gives you on each pass.",
    "Consider what should happen when the score is exactly 90.",
    "The error message says the variable is declared and not used; where is it read?",
    "Use the `switch` statement without a condition, then order the cases.",
    "Return early: handle the error before you use the value.",
    "Look at the `strings.Builder` type in the standard library.",
    "What does `len(items)` return for an empty slice?",
    "let me explain why the loop stops early",
    "Let the loop run once and print the value.",
    "If score == 90, which case should match?",
    "- Check the boundary.\n  Then check the value just below it.",
    "Ask yourself:\nwhat is the zero value of an int?",
]
CODE = [
    "Try this:\n```go\nfor i := range n {}\n```",
    "Like so:\n~~~\nx := 1\n~~~",
    "func grade(score int) string {",
    "package grading",
    'import "fmt"',
    "import (",
    "def grade(score):",
    "class Grader:",
    '    if score >= 90 {\n        return "A"\n    }',
    "total += value;",
    "}",
    "`for i := 0; i < n; i++ {`",
    "var score = 90",
    'const grade = "A"',
    "let mut total = 0",
    "var count int",
    "async def grade(score):",
    "pub fn grade(score: u32) -> char {",
    "export function grade(score) {",
    "score := 90",
    "total += value",
    "    score := 90",
    'Then:\n\n    return "A"',
]


@pytest.mark.parametrize("text", PROSE)
def test_prose_with_short_inline_names_is_not_code(text: str) -> None:
    assert code_in_reply({"explanation": text}) is None


@pytest.mark.parametrize("text", CODE)
def test_code_in_any_field_is_found(text: str) -> None:
    reply = {
        "explanation": "Some guidance.",
        "guiding_questions": ["What is the boundary?", text],
        "next_step": "Write a test first.",
    }

    reason = code_in_reply(reply)

    assert reason is not None


def test_the_reason_names_the_offending_line() -> None:
    reason = code_in_reply({"next_step": "Start with:\nfunc main() {"})

    assert reason is not None
    assert "func main() {" in reason


def test_the_educational_agents_are_built_in_and_least_privileged() -> None:
    registry = AgentRegistry()

    for agent_id in ("instructor", "test_evaluator"):
        definition = registry.get(agent_id)
        assert definition.permissions == frozenset({AgentPermission.READ_CONTEXT})
        assert definition.handoffs == frozenset()
        properties = definition.output_schema["properties"]
        assert isinstance(properties, dict)
        assert not any("code" in name for name in properties)
