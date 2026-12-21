"""Deterministic tests for language identification and Go discovery."""

from __future__ import annotations

import json
import urllib.error
from email.message import Message
from pathlib import Path
from typing import cast

import pytest

from open_apprentice.agents.runtime import AgentRuntime
from open_apprentice.environment import initialize_environment
from open_apprentice.language_intelligence import LanguageDiscoveryEngine
from open_apprentice.language_intelligence.analysis import (
    ANALYSIS_SCHEMA,
    AgentLanguageAnalyzer,
)
from open_apprentice.language_intelligence.documentation import (
    DocumentationRetriever,
    DocumentationSourceRegistry,
    LocalSourceMetadataCache,
    go_documentation_sources,
)
from open_apprentice.language_intelligence.go import GO_ENV_KEYS
from open_apprentice.language_intelligence.identification import (
    LanguageIdentifier,
    parse_go_module,
)
from open_apprentice.language_intelligence.models import (
    Authority,
    DetectionMethod,
    EvidenceType,
    RetrievalStatus,
    ToolStatus,
    VerificationStatus,
)
from open_apprentice.providers.process import ProcessRequest, ProcessResult


class FakeProcessExecutor:
    def __init__(
        self,
        *,
        version: str = "go version go1.22.1 linux/amd64\n",
        exit_code: int = 0,
    ) -> None:
        self.version = version
        self.exit_code = exit_code
        self.requests: list[ProcessRequest] = []

    def run(self, request: ProcessRequest, cancellation_event=None) -> ProcessResult:
        del cancellation_event
        self.requests.append(request)
        if request.arguments == ("version",):
            if request.executable.endswith("go1.23.1"):
                return ProcessResult("go version go1.23.1 linux/amd64\n", "", 0, 0.01)
            return ProcessResult(self.version, "", self.exit_code, 0.01)
        if request.arguments[:2] == ("env", "-json"):
            values = {
                "GOROOT": "/go",
                "GOPATH": "/go-work",
                "GOMOD": str(request.working_directory / "go.mod"),
                "GOWORK": "",
                "GOOS": "linux",
                "GOARCH": "amd64",
                "GOVERSION": "go1.22.1",
            }
            return ProcessResult(json.dumps(values), "", 0, 0.01)
        if request.arguments == ("list", "-m", "-json"):
            return ProcessResult(
                json.dumps({"Path": "example.test/course", "Main": True}),
                "",
                0,
                0.01,
            )
        if request.arguments == ("list", "-e", "-json", "./..."):
            return ProcessResult(
                json.dumps({"ImportPath": "example.test/course", "Name": "main"}),
                "",
                0,
                0.01,
            )
        if request.arguments == ("test", "-count=1", "-v"):
            return ProcessResult("=== RUN TestIntegerAddition\nPASS\n", "", 0, 0.01)
        return ProcessResult("", "unexpected command", 2, 0.01)


class MemoryCache:
    def __init__(self) -> None:
        self.documents: dict[str, dict[str, object]] = {}

    def get(self, source_id: str) -> dict[str, object] | None:
        return self.documents.get(source_id)

    def put(self, source_id: str, document: dict[str, object]) -> None:
        self.documents[source_id] = document


class FakeResponse:
    def __init__(
        self,
        body: bytes,
        *,
        content_type: str = "text/plain",
        url: str = "https://go.dev/ref/spec",
        etag: str | None = None,
    ) -> None:
        self.body = body
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = content_type
        self.headers["Content-Length"] = str(len(body))
        if etag:
            self.headers["ETag"] = etag

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def geturl(self) -> str:
        return self.url

    def read(self, size: int = -1) -> bytes:
        return self.body if size < 0 else self.body[:size]


def _project(tmp_path: Path, version: str = "1.22") -> Path:
    project = tmp_path / "project"
    project.mkdir()
    (project / "go.mod").write_text(
        f"module example.test/course\n\ngo {version} // declared minimum\n",
        encoding="utf-8",
    )
    return project


