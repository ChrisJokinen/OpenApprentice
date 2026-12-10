"""Validate repository-required files and JSON/YAML syntax."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = (
    "README.md",
    "LICENSE",
    "LICENSE-CONTENT",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "docs/PROJECT_CHARTER.md",
    "docs/ARCHITECTURE.md",
    "docs/CLI_SPECIFICATION.md",
    "docs/DEVELOPMENT.md",
    "pyproject.toml",
)
PRIVATE_DATA_ROOTS = {
    "student-data",
    "student_data",
    "student-records",
    "student_records",
    "learning-records",
    "learning_records",
    "submissions",
    "assessment-output",
    "assessment_output",
    "telemetry-queue",
    "telemetry_queue",
}
IGNORED_DIRECTORIES = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "build",
    "dist",
    "htmlcov",
    "site-packages",
}


def validate_required_files() -> list[str]:
    return [
        f"Required repository file is missing: {relative_path}"
        for relative_path in REQUIRED_FILES
        if not (ROOT / relative_path).is_file()
    ]


def validate_json_and_yaml() -> list[str]:
    errors: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or any(
            part in IGNORED_DIRECTORIES for part in path.relative_to(ROOT).parts
        ):
            continue
        try:
            if path.suffix.lower() == ".json":
                json.loads(path.read_text(encoding="utf-8"))
            elif path.suffix.lower() in {".yaml", ".yml"}:
                yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, yaml.YAMLError) as exc:
            errors.append(f"{path.relative_to(ROOT)}: {exc}")
    return errors


def validate_private_data_paths() -> list[str]:
    return [
        f"Private learner-data path is not allowed in the repository: "
        f"{path.relative_to(ROOT)}"
        for path in ROOT.iterdir()
        if path.name in PRIVATE_DATA_ROOTS
    ]


def main() -> int:
    errors = (
        validate_required_files()
        + validate_json_and_yaml()
        + validate_private_data_paths()
    )
    if errors:
        print("\n".join(errors))
        return 1
    print("Repository file, structured-data, and privacy-path checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
