"""Bundled original educational material carries its CC BY 4.0 license (ADR 0010)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "open_apprentice"
CONTENT_LICENSE = "CC-BY-4.0"


@pytest.mark.parametrize(
    "path",
    sorted(
        [
            *(PACKAGE / "curricula").glob("*.json"),
            *(PACKAGE / "taxonomies").glob("*.json"),
        ]
    ),
    ids=lambda path: path.name,
)
def test_bundled_content_declares_the_content_license(path: Path) -> None:
    document = json.loads(path.read_text(encoding="utf-8"))

    assert document["license"] == CONTENT_LICENSE
    assert any(
        "OpenApprentice contributors" in item for item in document["attribution"]
    )


def test_repository_ships_the_content_license_text() -> None:
    text = (ROOT / "LICENSE-CONTENT").read_text(encoding="utf-8")

    assert text.startswith("Attribution 4.0 International")
    assert "Creative Commons Attribution 4.0 International Public License" in text