def test_identification_prefers_manifest_and_explicit_selection(
    tmp_path: Path,
) -> None:
    project = _project(tmp_path)
    identifier = LanguageIdentifier()

    detected = identifier.identify(project)
    explicit = identifier.identify(project, explicit_language_id="go")

    assert detected.candidates[0].detection_method == DetectionMethod.PROJECT_MANIFEST
    assert detected.candidates[0].confidence > 0.9
    assert explicit.candidates[0].detection_method == DetectionMethod.EXPLICIT
    assert explicit.candidates[0].confidence == 1.0
    assert identifier.identify(tmp_path / "missing").candidates == ()


def test_identification_uses_source_extension_without_running_project_files(
    tmp_path: Path,
) -> None:
    (tmp_path / "main.go").write_text("package main\n", encoding="utf-8")

    result = LanguageIdentifier().identify(tmp_path)

    assert result.candidates[0].detection_method == DetectionMethod.FILE_EXTENSION
    assert result.candidates[0].evidence == ("Project contains Go source files.",)


def test_go_module_version_and_module_are_read_as_declarative_metadata(
    tmp_path: Path,
) -> None:
    project = _project(tmp_path, "1.23.1")

    result = parse_go_module(project)

    assert result["module_path"] == "example.test/course"
    assert result["go_version"] == "1.23.1"
    assert result["manifest_found"] is True


def test_go_missing_returns_partial_and_does_not_run_processes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project(tmp_path, "1.25")
    environment = initialize_environment(tmp_path / "environment")
    process = FakeProcessExecutor()
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which", lambda _: None
    )

    result = LanguageDiscoveryEngine(environment, process_executor=process).discover(
        project_path=project, language_id="go"
    )

    assert result.status.value == "partial"
    assert result.installed_versions == ()
    assert result.project_declared_version == "1.25"
    assert result.toolchains[0].status == ToolStatus.NOT_INSTALLED
    assert result.behavioral_verifications == ()
    assert process.requests == []
    assert "no local toolchain" in " ".join(result.unresolved_questions)
    assert LanguageDiscoveryEngine(environment).cache.load("go")["status"] == "partial"


def test_go_discovery_records_versions_environment_module_and_fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project(tmp_path, "1.20")
    environment = initialize_environment(tmp_path / "environment")
    process = FakeProcessExecutor()
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which",
        lambda executable: (
            f"/mock/{executable}" if executable in {"go", "gofmt"} else None
        ),
    )
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.os.access", lambda *_: True
    )

    result = LanguageDiscoveryEngine(environment, process_executor=process).discover(
        project_path=project, language_id="go"
    )

    assert result.toolchain_version == "1.22.1"
    assert result.project_declared_version == "1.20"
    assert result.project["module_path"] == "example.test/course"
    assert result.project["packages"] == [
        {"import_path": "example.test/course", "name": "main"}
    ]
    assert result.environment["GOOS"] == "linux"
    assert result.environment["GOARCH"] == "amd64"
    assert result.behavioral_verifications[0].status == VerificationStatus.PASSED
    assert (
        result.behavioral_verifications[0].fixture_id
        == "go-generated-integer-addition-v1"
    )
    assert all(request.environment for request in process.requests)
    assert all(request.environment["GOPROXY"] == "off" for request in process.requests)
    assert all(
        request.arguments
        in {
            ("version",),
            ("env", "-json", *GO_ENV_KEYS),
            ("list", "-m", "-json"),
            ("list", "-e", "-json", "./..."),
            ("test", "-count=1", "-v"),
        }
        for request in process.requests
    )
    assert result.status.value == "partial"
    assert any(
        "license metadata is unknown" in gap.lower()
        for gap in result.unresolved_questions
    )
    assert result.evidence[-1].evidence_type == EvidenceType.BEHAVIORAL_VERIFICATION


