"""The language adapter registry: the built-in Go adapter plus installed plugins.

Adapters are code, installed like any Python package and trusted to the same
degree; they are found through the ``open_apprentice.languages`` entry-point
group and never loaded from course or content packages (ADR 0023). An entry
point names a factory that accepts a process executor and returns an
adapter; an adapter class whose constructor takes the executor qualifies.

An adapter that fails to load is recorded with its reason and skipped, so a
broken plugin never stops the built-in adapter or the CLI.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum
from importlib import metadata
from typing import Any, Protocol

from open_apprentice import __version__
from open_apprentice.errors import InvalidInputError, UnsupportedCapabilityError
from open_apprentice.language_intelligence.contract import (
    SUPPORTED_CONTRACT_VERSIONS,
    TEST_EXECUTION_CONTRACT_VERSION,
    AdapterCapability,
    LanguageAdapter,
    TestExecutionAdapter,
    require_capability,
)
from open_apprentice.providers.process import ProcessExecutor, SubprocessExecutor

ENTRY_POINT_GROUP = "open_apprentice.languages"
CORE_DISTRIBUTION = "open-apprentice"

AdapterFactory = Callable[[ProcessExecutor], LanguageAdapter]


class AdapterOrigin(StrEnum):
    BUILT_IN = "built-in"
    THIRD_PARTY = "third-party"


@dataclass(frozen=True)
class LoadedAdapter:
    language_id: str
    display_name: str
    contract_version: int
    distribution: str
    distribution_version: str | None
    origin: AdapterOrigin
    capabilities: tuple[str, ...]


@dataclass(frozen=True)
class AdapterLoadFailure:
    entry_point: str
    distribution: str | None
    reason: str


class _EntryPoint(Protocol):
    name: str

    def load(self) -> Any: ...


def _builtin_factories() -> tuple[AdapterFactory, ...]:
    from open_apprentice.language_intelligence.go import GoLanguageAdapter

    return (GoLanguageAdapter,)


def _capabilities(
    adapter: LanguageAdapter, language_id: str, distribution: str
) -> frozenset[AdapterCapability]:
    declared = getattr(adapter, "capabilities", None)
    if not isinstance(declared, frozenset | set) or not all(
        isinstance(item, AdapterCapability) for item in declared
    ):
        raise InvalidInputError(
            f"Language adapter {language_id!r} from {distribution} must declare "
            "its capabilities as a set of AdapterCapability values."
        )
    return frozenset(declared)


class LanguageAdapterRegistry:
    """Hold adapter factories by language; refuse duplicates and unknown contracts."""

    def __init__(
        self,
        *,
        builtins: Iterable[AdapterFactory] | None = None,
        entry_points: Iterable[_EntryPoint] | None = None,
    ) -> None:
        self._factories: dict[str, AdapterFactory] = {}
        self._adapters: dict[str, LanguageAdapter] = {}
        self._loaded: dict[str, LoadedAdapter] = {}
        self._failures: list[AdapterLoadFailure] = []
        self._source_owners: dict[str, str] = {}
        for factory in _builtin_factories() if builtins is None else builtins:
            self.register(
                factory,
                origin=AdapterOrigin.BUILT_IN,
                distribution=CORE_DISTRIBUTION,
                distribution_version=__version__,
            )
        for entry_point in entry_points or ():
            self._load_entry_point(entry_point)

    def register(
        self,
        factory: AdapterFactory,
        *,
        origin: AdapterOrigin = AdapterOrigin.THIRD_PARTY,
        distribution: str = "unknown",
        distribution_version: str | None = None,
    ) -> LanguageAdapter:
        adapter = factory(SubprocessExecutor())
        language_id = getattr(adapter, "language_id", None)
        if not isinstance(language_id, str) or not re.fullmatch(
            r"[a-z][a-z0-9_-]*", language_id
        ):
            raise InvalidInputError(
                f"Language adapter from {distribution} has no valid language_id; "
                "use a stable lowercase identifier."
            )
        contract_version = getattr(adapter, "contract_version", None)
        if contract_version not in SUPPORTED_CONTRACT_VERSIONS:
            supported = ", ".join(str(v) for v in sorted(SUPPORTED_CONTRACT_VERSIONS))
            raise InvalidInputError(
                f"Language adapter {language_id!r} from {distribution} uses contract "
                f"version {contract_version!r}; this OpenApprentice supports "
                f"{supported}. Install an adapter release built for it."
            )
        if not isinstance(adapter, LanguageAdapter):
            raise InvalidInputError(
                f"Language adapter {language_id!r} from {distribution} does not "
                "implement the language adapter contract."
            )
        capabilities = _capabilities(adapter, language_id, distribution)
        if AdapterCapability.TEST_EXECUTION in capabilities:
            if contract_version < TEST_EXECUTION_CONTRACT_VERSION:
                raise InvalidInputError(
                    f"Language adapter {language_id!r} from {distribution} declares "
                    f"test execution under contract version {contract_version}; it "
                    f"needs contract version {TEST_EXECUTION_CONTRACT_VERSION}."
                )
            if not isinstance(adapter, TestExecutionAdapter):
                raise InvalidInputError(
                    f"Language adapter {language_id!r} from {distribution} declares "
                    "test execution but does not implement it."
                )
        if language_id in self._factories:
            existing = self._loaded[language_id]
            raise InvalidInputError(
                f"Language {language_id!r} is already provided by "
                f"{existing.distribution}; uninstall one of the adapters from "
                f"{existing.distribution} and {distribution}."
            )
        source_ids: dict[str, str] = {}
        if AdapterCapability.DOCUMENTATION_SOURCES in capabilities:
            for source in adapter.documentation_sources():
                if source.language_id != language_id:
                    raise InvalidInputError(
                        f"Language adapter {language_id!r} from {distribution} "
                        f"registers source {source.source_id!r} for another "
                        "language."
                    )
                owner = self._source_owners.get(source.source_id)
                if owner is not None or source.source_id in source_ids:
                    raise InvalidInputError(
                        f"Documentation source {source.source_id!r} from "
                        f"{distribution} is already registered for "
                        f"{owner or language_id!r}; source IDs share one cache and "
                        "must be unique across adapters."
                    )
                source_ids[source.source_id] = language_id
        # Build every record before changing any state, so a refused adapter
        # leaves the registry exactly as it was.
        loaded = LoadedAdapter(
            language_id=language_id,
            display_name=str(adapter.display_name),
            contract_version=adapter.contract_version,
            distribution=distribution,
            distribution_version=distribution_version,
            origin=origin,
            capabilities=tuple(sorted(item.value for item in capabilities)),
        )
        self._factories[language_id] = factory
        self._adapters[language_id] = adapter
        self._loaded[language_id] = loaded
        self._source_owners.update(source_ids)
        return adapter

    def _load_entry_point(self, entry_point: _EntryPoint) -> None:
        distribution = getattr(entry_point, "dist", None)
        name = getattr(distribution, "name", None)
        version = getattr(distribution, "version", None)
        try:
            factory = entry_point.load()
            self.register(
                factory,
                origin=AdapterOrigin.THIRD_PARTY,
                distribution=name or entry_point.name,
                distribution_version=version,
            )
        except Exception as exc:  # a broken plugin must not stop the CLI
            self._failures.append(
                AdapterLoadFailure(
                    entry_point=entry_point.name,
                    distribution=name,
                    reason=str(exc) or type(exc).__name__,
                )
            )

    def ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters))

    def adapters(self) -> tuple[LanguageAdapter, ...]:
        return tuple(self._adapters[language_id] for language_id in self.ids())

    def loaded(self) -> tuple[LoadedAdapter, ...]:
        return tuple(self._loaded[language_id] for language_id in self.ids())

    def failures(self) -> tuple[AdapterLoadFailure, ...]:
        return tuple(self._failures)

    def get(
        self, language_id: str, operation: str = "language support"
    ) -> LanguageAdapter:
        adapter = self._adapters.get(language_id)
        if adapter is None:
            raise UnsupportedCapabilityError(language_id, operation)
        return adapter

    def require(
        self,
        language_id: str,
        capability: AdapterCapability,
        operation: str,
    ) -> LanguageAdapter:
        adapter = self.get(language_id, operation)
        require_capability(adapter, capability, operation)
        return adapter

    def create(
        self, language_id: str, process_executor: ProcessExecutor
    ) -> LanguageAdapter:
        """Return a fresh adapter that runs commands through the given executor."""
        self.get(language_id)
        return self._factories[language_id](process_executor)


def installed_entry_points() -> Iterable[_EntryPoint]:
    """Adapter entry points of installed distributions; tests replace this."""
    return metadata.entry_points(group=ENTRY_POINT_GROUP)


@functools.cache
def language_registry() -> LanguageAdapterRegistry:
    """The process-wide registry; installed plugins are read once."""
    return LanguageAdapterRegistry(entry_points=installed_entry_points())
