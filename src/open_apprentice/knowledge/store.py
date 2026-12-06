"""Read, validate, and export canonical language knowledge documents."""

from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path
from typing import Protocol, cast

from open_apprentice.environment import atomic_write
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import LanguageKnowledge


class KnowledgeStore(Protocol):
    """Storage boundary used by language knowledge consumers."""

    def list_languages(self) -> tuple[str, ...]: ...

    def get(self, language_id: str) -> LanguageKnowledge: ...


class JsonKnowledgeStore:
    """Load packaged JSON models without coupling consumers to file layout."""

    def list_languages(self) -> tuple[str, ...]:
        directory = files("open_apprentice").joinpath("knowledge")
        return tuple(
            sorted(
                path.name.removesuffix(".json")
                for path in directory.iterdir()
                if path.name.endswith(".json")
            )
        )

    def get(self, language_id: str) -> LanguageKnowledge:
        if language_id not in self.list_languages():
            raise InvalidInputError(f"No language knowledge model for {language_id!r}.")
        resource = files("open_apprentice").joinpath("knowledge", f"{language_id}.json")
        with resource.open("r", encoding="utf-8") as model_file:
            return _load(model_file.read(), f"knowledge model {language_id!r}")

    def import_file(self, path: Path) -> LanguageKnowledge:
        if path.is_symlink() or not path.is_file():
            raise InvalidInputError(
                "Knowledge import requires an existing, non-symbolic-link file."
            )
        return _load(path.read_text(encoding="utf-8"), f"knowledge file {path}")

    def export_file(self, knowledge: LanguageKnowledge, path: Path) -> None:
        document = knowledge.to_dict()
        from open_apprentice.knowledge.models import validate_knowledge_document

        validate_knowledge_document(cast(dict[str, object], document))
        atomic_write(path, json.dumps(document, indent=2, ensure_ascii=False) + "\n")


def _load(content: str, label: str) -> LanguageKnowledge:
    try:
        value = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ConfigurationError(f"Invalid JSON in {label}: {exc.msg}.") from exc
    if not isinstance(value, dict):
        raise ConfigurationError(f"{label} must contain a JSON object.")
    return LanguageKnowledge.from_dict(cast(dict[str, object], value))