def test_go_side_by_side_versions_are_reported_without_selecting_newest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from open_apprentice.language_intelligence.go import GoLanguageAdapter

    project = _project(tmp_path)
    environment = initialize_environment(tmp_path / "environment")
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which",
        lambda executable: f"/mock/{executable}",
    )
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.os.access", lambda *_: True
    )
    monkeypatch.setattr(
        GoLanguageAdapter,
        "_versioned_executables",
        staticmethod(lambda _active, _project: ("/mock/go1.23.1",)),
    )

    result = LanguageDiscoveryEngine(
        environment, process_executor=FakeProcessExecutor()
    ).discover(project_path=project, language_id="go")

    assert result.toolchain_version == "1.22.1"
    assert result.installed_versions == ("1.22.1", "1.23.1")
    assert any("1.23.1" in finding.claim for finding in result.findings)


def test_project_version_older_than_installed_toolchain_is_a_conflict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project(tmp_path, "1.24")
    environment = initialize_environment(tmp_path / "environment")
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which",
        lambda executable: f"/mock/{executable}",
    )
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.os.access", lambda *_: True
    )

    result = LanguageDiscoveryEngine(
        environment, process_executor=FakeProcessExecutor()
    ).discover(project_path=project, language_id="go")

    assert result.toolchain_version == "1.22.1"
    assert result.project_declared_version == "1.24"
    assert result.toolchains[0].status == ToolStatus.INCOMPATIBLE
    assert result.conflicts
    conflict = result.conflict_details[0]
    assert conflict.claims == (
        "Installed Go version is 1.22.1.",
        "go.mod declares Go 1.24.",
    )
    assert conflict.evidence_ids == ("go-version", "project-go-version")
    assert set(conflict.evidence_ids) <= {
        evidence.evidence_id for evidence in result.evidence
    }
    assert LanguageDiscoveryEngine(environment).cache.load("go")["conflict_details"]


def test_unparseable_go_version_is_not_reported_as_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project(tmp_path)
    environment = initialize_environment(tmp_path / "environment")
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which",
        lambda executable: f"/mock/{executable}",
    )
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.os.access", lambda *_: True
    )

    result = LanguageDiscoveryEngine(
        environment,
        process_executor=FakeProcessExecutor(version="unexpected output\n"),
    ).discover(project_path=project, language_id="go")

    assert result.toolchain_version is None
    assert result.toolchains[0].status == ToolStatus.VERSION_UNKNOWN


