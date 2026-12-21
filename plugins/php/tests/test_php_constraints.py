"""Composer version constraints, read the way Composer documents them."""

from __future__ import annotations

import pytest

from open_apprentice_php.constraints import UnsupportedConstraintError, satisfies


@pytest.mark.parametrize(
    ("constraint", "admitted", "rejected"),
    [
        ("^8.2", ["8.2.0", "8.4.1"], ["8.1.9", "9.0.0"]),
        ("^0.3", ["0.3.0", "0.3.9"], ["0.4.0", "0.2.9"]),
        ("~8.2", ["8.2.0", "8.9.0"], ["8.1.0", "9.0.0"]),
        ("~8.2.1", ["8.2.1", "8.2.5"], ["8.2.0", "8.3.0"]),
        ("8.2.*", ["8.2.0", "8.2.9"], ["8.1.9", "8.3.0"]),
        ("8.*", ["8.0.0", "8.4.1"], ["7.4.0", "9.0.0"]),
        ("*", ["5.6.0", "8.4.1"], []),
        (">=8.1 <8.4", ["8.1.0", "8.3.9"], ["8.0.9", "8.4.0"]),
        (">=8.1,<8.4", ["8.1.0", "8.3.9"], ["8.0.9", "8.4.0"]),
        (">=8.1, <8.4", ["8.3.9"], ["8.4.0"]),
        (">=8.1 , <8.4", ["8.3.9"], ["8.4.0"]),
        (">= 8.1", ["8.1.0"], ["8.0.9"]),
        (">8.1", ["8.1.1"], ["8.1.0"]),
        ("<=8.2", ["8.2.0"], ["8.2.1"]),
        ("8.1 - 8.3", ["8.1.0", "8.3.9"], ["8.0.9", "8.4.0"]),
        ("8.1 - 8.3.2", ["8.3.2"], ["8.3.3"]),
        ("^7.4 || ^8.0", ["7.4.1", "8.3.0"], ["7.3.0", "9.0.0"]),
        ("^7.4 | ^8.0", ["7.4.1", "8.3.0"], ["7.3.0"]),
        ("8.2.1", ["8.2.1"], ["8.2.0", "8.2.2"]),
        ("==8.2.1", ["8.2.1"], ["8.2.2"]),
        ("8.2", ["8.2.0"], ["8.2.1"]),
        ("!=8.2.0", ["8.2.1"], ["8.2.0"]),
        ("v8.2.1", ["8.2.1"], ["8.2.0"]),
        (" ^8.2 ", ["8.3.0"], ["8.1.0"]),
    ],
)
def test_constraint_admits_and_rejects_versions(
    constraint: str, admitted: list[str], rejected: list[str]
) -> None:
    for version in admitted:
        assert satisfies(version, constraint), (version, constraint)
    for version in rejected:
        assert not satisfies(version, constraint), (version, constraint)


@pytest.mark.parametrize(
    "constraint",
    [
        "",
        "   ",
        "^8.2@dev",
        "dev-main",
        ">=",
        "abc",
        "^8.2 ||",
        "8.1 -",
        "^^8",
        "^8.1,",
        ",^8.1",
        "^8.1,,^8.2",
        "^8.1, ,^8.2",
        "> =8.1",
        ">= =8.1",
    ],
)
def test_unreadable_constraint_is_refused_not_guessed(constraint: str) -> None:
    with pytest.raises(UnsupportedConstraintError):
        satisfies("8.3.0", constraint)


def test_installed_version_with_a_suffix_is_compared_by_its_numbers() -> None:
    assert satisfies("8.3.6-1ubuntu1", "^8.3")
    with pytest.raises(UnsupportedConstraintError):
        satisfies("unknown", "^8.3")


def test_oversized_number_is_refused() -> None:
    with pytest.raises(UnsupportedConstraintError):
        satisfies("8.3.0", "^" + "9" * 5000)
    with pytest.raises(UnsupportedConstraintError):
        satisfies("9" * 5000, "^8.3")
