"""Read, validate, and export canonical language knowledge documents."""

from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path
from typing import Protocol, cast

from open_apprentice.content import installed_documents
from open_apprentice.environment import LocalEnvironment, atomic_write
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import LanguageKnowledge


class KnowledgeStore(Protocol):
    """Storage boundary used by language knowledge consumers."""

    def list_languages(self) -> tuple[str, ...]: ...

    def get(self, language_id: str) -> LanguageKnowledge: ...


class JsonKnowledgeStore:
    """Load packaged JSON models without coupling consumers to file layout.

    With an environment, models from installed content packages are added
    to the bundled ones (ADR 0026); without one, only bundled models load.
    """

    def __init__(self, environment: LocalEnvironment | None = None) -> None:
        self.environment = environment
        self._installed: dict[str, dict[str, object]] | None = None

    def _installed_models(self) -> dict[str, dict[str, object]]:
        if self._installed is None:
            self._installed = {
                item.stem: item.document
                for _, item in installed_documents(self.environment, "knowledge")
            }
        return self._installed

    def _bundled_languages(self) -> tuple[str, ...]:
        directory = files("open_apprentice").joinpath("knowledge")
        return tuple(
            sorted(
                path.name.removesuffix(".json")
                for path in directory.iterdir()
                if path.name.endswith(".json")
            )
        )

    def list_languages(self) -> tuple[str, ...]:
        return tuple(sorted({*self._bundled_languages(), *self._installed_models()}))

    def get(self, language_id: str) -> LanguageKnowledge:
        if language_id in self._bundled_languages():
            resource = files("open_apprentice").joinpath(
                "knowledge", f"{language_id}.json"
            )
            with resource.open("r", encoding="utf-8") as model_file:
                return _load(model_file.read(), f"knowledge model {language_id!r}")
        installed = self._installed_models().get(language_id)
        if installed is None:
            raise InvalidInputError(f"No language knowledge model for {language_id!r}.")
        return LanguageKnowledge.from_dict(installed)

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