def test_offline_cli_discovery_does_not_claim_documentation_was_retrieved(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from open_apprentice.cli import main

    project = _project(tmp_path)
    environment = initialize_environment(tmp_path / "environment")
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which", lambda _: None
    )
    monkeypatch.setattr("open_apprentice.environment.shutil.which", lambda _: None)

    assert (
        main(
            [
                "language",
                "discover",
                "go",
                "--project",
                str(project),
                "--path",
                str(environment.root),
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "Network retrieval was explicitly enabled" not in output
    cached = LanguageDiscoveryEngine(environment).cache.load("go")
    assert all(
        item["retrieval_status"] == "unavailable"
        for item in cached["retrieved_sources"]
    )


def test_go_sources_are_official_and_registry_rejects_duplicate_ids() -> None:
    sources = go_documentation_sources()
    registry = DocumentationSourceRegistry(sources)

    assert len(registry.for_language("go")) == 5
    assert all(source.authority == Authority.OFFICIAL for source in sources)
    with pytest.raises(ValueError, match="Duplicate"):
        registry.register(sources[0])


def test_source_registry_rejects_credentials_and_non_http_urls() -> None:
    source = go_documentation_sources()[0]
    registry = DocumentationSourceRegistry()

    with pytest.raises(ValueError, match="public HTTP"):
        registry.register(
            source.__class__(
                **{
                    **source.__dict__,
                    "canonical_url": "file:///etc/passwd",
                }
            )
        )


def test_documentation_retrieval_captures_hash_and_only_short_excerpt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = go_documentation_sources()[0]
    cache = MemoryCache()
    retriever = DocumentationRetriever(cache, max_bytes=1024)
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.documentation.urllib.request.urlopen",
        lambda *_args, **_kwargs: FakeResponse(
            b"official specification text", etag='"v1"'
        ),
    )

    record, content = retriever.retrieve(source, network=True)
    cached, cached_content = retriever.retrieve(source)

    assert record.retrieval_status == RetrievalStatus.RETRIEVED
    assert len(record.content_hash or "") == 64
    assert content == "official specification text"
    assert cached.retrieval_status == RetrievalStatus.CACHED
    assert cached_content == content
    assert cache.documents[source.source_id]["etag"] == '"v1"'


def test_documentation_retrieval_tracks_redirect_and_conditional_not_modified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = go_documentation_sources()[0]
    cache = MemoryCache()
    retriever = DocumentationRetriever(cache)
    redirected = FakeResponse(
        b"official specification text",
        url="https://go.dev/ref/spec?revision=current",
        etag='"v1"',
    )
    urlopen = (
        "open_apprentice.language_intelligence.documentation.urllib.request.urlopen"
    )
    monkeypatch.setattr(urlopen, lambda *_args, **_kwargs: redirected)
    retrieved, content = retriever.retrieve(source, network=True)
    assert retrieved.canonical_url == "https://go.dev/ref/spec?revision=current"
    assert content == "official specification text"

    def not_modified(request, *, timeout):
        assert timeout == retriever.timeout_seconds
        assert request.get_header("If-none-match") == '"v1"'
        raise urllib.error.HTTPError(
            source.canonical_url, 304, "Not Modified", Message(), None
        )

    monkeypatch.setattr(urlopen, not_modified)
    cached, cached_content = retriever.retrieve(source, network=True, refresh=True)
    assert cached.retrieval_status == RetrievalStatus.NOT_MODIFIED
    assert cached.canonical_url == "https://go.dev/ref/spec?revision=current"
    assert cached.content_hash == retrieved.content_hash
    assert cached_content is None


def test_documentation_retrieval_rejects_bad_content_type_oversize_and_malformed_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = go_documentation_sources()[0]
    retriever = DocumentationRetriever(MemoryCache(), max_bytes=1024)
    urlopen = (
        "open_apprentice.language_intelligence.documentation.urllib.request.urlopen"
    )

    monkeypatch.setattr(
        urlopen,
        lambda *_args, **_kwargs: FakeResponse(
            b"x", content_type="application/octet-stream"
        ),
    )
    unsupported, _ = retriever.retrieve(source, network=True)
    assert unsupported.retrieval_status == RetrievalStatus.FAILED

    monkeypatch.setattr(urlopen, lambda *_args, **_kwargs: FakeResponse(b"x" * 2048))
    oversized, _ = retriever.retrieve(source, network=True)
    assert oversized.retrieval_status == RetrievalStatus.FAILED

    monkeypatch.setattr(
        urlopen,
        lambda *_args, **_kwargs: FakeResponse(
            b"{invalid", content_type="application/json"
        ),
    )
    malformed, _ = retriever.retrieve(source, network=True)
    assert malformed.retrieval_status == RetrievalStatus.FAILED


def test_documentation_cache_is_offline_by_default(tmp_path: Path) -> None:
    retriever = DocumentationRetriever(LocalSourceMetadataCache(tmp_path / "cache"))
    record, content = retriever.retrieve(go_documentation_sources()[0])

    assert record.retrieval_status == RetrievalStatus.UNAVAILABLE
    assert content is None


def test_ai_analysis_validates_provider_output_and_never_promotes_it_to_fact() -> None:
    from open_apprentice.agents.models import AgentExecutionResult, ExecutionStatus

    class FakeRuntime:
        def execute(self, request):
            assert request.agent_id == "general_assistant"
            assert "output_schema" in request.task
            return AgentExecutionResult(
                execution_id="execution",
                agent_id="general_assistant",
                agent_version="1.0.0",
                provider_id="fake",
                provider_version="1.0",
                status=ExecutionStatus.COMPLETED,
                output={
                    "response": json.dumps(
                        {
                            "findings": [
                                {
                                    "claim": "A documented candidate.",
                                    "basis": "documented",
                                    "source_ids": ["go_language_specification"],
                                    "applicable_version": "1.22",
                                    "confidence": 0.8,
                                }
                            ],
                            "unresolved_questions": [],
                            "conflicts": [],
                        }
                    )
                },
                validation_errors=(),
                duration_seconds=0.1,
                failure_kind=None,
                failure_message=None,
                effective_permissions=frozenset(),
            )

    source = go_documentation_sources()[0]
    analyzer = AgentLanguageAnalyzer(cast(AgentRuntime, FakeRuntime()))
    outcome = analyzer.analyze(
        language_id="go",
        language_version="1.22",
        objective="Extract candidate facts.",
        sources=(source,),
        retrieved_sources=(),
        source_material={source.source_id: "A short synthetic source excerpt."},
    )

    assert outcome.status == "completed"
    assert outcome.findings[0].evidence_type == EvidenceType.AI_INFERENCE
    assert outcome.findings[0].evidence_ids == ("source-go_language_specification",)
    assert ANALYSIS_SCHEMA["type"] == "object"


def test_ai_analysis_rejects_missing_or_unknown_evidence_references() -> None:
    from open_apprentice.agents.models import AgentExecutionResult, ExecutionStatus

    class FakeRuntime:
        def execute(self, request):
            del request
            return AgentExecutionResult(
                execution_id="execution",
                agent_id="general_assistant",
                agent_version="1.0.0",
                provider_id="fake",
                provider_version="1.0",
                status=ExecutionStatus.COMPLETED,
                output={
                    "response": json.dumps(
                        {
                            "findings": [
                                {
                                    "claim": "Uncited candidate.",
                                    "basis": "inferred",
                                    "source_ids": ["made-up-source"],
                                    "applicable_version": None,
                                    "confidence": None,
                                }
                            ],
                            "unresolved_questions": [],
                            "conflicts": [],
                        }
                    )
                },
                validation_errors=(),
                duration_seconds=0.1,
                failure_kind=None,
                failure_message=None,
                effective_permissions=frozenset(),
            )

    analyzer = AgentLanguageAnalyzer(cast(AgentRuntime, FakeRuntime()))
    outcome = analyzer.analyze(
        language_id="go",
        language_version=None,
        objective="Analyze.",
        sources=(go_documentation_sources()[0],),
        retrieved_sources=(),
        source_material={},
    )

    assert outcome.findings[0].evidence_type == EvidenceType.AI_INFERENCE
    assert not outcome.findings[0].evidence_ids
    assert any("unknown source IDs" in item for item in outcome.unresolved_questions)


# FEATURE-043: a go or gofmt inside the project is never run.


def _planted(project: Path, name: str) -> Path:
    path = project / "bin" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_go_and_gofmt_inside_the_project_are_never_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from open_apprentice.language_intelligence.go import GoLanguageAdapter

    project = _project(tmp_path)
    planted = {name: str(_planted(project, name)) for name in ("go", "gofmt")}
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which", planted.get
    )
    monkeypatch.setenv("PATH", "")
    process = FakeProcessExecutor()

    inspection = GoLanguageAdapter(process).discover(project)
    tools = {tool.tool_id: tool for tool in inspection.toolchains}

    assert process.requests == []
    assert tools["go"].status == ToolStatus.NOT_EXECUTABLE
    assert tools["gofmt"].status == ToolStatus.NOT_EXECUTABLE
    assert tools["go"].executable_path == "<project>/bin/go"
    inside = [q for q in inspection.unresolved_questions if "inside the project" in q]
    assert len(inside) == 2, inspection.unresolved_questions
    assert not any("not installed" in q for q in inspection.unresolved_questions)


def test_go_linked_from_a_project_reached_through_a_linked_folder_is_never_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With /alias -> /real, /alias/project/bin/go is still the project's."""
    from open_apprentice.language_intelligence.go import GoLanguageAdapter

    outside = tmp_path / "tools"
    outside.mkdir()
    for name in ("go", "gofmt"):
        (outside / name).write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (outside / name).chmod(0o755)
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "alias").symlink_to(real, target_is_directory=True)
    project = tmp_path / "alias" / "project"
    project.mkdir()
    (project / "go.mod").write_text("module example.com/x\n\ngo 1.22\n", "utf-8")
    (project / "bin").mkdir()
    planted = {}
    for name in ("go", "gofmt"):
        (project / "bin" / name).symlink_to(outside / name)
        planted[name] = str(project / "bin" / name)
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which", planted.get
    )
    monkeypatch.setenv("PATH", "")
    process = FakeProcessExecutor()

    inspection = GoLanguageAdapter(process).discover(project)
    tools = {tool.tool_id: tool for tool in inspection.toolchains}

    assert process.requests == []
    assert tools["go"].status == ToolStatus.NOT_EXECUTABLE
    assert tools["gofmt"].status == ToolStatus.NOT_EXECUTABLE
    assert tools["go"].executable_path == "<project>/bin/go"


