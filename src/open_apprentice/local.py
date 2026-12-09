"""Local implementations for registries, configuration, and session records."""

from __future__ import annotations

import importlib
import json
import os
import re
import stat
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Protocol, cast

import yaml

from open_apprentice import __version__
from open_apprentice.environment import (
    MODES,
    LocalEnvironment,
    atomic_write,
    detect_environment,
    detect_language,
    language_ids,
    language_metadata,
    load_json,
    load_yaml,
    new_session,
    resolve_workspace,
    safe_child,
    tool_detections,
    utc_now,
    validate_document,
    write_json,
    write_yaml,
)
from open_apprentice.errors import (
    ConfigurationError,
    InvalidInputError,
    MissingConfigurationError,
    UnsafePathError,
    UnsupportedEnvironmentError,
)
from open_apprentice.providers.registry import (
    provider_configuration,
    provider_registry,
    validate_provider_configuration,
)


class _WindowsLocking(Protocol):
    LK_NBLCK: int
    LK_UNLCK: int

    def locking(self, descriptor: int, mode: int, length: int) -> None: ...


@contextmanager
def mutation_lock(path: Path) -> Iterator[None]:
    """Serialize local mutations; OS locks are released automatically on exit."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        if os.name == "nt":
            msvcrt = cast(_WindowsLocking, importlib.import_module("msvcrt"))

            if os.fstat(descriptor).st_size == 0:
                os.write(descriptor, b"\0")
            os.lseek(descriptor, 0, os.SEEK_SET)
            deadline = time.monotonic() + 2
            while True:
                try:
                    msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if time.monotonic() >= deadline:
                        raise InvalidInputError(
                            "Another OpenApprentice command is modifying this "
                            "environment. Retry shortly."
                        ) from exc
                    time.sleep(0.05)
        else:
            import fcntl

            deadline = time.monotonic() + 2
            while True:
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError as exc:
                    if time.monotonic() >= deadline:
                        raise InvalidInputError(
                            "Another OpenApprentice command is modifying this "
                            "environment. Retry shortly."
                        ) from exc
                    time.sleep(0.05)
        yield
    finally:
        if os.name == "nt":
            msvcrt = cast(_WindowsLocking, importlib.import_module("msvcrt"))

            os.lseek(descriptor, 0, os.SEEK_SET)
            try:
                msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        else:
            import fcntl

            fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def sanitize(document: object) -> object:
    if isinstance(document, dict):
        redacted: dict[str, object] = {}
        for key, value in document.items():
            if re.search(
                r"(secret|token|password|credential|api[_-]?key)", str(key), re.I
            ):
                redacted[str(key)] = "[redacted]"
            else:
                redacted[str(key)] = sanitize(value)
        return redacted
    if isinstance(document, list):
        return [sanitize(value) for value in document]
    return document


class LocalServices:
    """Operations over one initialized, student-controlled environment."""

    def __init__(self, environment: LocalEnvironment) -> None:
        self.environment = environment

    def config(self) -> dict[str, Any]:
        return load_yaml(self.environment.config_path, "config")

    def profile(self) -> dict[str, Any]:
        return load_yaml(self.environment.profile_path, "student")

    def providers(self) -> dict[str, Any]:
        return load_yaml(self.environment.providers_path, "providers")

    def languages(self) -> dict[str, Any]:
        return load_yaml(self.environment.languages_path, "languages")

    def courses(self) -> dict[str, Any]:
        return load_yaml(self.environment.courses_path, "courses")

    def state(self) -> dict[str, Any]:
        return load_json(self.environment.state_path, "state")

    def save_config(self, config: dict[str, Any]) -> None:
        write_yaml(self.environment.config_path, config, "config")

    def save_providers(self, providers: dict[str, Any]) -> None:
        write_yaml(self.environment.providers_path, providers, "providers")

    def save_languages(self, languages: dict[str, Any]) -> None:
        write_yaml(self.environment.languages_path, languages, "languages")

    def save_courses(self, courses: dict[str, Any]) -> None:
        write_yaml(self.environment.courses_path, courses, "courses")

    def save_state(self, state: dict[str, Any]) -> None:
        write_json(self.environment.state_path, state, "state")

    def add_language(self, language_id: str, version: str | None = None) -> None:
        adapter_metadata = language_metadata(language_id)
        if adapter_metadata is None:
            raise InvalidInputError(
                f"Unknown language {language_id!r}. Registered language IDs: "
                f"{', '.join(language_ids())}."
            )
        if version is not None and not re.fullmatch(r"[A-Za-z0-9._+-]+", version):
            raise InvalidInputError("Language version contains unsupported characters.")
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            languages = self.languages()
            entries = languages["languages"]
            existing = next(
                (entry for entry in entries if entry["id"] == language_id), None
            )
            if existing is not None:
                if version is not None:
                    existing["version"] = version
            else:
                entries.append({"id": language_id, "version": version})
            metadata = {
                "schema_version": 1,
                **adapter_metadata,
            }
            metadata_path = safe_child(
                self.environment.control, "languages", language_id, "language.yaml"
            )
            if metadata_path.exists():
                load_yaml(metadata_path, "language")
            else:
                write_yaml(metadata_path, metadata, "language")
            self.save_languages(languages)
            config = self.config()
            if config["selected_language"] is None:
                config["selected_language"] = language_id
                self.save_config(config)

    def select_language(self, language_id: str) -> None:
        if not any(item["id"] == language_id for item in self.languages()["languages"]):
            raise InvalidInputError(f"Language {language_id!r} is not registered.")
        config = self.config()
        config["selected_language"] = language_id
        self.save_config(config)

    def remove_language(self, language_id: str) -> None:
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            languages = self.languages()
            remaining = [
                entry for entry in languages["languages"] if entry["id"] != language_id
            ]
            if len(remaining) == len(languages["languages"]):
                raise InvalidInputError(f"Language {language_id!r} is not registered.")
            languages["languages"] = remaining
            self.save_languages(languages)
            config = self.config()
            if config["selected_language"] == language_id:
                config["selected_language"] = None
                self.save_config(config)

    def select_provider(self, provider_id: str | None) -> None:
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            providers = self.providers()
            if provider_id is not None and not any(
                item["id"] == provider_id for item in providers["providers"]
            ):
                raise InvalidInputError(f"Provider {provider_id!r} is not registered.")
            providers["selected_provider"] = provider_id
            self.save_providers(providers)

    def provider_status(self) -> list[dict[str, object]]:
        providers = self.providers()
        validate_provider_configuration(providers)
        registry = provider_registry()
        results: list[dict[str, object]] = []
        for provider in providers["providers"]:
            provider_id = str(provider["id"])
            configuration = provider_configuration(providers, provider_id)
            discovery = registry.get(provider_id).discover(configuration)
            results.append(
                {
                    **provider,
                    "installed": discovery.installed,
                    "executable_available": discovery.executable_available,
                    "compatible_version": discovery.compatible_version,
                    "executable_path": discovery.executable_path,
                    "version": discovery.version,
                    "authentication_status": discovery.authentication_status.value,
                    "operational_status": discovery.operational_status.value,
                    "diagnostic": discovery.diagnostic,
                    "capabilities": [
                        {
                            "id": item.capability.value,
                            "status": item.status.value,
                            "evidence": item.evidence,
                            "source_url": item.source_url,
                            "verified": item.verified,
                            "limitations": item.limitations,
                        }
                        for item in discovery.capabilities
                    ],
                }
            )
        return results

    def add_course(self, source: Path) -> dict[str, Any]:
        if source.is_symlink():
            raise UnsafePathError("Course directories cannot be symbolic links.")
        directory = source.expanduser().resolve()
        if not directory.is_dir():
            raise InvalidInputError(f"Course directory does not exist: {directory}")
        manifest_path = directory / "course.yaml"
        if manifest_path.is_symlink():
            raise UnsafePathError("Course metadata cannot be a symbolic link.")
        try:
            manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise InvalidInputError(
                f"Course directory must contain a valid course.yaml: {directory}"
            ) from exc
        except (OSError, UnicodeError, yaml.YAMLError) as exc:
            raise ConfigurationError(f"Could not read course metadata: {exc}") from exc
        validate_document(manifest, "course")
        languages = {entry["id"] for entry in self.languages()["languages"]}
        if manifest["language_id"] not in languages:
            raise InvalidInputError(
                f"Course language {manifest['language_id']!r} must be registered first."
            )
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            courses = self.courses()
            if any(entry["id"] == manifest["id"] for entry in courses["courses"]):
                raise InvalidInputError(
                    f"Course {manifest['id']!r} is already registered."
                )
            registration = {
                "id": manifest["id"],
                "path": str(directory),
                "language_id": manifest["language_id"],
                "supported_versions": manifest["supported_versions"],
                "name": manifest["name"],
            }
            courses["courses"].append(registration)
            self.save_courses(courses)
        return registration

    def remove_course(self, course_id: str) -> None:
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            courses = self.courses()
            remaining = [item for item in courses["courses"] if item["id"] != course_id]
            if len(remaining) == len(courses["courses"]):
                raise InvalidInputError(f"Course {course_id!r} is not registered.")
            courses["courses"] = remaining
            self.save_courses(courses)
            config = self.config()
            if config["active_course"] == course_id:
                config["active_course"] = None
                self.save_config(config)

    def switch_course(self, course_id: str) -> None:
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            course = next(
                (item for item in self.courses()["courses"] if item["id"] == course_id),
                None,
            )
            if course is None:
                raise InvalidInputError(f"Course {course_id!r} is not registered.")
            if not any(
                item["id"] == course["language_id"]
                for item in self.languages()["languages"]
            ):
                raise InvalidInputError(
                    f"Course language {course['language_id']!r} is not registered."
                )
            config = self.config()
            config["active_course"] = course_id
            config["selected_language"] = course["language_id"]
            self.save_config(config)

    def select_mode(self, mode: str) -> None:
        if mode not in MODES:
            raise InvalidInputError(
                f"Unknown learning mode {mode!r}. Choose one of: {', '.join(MODES)}."
            )
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            config = self.config()
            config["learning_mode"] = mode
            self.save_config(config)

    def set_workspace(
        self,
        path: Path,
        *,
        approve_ignore_update: bool,
        confirm_ignore_update: Callable[[], bool],
    ) -> tuple[Path, str | None]:
        target = resolve_workspace(self.environment, path)
        target.mkdir(parents=True, exist_ok=True, mode=0o700)
        warning = self.ensure_gitignore(
            target,
            approve_existing=approve_ignore_update,
            confirm=confirm_ignore_update,
        )
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            config = self.config()
            config["workspace"] = str(target)
            self.save_config(config)
        return target, warning

    def session_records(self) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        if not self.environment.sessions_path.exists():
            return records
        for path in sorted(self.environment.sessions_path.glob("*.json")):
            if path.is_symlink():
                raise UnsafePathError(
                    f"Refusing symbolic link in session records: {path}"
                )
            records.append(load_json(path, "session"))
        return records

    def start_session(self) -> dict[str, Any]:
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            config = self.config()
            selected = config["selected_language"]
            language = next(
                (
                    item
                    for item in self.languages()["languages"]
                    if item["id"] == selected
                ),
                None,
            )
            if language is None:
                raise InvalidInputError(
                    "Register and select a language before starting a session."
                )
            records = self.session_records()
            state = self.state()
            active = [record for record in records if record["status"] == "active"]
            state_session_id = state["active_session_id"]
            if state_session_id is not None and not any(
                record["session_id"] == state_session_id
                and record["status"] == "active"
                for record in records
            ):
                raise ConfigurationError(
                    "Local state references a missing or inactive session. "
                    "Preserve the files and repair session state before starting."
                )
            if active:
                raise InvalidInputError(
                    f"Session {active[0]['session_id']} is already active or needs "
                    "recovery. "
                    "Run `apprentice stop --interrupted` to recover it."
                )
            session = new_session(
                language, config["active_course"], config["learning_mode"]
            )
            path = safe_child(
                self.environment.control,
                "records",
                "sessions",
                f"{session['session_id']}.json",
            )
            write_json(path, session, "session", overwrite=False)
            self.save_state(
                {"schema_version": 1, "active_session_id": session["session_id"]}
            )
            return session

    def stop_session(self, interrupted: bool = False) -> dict[str, Any]:
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "mutations.lock")
        ):
            active = [
                record
                for record in self.session_records()
                if record["status"] == "active"
            ]
            if not active:
                raise InvalidInputError("There is no active learning session.")
            if len(active) > 1:
                raise ConfigurationError(
                    "Multiple active session records exist; preserve them and repair "
                    "the session state before continuing."
                )
            session = active[0]
            session["status"] = "interrupted" if interrupted else "completed"
            session["ended_at"] = utc_now()
            path = safe_child(
                self.environment.control,
                "records",
                "sessions",
                f"{session['session_id']}.json",
            )
            write_json(path, session, "session")
            self.save_state({"schema_version": 1, "active_session_id": None})
            return session

    def validate_all(self) -> None:
        self.environment.require_initialized()
        self.profile()
        providers = self.providers()
        validate_provider_configuration(providers)
        languages = self.languages()
        courses = self.courses()
        config = self.config()
        provider_ids = {item["id"] for item in providers["providers"]}
        language_ids = {item["id"] for item in languages["languages"]}
        course_by_id = {item["id"]: item for item in courses["courses"]}
        selected_provider = providers["selected_provider"]
        if selected_provider is not None and selected_provider not in provider_ids:
            raise ConfigurationError(
                f"Selected provider {selected_provider!r} is not registered."
            )
        selected_language = config["selected_language"]
        if selected_language is not None and selected_language not in language_ids:
            raise ConfigurationError(
                f"Selected language {selected_language!r} is not registered."
            )
        active_course = config["active_course"]
        if active_course is not None and active_course not in course_by_id:
            raise ConfigurationError(
                f"Active course {active_course!r} is not registered."
            )
        if (
            active_course is not None
            and selected_language != course_by_id[active_course]["language_id"]
        ):
            raise ConfigurationError(
                f"Active course {active_course!r} is incompatible with the "
                "selected language."
            )
        for course in courses["courses"]:
            if course["language_id"] not in language_ids:
                raise ConfigurationError(
                    f"Course {course['id']!r} refers to unregistered language "
                    f"{course['language_id']!r}; re-register the language or remove "
                    "the course registration."
                )
            manifest = Path(str(course["path"])) / "course.yaml"
            metadata = load_yaml(manifest, "course")
            if (
                metadata["id"] != course["id"]
                or metadata["language_id"] != course["language_id"]
            ):
                raise ConfigurationError(
                    f"Course {course['id']!r} registration no longer matches "
                    f"its metadata at {manifest}."
                )
        state = self.state()
        records = self.session_records()
        ids = {record["session_id"] for record in records}
        active_records = [record for record in records if record["status"] == "active"]
        if len(active_records) > 1:
            raise ConfigurationError(
                "Multiple active session records exist; preserve them and repair "
                "the session state before continuing."
            )
        active_id = state["active_session_id"]
        if active_records and active_id != active_records[0]["session_id"]:
            raise ConfigurationError(
                "The active session record and state.json disagree; recover it "
                "with `apprentice stop --interrupted`."
            )
        if active_id is not None and active_id not in ids:
            raise ConfigurationError(
                "Local state references a missing session record; preserve data "
                "and repair the state file."
            )
        if active_id is not None and not any(
            record["session_id"] == active_id and record["status"] == "active"
            for record in records
        ):
            raise ConfigurationError(
                "Local state references a session that is no longer active; "
                "preserve the record and repair state.json."
            )

    def status(self) -> dict[str, object]:
        issues: list[str] = []
        try:
            self.validate_all()
        except (
            ConfigurationError,
            MissingConfigurationError,
            UnsupportedEnvironmentError,
        ) as exc:
            issues.append(str(exc))
        try:
            config = self.config()
        except (
            ConfigurationError,
            MissingConfigurationError,
            UnsupportedEnvironmentError,
        ) as exc:
            issues.append(str(exc))
            config = {
                "selected_language": None,
                "active_course": None,
                "learning_mode": None,
                "workspace": str(self.environment.root / "workspace"),
            }
        try:
            languages = self.languages()["languages"]
        except (
            ConfigurationError,
            MissingConfigurationError,
            UnsupportedEnvironmentError,
        ) as exc:
            issues.append(str(exc))
            languages = []
        try:
            courses = self.courses()["courses"]
        except (
            ConfigurationError,
            MissingConfigurationError,
            UnsupportedEnvironmentError,
        ) as exc:
            issues.append(str(exc))
            courses = []
        try:
            providers = self.provider_status()
            selected_provider = self.providers()["selected_provider"]
        except (
            ConfigurationError,
            MissingConfigurationError,
            UnsupportedEnvironmentError,
        ) as exc:
            issues.append(str(exc))
            providers = []
            selected_provider = None
        provider = next(
            (item for item in providers if item["id"] == selected_provider), None
        )
        provider_availability = (
            "available"
            if provider is not None and provider["available"]
            else "unavailable"
        )
        language_statuses: list[str] = []
        for language in languages:
            language_id = str(language["id"])
            detection = detect_language(
                language_id,
                str(language["version"]) if language["version"] else None,
            )
            status = (
                "toolchain detection not supported"
                if not detection.get("detection_supported", True)
                else "available"
                if detection["available"]
                else "unavailable"
            )
            if detection.get("version"):
                status += f"; installed {detection['version']}"
            if detection["version_compatible"] is False:
                status += "; version conflict"
                issues.append(
                    f"Selected {language_id} version {language['version']} conflicts "
                    f"with installed version {detection['version']}."
                )
            language_statuses.append(f"{language_id} ({status})")
        return {
            "framework_version": __version__,
            "environment": str(self.environment.root),
            "configuration": "valid" if not issues else "invalid",
            "configuration_issues": list(dict.fromkeys(issues)) or ["none"],
            "selected_provider": (
                "not configured"
                if provider is None
                else f"{provider['name']} ({provider_availability})"
            ),
            "selected_language": config["selected_language"] or "not selected",
            "active_course": config["active_course"] or "not selected",
            "languages": language_statuses,
            "courses": [item["id"] for item in courses],
            "workspace": config["workspace"],
            "student_record": (
                "available" if self.environment.profile_path.is_file() else "missing"
            ),
        }

    def doctor(self) -> tuple[dict[str, object], list[str], list[str]]:
        environment = dict(detect_environment())
        errors: list[str] = []
        warnings: list[str] = []
        adapters, failures = language_adapter_report()
        environment["language_adapters"] = adapters
        environment["language_adapter_failures"] = failures
        for failure in failures:
            warnings.append(
                f"Language adapter {failure['entry_point']!r} from "
                f"{failure['distribution'] or 'an unknown distribution'} failed "
                f"to load and was skipped: {failure['reason']}"
            )
        if not environment["python_supported"]:
            errors.append("Python 3.11 or newer is required.")
        try:
            self.validate_all()
        except (ConfigurationError, MissingConfigurationError) as exc:
            errors.append(str(exc))
        except UnsupportedEnvironmentError as exc:
            errors.append(str(exc))
        except UnsafePathError as exc:
            errors.append(str(exc))
            return environment, errors, warnings
        if self.environment.control.exists():
            if not os.access(self.environment.control, os.R_OK | os.W_OK | os.X_OK):
                errors.append("The .apprentice directory is not readable and writable.")
            for relative in (
                "providers",
                "languages",
                "courses",
                "records/sessions",
                "cache",
                "logs",
                "tmp",
            ):
                required = safe_child(self.environment.control, relative)
                if not required.is_dir():
                    errors.append(f"Required directory is missing: {relative}.")
            if os.name == "posix":
                mode = stat.S_IMODE(self.environment.control.stat().st_mode)
                if mode & 0o077:
                    warnings.append(
                        "The .apprentice directory is accessible to other users; "
                        "restrict its permissions to owner-only."
                    )
            for managed_path in self.environment.control.rglob("*"):
                if managed_path.is_symlink():
                    errors.append(
                        "Managed environment path is a symbolic link: "
                        f"{managed_path.name}"
                    )
                elif managed_path.is_file() and os.name == "posix":
                    mode = stat.S_IMODE(managed_path.stat().st_mode)
                    if mode & 0o077:
                        warnings.append(
                            f"Managed file {managed_path.name!r} is accessible to "
                            "other users; restrict it to owner-only."
                        )
        else:
            errors.append("No initialized environment was found.")
        for tool, result in tool_detections(environment):
            if not result["available"]:
                if tool == "git":
                    warnings.append(
                        "Git is unavailable; repository-based workflows cannot run."
                    )
                else:
                    warnings.append(f"Optional tool {tool!r} was not detected.")
        if self.environment.config_path.is_file():
            try:
                config = self.config()
                workspace = Path(str(config["workspace"]))
                if not workspace.is_dir():
                    errors.append(
                        f"Configured workspace directory is missing: {workspace}."
                    )
                elif os.name == "posix":
                    workspace_mode = stat.S_IMODE(workspace.stat().st_mode)
                    if workspace_mode & 0o077:
                        warnings.append(
                            "The workspace is accessible to other users; restrict "
                            "its permissions to owner-only."
                        )
                selected_language = config["selected_language"]
                if selected_language is not None:
                    language = next(
                        (
                            item
                            for item in self.languages()["languages"]
                            if item["id"] == selected_language
                        ),
                        None,
                    )
                    if language is not None:
                        detection = detect_language(
                            str(selected_language),
                            str(language["version"]) if language["version"] else None,
                        )
                        if not detection.get("detection_supported", True):
                            pass  # the adapter declares no toolchain detection
                        elif not detection["available"]:
                            warnings.append(
                                f"Selected language tool {selected_language!r} "
                                "is unavailable."
                            )
                        elif detection["version_compatible"] is False:
                            warnings.append(
                                f"Selected {selected_language} version "
                                f"{language['version']} conflicts with installed "
                                f"version {detection['version']}."
                            )
            except (ConfigurationError, UnsupportedEnvironmentError) as exc:
                if str(exc) not in errors:
                    errors.append(str(exc))
        return environment, errors, warnings

    def sessions_summary(self) -> tuple[int, str]:
        sessions = self.session_records()
        last = max(
            (item["started_at"] for item in sessions), default="not yet available"
        )
        return len(sessions), str(last)

    def ensure_gitignore(
        self,
        workspace: Path,
        *,
        approve_existing: bool,
        confirm: Any,
    ) -> str | None:
        git_directory = next(
            (
                parent / ".git"
                for parent in (self.environment.root, *self.environment.root.parents)
                if (parent / ".git").exists()
            ),
            None,
        )
        if git_directory is None:
            return None
        patterns = ["/.apprentice/"]
        try:
            relative_workspace = workspace.resolve().relative_to(
                self.environment.root.resolve()
            )
        except ValueError:
            relative_workspace = None
        if relative_workspace is not None:
            patterns.append(f"/{relative_workspace.as_posix().rstrip('/')}/")
        ignore_path = self.environment.root / ".gitignore"
        if ignore_path.is_symlink():
            raise UnsafePathError("Refusing to modify a symbolic-link .gitignore.")
        ignore_exists = ignore_path.exists()
        existing = ignore_path.read_text(encoding="utf-8") if ignore_exists else ""
        missing = [line for line in patterns if line not in existing.splitlines()]
        if not missing:
            return None
        if ignore_exists and not approve_existing and not confirm():
            return (
                "Existing .gitignore was left unchanged; local student data "
                "may be tracked."
            )
        body = existing
        if body and not body.endswith("\n"):
            body += "\n"
        if body and not body.endswith("\n\n"):
            body += "\n"
        body += "# OpenApprentice local environment; do not commit student data\n"
        body += "\n".join(missing) + "\n"
        atomic_write(ignore_path, body)
        return None


def format_yaml(document: object) -> str:
    return yaml.safe_dump(sanitize(document), sort_keys=False, allow_unicode=True)


def export_session_records(environment: LocalEnvironment, destination: Path) -> None:
    services = LocalServices(environment)
    records = services.session_records()
    payload = {"schema_version": 1, "sessions": records}
    if destination.exists():
        raise InvalidInputError(f"Refusing to overwrite existing export: {destination}")
    atomic_write(destination, json.dumps(payload, indent=2) + "\n", overwrite=False)


AdapterRows = list[dict[str, object]]


def language_adapter_report() -> tuple[AdapterRows, AdapterRows]:
    """Loaded language adapters and adapters that failed to load (ADR 0023)."""
    from open_apprentice.language_intelligence.registry import language_registry

    registry = language_registry()
    adapters: list[dict[str, object]] = [
        {
            "language_id": item.language_id,
            "display_name": item.display_name,
            "distribution": item.distribution,
            "version": item.distribution_version,
            "origin": item.origin.value,
            "contract_version": item.contract_version,
        }
        for item in registry.loaded()
    ]
    failures: list[dict[str, object]] = [
        {
            "entry_point": item.entry_point,
            "distribution": item.distribution,
            "reason": item.reason,
        }
        for item in registry.failures()
    ]
    return adapters, failures
