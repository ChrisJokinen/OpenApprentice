"""Bundled original educational material carries its CC BY 4.0 license (ADR 0010)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from open_apprentice.curriculum.models import Curriculum
from open_apprentice.curriculum.store import _content_digest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "open_apprentice"
CONTENT_LICENSE = "CC-BY-4.0"

# Bundled curriculum revisions shipped before ADR 0010, with the content digest
# that learners' review histories record. A shipped revision never changes:
# editing it in place makes every stored review history for it fail with
# "Curriculum content changed after review". The README license statement
# covers these files; a new revision declares the license in its own field.
PRE_LICENSE_CURRICULA = {
    (
        "go-go1-27-curriculum",
        "0.1.0",
    ): "sha256:75b5f53d9b17aa2d803e49d12720329248936d0cb7cd94d0014986055b347c86",
}


def _bundled_curricula() -> list[Curriculum]:
    return [
        Curriculum.from_dict(json.loads(path.read_text(encoding="utf-8")))
        for path in sorted((PACKAGE / "curricula").glob("*.json"))
    ]


@pytest.mark.parametrize(
    "path",
    sorted((PACKAGE / "taxonomies").glob("*.json")),
    ids=lambda path: path.name,
)
def test_bundled_taxonomies_declare_the_content_license(path: Path) -> None:
    document = json.loads(path.read_text(encoding="utf-8"))

    assert document["license"] == CONTENT_LICENSE
    assert any(
        "OpenApprentice contributors" in item for item in document["attribution"]
    )


def test_new_bundled_curricula_declare_the_content_license() -> None:
    for curriculum in _bundled_curricula():
        key = (curriculum.curriculum_id, curriculum.curriculum_version)
        if key in PRE_LICENSE_CURRICULA:
            continue
        assert curriculum.license == CONTENT_LICENSE, key
        assert any(
            "OpenApprentice contributors" in item for item in curriculum.attribution
        ), key


def test_shipped_curriculum_revisions_are_never_edited_in_place() -> None:
    shipped = {
        (item.curriculum_id, item.curriculum_version): _content_digest(item)
        for item in _bundled_curricula()
    }

    for key, digest in PRE_LICENSE_CURRICULA.items():
        assert shipped[key] == digest, (
            f"{key[0]}@{key[1]} changed; publish a new revision instead."
        )


def test_repository_ships_the_content_license_text() -> None:
    text = (ROOT / "LICENSE-CONTENT").read_text(encoding="utf-8")

    assert text.startswith("Attribution 4.0 International")
    assert "Creative Commons Attribution 4.0 International Public License" in text
