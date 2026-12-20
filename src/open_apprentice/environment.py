"""Local environment paths, schema validation, safe writes, and tool detection."""

from __future__ import annotations

import functools
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import jsonschema
import yaml

from open_apprentice import __version__
from open_apprentice.errors import (
    ConfigurationError,
    InvalidInputError,
    MissingConfigurationError,
    UnsafePathError,
    UnsupportedEnvironmentError,
)

SCHEMA_VERSION = 1
MODES = (
    "learn_from_scratch",
    "language_refresher",
    "version_upgrade",
    "proficiency_assessment",
    "targeted_competency_improvement",
    "advanced_study",
)
MODE_LABELS = {
    "learn_from_scratch": "Learn from scratch",
    "language_refresher": "Language refresher",
    "version_upgrade": "Version upgrade",
    "proficiency_assessment": "Proficiency assessment",
    "targeted_competency_improvement": "Targeted competency improvement",
    "advanced_study": "Advanced study",
}
SCHEMAS = {
    "config": "config.schema.json",
    "student": "student.schema.json",
    "providers": "provider-registry.schema.json",
    "languages": "language-registry.schema.json",
    "language": "language.schema.json",
    "courses": "course-registry.schema.json",
    "course": "course.schema.json",
    "session": "session.schema.json",
    "state": "state.schema.json",
    "agent_execution": "agent-execution.schema.json",
    "agent_approval": "agent-approval.schema.json",
    "language_discovery": "language-discovery.schema.json",
    "competency_profile": "competency-profile.schema.json",
    "competency_taxonomy": "competency-taxonomy.schema.json",
    "curriculum_approval": "curriculum-approval.schema.json",
    "adaptive_learning": "adaptive-learning-record.schema.json",
    "assessment_definition": "assessment-definition.schema.json",
    "assessment_instance": "assessment-instance.schema.json",
    "feedback_report": "feedback-report.schema.json",
    "aggregate_feedback": "aggregate-feedback.schema.json",
    "privacy_settings": "privacy-settings.schema.json",
    "content_proposal": "content-proposal.schema.json",
    "aggregate_payload": "aggregate-payload.schema.json",
    "aggregate_export": "aggregate-export.schema.json",
    "aggregate_export_record": "aggregate-export-record.schema.json",
    "content_package": "content-package.schema.json",
}


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _schema_file(contract: str) -> str:
    try:
        return SCHEMAS[contract]
    except KeyError as exc:
        raise ConfigurationError(f"Unknown configuration contract: {contract}") from exc


def _load_packaged_schema(filename: str) -> dict[str, Any]:
    resource = files("open_apprentice").joinpath("schemas", filename)
    with resource.open("r", encoding="utf-8") as schema_file:
        return cast(dict[str, Any], json.load(schema_file))


def schema_document(contract: str) -> dict[str, Any]:
    """Return a fresh, checked copy of a contract's schema; callers may change it."""
    schema = _load_packaged_schema(_schema_file(contract))
    jsonschema.Draft202012Validator.check_schema(schema)
    return schema


@functools.cache
def packaged_validator(filename: str) -> jsonschema.Draft202012Validator:
    """Build one validator per packaged schema file and reuse it.

    Packaged schemas do not change while the process runs, so the schema is
    checked once here instead of on every validation (F-005, WORK-014).
    """
    schema = _load_packaged_schema(filename)
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(
        schema, format_checker=jsonschema.FormatChecker()
    )


def validate_document(document: object, contract: str) -> None:
    validator = packaged_validator(_schema_file(contract))
    if not isinstance(document, dict):
        raise ConfigurationError(f"{contract} must contain a YAML or JSON object.")
    version = document.get("schema_version")
    if version != SCHEMA_VERSION:
        raise UnsupportedEnvironmentError(
            f"{contract} schema version {version!r} is unsupported; "
            f"this CLI supports version {SCHEMA_VERSION}. Preserve the file; "
            "`apprentice records check` reports which records can be migrated."
        )
    errors = sorted(validator.iter_errors(document), key=lambda error: list(error.path))
    if errors:
        issue = errors[0]
        location = ".".join(str(part) for part in issue.path) or "document"
        raise ConfigurationError(f"Invalid {contract} at {location}: {issue.message}")


