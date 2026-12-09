"""Tests for bundled schemas and safe example documents."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import jsonschema
import pytest
import yaml

from open_apprentice.curriculum.models import validate_curriculum_document
from open_apprentice.environment import (
    packaged_validator,
    schema_document,
    validate_document,
)
from open_apprentice.errors import ConfigurationError
from open_apprentice.knowledge.models import validate_knowledge_document
from open_apprentice.knowledge.store import JsonKnowledgeStore

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "src" / "open_apprentice" / "schemas"


def test_all_bundled_schemas_are_valid_json_schema() -> None:
    for path in SCHEMA_DIR.glob("*.json"):
        schema = json.loads(path.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)


def test_examples_validate_without_personal_data_or_credentials() -> None:
    contracts = {
        "config.yaml": "config",
        "student.yaml": "student",
        "course.yaml": "course",
    }
    for filename, contract in contracts.items():
        document = yaml.safe_load(
            (ROOT / "examples" / filename).read_text(encoding="utf-8")
        )
        validate_document(document, contract)
        assert not any(
            key.lower() in {"password", "token", "api_key", "credential"}
            for key in document
        )


def _count_schema_checks(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    calls: list[object] = []
    original = jsonschema.Draft202012Validator.check_schema

    def counting(schema: object) -> None:
        calls.append(schema)
        original(schema)  # type: ignore[arg-type]

    monkeypatch.setattr(jsonschema.Draft202012Validator, "check_schema", counting)
    packaged_validator.cache_clear()
    return calls


def test_each_packaged_schema_is_checked_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _count_schema_checks(monkeypatch)
    document = yaml.safe_load(
        (ROOT / "examples" / "student.yaml").read_text(encoding="utf-8")
    )

    for _ in range(5):
        validate_document(document, "student")

    assert len(calls) == 1


def test_knowledge_and_curriculum_schemas_are_checked_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    knowledge = JsonKnowledgeStore().get("go").to_dict()
    curriculum = json.loads(
        (ROOT / "src/open_apprentice/curricula/go-go1-27.json").read_text("utf-8")
    )
    calls = _count_schema_checks(monkeypatch)

    for _ in range(3):
        validate_knowledge_document(cast(dict[str, object], knowledge))
        validate_curriculum_document(curriculum)

    assert len(calls) == 2


def test_cached_validation_still_rejects_invalid_documents() -> None:
    packaged_validator.cache_clear()
    document = yaml.safe_load(
        (ROOT / "examples" / "student.yaml").read_text(encoding="utf-8")
    )
    validate_document(document, "student")

    with pytest.raises(ConfigurationError, match="Invalid student"):
        validate_document({**document, "learning_objectives": "x"}, "student")
    with pytest.raises(ConfigurationError, match="Unknown configuration contract"):
        validate_document(document, "no-such-contract")


def test_schema_document_returns_an_independent_copy() -> None:
    first = schema_document("student")
    first["properties"] = {}

    assert schema_document("student")["properties"] != {}
