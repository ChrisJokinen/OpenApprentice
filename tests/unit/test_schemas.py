"""Tests for bundled schemas and safe example documents."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import yaml

from open_apprentice.environment import validate_document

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