def _assert_not_symlink(path: Path) -> None:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return
    if stat.S_ISLNK(mode):
        raise UnsafePathError(f"Refusing to follow symbolic link: {path}")


def safe_child(root: Path, *parts: str) -> Path:
    if any(Path(part).is_absolute() or ".." in Path(part).parts for part in parts):
        raise UnsafePathError("A managed environment path cannot escape its root.")
    resolved_root = root.resolve()
    candidate = resolved_root.joinpath(*parts)
    try:
        candidate.relative_to(resolved_root)
    except ValueError as exc:
        raise UnsafePathError(
            "A managed environment path cannot escape its root."
        ) from exc
    current = resolved_root
    for part in parts:
        for component in Path(part).parts:
            current = current / component
            _assert_not_symlink(current)
    return candidate


def atomic_write(path: Path, data: str, *, overwrite: bool = True) -> None:
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    _assert_not_symlink(parent)
    _assert_not_symlink(path)
    if path.exists() and not overwrite:
        raise InvalidInputError(f"Refusing to overwrite existing file: {path}")
    descriptor, temporary_name = tempfile.mkstemp(prefix=".apprentice-", dir=parent)
    temporary = Path(temporary_name)
    try:
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
            temporary.unlink()
        if os.name == "posix":
            os.chmod(path, 0o600)
    except FileExistsError as exc:
        temporary.unlink(missing_ok=True)
        raise InvalidInputError(f"Refusing to overwrite existing file: {path}") from exc
    except BaseException:
        try:
            temporary.unlink(missing_ok=True)
        finally:
            raise


def yaml_text(document: dict[str, object]) -> str:
    return yaml.safe_dump(document, sort_keys=False, allow_unicode=True)


def load_yaml(path: Path, contract: str) -> dict[str, Any]:
    _assert_not_symlink(path)
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise MissingConfigurationError(
            f"Missing {path.name}. Initialize an environment with `apprentice init`."
        ) from exc
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ConfigurationError(f"Could not read {path}: {exc}") from exc
    validate_document(raw, contract)
    return cast(dict[str, Any], raw)


