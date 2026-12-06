"""Initial Go discovery adapter using fixed, non-shell Go tooling commands."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from open_apprentice.language_intelligence.identification import parse_go_module
from open_apprentice.language_intelligence.models import (
    BehavioralVerification,
    IntrospectionFinding,
    ToolCategory,
    ToolchainRecord,
    ToolStatus,
    VerificationStatus,
)
from open_apprentice.providers.process import (
    ProcessExecutor,
    ProcessRequest,
    ProcessResult,
)

VERSION_PATTERN = re.compile(r"\bgo(\d+(?:\.\d+){1,2})")
GO_ENV_KEYS = ("GOROOT", "GOPATH", "GOMOD", "GOWORK", "GOOS", "GOARCH", "GOVERSION")
SAFE_GO_ENVIRONMENT = {
    "GOTOOLCHAIN": "local",
    "GOENV": "off",
    "GOPROXY": "off",
    "GOSUMDB": "off",
    "GOFLAGS": "-mod=readonly",
}
SMOKE_TEST_SOURCE = """package discovery

import "testing"

func TestIntegerAddition(t *testing.T) {
\tif got := 2 + 2; got != 4 {
\t\tt.Fatalf("got %d, want 4", got)
\t}
}
"""


@dataclass(frozen=True)
class GoInspection:
    installed_version: str | None
    installed_versions: tuple[str, ...]
    environment: dict[str, str | None]
    project: dict[str, object]
    toolchains: tuple[ToolchainRecord, ...]
    introspection: tuple[IntrospectionFinding, ...]
    behavioral_verifications: tuple[BehavioralVerification, ...]
    conflicts: tuple[str, ...]
    unresolved_questions: tuple[str, ...]


class GoLanguageAdapter:
    """Discover Go without executing files or build scripts from a project."""

    language_id = "go"
    display_name = "Go"

    def __init__(
        self,
        process_executor: ProcessExecutor,
        *,
        timeout_seconds: int = 20,
        output_limit_bytes: int = 256 * 1024,
    ) -> None:
        if not 1 <= timeout_seconds <= 60:
            raise ValueError("Go discovery timeout must be between 1 and 60 seconds.")
        if not 1024 <= output_limit_bytes <= 1_048_576:
            raise ValueError("Go output limit must be between 1 KiB and 1 MiB.")
        self.process_executor = process_executor
        self.timeout_seconds = timeout_seconds
        self.output_limit_bytes = output_limit_bytes

    def discover(self, project_path: Path) -> GoInspection:
        project = parse_go_module(project_path)
        go_path = shutil.which("go")
        gofmt_path = shutil.which("gofmt")
        versioned_paths = self._versioned_executables(go_path, project_path)
        conflicts: list[str] = []
        unresolved: list[str] = []
        if go_path is None:
            alternate_records, alternate_versions = self._inspect_alternates(
                versioned_paths, project_path, project
            )
            go_record = self._unavailable_tool(
                "go", "Go toolchain", ToolCategory.COMPILER, "go version"
            )
            toolchains = (
                go_record,
                self._tool_record(
                    "gofmt",
                    "gofmt",
                    ToolCategory.FORMATTER,
                    gofmt_path,
                    None,
                    ToolStatus.AVAILABLE
                    if gofmt_path and os.access(gofmt_path, os.X_OK)
                    else ToolStatus.NOT_EXECUTABLE
                    if gofmt_path
                    else ToolStatus.NOT_INSTALLED,
                    "Executable resolution; standalone version not queried.",
                ),
                *alternate_records,
            )
            unresolved.append(
                "The default go executable is not installed; runtime inspection "
                "through PATH is unavailable."
            )
            if alternate_versions:
                unresolved.append(
                    "Versioned Go executables were detected but not selected as "
                    "the active toolchain."
                )
            if project.get("go_version"):
                unresolved.append(
                    "The project declares a Go version but no local toolchain "
                    "is available."
                )
            return GoInspection(
                installed_version=None,
                installed_versions=alternate_versions,
                environment={key: None for key in GO_ENV_KEYS},
                project=project,
                toolchains=toolchains,
                introspection=(),
                behavioral_verifications=(),
                conflicts=(),
                unresolved_questions=tuple(unresolved),
            )
        if not os.access(go_path, os.X_OK):
            return GoInspection(
                installed_version=None,
                installed_versions=(),
                environment={key: None for key in GO_ENV_KEYS},
                project=project,
                toolchains=(
                    self._tool_record(
                        "go",
                        "Go toolchain",
                        ToolCategory.COMPILER,
                        go_path,
                        None,
                        ToolStatus.NOT_EXECUTABLE,
                        "Executable permission check.",
                    ),
                ),
                introspection=(),
                behavioral_verifications=(),
                conflicts=(),
                unresolved_questions=(
                    "Go executable was found but cannot be executed.",
                ),
            )

        alternate_records, alternate_versions = self._inspect_alternates(
            versioned_paths, project_path, project
        )
        version_result = self._run(go_path, ("version",), project_path)
        version_output = _combined_output(
            version_result.standard_output, version_result.standard_error
        )
        version_match = VERSION_PATTERN.search(version_output)
        version = (
            version_match.group(1)
            if version_match and version_result.exit_code == 0
            else None
        )
        status = (
            ToolStatus.AVAILABLE
            if version
            else (
                ToolStatus.FAILED
                if version_result.exit_code not in (0, None)
                else ToolStatus.VERSION_UNKNOWN
            )
        )
        toolchains_list = [
            self._tool_record(
                "go",
                "Go toolchain",
                ToolCategory.COMPILER,
                go_path,
                version,
                status,
                "go version",
                _diagnostic(version_result),
            )
        ]
        toolchains_list.append(
            self._tool_record(
                "gofmt",
                "gofmt",
                ToolCategory.FORMATTER,
                gofmt_path,
                None,
                ToolStatus.AVAILABLE
                if gofmt_path and os.access(gofmt_path, os.X_OK)
                else ToolStatus.NOT_EXECUTABLE
                if gofmt_path
                else ToolStatus.NOT_INSTALLED,
                "Executable resolution; standalone version not queried.",
            )
        )
        for tool_id, name, category in (
            ("go-test", "Go test runner", ToolCategory.TEST_RUNNER),
            ("go-package-manager", "Go package manager", ToolCategory.PACKAGE_MANAGER),
            ("go-runtime", "Go runtime", ToolCategory.RUNTIME),
            ("go-vet", "go vet static analyzer", ToolCategory.STATIC_ANALYZER),
            ("go-build", "Go build system", ToolCategory.BUILD_SYSTEM),
        ):
            toolchains_list.append(
                self._tool_record(
                    tool_id,
                    name,
                    category,
                    go_path,
                    version,
                    status,
                    "Go toolchain executable and go version",
                )
            )
        toolchains_list.extend(alternate_records)
        if not version:
            unresolved.append(
                "The Go executable responded without a parseable version."
            )
        if version and project.get("go_version"):
            if _version_tuple(version) < _version_tuple(str(project["go_version"])):
                conflicts.append(
                    f"Installed Go {version} is older than the project go.mod "
                    f"directive {project['go_version']}."
                )
                toolchains_list[0] = self._tool_record(
                    "go",
                    "Go toolchain",
                    ToolCategory.COMPILER,
                    go_path,
                    version,
                    ToolStatus.INCOMPATIBLE,
                    "go version",
                    conflicts[-1],
                )

        env, env_findings, env_issue = self._inspect_environment(
            go_path, project_path, version
        )
        findings = list(env_findings)
        if env_issue:
            unresolved.append(env_issue)
        if project.get("manifest_found") and project.get("module_path"):
            module_findings, module_issue = self._inspect_module(
                go_path, project_path, version
            )
            findings.extend(module_findings)
            if module_issue:
                unresolved.append(module_issue)
            packages, package_findings, package_issue = self._inspect_packages(
                go_path, project_path, version
            )
            project["packages"] = packages
            findings.extend(package_findings)
            if package_issue:
                unresolved.append(package_issue)
        else:
            unresolved.append("No readable go.mod module metadata was found.")
        verification, verification_issue = self._verify_smoke_test(
            go_path, project_path, version
        )
        verifications: tuple[BehavioralVerification, ...] = (
            (verification,) if verification is not None else ()
        )
        if verification_issue:
            unresolved.append(verification_issue)
        return GoInspection(
            installed_version=version,
            installed_versions=tuple(
                dict.fromkeys(([version] if version else []) + list(alternate_versions))
            ),
            environment=env,
            project=project,
            toolchains=tuple(toolchains_list),
            introspection=tuple(findings),
            behavioral_verifications=verifications,
            conflicts=tuple(conflicts),
            unresolved_questions=tuple(unresolved),
        )

    def _inspect_alternates(
        self,
        paths: tuple[str, ...],
        project_path: Path,
        project: dict[str, object],
    ) -> tuple[tuple[ToolchainRecord, ...], tuple[str, ...]]:
        records: list[ToolchainRecord] = []
        versions: list[str] = []
        for path in paths:
            result = self._run(path, ("version",), project_path)
            output = _combined_output(result.standard_output, result.standard_error)
            match = VERSION_PATTERN.search(output)
            version = match.group(1) if match and result.exit_code == 0 else None
            status = ToolStatus.AVAILABLE if version else ToolStatus.VERSION_UNKNOWN
            if (
                version
                and project.get("go_version")
                and _version_tuple(version) < _version_tuple(str(project["go_version"]))
            ):
                status = ToolStatus.INCOMPATIBLE
            basename = Path(path).name
            suffix = re.sub(r"[^a-zA-Z0-9]+", "-", version or basename).strip("-")
            records.append(
                self._tool_record(
                    f"go-side-by-side-{suffix}",
                    f"Go toolchain ({basename})",
                    ToolCategory.COMPILER,
                    path,
                    version,
                    status,
                    "go version",
                    _diagnostic(result),
                    executable_name=basename,
                )
            )
            if version:
                versions.append(version)
        return tuple(records), tuple(dict.fromkeys(versions))

    @staticmethod
    def _versioned_executables(
        active_path: str | None, project_path: Path
    ) -> tuple[str, ...]:
        paths: list[str] = []
        active_resolved = Path(active_path).resolve() if active_path else None
        project_root = project_path.resolve()
        for raw_directory in os.environ.get("PATH", "").split(os.pathsep):
            if not raw_directory:
                continue
            directory = Path(raw_directory).expanduser()
            if not directory.is_absolute():
                continue
            try:
                resolved_directory = directory.resolve()
                if resolved_directory.is_relative_to(project_root):
                    continue
                for candidate in resolved_directory.iterdir():
                    if not re.fullmatch(r"go\d+(?:\.\d+)+", candidate.name):
                        continue
                    if not candidate.is_file() or not os.access(candidate, os.X_OK):
                        continue
                    resolved = candidate.resolve()
                    if resolved != active_resolved:
                        paths.append(str(resolved))
            except OSError:
                continue
        return tuple(dict.fromkeys(paths))

    def _inspect_environment(
        self, executable: str, project_path: Path, version: str | None
    ) -> tuple[dict[str, str | None], tuple[IntrospectionFinding, ...], str | None]:
        result = self._run(
            executable,
            ("env", "-json", *GO_ENV_KEYS),
            project_path,
        )
        output = result.standard_output
        if result.exit_code != 0:
            empty: dict[str, str | None] = {key: None for key in GO_ENV_KEYS}
            return empty, (), f"go env inspection failed: {_diagnostic(result)}"
        try:
            raw = json.loads(output)
        except json.JSONDecodeError:
            empty = {key: None for key in GO_ENV_KEYS}
            return empty, (), "go env returned malformed JSON."
        if not isinstance(raw, dict):
            empty = {key: None for key in GO_ENV_KEYS}
            return empty, (), "go env returned an unexpected JSON shape."
        values = {
            key: str(raw[key]) if isinstance(raw.get(key), str) and raw[key] else None
            for key in GO_ENV_KEYS
        }
        for key in ("GOROOT", "GOPATH", "GOMOD", "GOWORK"):
            value = values[key]
            if value is not None:
                values[key] = _display_go_path(key, value, project_path)
        findings = tuple(
            IntrospectionFinding(
                name=f"go_env.{key}",
                value=values[key],
                supported=values[key] is not None,
                method="go env -json with an explicit allowlist of environment keys",
                applicable_version=values.get("GOVERSION") or version,
                evidence_id=f"go-env-{key.lower()}",
                diagnostic=None
                if values[key] is not None
                else "Value was empty or unavailable.",
            )
            for key in GO_ENV_KEYS
        )
        return values, findings, None

    def _inspect_module(
        self, executable: str, project_path: Path, version: str | None
    ) -> tuple[tuple[IntrospectionFinding, ...], str | None]:
        result = self._run(
            executable,
            ("list", "-m", "-json"),
            project_path,
        )
        if result.exit_code != 0:
            return (), f"Go module query was unavailable: {_diagnostic(result)}"
        try:
            raw = json.loads(result.standard_output)
        except json.JSONDecodeError:
            return (), "go list -m returned malformed JSON."
        if not isinstance(raw, dict):
            return (), "go list -m returned an unexpected JSON shape."
        return (
            (
                IntrospectionFinding(
                    name="go_module.path",
                    value=str(raw["Path"]) if raw.get("Path") else None,
                    supported=bool(raw.get("Path")),
                    method="go list -m -json; module downloads disabled",
                    applicable_version=version,
                    evidence_id="go-module-path",
                ),
                IntrospectionFinding(
                    name="go_module.version",
                    value=str(raw["Version"]) if raw.get("Version") else None,
                    supported=bool(raw.get("Version")),
                    method="go list -m -json; module downloads disabled",
                    applicable_version=version,
                    evidence_id="go-module-version",
                ),
            ),
            None,
        )

    def _inspect_packages(
        self, executable: str, project_path: Path, version: str | None
    ) -> tuple[list[dict[str, str]], tuple[IntrospectionFinding, ...], str | None]:
        result = self._run(
            executable,
            ("list", "-e", "-json", "./..."),
            project_path,
        )
        packages: list[dict[str, str]] = []
        decoder = json.JSONDecoder()
        offset = 0
        try:
            while offset < len(result.standard_output) and len(packages) < 200:
                while (
                    offset < len(result.standard_output)
                    and result.standard_output[offset].isspace()
                ):
                    offset += 1
                if offset >= len(result.standard_output):
                    break
                package, offset = decoder.raw_decode(result.standard_output, offset)
                if not isinstance(package, dict):
                    raise json.JSONDecodeError(
                        "Expected package metadata object.",
                        result.standard_output,
                        offset,
                    )
                import_path = package.get("ImportPath")
                name = package.get("Name")
                if isinstance(import_path, str) and isinstance(name, str):
                    packages.append({"import_path": import_path, "name": name})
        except json.JSONDecodeError:
            return (
                [],
                (
                    IntrospectionFinding(
                        name="go_packages",
                        value=None,
                        supported=False,
                        method="go list -e -json ./...; network disabled",
                        applicable_version=version,
                        evidence_id="go-packages",
                        diagnostic="go list returned malformed or truncated JSON.",
                    ),
                ),
                "Go package introspection returned malformed or oversized output.",
            )
        issue = None
        if result.output_limit_exceeded:
            issue = "Go package introspection exceeded the output limit."
        elif result.exit_code != 0 and not packages:
            issue = f"Go package introspection was unavailable: {_diagnostic(result)}"
        detail = json.dumps(packages, ensure_ascii=False)
        finding = IntrospectionFinding(
            name="go_packages",
            value=detail,
            supported=bool(packages),
            method="go list -e -json ./...; network disabled; package names only",
            applicable_version=version,
            evidence_id="go-packages",
            diagnostic=issue,
        )
        return packages, (finding,), issue

    def _verify_smoke_test(
        self, executable: str, project_path: Path, version: str | None
    ) -> tuple[BehavioralVerification | None, str | None]:
        try:
            with tempfile.TemporaryDirectory(
                prefix="open-apprentice-go-check-"
            ) as directory:
                fixture_dir = Path(directory)
                (fixture_dir / "discovery_test.go").write_text(
                    SMOKE_TEST_SOURCE, encoding="utf-8"
                )
                result = self._run(
                    executable,
                    ("test", "-count=1", "-v"),
                    fixture_dir,
                    extra_environment={"GO111MODULE": "off"},
                )
        except OSError as exc:
            return (
                None,
                f"Could not create the generated Go verification fixture: {exc}",
            )
        output = _combined_output(result.standard_output, result.standard_error)
        if result.timed_out or result.output_limit_exceeded or result.exit_code is None:
            status = VerificationStatus.INDETERMINATE
        elif result.exit_code == 0:
            status = VerificationStatus.PASSED
        else:
            status = VerificationStatus.FAILED
        verification = BehavioralVerification(
            verification_id="go-generated-smoke-v1",
            claim="The installed Go toolchain can compile and run a generated Go test.",
            language_id="go",
            language_version=version,
            toolchain_id="go",
            fixture_id="go-generated-integer-addition-v1",
            execution_method=(
                "go test -count=1 -v on a built-in generated fixture in a temporary "
                "directory; no project or student source is executed"
            ),
            expected_result="The generated integer addition test passes.",
            actual_result=(
                "Generated test passed."
                if status == VerificationStatus.PASSED
                else "Generated test failed."
                if status == VerificationStatus.FAILED
                else "Generated test did not complete within limits."
            ),
            status=status,
            output=output[:16_384],
            observed_at=_now(),
        )
        issue = (
            None
            if status == VerificationStatus.PASSED
            else (f"Generated Go smoke test was {status.value}.")
        )
        return verification, issue

    def _run(
        self,
        executable: str,
        arguments: tuple[str, ...],
        working_directory: Path,
        *,
        extra_environment: dict[str, str] | None = None,
    ) -> ProcessResult:
        environment = {**SAFE_GO_ENVIRONMENT, **(extra_environment or {})}
        try:
            return self.process_executor.run(
                ProcessRequest(
                    executable=executable,
                    arguments=arguments,
                    working_directory=working_directory,
                    timeout_seconds=self.timeout_seconds,
                    output_limit_bytes=self.output_limit_bytes,
                    environment=environment,
                )
            )
        except OSError as exc:
            return ProcessResult(
                standard_output="",
                standard_error=str(exc),
                exit_code=127,
                duration_seconds=0.0,
            )

    @staticmethod
    def _tool_record(
        tool_id: str,
        name: str,
        category: ToolCategory,
        executable_path: str | None,
        version: str | None,
        status: ToolStatus,
        method: str,
        diagnostic: str | None = None,
        *,
        executable_name: str | None = None,
    ) -> ToolchainRecord:
        return ToolchainRecord(
            tool_id=tool_id,
            name=name,
            category=category,
            executable=(executable_name or ("gofmt" if tool_id == "gofmt" else "go")),
            executable_path=executable_path,
            status=status,
            version=version,
            version_method=method,
            detected_at=_now(),
            diagnostic=diagnostic,
        )

    @staticmethod
    def _unavailable_tool(
        tool_id: str, name: str, category: ToolCategory, method: str
    ) -> ToolchainRecord:
        return ToolchainRecord(
            tool_id=tool_id,
            name=name,
            category=category,
            executable="go",
            executable_path=None,
            status=ToolStatus.NOT_INSTALLED,
            version=None,
            version_method=method,
            detected_at=_now(),
        )


def _version_tuple(value: str) -> tuple[int, ...]:
    match = VERSION_PATTERN.search(value)
    if match:
        value = match.group(1)
    return tuple(int(part) for part in re.findall(r"\d+", value))


def _display_go_path(key: str, value: str, project_path: Path) -> str | None:
    if value in {"off", "/dev/null"}:
        return None

    def display(path_value: str) -> str:
        path = Path(path_value).expanduser()
        try:
            resolved = path.resolve()
            project = project_path.resolve()
            if resolved.is_relative_to(project):
                return "<project>/" + resolved.relative_to(project).as_posix()
            home = Path.home().resolve()
            if resolved.is_relative_to(home):
                suffix = resolved.relative_to(home).as_posix()
                return "~" if suffix == "." else f"~/{suffix}"
        except OSError:
            return "<unresolved-path>"
        return str(path)

    if key == "GOPATH":
        return os.pathsep.join(display(part) for part in value.split(os.pathsep))
    return display(value)


def _combined_output(stdout: str, stderr: str) -> str:
    return "\n".join(part for part in (stdout, stderr) if part).strip()


def _diagnostic(result: object) -> str:
    if getattr(result, "timed_out", False):
        return "command timed out"
    if getattr(result, "output_limit_exceeded", False):
        return "command output exceeded the configured limit"
    code = getattr(result, "exit_code", None)
    output = _combined_output(
        str(getattr(result, "standard_output", "")),
        str(getattr(result, "standard_error", "")),
    )
    return f"exit status {code}" + (f": {output[:512]}" if output else "")


def _now() -> str:
    from datetime import UTC, datetime

    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
