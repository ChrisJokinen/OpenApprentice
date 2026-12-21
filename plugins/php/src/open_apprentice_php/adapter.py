"""The PHP language adapter: markers, toolchains, composer.json, and sources.

Installed as the open-apprentice-php distribution and found through the
``open_apprentice.languages`` entry point (ADR 0023); the core never imports
it. Discovery never runs a project file: every command runs from a fresh
temporary directory, php with ``-n`` so no php.ini is read, and Composer
with plugins and network disabled.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.contract import (
    CONTRACT_VERSION,
    AdapterCapability,
    InspectionReport,
    LanguageInspection,
    LanguageMarkers,
    SandboxImage,
    TestExecutionPlan,
    TestRunSummary,
    ToolchainProbe,
)
from open_apprentice.language_intelligence.models import (
    Authority,
    BehavioralVerification,
    DocumentationSource,
    EvidenceConflict,
    EvidenceRecord,
    EvidenceType,
    Finding,
    IntrospectionFinding,
    SourceCategory,
    ToolCategory,
    ToolchainRecord,
    ToolStatus,
    VerificationStatus,
)
from open_apprentice.providers.process import (
    ProcessExecutor,
    ProcessRequest,
    ProcessResult,
    SubprocessExecutor,
)
from open_apprentice_php.constraints import UnsupportedConstraintError, satisfies
from open_apprentice_php.teamcity import TIMED_OUT_MARKER, summarize_teamcity

MAX_MANIFEST_BYTES = 1_048_576
# Lock files list every package with its metadata, so they run larger.
MAX_LOCK_BYTES = 8 * 1_048_576

# The official composer image pinned by digest (FEATURE-044): it carries the
# zip extension, unzip, and git that Composer needs, which the php images
# lack, and one PHP version. Each change is reviewed in a pull request.
PHP_SANDBOX_IMAGES = (
    SandboxImage(
        repository="docker.io/library/composer",
        tag="2.11.4",
        digest="sha256:e9b7acaf51666397cca0df2e570b7e1bf01a3bb8154737244025b6e215baaa0e",
        toolchain_version="PHP 8.5.14",
    ),
)
PHP_TEST_METHOD = "phpunit"
# Runs PHPUnit from the project copy. In the sandbox the copy's vendor is
# replaced by a link to the one prepared in /deps, so the project's own
# phpunit.xml bootstrap finds it; on the learner's machine their own vendor
# is used. When timeout stops PHPUnit, one marker line says so.
PHPUNIT_WRAPPER = f"""\
if [ -n "${{OPEN_APPRENTICE_VENDOR:-}}" ]; then
  rm -rf vendor && ln -s "$OPEN_APPRENTICE_VENDOR" vendor || exit 3
fi
if command -v timeout >/dev/null 2>&1; then
  timeout "$1" php vendor/bin/phpunit --teamcity
  status=$?
  [ "$status" -eq 124 ] && echo '{TIMED_OUT_MARKER}'
  exit "$status"
