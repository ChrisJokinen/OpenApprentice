"""Assessment definitions shipped with the package (FEATURE-019).

The catalog is read-only packaged content. A learner copies a definition into
the local store with ``apprentice assessment import --bundled ID``; validating,
publishing, and attempting it then follow the local assessment workflow.
"""

from __future__ import annotations

import json
from importlib.resources import files
from typing import cast

from open_apprentice.assessment.models import Assessment, assessment_from_dict
from open_apprentice.content import installed_documents
from open_apprentice.environment import LocalEnvironment, validate_document
from open_apprentice.errors import (
    ConfigurationError,
    InvalidInputError,
    UnsupportedEnvironmentError,
)


def bundled_assessments(
    environment: LocalEnvironment | None = None,
) -> tuple[Assessment, ...]:
    """Every shipped definition, ordered by id and version.

    A definition that is not valid JSON, fails its schema, is not named
    ``<assessment_id>-<version>.json``, or repeats another's id and version is
    a packaging error. With an environment, definitions from installed
    content packages are added (ADR 0026).
    """
    assessments: dict[tuple[str, str], Assessment] = {}
    for name, raw in _bundled_assessment_documents():
        try:
            validate_document(raw, "assessment_definition")
            assessment = assessment_from_dict(cast(dict[str, object], raw))
        except (InvalidInputError, UnsupportedEnvironmentError) as exc:
            # InvalidInputError covers schema failures (ConfigurationError) and
            # model checks the schema cannot express.
            raise ConfigurationError(f"Bundled assessment {name}: {exc}") from exc
        key = (assessment.assessment_id, assessment.version)
        if name != f"{key[0]}-{key[1]}.json":
            raise ConfigurationError(
                f"Bundled assessment {name} must be named {key[0]}-{key[1]}.json."
            )
        if key in assessments:
            raise ConfigurationError(
                f"Bundled assessment {name} repeats {key[0]}@{key[1]}."
            )
        assessments[key] = assessment
    for _, item in installed_documents(environment, "assessment"):
        # The package passed its checks, so nothing here repeats bundled
        # content (Q-077).
        assessment = assessment_from_dict(item.document)
        assessments[(assessment.assessment_id, assessment.version)] = assessment
    return tuple(assessments[key] for key in sorted(assessments))


def bundled_assessment(
    assessment_id: str,
    version: str | None = None,
    *,
    environment: LocalEnvironment | None = None,
) -> Assessment:
    """One shipped definition; without a version, the highest one shipped."""
    matches = [
        item
        for item in bundled_assessments(environment)
        if item.assessment_id == assessment_id
        and (version is None or item.version == version)
    ]
    if not matches:
        reference = assessment_id if version is None else f"{assessment_id}@{version}"
        raise InvalidInputError(
            f"Assessment {reference} is not in the catalog. "
            "Run `apprentice assessment catalog` to list shipped assessments."
        )
    return max(matches, key=lambda item: _version_key(item.version))


def _version_key(version: str) -> tuple[tuple[int, ...], bool]:
    """Order by numeric core; a pre-release sorts below its release."""
    core, _, prerelease = version.split("+", 1)[0].partition("-")
    return tuple(int(part) for part in core.split(".")), not prerelease


def _bundled_assessment_documents() -> tuple[tuple[str, object], ...]:
    """Packaged definitions as (file name, parsed JSON)."""
    directory = files("open_apprentice").joinpath("assessments")
    try:
        resources = sorted(
            (item for item in directory.iterdir() if item.name.endswith(".json")),
            key=lambda item: item.name,
        )
    except FileNotFoundError:
        return ()
    documents: list[tuple[str, object]] = []
    for resource in resources:
        try:
            with resource.open("r", encoding="utf-8") as document:
                documents.append((resource.name, json.load(document)))
        except json.JSONDecodeError as exc:
            raise ConfigurationError(
                f"Bundled assessment {resource.name} is not valid JSON: {exc.msg}."
            ) from exc
    return tuple(documents)