def load_json(path: Path, contract: str) -> dict[str, Any]:
    _assert_not_symlink(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise MissingConfigurationError(f"Missing local record: {path.name}") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ConfigurationError(f"Could not read {path}: {exc}") from exc
    validate_document(raw, contract)
    return cast(dict[str, Any], raw)


class LocalConfigurationValidator:
    """Local schema validator for YAML configuration and JSON records."""

    def load(self, path: Path, contract: str) -> dict[str, object]:
        if path.suffix.lower() == ".json":
            return load_json(path, contract)
        return load_yaml(path, contract)

    def validate(self, document: dict[str, object], contract: str) -> None:
        validate_document(document, contract)


def write_yaml(
    path: Path,
    document: dict[str, object],
    contract: str,
    *,
    overwrite: bool = True,
) -> None:
    validate_document(document, contract)
    atomic_write(path, yaml_text(document), overwrite=overwrite)


def write_json(
    path: Path,
    document: dict[str, object],
    contract: str,
    *,
    overwrite: bool = True,
) -> None:
    validate_document(document, contract)
    atomic_write(
        path,
        json.dumps(document, indent=2, ensure_ascii=False) + "\n",
        overwrite=overwrite,
    )


class LocalEnvironment:
    """Resolved paths and validated access to one local learning environment."""

    def __init__(self, root: Path) -> None:
        if root.is_symlink():
            raise UnsafePathError(f"Environment root cannot be a symbolic link: {root}")
        self.root = root.expanduser().absolute()
        self.control = safe_child(self.root, ".apprentice")

    @property
    def config_path(self) -> Path:
        return safe_child(self.control, "config.yaml")

    @property
    def profile_path(self) -> Path:
        return safe_child(self.control, "student.yaml")

    @property
    def providers_path(self) -> Path:
        return safe_child(self.control, "providers", "providers.yaml")

    @property
    def languages_path(self) -> Path:
        return safe_child(self.control, "languages", "registry.yaml")

    @property
    def courses_path(self) -> Path:
        return safe_child(self.control, "courses", "registry.yaml")

    @property
    def curricula_path(self) -> Path:
        return safe_child(self.control, "curricula")

    @property
    def state_path(self) -> Path:
        return safe_child(self.control, "state.json")

    @property
    def sessions_path(self) -> Path:
        return safe_child(self.control, "records", "sessions")

    @property
    def agent_executions_path(self) -> Path:
        return safe_child(self.control, "records", "agent-executions")

    @property
    def agent_approvals_path(self) -> Path:
        return safe_child(self.control, "records", "agent-approvals")

    @property
    def logs_path(self) -> Path:
        return safe_child(self.control, "logs", "apprentice.log")

    def is_initialized(self) -> bool:
        return self.control.is_dir() and self.config_path.is_file()

    def require_initialized(self) -> None:
        if not self.is_initialized():
            raise MissingConfigurationError(
                f"No OpenApprentice environment at {self.root}; run `apprentice init`."
            )

    def require_control_directory(self) -> None:
        """Like require_initialized, but a linked or broken config.yaml passes.

        `records check` must report such a record rather than stop on it; it
        reads every file without following links.
        """
        config = self.control / "config.yaml"
        if not self.control.is_dir() or not (config.is_symlink() or config.exists()):
            raise MissingConfigurationError(
                f"No OpenApprentice environment at {self.root}; run `apprentice init`."
            )


def resolve_workspace(environment: LocalEnvironment, path: Path) -> Path:
    if path.is_symlink():
        raise UnsafePathError("Workspace root cannot be a symbolic link.")
    candidate = path.expanduser()
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    target = candidate.resolve()
    control = environment.control.resolve()
    if target == environment.root.resolve():
        raise ConfigurationError(
            "The workspace must be separate from the environment root."
        )
    if target.is_relative_to(control) or control.is_relative_to(target):
        raise UnsafePathError(
            "The workspace cannot contain or be inside the .apprentice directory."
        )
    if target.exists() and not target.is_dir():
        raise ConfigurationError(f"Workspace path is not a directory: {target}")
    return target


def default_documents(workspace: Path) -> dict[str, dict[str, object]]:
    return {
        "config.yaml": {
            "schema_version": SCHEMA_VERSION,
            "workspace": str(workspace),
            "selected_language": None,
            "active_course": None,
            "learning_mode": None,
        },
        "student.yaml": {
            "schema_version": SCHEMA_VERSION,
            "created_at": utc_now(),
            "display_name": None,
            "preferred_language": None,
            "interaction_preferences": {},
            "learning_objectives": [],
            "selected_modes": [],
        },
        "providers/providers.yaml": {
            "schema_version": SCHEMA_VERSION,
            "selected_provider": None,
            "default_timeout_seconds": 120,
            "output_limit_bytes": 1_048_576,
            "default_permission_profile": "prompt_only",
            "providers": provider_metadata(),
        },
        "languages/registry.yaml": {"schema_version": SCHEMA_VERSION, "languages": []},
        "courses/registry.yaml": {"schema_version": SCHEMA_VERSION, "courses": []},
        "state.json": {"schema_version": SCHEMA_VERSION, "active_session_id": None},
    }


def initialize_environment(
    root: Path, workspace: Path | None = None
) -> LocalEnvironment:
    environment = LocalEnvironment(root)
    if environment.control.exists() and not environment.control.is_dir():
        raise UnsafePathError(f"Managed path is not a directory: {environment.control}")
    existing_config = environment.config_path
    configured_workspace: Path | None = None
    if existing_config.exists():
        existing_document = load_yaml(existing_config, "config")
        configured_workspace = Path(str(existing_document["workspace"]))
        if (
            workspace is not None
            and workspace.expanduser().resolve() != configured_workspace.resolve()
        ):
            raise ConfigurationError(
                "The environment already uses a different workspace; existing "
                "configuration was preserved."
            )
    environment.root.mkdir(parents=True, exist_ok=True, mode=0o700)
    environment.control.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(environment.control, 0o700)
    for directory in (
        "providers",
        "languages",
        "courses",
        "records/sessions",
        "records/agent-executions",
        "records/agent-approvals",
        "cache",
        "logs",
        "tmp",
    ):
        safe_child(environment.control, directory).mkdir(
            parents=True, exist_ok=True, mode=0o700
        )
    requested_workspace = (
        workspace or configured_workspace or environment.root / "workspace"
    )
    resolved_workspace = resolve_workspace(environment, requested_workspace)
    resolved_workspace.mkdir(parents=True, exist_ok=True, mode=0o700)
    documents = default_documents(resolved_workspace)
    for relative, document in documents.items():
        destination = safe_child(environment.control, *Path(relative).parts)
        if not destination.exists():
            contract = (
                "state"
                if relative.endswith(".json")
                else {
                    "config.yaml": "config",
                    "student.yaml": "student",
                    "providers/providers.yaml": "providers",
                    "languages/registry.yaml": "languages",
                    "courses/registry.yaml": "courses",
                }[relative]
            )
            if relative.endswith(".json"):
                write_json(destination, document, contract, overwrite=False)
            else:
                write_yaml(destination, document, contract, overwrite=False)
        else:
            contract = (
                "state"
                if relative.endswith(".json")
                else {
                    "config.yaml": "config",
                    "student.yaml": "student",
                    "providers/providers.yaml": "providers",
                    "languages/registry.yaml": "languages",
                    "courses/registry.yaml": "courses",
                }[relative]
            )
            if relative.endswith(".json"):
                load_json(destination, contract)
            else:
                load_yaml(destination, contract)
    return environment


def detect_command(executable: str, arguments: list[str]) -> dict[str, object]:
    path = shutil.which(executable)
    if path is None:
        return {"available": False, "executable": executable, "version": None}
    try:
        result = subprocess.run(
            [path, *arguments],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "available": False,
            "executable": executable,
            "version": None,
            "error": str(exc),
        }
    output = (result.stdout or result.stderr).strip().splitlines()
    return {
        "available": result.returncode == 0,
        "executable": executable,
        "version": output[0] if output else None,
        "return_code": result.returncode,
    }


def provider_metadata() -> list[dict[str, object]]:
    """Providers known to the provider registry, as stored in providers.yaml."""
    from open_apprentice.providers.registry import provider_registry

    return [
        {"id": item.provider_id, "name": item.name, "executable": item.executable}
        for item in provider_registry().registered_metadata()
    ]


def language_metadata(language_id: str) -> dict[str, object] | None:
    """Registration metadata for a loaded language adapter, or None."""
    from open_apprentice.language_intelligence.registry import language_registry

    registry = language_registry()
    if language_id not in registry.ids():
        return None
    adapter = registry.get(language_id)
    from open_apprentice.language_intelligence.contract import AdapterCapability

    return {
        "id": adapter.language_id,
        "name": adapter.display_name,
        "executable": adapter.probe.executable,
        "version_arguments": list(adapter.probe.version_arguments),
        "version_pattern": adapter.probe.version_pattern,
        "toolchain_detection": (
            AdapterCapability.TOOLCHAIN_DETECTION in adapter.capabilities
        ),
    }


def language_ids() -> tuple[str, ...]:
    """Languages that a loaded adapter supports."""
    from open_apprentice.language_intelligence.registry import language_registry

    return language_registry().ids()


def detected_tools() -> tuple[str, ...]:
    """Top-level executables that environment detection reports: git and providers.

    Language toolchains are reported separately under ``languages``, so an
    adapter's identifier can never overwrite a host fact or a provider result.
    """
    return ("git", *(str(item["id"]) for item in provider_metadata()))


def language_detections(report: dict[str, object]) -> dict[str, dict[str, object]]:
    """The per-language toolchain results of an environment report."""
    languages = report.get("languages")
    if not isinstance(languages, dict):
        return {}
    return {
        str(language_id): result
        for language_id, result in languages.items()
        if isinstance(result, dict)
    }


def tool_detections(report: dict[str, object]) -> list[tuple[str, dict[str, object]]]:
    """Git, provider, and language toolchain results of a report, in that order."""
    tools = [
        (name, result)
        for name in detected_tools()
        if isinstance(result := report.get(name), dict)
    ]
    return tools + list(language_detections(report).items())


def detect_language(
    language_id: str, selected_version: str | None = None
) -> dict[str, object]:
    metadata = language_metadata(language_id)
    if metadata is None or not metadata["toolchain_detection"]:
        return {
            "available": False,
            "executable": None if metadata is None else metadata["executable"],
            "version": None,
            "language_id": language_id,
            "selected_version": selected_version,
            "version_compatible": None,
            "detection_supported": False,
        }
    executable = str(metadata["executable"])
    raw_arguments = metadata.get("version_arguments", ["--version"])
    arguments = (
        [str(part) for part in raw_arguments]
        if isinstance(raw_arguments, list)
        else ["--version"]
    )
    detection = detect_command(executable, arguments)
    reported_version: str | None = None
    pattern = metadata.get("version_pattern")
    if detection["available"] and isinstance(pattern, str):
        match = re.search(pattern, str(detection.get("version", "")))
        if match:
            reported_version = match.group(1)
    result: dict[str, object] = {
        **detection,
        "language_id": language_id,
        "version": reported_version or detection.get("version"),
        "selected_version": selected_version,
        "detection_supported": True,
    }
    if selected_version and reported_version:
        selected_parts = re.findall(r"\d+", selected_version)
        installed_parts = re.findall(r"\d+", reported_version)
        result["version_compatible"] = (
            bool(selected_parts)
            and installed_parts[: len(selected_parts)] == selected_parts
        )
    else:
        result["version_compatible"] = None
    return result


def detect_environment() -> dict[str, object]:
    """Host facts, git, every registered provider, and language toolchains.

    Language results sit under ``languages``, keyed by language id, and only
    for adapters that declare toolchain detection.
    """
    report: dict[str, object] = {
        "operating_system": platform.system() or "unknown",
        "architecture": platform.machine() or "unknown",
        "python": platform.python_version(),
        "git": detect_command("git", ["--version"]),
    }
    for provider in provider_metadata():
        report[str(provider["id"])] = detect_command(
            str(provider["executable"]), ["--version"]
        )
    languages: dict[str, object] = {}
    for language_id in language_ids():
        metadata = language_metadata(language_id)
        # An adapter that does not declare toolchain detection is never run.
        if metadata is None or not metadata["toolchain_detection"]:
            continue
        arguments = metadata["version_arguments"]
        languages[language_id] = detect_command(
            str(metadata["executable"]),
            [str(part) for part in arguments]
            if isinstance(arguments, list)
            else ["--version"],
        )
    report["languages"] = languages
    report["framework_version"] = __version__
    report["python_supported"] = sys.version_info >= (3, 11)
    return report


class LocalEnvironmentDetector:
    """Read-only detector for the host and supported executables."""

    def detect(self) -> dict[str, object]:
        return detect_environment()


def new_session(
    language: dict[str, object], course_id: str | None, mode: str | None
) -> dict[str, object]:
    return {
        "schema_version": SCHEMA_VERSION,
        "session_id": str(uuid4()),
        "started_at": utc_now(),
        "ended_at": None,
        "status": "active",
        "language_id": language["id"],
        "language_version": language.get("version"),
        "course_id": course_id,
        "learning_mode": mode,
    }
