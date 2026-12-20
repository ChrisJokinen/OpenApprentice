"""Language adapter contract, registry, plugin loading, and the ARCH-003 guard.

A fake second language stands in for PHP (ADR 0023): its manifest declares a
version constraint rather than an exact version, and it has several
toolchains side by side. Nothing in core or Go code changes to support it.
"""

from __future__ import annotations

import ast
import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from open_apprentice.cli import main
from open_apprentice.environment import (
    detect_environment,
    detect_language,
    initialize_environment,
)
from open_apprentice.errors import InvalidInputError, UnsupportedCapabilityError
from open_apprentice.language_intelligence import registry as registry_module
from open_apprentice.language_intelligence.cache import DiscoveryCache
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
from open_apprentice.language_intelligence.engine import LanguageDiscoveryEngine
from open_apprentice.language_intelligence.identification import LanguageIdentifier
from open_apprentice.language_intelligence.models import (
    Authority,
    DetectionMethod,
    DocumentationSource,
    EvidenceRecord,
    EvidenceType,
    SourceCategory,
    ToolCategory,
    ToolchainRecord,
    ToolStatus,
)
from open_apprentice.language_intelligence.registry import (
    AdapterOrigin,
    LanguageAdapterRegistry,
    language_registry,
)
from open_apprentice.local import LocalServices
from open_apprentice.providers.adapters import ClaudeCodeAdapter
from open_apprentice.providers.models import ProviderMetadata
from open_apprentice.providers.process import ProcessExecutor
from open_apprentice.providers.registry import provider_registry

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src" / "open_apprentice"
# The adapter itself may name its language; the registry seeds the built-in.
ADAPTER_MODULES = {
    SOURCE_ROOT / "language_intelligence" / "go.py",
    SOURCE_ROOT / "language_intelligence" / "registry.py",
}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class PhpLikeAdapter:
    """A test-only adapter shaped by PHP's differences from Go."""

    language_id = "phplike"
    display_name = "PHP-like (test)"
    contract_version = CONTRACT_VERSION
    capabilities = frozenset(
        {
            AdapterCapability.IDENTIFICATION,
            AdapterCapability.PROJECT_INSPECTION,
            AdapterCapability.DOCUMENTATION_SOURCES,
        }
    )
    markers = LanguageMarkers(
        extensions=frozenset({".phpl"}),
        manifests=frozenset({"composer.phpl.json"}),
        manifest_evidence="Project contains a composer.phpl.json manifest.",
        extension_evidence="Project contains PHP-like source files.",
    )
    probe = ToolchainProbe(
        executable="phplike-test-executable-not-installed",
        version_arguments=("--version",),
        version_pattern=r"(\d+\.\d+\.\d+)",
    )

    def __init__(self, process_executor: ProcessExecutor | None = None) -> None:
        self.process_executor = process_executor

    def discover(self, project_path: Path) -> LanguageInspection:
        manifest = json.loads(
            (project_path / "composer.phpl.json").read_text(encoding="utf-8")
        )
        constraint = str(manifest["require"]["php"])
        toolchains = tuple(
            ToolchainRecord(
                tool_id=f"phplike-{version}",
                name=f"PHP-like {version}",
                category=ToolCategory.INTERPRETER,
                executable=f"phplike{version}",
                executable_path=f"/fake/phplike{version}",
                status=ToolStatus.AVAILABLE,
                version=version,
                version_method="fixed test data",
                detected_at=_now(),
            )
            for version in ("8.2.0", "8.3.0")
        )
        return LanguageInspection(
            installed_version="8.3.0",
            installed_versions=("8.3.0", "8.2.0"),
            environment={},
            project={"manifest_found": True, "constraint": constraint},
            toolchains=toolchains,
            introspection=(),
            behavioral_verifications=(),
            conflicts=(),
            unresolved_questions=(),
            declared_version=constraint,
            toolchain_ready=True,
            environment_complete=True,
        )

    def report(
        self, inspection: LanguageInspection, observed_at: str
    ) -> InspectionReport:
        return InspectionReport(
            evidence=(
                EvidenceRecord(
                    evidence_id="phplike-constraint",
                    evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                    description=(
                        f"composer.phpl.json requires {inspection.declared_version}."
                    ),
                    source_id=None,
                    source_url=None,
                    applicable_version=None,
                    observed_at=observed_at,
                    confidence=1.0,
                ),
            ),
            stage_notes={"toolchain_discovery": "PHP-like interpreters listed."},
        )

    def documentation_sources(self) -> tuple[DocumentationSource, ...]:
        return (
            DocumentationSource(
                source_id="phplike_manual",
                language_id=self.language_id,
                category=SourceCategory.DOCUMENTATION,
                publisher="Test publisher",
                title="PHP-like manual",
                canonical_url="https://example.test/manual",
                applicable_versions=(),
                publication_revision=None,
                retrieval_method="https",
                license=None,
                attribution="Test publisher",
                usage_restrictions="Test data.",
                authority=Authority.OFFICIAL,
                last_verified_at=_now(),
            ),
        )


