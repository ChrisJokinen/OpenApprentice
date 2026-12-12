"""Refuse Instructor replies that contain code (BUSINESS-003, Q-039).

The Instructor's output contract has no code field and its instructions
forbid code; this deterministic check is the backstop. It looks for the
shapes code takes across common languages rather than any one language's
keywords alone (ARCH-003): a fenced or indented block, a declaration or
assignment line, or a statement line ending in an opening brace or a
semicolon. Short names quoted inline in prose are allowed.
"""

from __future__ import annotations

import re

from open_apprentice.providers.models import JsonValue

_DECLARATION = re.compile(
    r"""^(?:
        (?:(?:pub|export|async)\s+)*
        (?:func|def|fn|function)\s*(?:\w+\s*)?\(   # function or method
      | (?:var|let|const|val)\s+(?:mut\s+)?       # initialized variable
        [A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*
        (?:\s*:\s*[\w\[\]<>*.]+)?\s*:?=(?!=)
      | var\s+[A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*  # typed Go variable
        \s+[\w\[\]*.]+\s*(?:=.*)?$
      | [A-Za-z_][\w.]*(?:\[[^\]]*\])?          # assignment
        (?:\s*,\s*[A-Za-z_][\w.]*)*
        \s*(?::=|[-+*/%|&^]?=)(?!=)\s*\S
      | package\s+\w+\s*$                           # package clause
      | import\s*(?:\(|["']|[\w.]+\s*$)             # import declaration
      | class\s+\w+.*[:{(]\s*$                      # class declaration
    )""",
    re.VERBOSE,
)
_CLOSING_ONLY = re.compile(r"^[})\]]+[;,)]*$")


def code_in_reply(reply: JsonValue) -> str | None:
    """A reason naming the first code-like line in any text field, or None."""
    for text in _texts(reply):
        reason = _code_in_text(text)
        if reason is not None:
            return reason
    return None


def _code_in_text(text: str) -> str | None:
    lines = text.splitlines()
    indented = 0
    previous_blank = True  # the start of a field opens a block, as a blank does
    for raw in lines:
        if raw.startswith(("    ", "\t")) and raw.strip():
            indented += 1
            # One indented line after a blank, or two in a row, is a block.
            if previous_blank or indented >= 2:
                return f"an indented code block ({raw.strip()!r})"
        else:
            indented = 0
        previous_blank = not raw.strip()
        line = raw.strip().strip("`").strip()
        if line.startswith(("```", "~~~")) or raw.strip().startswith(("```", "~~~")):
            return "a fenced code block"
        if not line:
            continue
        if _DECLARATION.match(line):
            return f"a declaration ({line!r})"
        if _CLOSING_ONLY.match(line):
            return f"a closing brace line ({line!r})"
        if line.endswith(("{", ";")):
            return f"a statement line ({line!r})"
    return None


def _texts(value: JsonValue) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [text for item in value for text in _texts(item)]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _texts(item)]
    return []
