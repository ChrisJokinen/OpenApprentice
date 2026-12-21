"""Composer version constraints, as used by composer.json's require.php.

Only the documented, stable syntax is read: exact versions, comparisons
(``>=``, ``<=``, ``>``, ``<``, ``!=``, ``==``, ``=``), ``^`` and ``~``,
wildcards (``8.2.*``, ``*``), hyphen ranges (``8.1 - 8.3``), AND by space or
comma, and OR by ``||`` or ``|``. Anything else, such as stability flags or
branch names, is refused so a caller never reports a guess as a fact.
"""

from __future__ import annotations

import re
from collections.abc import Callable

_PARTS = 4
_NUMBER = re.compile(r"v?(\d+(?:\.\d+){0,3})")
_WILDCARD = re.compile(r"v?(\d+(?:\.\d+){0,2})\.\*")
_OPERATOR = re.compile(r"(>=|<=|==|!=|>|<|=|\^|~)?(.+)")
_HYPHEN = re.compile(r"(\S+)\s+-\s+(\S+)")

Version = tuple[int, ...]
Check = Callable[[Version], bool]


class UnsupportedConstraintError(ValueError):
    """The constraint uses syntax this adapter does not evaluate."""


def satisfies(version: str, constraint: str) -> bool:
    """Whether an installed version, such as 8.3.6, meets a constraint."""
    match = re.match(r"\s*v?(\d+(?:\.\d+){0,3})", version)
    if match is None:
        raise UnsupportedConstraintError(f"Not a version number: {version!r}.")
    return _parse(constraint)(_pad(_numbers(match.group(1))))


def _parse(constraint: str) -> Check:
    groups = re.split(r"\s*\|\|?\s*", constraint.strip())
    if not constraint.strip() or any(not group for group in groups):
        raise UnsupportedConstraintError(f"Empty constraint in {constraint!r}.")
    alternatives = [_parse_group(group) for group in groups]
    return lambda version: any(check(version) for check in alternatives)


def _parse_group(group: str) -> Check:
    hyphen = _HYPHEN.fullmatch(group)
    if hyphen:
        return _hyphen_range(hyphen.group(1), hyphen.group(2))
    if re.search(r"^,|,$|,\s*,", group.strip()):
        raise UnsupportedConstraintError(f"Stray comma in {group!r}.")
    if re.search(r"[<>=!~^]\s+[<>=!~^]", group):
        raise UnsupportedConstraintError(f"Operator split by a space in {group!r}.")
    # Composer allows a space between an operator and its version.
    joined = re.sub(r"(>=|<=|==|!=|>|<|=|\^|~)\s+", r"\1", group)
    terms = [term for term in re.split(r"\s*,\s*|\s+", joined) if term]
    if not terms:
        raise UnsupportedConstraintError(f"Empty constraint group {group!r}.")
    checks = [_term(term) for term in terms]
    return lambda version: all(check(version) for check in checks)


def _term(term: str) -> Check:
    if term == "*":
        return lambda version: True
    wildcard = _WILDCARD.fullmatch(term)
    if wildcard:
        given = _numbers(wildcard.group(1))
        return _between(_pad(given), _bump(given, len(given) - 1))
    match = _OPERATOR.fullmatch(term)
    assert match is not None  # the pattern accepts any non-empty term
    operator, rest = match.group(1) or "==", match.group(2)
    number = _NUMBER.fullmatch(rest)
    if number is None:
        raise UnsupportedConstraintError(f"Unsupported constraint {term!r}.")
    given = _numbers(number.group(1))
    bound = _pad(given)
    if operator == "^":
        nonzero = [index for index, part in enumerate(given) if part]
        return _between(bound, _bump(given, nonzero[0] if nonzero else len(given) - 1))
    if operator == "~":
        return _between(bound, _bump(given, max(len(given) - 2, 0)))
    comparisons: dict[str, Check] = {
        ">=": lambda version: version >= bound,
        "<=": lambda version: version <= bound,
        ">": lambda version: version > bound,
        "<": lambda version: version < bound,
        "!=": lambda version: version != bound,
        "==": lambda version: version == bound,
        "=": lambda version: version == bound,
    }
    return comparisons[operator]


def _hyphen_range(low: str, high: str) -> Check:
    low_match, high_match = _NUMBER.fullmatch(low), _NUMBER.fullmatch(high)
    if low_match is None or high_match is None:
        raise UnsupportedConstraintError(f"Unsupported range {low} - {high}.")
    lower = _pad(_numbers(low_match.group(1)))
    upper = _numbers(high_match.group(1))
    if len(upper) >= 3:
        inclusive = _pad(upper)
        return lambda version: lower <= version <= inclusive
    return _between(lower, _bump(upper, len(upper) - 1))


def _between(lower: Version, upper: Version) -> Check:
    return lambda version: lower <= version < upper


def _numbers(text: str) -> list[int]:
    try:
        return [int(part) for part in text.split(".")]
    except ValueError as exc:  # beyond Python's integer-string limit
        raise UnsupportedConstraintError(f"Number too long in {text[:20]!r}.") from exc


def _pad(parts: list[int]) -> Version:
    return tuple(parts + [0] * (_PARTS - len(parts)))


def _bump(parts: list[int], index: int) -> Version:
    """The version just above every version sharing parts[: index + 1]."""
    return _pad(parts[:index] + [parts[index] + 1])