class SourcesOnlyAdapter(PhpLikeAdapter):
    language_id = "sourcesonly"
    capabilities = frozenset({AdapterCapability.DOCUMENTATION_SOURCES})


class FutureContractAdapter(PhpLikeAdapter):
    language_id = "future"
    contract_version = CONTRACT_VERSION + 1


@dataclass
class FakeDistribution:
    name: str
    version: str


@dataclass
class FakeEntryPoint:
    name: str
    target: object
    dist: FakeDistribution | None = None

    def load(self) -> object:
        if isinstance(self.target, Exception):
            raise self.target
        return self.target


@pytest.fixture
def installed_plugins(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[Any]]:
    """Entry points the process-wide registry will read; edit before first use."""
    plugins: list[Any] = []
    monkeypatch.setattr(registry_module, "installed_entry_points", lambda: plugins)
    language_registry.cache_clear()
    yield plugins
    language_registry.cache_clear()


def _php_project(tmp_path: Path) -> Path:
    project = tmp_path / "php-project"
    project.mkdir()
    (project / "composer.phpl.json").write_text(
        json.dumps({"require": {"php": "^8.2"}}), encoding="utf-8"
    )
    (project / "index.phpl").write_text("<?php echo 1;\n", encoding="utf-8")
    return project


def test_unknown_language_is_refused_with_a_typed_error(tmp_path: Path) -> None:
    environment = initialize_environment(tmp_path / "environment")
    engine = LanguageDiscoveryEngine(environment)

    with pytest.raises(UnsupportedCapabilityError, match="'cobol'.*discovery"):
        engine.discover(project_path=tmp_path, language_id="cobol")
    with pytest.raises(UnsupportedCapabilityError, match="documentation lookup"):
        engine.documentation_sources("cobol")
    with pytest.raises(UnsupportedCapabilityError, match="discovery cache"):
        DiscoveryCache(environment).load("cobol")


def test_undeclared_capability_is_refused_not_partially_reported(
    tmp_path: Path,
) -> None:
    registry = LanguageAdapterRegistry(builtins=(SourcesOnlyAdapter,))
    environment = initialize_environment(tmp_path / "environment")
    engine = LanguageDiscoveryEngine(environment, registry=registry)

    with pytest.raises(UnsupportedCapabilityError) as raised:
        engine.discover(project_path=tmp_path, language_id="sourcesonly")

    assert (raised.value.language_id, raised.value.operation) == (
        "sourcesonly",
        "discovery",
    )
    assert DiscoveryCache(environment, registry).load("sourcesonly") is None
    assert engine.documentation_sources("sourcesonly")[0].title == "PHP-like manual"


def test_fake_second_language_is_discovered_and_cached(tmp_path: Path) -> None:
    registry = LanguageAdapterRegistry(builtins=())
    registry.register(PhpLikeAdapter)
    environment = initialize_environment(tmp_path / "environment")
    engine = LanguageDiscoveryEngine(environment, registry=registry)

    result = engine.discover(project_path=_php_project(tmp_path))

    assert result.language.language_id == "phplike"
    assert result.language.detection_method == DetectionMethod.PROJECT_MANIFEST
    assert result.project_declared_version == "^8.2"
    assert [item.version for item in result.toolchains] == ["8.2.0", "8.3.0"]
    assert result.evidence[0].evidence_id == "phplike-constraint"
    assert result.stages[1].detail == "PHP-like interpreters listed."
    cached = engine.cache.load("phplike")
    assert cached is not None and cached["discovery_id"] == result.discovery_id


