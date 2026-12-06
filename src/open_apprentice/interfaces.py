"""Small interfaces separating the CLI from local implementations."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol


class ConfigurationValidator(Protocol):
    def load(self, path: Path, contract: str) -> dict[str, object]: ...

    def validate(self, document: dict[str, object], contract: str) -> None: ...


class ProviderRegistry(Protocol):
    def providers(self) -> dict[str, object]: ...

    def provider_status(self) -> list[dict[str, object]]: ...

    def select_provider(self, provider_id: str | None) -> None: ...


class LanguageRegistry(Protocol):
    def languages(self) -> dict[str, object]: ...

    def add_language(self, language_id: str, version: str | None = None) -> None: ...

    def remove_language(self, language_id: str) -> None: ...

    def select_language(self, language_id: str) -> None: ...


class CourseRegistry(Protocol):
    def courses(self) -> dict[str, object]: ...

    def add_course(self, course_path: Path) -> dict[str, object]: ...

    def remove_course(self, course_id: str) -> None: ...

    def switch_course(self, course_id: str) -> None: ...


class EnvironmentDetector(Protocol):
    def detect(self) -> dict[str, object]: ...


class LearningSessionManager(Protocol):
    def start_session(self) -> dict[str, object]: ...

    def stop_session(self, interrupted: bool = False) -> dict[str, object]: ...


class StudentRecordAccess(Protocol):
    def profile(self) -> dict[str, object]: ...

    def session_records(self) -> list[dict[str, object]]: ...


class WorkspaceManager(Protocol):
    def set_workspace(
        self,
        path: Path,
        *,
        approve_ignore_update: bool,
        confirm_ignore_update: Callable[[], bool],
    ) -> tuple[Path, str | None]: ...