fi
exec php vendor/bin/phpunit --teamcity
"""
_PREPARE_COMMAND = (
    "composer",
    "install",
    "--no-scripts",
    "--no-plugins",
    "--no-interaction",
    "--no-progress",
    "--prefer-dist",
)
_PREPARE_ENVIRONMENT = {
    "COMPOSER_VENDOR_DIR": "/deps/vendor",
    "COMPOSER_BIN_DIR": "/deps/vendor/bin",
    "COMPOSER_HOME": "/tmp/composer",
    "COMPOSER_CACHE_DIR": "/tmp/composer-cache",
    "HOME": "/tmp",
}
# A pre-release marker stays part of the version (8.4.0RC1); a distribution
# build suffix such as -1ubuntu2.19 does not.
PHP_VERSION_PATTERN = re.compile(
    r"^PHP (\d+\.\d+\.\d+(?:-?(?i:alpha|beta|RC|dev)\d*)?)", re.MULTILINE
)
PRE_RELEASE = re.compile(r"\d(?:-?(?i:alpha|beta|RC|dev)\d*)$")
COMPOSER_VERSION_PATTERN = re.compile(r"Composer version (\d+\.\d+\.\d+)")
# Debian names side-by-side interpreters php8.3, Alpine php83.
VERSIONED_PHP = re.compile(r"php\d+(?:\.\d+)?")
ENVIRONMENT_KEYS = ("PHP_VERSION", "PHP_OS_FAMILY", "PHP_INT_SIZE")
ENVIRONMENT_CODE = (
    "echo json_encode(['PHP_VERSION' => PHP_VERSION, "
    "'PHP_OS_FAMILY' => PHP_OS_FAMILY, 'PHP_INT_SIZE' => PHP_INT_SIZE]);"
)
COMPOSER_ENVIRONMENT = {"COMPOSER_DISABLE_NETWORK": "1", "COMPOSER_NO_INTERACTION": "1"}
SMOKE_FILE = "discovery_check.php"
SMOKE_SOURCE = """<?php
declare(strict_types=1);