def test_language_discover_cli_uses_an_installed_plugin(
    tmp_path: Path,
    installed_plugins: list[Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    installed_plugins.append(
        FakeEntryPoint("phplike", PhpLikeAdapter, FakeDistribution("phplike", "0.1"))
    )
    root = tmp_path / "learning"
    initialize_environment(root)

    code = main(
        [
            "language",
            "discover",
            "phplike",
            "--project",
            str(_php_project(tmp_path)),
            "--path",
            str(root),
        ]
    )

    assert code == 0
    assert "phplike" in capsys.readouterr().out


def test_entry_point_adapter_is_registered_with_its_distribution(
    installed_plugins: list[Any],
) -> None:
    installed_plugins.append(
        FakeEntryPoint("phplike", PhpLikeAdapter, FakeDistribution("oa-php", "2.0"))
    )

    loaded = {item.language_id: item for item in language_registry().loaded()}

    assert loaded["phplike"].distribution == "oa-php"
    assert loaded["phplike"].distribution_version == "2.0"
    assert loaded["phplike"].origin == AdapterOrigin.THIRD_PARTY
    assert loaded["go"].origin == AdapterOrigin.BUILT_IN


def test_duplicate_and_unsupported_contract_are_refused() -> None:
    registry = LanguageAdapterRegistry(builtins=(PhpLikeAdapter,))

    with pytest.raises(InvalidInputError, match="already provided by"):
        registry.register(PhpLikeAdapter, distribution="another-php")
    with pytest.raises(InvalidInputError, match="contract version 3"):
        registry.register(FutureContractAdapter, distribution="future-pkg")


def test_refused_plugins_are_reported_and_skipped(
    installed_plugins: list[Any],
) -> None:
    class ShadowsGo(PhpLikeAdapter):
        language_id = "go"

    installed_plugins.extend(
        [
            FakeEntryPoint("shadow", ShadowsGo, FakeDistribution("shadow-go", "1.0")),
            FakeEntryPoint(
                "future", FutureContractAdapter, FakeDistribution("future", "9.0")
            ),
        ]
    )

    registry = language_registry()

    reasons = {item.entry_point: item.reason for item in registry.failures()}
    assert "already provided by open-apprentice" in reasons["shadow"]
    assert "contract version 3" in reasons["future"]
    assert registry.ids() == ("go",)


def test_doctor_and_language_list_show_loaded_and_failed_adapters(
    tmp_path: Path,
    installed_plugins: list[Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    installed_plugins.extend(
        [
            FakeEntryPoint(
                "phplike", PhpLikeAdapter, FakeDistribution("oa-php", "2.0")
            ),
            FakeEntryPoint(
                "broken",
                ImportError("No module named 'oa_broken'"),
                FakeDistribution("oa-broken", "0.3"),
            ),
        ]
    )
    root = tmp_path / "learning"
    initialize_environment(root)

    main(["doctor", "--path", str(root)])
    doctor = capsys.readouterr().out
    assert main(["language", "list", "--path", str(root)]) == 0
    listing = capsys.readouterr().out

    for output in (doctor, listing):
        assert "go: Go — open-apprentice" in output
        assert "(built-in)" in output
        assert "phplike: PHP-like (test) — oa-php 2.0 (third-party)" in output
        assert "failed: broken from oa-broken" in output
        assert "No module named 'oa_broken'" in output
    assert "WARNING: Language adapter 'broken'" in doctor
    assert main(["language", "sources", "go", "--path", str(root)]) == 0


def test_registered_provider_is_detected_and_reported(tmp_path: Path) -> None:
    class ExampleProvider(ClaudeCodeAdapter):
        metadata = ProviderMetadata(
            "example", "Example CLI", "example-cli-not-installed"
        )

    provider_registry.cache_clear()
    try:
        provider_registry().register("example", ExampleProvider)
        report = detect_environment()
        services = LocalServices(initialize_environment(tmp_path / "learning"))
        _, _, warnings = services.doctor()
    finally:
        provider_registry.cache_clear()

    assert report["example"] == {
        "available": False,
        "executable": "example-cli-not-installed",
        "version": None,
    }
    assert "Optional tool 'example' was not detected." in warnings


def language_literal_comparisons(source: str, language_ids: set[str]) -> list[int]:
    """Lines where a known language identifier literal is compared to anything."""

    def literals(node: ast.expr) -> list[ast.Constant]:
        if isinstance(node, ast.Constant):
            return [node]
        if isinstance(node, ast.Set | ast.Tuple | ast.List):
            return [item for item in node.elts if isinstance(item, ast.Constant)]
        return []

    lines: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Compare):
            for operand in (node.left, *node.comparators):
                if any(item.value in language_ids for item in literals(operand)):
                    lines.append(node.lineno)
                    break
    return lines


def test_guard_detects_a_language_literal_comparison() -> None:
    source = 'if language_id == "go":\n    pass\nif x in {"go"}:\n    pass\n'

    assert language_literal_comparisons(source, {"go"}) == [1, 3]
    assert language_literal_comparisons('if tool == "gofmt":\n    pass\n', {"go"}) == []


def test_no_core_module_compares_a_language_id_to_a_literal() -> None:
    builtin_ids = set(LanguageAdapterRegistry(entry_points=()).ids())
    assert builtin_ids

    violations = [
        f"{path.relative_to(SOURCE_ROOT)}:{line}"
        for path in sorted(SOURCE_ROOT.rglob("*.py"))
        if path not in ADAPTER_MODULES
        for line in language_literal_comparisons(
            path.read_text(encoding="utf-8"), builtin_ids
        )
    ]

    assert violations == [], (
        "Language behavior belongs in a language adapter (ARCH-003): "
        + ", ".join(violations)
    )


# Review follow-ups on PR #19: each test pins one reported defect.


class ProbedAdapter(PhpLikeAdapter):
    """Detects its toolchain with an executable whose name differs from its id."""

    language_id = "probed"
    capabilities = PhpLikeAdapter.capabilities | {AdapterCapability.TOOLCHAIN_DETECTION}
    probe = ToolchainProbe(
        executable=sys.executable,
        version_arguments=("--version",),
        version_pattern=r"(\d+\.\d+\.\d+)",
    )

    def documentation_sources(self) -> tuple[DocumentationSource, ...]:
        return ()


class PythonNamedAdapter(ProbedAdapter):
    language_id = "python"


def test_detection_of_an_unloaded_language_keeps_the_result_shape(
    tmp_path: Path,
    installed_plugins: list[Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    installed_plugins.append(FakeEntryPoint("phplike", PhpLikeAdapter))
    root = tmp_path / "learning"
    initialize_environment(root)
    assert main(["language", "add", "phplike", "--path", str(root)]) == 0
    installed_plugins.clear()  # the adapter is uninstalled afterwards
    language_registry.cache_clear()

    assert detect_language("phplike")["version_compatible"] is None
    assert main(["language", "list", "--path", str(root)]) == 0
    assert main(["language", "show", "phplike", "--path", str(root)]) == 0
    assert main(["status", "--path", str(root)]) in {0, 1}
    assert "phplike" in capsys.readouterr().out


def test_language_detections_cannot_overwrite_host_or_provider_facts(
    installed_plugins: list[Any],
) -> None:
    installed_plugins.append(FakeEntryPoint("python", PythonNamedAdapter))

    report = detect_environment()

    assert isinstance(report["python"], str)
    languages = report["languages"]
    assert isinstance(languages, dict)
    assert set(languages) >= {"go", "python"}


def test_adapter_without_toolchain_detection_is_never_probed(
    installed_plugins: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed_plugins.append(FakeEntryPoint("phplike", PhpLikeAdapter))
    probed: list[str] = []

    def record(executable: str, arguments: list[str]) -> dict[str, object]:
        probed.append(executable)
        return {"available": False, "executable": executable, "version": None}

    monkeypatch.setattr("open_apprentice.environment.detect_command", record)

    report = detect_environment()
    detection = detect_language("phplike")

    assert PhpLikeAdapter.probe.executable not in probed
    assert "phplike" not in report["languages"]  # type: ignore[operator]
    assert detection["detection_supported"] is False
    assert detection["version_compatible"] is None


def test_language_status_probes_the_adapter_executable(
    tmp_path: Path,
    installed_plugins: list[Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    installed_plugins.extend(
        [
            FakeEntryPoint("probed", ProbedAdapter),
            FakeEntryPoint("phplike", PhpLikeAdapter),
        ]
    )
    root = tmp_path / "learning"
    initialize_environment(root)

    main(["language", "status", "probed", "--path", str(root)])
    probed = capsys.readouterr().out
    main(["language", "status", "phplike", "--path", str(root)])
    unsupported = capsys.readouterr().out

    assert "Detected toolchain executable: yes" in probed
    assert "Detected toolchain executable: not supported" in unsupported


def test_refused_adapter_leaves_the_registry_unchanged() -> None:
    class StringCapabilities(PhpLikeAdapter):
        language_id = "strings"
        capabilities = frozenset({"identification"})  # type: ignore[assignment]

    class SameSourceId(PhpLikeAdapter):
        language_id = "samesource"

    registry = LanguageAdapterRegistry(builtins=(PhpLikeAdapter,))

    with pytest.raises(InvalidInputError, match="AdapterCapability"):
        registry.register(StringCapabilities, distribution="strings-pkg")
    with pytest.raises(InvalidInputError, match="'phplike_manual'.*unique"):
        registry.register(SameSourceId, distribution="same-pkg")

    assert registry.ids() == ("phplike",)
    assert [item.language_id for item in registry.loaded()] == ["phplike"]


def test_identification_and_fallback_honor_declared_capabilities(
    tmp_path: Path,
) -> None:
    class OnPathWithoutDetection(PhpLikeAdapter):
        probe = ProbedAdapter.probe

    project = _php_project(tmp_path)
    sources_only = LanguageAdapterRegistry(builtins=(SourcesOnlyAdapter,))
    no_detection = LanguageAdapterRegistry(builtins=(OnPathWithoutDetection,))
    environment = initialize_environment(tmp_path / "environment")
    empty = tmp_path / "empty"
    empty.mkdir()

    assert LanguageIdentifier(sources_only).identify(project).candidates == ()
    explicit = LanguageIdentifier(sources_only).identify(
        project, explicit_language_id="sourcesonly"
    )
    assert explicit.candidates[0].evidence == ("Explicit selection: sourcesonly.",)
    with pytest.raises(InvalidInputError, match="No supported language"):
        LanguageDiscoveryEngine(environment, registry=no_detection).discover(
            project_path=empty
        )


class SandboxedAdapter(PhpLikeAdapter):
    """A contract version 2 adapter that declares test execution (Q-030)."""

    language_id = "sandboxed"
    capabilities = PhpLikeAdapter.capabilities | {AdapterCapability.TEST_EXECUTION}

    def sandbox_images(self) -> tuple[SandboxImage, ...]:
        return (SandboxImage("example/php", "8.3", "sha256:" + "a" * 64, "8.3.0"),)

    def test_execution_plan(
        self, language_version: str, project_path: Path, timeout_seconds: int
    ) -> TestExecutionPlan:
        return TestExecutionPlan(
            method="phpunit",
            image=self.sandbox_images()[0],
            test_command=("phpunit",),
            test_environment={},
        )

    def summarize_test_output(self, output: str) -> TestRunSummary:
        raise NotImplementedError


def test_test_execution_needs_contract_version_2_and_its_methods() -> None:
    class VersionOneTesting(SandboxedAdapter):
        language_id = "versionone"
        contract_version = 1

    class VersionOnePlain(PhpLikeAdapter):
        language_id = "versiononeplain"
        contract_version = 1
        capabilities = frozenset({AdapterCapability.IDENTIFICATION})

    class DeclaredOnly(PhpLikeAdapter):
        language_id = "declaredonly"
        capabilities = PhpLikeAdapter.capabilities | {AdapterCapability.TEST_EXECUTION}

    registry = LanguageAdapterRegistry(builtins=())

    registry.register(SandboxedAdapter, distribution="sandboxed-pkg")
    registry.register(VersionOnePlain, distribution="v1-pkg")
    with pytest.raises(InvalidInputError, match="contract version 1; it needs"):
        registry.register(VersionOneTesting, distribution="old-pkg")
    with pytest.raises(InvalidInputError, match="does not implement it"):
        registry.register(DeclaredOnly, distribution="half-pkg")

    assert registry.ids() == ("sandboxed", "versiononeplain")


def test_core_never_imports_a_language_plugin() -> None:
    """Adding PHP needs no core change (ADR 0023, FEATURE-042 AC-1)."""
    plugin_root = SOURCE_ROOT.parents[1] / "plugins"
    plugin_packages = {
        path.name for path in plugin_root.glob("*/src/*") if path.is_dir()
    }
    assert "open_apprentice_php" in plugin_packages

    mentions = [
        str(path.relative_to(SOURCE_ROOT))
        for path in sorted(SOURCE_ROOT.rglob("*.py"))
        if any(name in path.read_text(encoding="utf-8") for name in plugin_packages)
    ]

    assert mentions == []