def test_go_linked_from_outside_into_the_project_is_never_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from open_apprentice.language_intelligence.go import GoLanguageAdapter

    project = _project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "go").symlink_to(_planted(project, "go"))
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which",
        lambda name: str(outside / "go") if name == "go" else None,
    )
    monkeypatch.setenv("PATH", "")
    process = FakeProcessExecutor()

    inspection = GoLanguageAdapter(process).discover(project)

    assert process.requests == []
    assert inspection.toolchains[0].status == ToolStatus.NOT_EXECUTABLE


def test_versioned_go_resolving_into_the_project_is_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from open_apprentice.language_intelligence.go import GoLanguageAdapter

    project = _project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "go1.23.1").symlink_to(_planted(project, "go1.23.1"))
    monkeypatch.setenv("PATH", str(outside))

    assert GoLanguageAdapter._versioned_executables(None, project) == ()


def test_go_found_through_a_relative_path_entry_runs_the_checked_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Commands run in the project; a relative path would find its bin/go."""
    from open_apprentice.language_intelligence.go import GoLanguageAdapter

    project = _project(tmp_path)
    _planted(project, "go")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    checked = _planted(elsewhere, "go")
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("PATH", "bin")
    process = FakeProcessExecutor()

    GoLanguageAdapter(process).discover(project)

    assert process.requests
    assert {request.executable for request in process.requests} == {str(checked)}


def test_unexecutable_go_still_reports_gofmt_inside_the_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from open_apprentice.language_intelligence.go import GoLanguageAdapter

    project = _project(tmp_path)
    outside = tmp_path / "outside" / "go"
    outside.parent.mkdir()
    outside.write_text("not executable\n", encoding="utf-8")
    found = {"go": str(outside), "gofmt": str(_planted(project, "gofmt"))}
    monkeypatch.setattr(
        "open_apprentice.language_intelligence.go.shutil.which", found.get
    )
    monkeypatch.setenv("PATH", "")
    process = FakeProcessExecutor()

    inspection = GoLanguageAdapter(process).discover(project)
    tools = {tool.tool_id: tool for tool in inspection.toolchains}

    assert process.requests == []
    assert tools["go"].status == ToolStatus.NOT_EXECUTABLE
    assert tools["gofmt"].status == ToolStatus.NOT_EXECUTABLE
    assert any(
        "gofmt" in q and "inside the project" in q
        for q in inspection.unresolved_questions
    )