function add(int $left, int $right): int
{
    return $left + $right;
}
"""


@dataclass(frozen=True)
class _Session:
    """Where discovery commands run, and the PATH they see."""

    directory: Path
    search_path: str


class PhpLanguageAdapter:
    """Discover PHP without executing files from a project."""

    language_id = "php"
    display_name = "PHP"
    contract_version = CONTRACT_VERSION
    capabilities = frozenset(
        {
            AdapterCapability.IDENTIFICATION,
            AdapterCapability.TOOLCHAIN_DETECTION,
            AdapterCapability.PROJECT_INSPECTION,
            AdapterCapability.DOCUMENTATION_SOURCES,
            AdapterCapability.TEST_EXECUTION,
        }
    )
    markers = LanguageMarkers(
        extensions=frozenset({".php"}),
        manifests=frozenset({"composer.json"}),
        manifest_evidence="Project contains a Composer composer.json manifest.",
        extension_evidence="Project contains PHP source files.",
    )
    probe = ToolchainProbe(
        executable="php",
        version_arguments=("-n", "--version"),
        version_pattern=r"PHP (\d+\.\d+\.\d+)",
    )

    def __init__(
        self,
        process_executor: ProcessExecutor | None = None,
        *,
        timeout_seconds: int = 20,
        output_limit_bytes: int = 256 * 1024,
    ) -> None:
        if not 1 <= timeout_seconds <= 60:
            raise ValueError("PHP discovery timeout must be between 1 and 60 seconds.")
        if not 1024 <= output_limit_bytes <= 1_048_576:
            raise ValueError("PHP output limit must be between 1 KiB and 1 MiB.")
        self.process_executor = process_executor or SubprocessExecutor()
        self.timeout_seconds = timeout_seconds
        self.output_limit_bytes = output_limit_bytes

    def discover(self, project_path: Path) -> LanguageInspection:
        project = parse_composer_manifest(project_path)
        constraint = project.get("php_constraint")
        constraint = constraint if isinstance(constraint, str) else None
        unresolved: list[str] = []
        diagnostic = project.get("diagnostic")
        if isinstance(diagnostic, str):
            unresolved.append(diagnostic)
        php_path, php_inside = _outside_project(shutil.which("php"), project_path)
        composer_path, composer_inside = _outside_project(
            shutil.which("composer"), project_path
        )
        for name, inside in (("php", php_inside), ("composer", composer_inside)):
            if inside:
                unresolved.append(
                    f"The {name} found on PATH is inside the project ({inside}) and "
                    "was not run; project files are never executed."
                )
        versioned = _versioned_executables(php_path, project_path)
        with tempfile.TemporaryDirectory(prefix="open-apprentice-php-") as directory:
            session = _Session(Path(directory), _search_path(project_path))
            primary = self._interpreter(
                "php", "PHP interpreter", php_path, session, php_inside
            )
            alternates = [
                self._interpreter(
                    "php-side-by-side",
                    f"PHP interpreter ({Path(path).name})",
                    path,
                    session,
                )
                for path in versioned
            ]
            alternates = _distinct_ids(alternates)
            composer = self._composer(composer_path, session, composer_inside)
            ready = primary.status == ToolStatus.AVAILABLE and php_path is not None
            environment: dict[str, str | None] = dict.fromkeys(ENVIRONMENT_KEYS)
            introspection: tuple[IntrospectionFinding, ...] = ()
            verifications: tuple[BehavioralVerification, ...] = ()
            if ready and php_path is not None:
                environment, introspection, issue = self._environment(
                    php_path, session, primary.version
                )
                if issue:
                    unresolved.append(issue)
                verification = self._lint_check(php_path, session, primary.version)
                verifications = (verification,)
                if verification.status != VerificationStatus.PASSED:
                    unresolved.append(
                        "The generated PHP file did not lint: "
                        f"{verification.status.value}."
                    )
        if php_path is None and php_inside is None:
            unresolved.append(
                "The default php executable is not installed; the active PHP "
                "interpreter is unknown."
            )
        elif php_path is not None and primary.version is None:
            unresolved.append("The php executable gave no readable version.")
        conflicts: list[str] = []
        checked: list[ToolchainRecord] = []
        for record in (primary, *alternates):
            compatible, issue = _compatibility(record.version, constraint)
            if issue and issue not in unresolved:
                unresolved.append(issue)
            if compatible is False:
                label = Path(record.executable_path or record.executable).name
                conflicts.append(
                    f"PHP {record.version} ({label}) does not satisfy the "
                    f"composer.json constraint {constraint}."
                )
                record = _replace_status(record, ToolStatus.INCOMPATIBLE, conflicts[-1])
            checked.append(record)
        primary, alternates = checked[0], checked[1:]
        lint = _derived(primary, "php-lint", "PHP lint (php -l)")
        installed = [record.version for record in checked if record.version]
        return LanguageInspection(
            installed_version=primary.version,
            installed_versions=tuple(dict.fromkeys(installed)),
            environment=environment,
            project=project,
            toolchains=(primary, lint, *alternates, composer),
            introspection=introspection,
            behavioral_verifications=verifications,
            conflicts=tuple(conflicts),
            unresolved_questions=tuple(unresolved),
            declared_version=constraint,
            toolchain_ready=primary.status == ToolStatus.AVAILABLE,
            environment_complete=bool(environment.get("PHP_VERSION")),
        )

    def report(
        self, inspection: LanguageInspection, observed_at: str
    ) -> InspectionReport:
        """Word the PHP toolchain and composer.json observations as evidence."""
        evidence: list[EvidenceRecord] = []
        findings: list[Finding] = []

        def observe(
            evidence_id: str, description: str, claim: str, version: str
        ) -> None:
            evidence.append(
                EvidenceRecord(
                    evidence_id=evidence_id,
                    evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                    description=description,
                    source_id=None,
                    source_url=None,
                    applicable_version=version,
                    observed_at=observed_at,
                    confidence=1.0,
                )
            )
            findings.append(
                Finding(
                    claim=claim,
                    evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                    evidence_ids=(evidence_id,),
                    applicable_version=version,
                    confidence=1.0,
                )
            )

        declared = inspection.declared_version
        primary = next(
            (item for item in inspection.toolchains if item.tool_id == "php"), None
        )
        if primary is not None and primary.version:
            observe(
                "php-version",
                f"php -n --version reported PHP {primary.version}.",
                f"The active PHP interpreter reports version {primary.version}.",
                primary.version,
            )
        if declared:
            observe(
                "project-php-constraint",
                f"composer.json requires PHP {declared}.",
                f"The project requires PHP {declared} in composer.json.",
                declared,
            )
        for tool in inspection.toolchains:
            if tool.tool_id.startswith("php-side-by-side-") and tool.version:
                observe(
                    f"versioned-{tool.tool_id}",
                    f"{tool.executable} reported PHP {tool.version}.",
                    f"An installed PHP interpreter reports version {tool.version}.",
                    tool.version,
                )
            if tool.tool_id == "composer" and tool.version:
                observe(
                    "composer-version",
                    f"composer --version reported Composer {tool.version}.",
                    f"Composer {tool.version} is installed.",
                    tool.version,
                )
        conflicts: list[EvidenceConflict] = []
        for tool in inspection.toolchains:
            interpreter = tool.tool_id == "php" or tool.tool_id.startswith(
                "php-side-by-side-"
            )
            if (
                not interpreter
                or tool.status != ToolStatus.INCOMPATIBLE
                or tool.version is None
            ):
                continue
            evidence_id = (
                "php-version" if tool.tool_id == "php" else f"versioned-{tool.tool_id}"
            )
            conflicts.append(
                EvidenceConflict(
                    description=tool.diagnostic or "",
                    claims=(
                        f"Installed PHP version is {tool.version}.",
                        f"composer.json requires PHP {declared}.",
                    ),
                    evidence_ids=(evidence_id, "project-php-constraint"),
                    applicable_versions=(tool.version, str(declared)),
                )
            )
        return InspectionReport(
            evidence=tuple(evidence),
            findings=tuple(findings),
            conflict_details=tuple(conflicts),
            stage_notes={
                "toolchain_discovery": "PHP interpreters and Composer inspected.",
                "environment_inspection": "Three PHP constants read with php -n -r.",
                "documentation_source_discovery": "Official PHP sources registered.",
                "compiler_introspection": "PHP constants read; no php.ini loaded.",
                "behavioral_verification": "Generated PHP file linted with php -l.",
            },
        )

    def _interpreter(
        self,
        tool_id: str,
        name: str,
        path: str | None,
        session: _Session,
        inside: str | None = None,
    ) -> ToolchainRecord:
        if inside is not None:
            return _record(
                tool_id,
                name,
                ToolCategory.INTERPRETER,
                "php",
                inside,
                None,
                ToolStatus.NOT_EXECUTABLE,
                "Not run: the executable is inside the project.",
            )
        if path is None:
            return _record(
                tool_id,
                name,
                ToolCategory.INTERPRETER,
                "php",
                None,
                None,
                ToolStatus.NOT_INSTALLED,
                "php -n --version",
            )
        if not os.access(path, os.X_OK):
            return _record(
                tool_id,
                name,
                ToolCategory.INTERPRETER,
                "php",
                path,
                None,
                ToolStatus.NOT_EXECUTABLE,
                "Executable permission check.",
            )
        result = self._run(path, ("-n", "--version"), session)
        match = PHP_VERSION_PATTERN.search(result.standard_output)
        version = match.group(1) if match and result.exit_code == 0 else None
        if tool_id == "php-side-by-side":
            suffix = re.sub(r"[^a-zA-Z0-9]+", "-", version or Path(path).name)
            tool_id = f"php-side-by-side-{suffix.strip('-')}"
        return _record(
            tool_id,
            name,
            ToolCategory.INTERPRETER,
            Path(path).name,
            path,
            version,
            _status(result, version),
            "php -n --version",
            None if version else _diagnostic(result),
        )

    def _composer(
        self, path: str | None, session: _Session, inside: str | None = None
    ) -> ToolchainRecord:
        method = "composer --version --no-plugins --no-interaction"
        if inside is not None:
            return _record(
                "composer",
                "Composer",
                ToolCategory.PACKAGE_MANAGER,
                "composer",
                inside,
                None,
                ToolStatus.NOT_EXECUTABLE,
                "Not run: the executable is inside the project.",
            )
        if path is None:
            return _record(
                "composer",
                "Composer",
                ToolCategory.PACKAGE_MANAGER,
                "composer",
                None,
                None,
                ToolStatus.NOT_INSTALLED,
                method,
            )
        result = self._run(
            path,
            ("--version", "--no-plugins", "--no-interaction"),
            session,
            COMPOSER_ENVIRONMENT,
        )
        match = COMPOSER_VERSION_PATTERN.search(result.standard_output)
        version = match.group(1) if match and result.exit_code == 0 else None
        return _record(
            "composer",
            "Composer",
            ToolCategory.PACKAGE_MANAGER,
            "composer",
            path,
            version,
            _status(result, version),
            method,
            None if version else _diagnostic(result),
        )

    def _environment(
        self, php_path: str, session: _Session, version: str | None
    ) -> tuple[dict[str, str | None], tuple[IntrospectionFinding, ...], str | None]:
        empty: dict[str, str | None] = dict.fromkeys(ENVIRONMENT_KEYS)
        result = self._run(php_path, ("-n", "-r", ENVIRONMENT_CODE), session)
        if result.exit_code != 0:
            return empty, (), f"PHP constants were unavailable: {_diagnostic(result)}"
        try:
            raw = json.loads(result.standard_output)
        except json.JSONDecodeError:
            return empty, (), "php -r returned malformed JSON."
        if not isinstance(raw, dict):
            return empty, (), "php -r returned an unexpected JSON shape."
        values: dict[str, str | None] = {
            key: str(raw[key])
            if isinstance(raw.get(key), str | int) and raw[key] != ""
            else None
            for key in ENVIRONMENT_KEYS
        }
        findings = tuple(
            IntrospectionFinding(
                name=f"php.{key}",
                value=values[key],
                supported=values[key] is not None,
                method="php -n -r with fixed code printing three PHP constants",
                applicable_version=version or values["PHP_VERSION"],
                evidence_id=f"php-constant-{key.lower().replace('_', '-')}",
                diagnostic=None if values[key] is not None else "Value unavailable.",
            )
            for key in ENVIRONMENT_KEYS
        )
        return values, findings, None

    def _lint_check(
        self, php_path: str, session: _Session, version: str | None
    ) -> BehavioralVerification:
        (session.directory / SMOKE_FILE).write_text(SMOKE_SOURCE, encoding="utf-8")
        result = self._run(php_path, ("-n", "-l", SMOKE_FILE), session)
        if result.timed_out or result.output_limit_exceeded or result.exit_code is None:
            status = VerificationStatus.INDETERMINATE
        elif result.exit_code == 0:
            status = VerificationStatus.PASSED
        else:
            status = VerificationStatus.FAILED
        return BehavioralVerification(
            verification_id="php-generated-lint-v1",
            claim="The installed PHP interpreter can parse a generated PHP file.",
            language_id="php",
            language_version=version,
            toolchain_id="php",
            fixture_id="php-generated-typed-function-v1",
            execution_method=(
                "php -n -l on a built-in generated file in a temporary directory; "
                "no project or student source is read or executed"
            ),
            expected_result="php -l reports no syntax errors.",
            actual_result={
                VerificationStatus.PASSED: "No syntax errors detected.",
                VerificationStatus.FAILED: "php -l reported an error.",
                VerificationStatus.INDETERMINATE: "php -l timed out or overflowed.",
            }[status],
            status=status,
            output=_combined(result)[:16_384],
            observed_at=_now(),
        )

    def _run(
        self,
        executable: str,
        arguments: tuple[str, ...],
        session: _Session,
        environment: dict[str, str] | None = None,
    ) -> ProcessResult:
        try:
            return self.process_executor.run(
                ProcessRequest(
                    executable=executable,
                    arguments=arguments,
                    working_directory=session.directory,
                    timeout_seconds=self.timeout_seconds,
                    output_limit_bytes=self.output_limit_bytes,
                    environment={"PATH": session.search_path, **(environment or {})},
                )
            )
        except OSError as exc:
            return ProcessResult("", str(exc), 127, 0.0)

    def sandbox_images(self) -> tuple[SandboxImage, ...]:
        return PHP_SANDBOX_IMAGES

    def test_execution_plan(
        self, language_version: str, project_path: Path, timeout_seconds: int
    ) -> TestExecutionPlan:
        image = _sandbox_image(language_version)
        _require_phpunit_lock(project_path)
        return TestExecutionPlan(
            method=PHP_TEST_METHOD,
            image=image,
            test_command=("sh", "-c", PHPUNIT_WRAPPER, "sh", f"{timeout_seconds}s"),
            test_environment={"OPEN_APPRENTICE_VENDOR": "/deps/vendor", "HOME": "/tmp"},
            # With network; no scripts or plugins, so no project code runs.
            prepare_command=_PREPARE_COMMAND,
            prepare_environment=dict(_PREPARE_ENVIRONMENT),
        )

    def summarize_test_output(self, output: str) -> TestRunSummary:
        return summarize_teamcity(output)

    def documentation_sources(self) -> tuple[DocumentationSource, ...]:
        return php_documentation_sources()


def parse_composer_manifest(project_path: Path) -> dict[str, object]:
    """Read require.php from a bounded composer.json; never follow a link."""
    manifest = project_path / "composer.json"

    def unread(reason: str, found: bool = True) -> dict[str, object]:
        return {"manifest_found": found, "php_constraint": None, "diagnostic": reason}

    if manifest.is_symlink():
        return unread("composer.json is a symbolic link and was not read.")
    if not manifest.is_file():
        return unread(
            "No composer.json was found; the project's PHP version is unknown.",
            found=False,
        )
    try:
        if manifest.stat().st_size > MAX_MANIFEST_BYTES:
            return unread("composer.json exceeds the 1 MiB inspection limit.")
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        return unread(f"composer.json could not be read: {exc}")
    if not isinstance(data, dict):
        return unread("composer.json is not a JSON object.")
    require = data.get("require")
    if require is None:
        return unread("composer.json does not require a PHP version.")
    if not isinstance(require, dict):
        return unread("composer.json's require is not an object.")
    if "php" not in require:
        return unread("composer.json does not require a PHP version.")
    constraint = require["php"]
    if not isinstance(constraint, str):
        return unread("composer.json's require.php is not a string.")
    return {"manifest_found": True, "php_constraint": constraint}


def _compatibility(
    version: str | None, constraint: str | None
) -> tuple[bool | None, str | None]:
    """Whether a version meets the constraint; None when that is unknown."""
    if version is None or constraint is None:
        return None, None
    if PRE_RELEASE.search(version):
        return None, (
            f"PHP {version} is a pre-release; its compatibility with the "
            f"composer.json constraint {constraint} is not judged."
        )
    try:
        return satisfies(version, constraint), None
    except UnsupportedConstraintError as exc:
        return None, (
            f"The composer.json PHP constraint {constraint!r} could not be "
            f"evaluated: {exc}"
        )


def _outside_project(
    path: str | None, project_path: Path
) -> tuple[str | None, str | None]:
    """The path if it may run, else None and how it is shown: <project>/..."""
    if path is None:
        return None, None
    given = Path(path).absolute()
    # Both spellings of the project, and of the executable: as given, with
    # its folders resolved (a project link keeps its name), and fully
    # resolved. A linked folder above the project must not hide its files.
    roots = (project_path.absolute(), project_path.resolve())
    candidates = (given, given.parent.resolve() / given.name, given.resolve())
    for candidate in candidates:
        for root in roots:
            if candidate.is_relative_to(root):
                shown = candidate.relative_to(root).as_posix()
                return None, f"<project>/{shown}"
    # which() may return a path relative to the current directory; commands
    # run elsewhere, so run exactly the file that was checked.
    return str(given), None


def _search_path(project_path: Path) -> str:
    """PATH without project or relative folders, for every command we run.

    Composer starts through '#!/usr/bin/env php', which searches PATH, so a
    project folder on PATH could otherwise supply the php it runs.
    """
    project_root = project_path.resolve()
    kept: list[str] = []
    for raw_directory in os.environ.get("PATH", "").split(os.pathsep):
        directory = Path(raw_directory).expanduser()
        if not raw_directory or not directory.is_absolute():
            continue
        try:
            resolved = directory.resolve()
        except OSError:
            continue
        if not resolved.is_relative_to(project_root):
            kept.append(str(resolved))
    return os.pathsep.join(dict.fromkeys(kept))


def _versioned_executables(
    active_path: str | None, project_path: Path
) -> tuple[str, ...]:
    """php8.3-style interpreters on PATH, outside the project, not the active one."""
    paths: list[str] = []
    seen: set[Path] = set()
    active = Path(active_path).resolve() if active_path else None
    project_root = project_path.resolve()
    for raw_directory in os.environ.get("PATH", "").split(os.pathsep):
        directory = Path(raw_directory).expanduser()
        if not raw_directory or not directory.is_absolute():
            continue
        try:
            resolved_directory = directory.resolve()
            if resolved_directory.is_relative_to(project_root):
                continue
            for candidate in sorted(resolved_directory.iterdir()):
                if not VERSIONED_PHP.fullmatch(candidate.name):
                    continue
                if not candidate.is_file() or not os.access(candidate, os.X_OK):
                    continue
                resolved = candidate.resolve()
                if resolved == active or resolved in seen:
                    continue
                if resolved.is_relative_to(project_root):
                    continue
                seen.add(resolved)
                # Run and label it by the name PATH found, such as php8.2,
                # even when it links to a file named php; run it from the
                # folder that was checked, never through a project link.
                paths.append(str(candidate))
        except OSError:
            continue
    return tuple(paths)


def _distinct_ids(records: list[ToolchainRecord]) -> list[ToolchainRecord]:
    """Give interpreters that report the same version distinct tool ids."""
    taken: set[str] = set()
    distinct: list[ToolchainRecord] = []
    for record in records:
        tool_id = record.tool_id
        if tool_id in taken:
            name = Path(record.executable_path or record.executable).name
            tool_id = f"{tool_id}-{re.sub(r'[^a-zA-Z0-9]+', '-', name).strip('-')}"
            base, count = tool_id, 2
            while tool_id in taken:
                tool_id, count = f"{base}-{count}", count + 1
        taken.add(tool_id)
        distinct.append(replace(record, tool_id=tool_id))
    return distinct


def _record(
    tool_id: str,
    name: str,
    category: ToolCategory,
    executable: str,
    path: str | None,
    version: str | None,
    status: ToolStatus,
    method: str,
    diagnostic: str | None = None,
) -> ToolchainRecord:
    return ToolchainRecord(
        tool_id=tool_id,
        name=name,
        category=category,
        executable=executable,
        executable_path=path,
        status=status,
        version=version,
        version_method=method,
        detected_at=_now(),
        diagnostic=diagnostic,
    )


def _replace_status(
    record: ToolchainRecord, status: ToolStatus, diagnostic: str
) -> ToolchainRecord:
    return _record(
        record.tool_id,
        record.name,
        record.category,
        record.executable,
        record.executable_path,
        record.version,
        status,
        record.version_method,
        diagnostic,
    )


def _derived(primary: ToolchainRecord, tool_id: str, name: str) -> ToolchainRecord:
    return _record(
        tool_id,
        name,
        ToolCategory.STATIC_ANALYZER,
        primary.executable,
        primary.executable_path,
        primary.version,
        primary.status,
        "The php executable and php -n --version",
        primary.diagnostic,
    )


def _status(result: ProcessResult, version: str | None) -> ToolStatus:
    if version:
        return ToolStatus.AVAILABLE
    if result.exit_code not in (0, None) or result.timed_out:
        return ToolStatus.FAILED
    return ToolStatus.VERSION_UNKNOWN


def _combined(result: ProcessResult) -> str:
    parts = (result.standard_output, result.standard_error)
    return "\n".join(part for part in parts if part).strip()


def _diagnostic(result: ProcessResult) -> str:
    if result.timed_out:
        return "command timed out"
    if result.output_limit_exceeded:
        return "command output exceeded the configured limit"
    output = _combined(result)
    return f"exit status {result.exit_code}" + (f": {output[:512]}" if output else "")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def php_documentation_sources() -> tuple[DocumentationSource, ...]:
    """Official PHP sources; PHP has no maintained formal specification."""
    verified_at = _now()
    manual = (
        "CC-BY-3.0",
        "The PHP Documentation Group",
        "Licensed CC BY 3.0 or later; attribute the PHP Documentation Group "
        "and link to the page.",
    )
    link_only = (
        None,
        "The PHP Group",
        "License terms are not asserted; cite by link and brief excerpt only.",
    )
    definitions = (
        (
            "php_manual",
            SourceCategory.DOCUMENTATION,
            "PHP Manual",
            "https://www.php.net/manual/en/",
            manual,
        ),
        (
            "php_language_reference",
            SourceCategory.REFERENCE,
            "PHP Manual: Language Reference",
            "https://www.php.net/manual/en/langref.php",
            manual,
        ),
        (
            "php_migration_guides",
            SourceCategory.MIGRATION_GUIDE,
            "PHP Manual: Migration guides (appendices)",
            "https://www.php.net/manual/en/appendices.php",
            manual,
        ),
        (
            "php_changelog",
            SourceCategory.RELEASE_NOTES,
            "PHP 8 ChangeLog",
            "https://www.php.net/ChangeLog-8.php",
            link_only,
        ),
        (
            "php_rfcs",
            SourceCategory.SUPPLEMENTARY,
            "PHP Request for Comments",
            "https://wiki.php.net/rfc",
            link_only,
        ),
    )
    return tuple(
        DocumentationSource(
            source_id=source_id,
            language_id="php",
            category=category,
            publisher=attribution,
            title=title,
            canonical_url=url,
            applicable_versions=(),
            publication_revision=None,
            retrieval_method="https",
            license=license_id,
            attribution=attribution,
            usage_restrictions=restriction,
            authority=Authority.OFFICIAL,
            last_verified_at=verified_at,
        )
        for source_id, category, title, url, (
            license_id,
            attribution,
            restriction,
        ) in definitions
    )


def _sandbox_image(language_version: str) -> SandboxImage:
    """The pinned image for a version such as 8.5, 8.5.14, or PHP 8.5."""
    version = re.sub(r"^\D+", "", language_version.strip())
    for image in PHP_SANDBOX_IMAGES:
        pinned = re.sub(r"^\D+", "", image.toolchain_version)
        if version and (pinned == version or pinned.startswith(version + ".")):
            return image
    available = ", ".join(image.toolchain_version for image in PHP_SANDBOX_IMAGES)
    raise InvalidInputError(
        f"No sandbox image is pinned for PHP {language_version!r}; pinned: {available}."
    )


def _require_phpunit_lock(project_path: Path) -> None:
    """Refuse unless composer.lock, read without running anything, has PHPUnit."""
    lock = project_path / "composer.lock"
    if lock.is_symlink():
        raise InvalidInputError("composer.lock is a symbolic link and was not read.")
    if not lock.is_file():
        raise InvalidInputError(
            "The project has no composer.lock; commit composer.lock so the sandbox "
            "installs the exact dependencies the tests were written against."
        )
    try:
        if lock.stat().st_size > MAX_LOCK_BYTES:
            raise InvalidInputError("composer.lock exceeds the 8 MiB inspection limit.")
        data = json.loads(lock.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise InvalidInputError(f"composer.lock could not be read: {exc}") from exc
    if not isinstance(data, dict):
        raise InvalidInputError("composer.lock is not a JSON object.")
    for key in ("packages", "packages-dev"):
        packages = data.get(key)
        if isinstance(packages, list) and any(
            isinstance(item, dict) and item.get("name") == "phpunit/phpunit"
            for item in packages
        ):
            return
    raise InvalidInputError(
        "composer.lock does not include phpunit/phpunit; add it with "
        "`composer require --dev phpunit/phpunit`."
    )
