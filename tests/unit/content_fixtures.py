"""Build content packages for tests (FEATURE-036).

The fixture package teaches a made-up language, "toy", whose content is the
bundled Go content under new IDs, so every document is realistic and valid.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable, Iterable
from importlib.resources import files
from pathlib import Path

from open_apprentice.curriculum.generation import knowledge_fingerprint
from open_apprentice.curriculum.models import Curriculum
from open_apprentice.curriculum.store import _content_digest
from open_apprentice.knowledge.models import LanguageKnowledge

MANIFEST = "content-package.json"
TOY_CURRICULUM = "toy-curriculum"
TOY_TAXONOMY = "toy-competencies"
TOY_ASSESSMENT = "toy-strings-practical"
ALL_PARTS = ("knowledge", "curriculum", "approval", "taxonomy", "assessment")


def _rename_language(value: object) -> None:
    """Set every language_id "go" in a document to "toy"."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "language_id" and item == "go":
                value[key] = "toy"
            else:
                _rename_language(item)
    elif isinstance(value, list):
        for item in value:
            _rename_language(item)


def _bundled(*parts: str) -> dict[str, object]:
    resource = files("open_apprentice").joinpath(*parts)
    return json.loads(resource.read_text(encoding="utf-8"))


def toy_documents(
    version: str = "1.0.0", parts: Iterable[str] = ALL_PARTS
) -> dict[str, object]:
    """Relative path -> JSON document for a valid toy package."""
    parts = set(parts)
    documents: dict[str, object] = {}
    knowledge_raw = copy.deepcopy(_bundled("knowledge", "go.json"))
    _rename_language(knowledge_raw)
    knowledge_raw["language"]["name"] = "Toy"  # type: ignore[index]
    knowledge = LanguageKnowledge.from_dict(knowledge_raw)
    fingerprint = knowledge_fingerprint(knowledge)
    if "knowledge" in parts:
        documents["knowledge/toy.json"] = knowledge.to_dict()
    curriculum_raw = copy.deepcopy(_bundled("curricula", "go-go1-27-0.3.0.json"))
    curriculum_raw.update(
        curriculum_id=TOY_CURRICULUM,
        curriculum_version=version,
        name="Toy curriculum",
        status="draft",
    )
    _rename_language(curriculum_raw)
    curriculum_raw["knowledge_model"]["fingerprint"] = fingerprint  # type: ignore[index]
    curriculum_raw["knowledge_model"]["snapshot_ref"] = fingerprint  # type: ignore[index]
    if "curriculum" in parts:
        documents[f"curricula/{TOY_CURRICULUM}-{version}.json"] = curriculum_raw
        documents[f"curricula/snapshots/{fingerprint.removeprefix('sha256:')}.json"] = (
            knowledge.to_dict()
        )
    if "approval" in parts:
        curriculum = Curriculum.from_dict(curriculum_raw)
        documents[f"curricula/approvals/{TOY_CURRICULUM}-{version}.json"] = {
            "schema_version": 1,
            "curriculum_id": TOY_CURRICULUM,
            "curriculum_version": version,
            "content_digest": _content_digest(curriculum),
            "review": {
                "status": "approved",
                "reviewer": "Toy Maintainer",
                "reviewed_on": "2026-12-17",
                "method": "toy package review",
            },
        }
    if "taxonomy" in parts:
        taxonomy = copy.deepcopy(
            _bundled("taxonomies", "go-go1-27-competencies-1.1.0.json")
        )
        _rename_language(taxonomy)
        taxonomy["taxonomy_id"] = TOY_TAXONOMY
        taxonomy["taxonomy_version"] = "1.0.0"
        taxonomy["curriculum"] = {
            "curriculum_id": TOY_CURRICULUM,
            "curriculum_version": version,
        }
        for competency in taxonomy["competencies"]:  # type: ignore[union-attr]
            competency["taxonomy_version"] = f"{TOY_TAXONOMY}@1.0.0"
        documents[f"taxonomies/{TOY_TAXONOMY}-1.0.0.json"] = taxonomy
    if "assessment" in parts:
        assessment = copy.deepcopy(
            _bundled("assessments", "go-strings-and-text-practical-1.0.0.json")
        )
        assessment["assessment_id"] = TOY_ASSESSMENT
        documents[f"assessments/{TOY_ASSESSMENT}-1.0.0.json"] = assessment
    return documents


def write_package(
    root: Path,
    documents: dict[str, object],
    *,
    package_id: str = "toy-content",
    version: str = "1.0.0",
    manifest: Callable[[dict[str, object]], None] | None = None,
) -> Path:
    """Write the documents and a manifest that lists each with its digest."""
    root.mkdir(parents=True, exist_ok=True)
    listed = []
    for relative, document in sorted(documents.items()):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        data = (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode()
        path.write_bytes(data)
        listed.append({"path": relative, "sha256": hashlib.sha256(data).hexdigest()})
    document: dict[str, object] = {
        "schema_version": 1,
        "package_id": package_id,
        "version": version,
        "name": "Toy content",
        "description": "A made-up language for testing content packages.",
        "license": "CC-BY-4.0",
        "attribution": ["Toy contributors."],
        "requires_open_apprentice": "0.1.0",
        "files": listed,
    }
    if manifest is not None:
        manifest(document)
    (root / MANIFEST).write_text(json.dumps(document, indent=2) + "\n")
    return root


def toy_package(root: Path, **kwargs: object) -> Path:
    version = str(kwargs.pop("curriculum_version", "1.0.0"))
    parts = kwargs.pop("parts", ALL_PARTS)
    return write_package(
        root,
        toy_documents(version, parts),
        **kwargs,  # type: ignore[arg-type]
    )
