"""Composable language discovery pipeline and validated result generation."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from shutil import which
from typing import cast
from uuid import uuid4

from open_apprentice import __version__
from open_apprentice.environment import LocalEnvironment, safe_child
from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.analysis import (
    AgentLanguageAnalyzer,
    AnalysisOutcome,
)
from open_apprentice.language_intelligence.cache import DiscoveryCache
from open_apprentice.language_intelligence.documentation import (
    DocumentationRetriever,
    DocumentationSourceRegistry,
    LocalSourceMetadataCache,
    go_documentation_sources,
)
from open_apprentice.language_intelligence.go import GoInspection, GoLanguageAdapter
from open_apprentice.language_intelligence.identification import LanguageIdentifier
from open_apprentice.language_intelligence.models import (
    Authority,
    DetectionMethod,
    DiscoveryResult,
    DiscoveryStatus,
    DocumentationSource,
    EvidenceConflict,
    EvidenceRecord,
    EvidenceType,
    Finding,
    JsonValue,
    LanguageIdentity,
    RetrievalStatus,
    RetrievedSource,
    SourceCategory,
    StageResult,
    StageStatus,
    ToolStatus,
)
from open_apprentice.providers.process import ProcessExecutor, SubprocessExecutor


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class LanguageDiscoveryEngine:
    """Coordinate independent detection, inspection, source, and validation stages."""

    def __init__(
        self,
        environment: LocalEnvironment,
        *,
        process_executor: ProcessExecutor | None = None,
        retriever: DocumentationRetriever | None = None,
        analyzer: AgentLanguageAnalyzer | None = None,
    ) -> None:
        self.environment = environment
        self.cache = DiscoveryCache(environment)
        cache_root = safe_child(
            environment.control, "cache", "language-intelligence", "sources"
        )
        self.retriever = retriever or DocumentationRetriever(
            LocalSourceMetadataCache(cache_root)
        )
        self.source_registry = DocumentationSourceRegistry(go_documentation_sources())
        self.go_adapter = GoLanguageAdapter(process_executor or SubprocessExecutor())
        self.identifier = LanguageIdentifier()
        self.analyzer = analyzer

    def discover(
        self,
        *,
        project_path: Path,
        language_id: str | None = None,
        registered_language_ids: tuple[str, ...] = (),
        network: bool = False,
        refresh: bool = False,
        analyze_ai: bool = False,
    ) -> DiscoveryResult:
        started = _now()
        project_path = project_path.expanduser()
        if project_path.is_symlink() or not project_path.is_dir():
            raise InvalidInputError(
                "Project inspection requires an existing, non-symbolic-link directory."
            )
        if language_id is not None and language_id != "go":
            raise InvalidInputError(
                f"Language {language_id!r} has no discovery adapter; Go is the "
                "initial supported adapter."
            )
        identified = self.identifier.identify(
            project_path,
            explicit_language_id=language_id,
            registered_language_ids=registered_language_ids,
        )
        candidate = identified.candidates[0] if identified.candidates else None
        if candidate is None and which("go"):
            explicit = self.identifier.identify(
                project_path, explicit_language_id="go"
            ).candidates[0]
            candidate = replace(
                explicit,
                detection_method=DetectionMethod.TOOLCHAIN,
                evidence=("Go executable is available on PATH.",),
                confidence=0.8,
            )
        if candidate is None:
            raise InvalidInputError(
                "No supported language could be identified. Specify `go`, register "
                "a language, or run discovery in a project containing go.mod or "
                "Go source files."
            )
        if identified.ambiguous and language_id is None:
            raise InvalidInputError(
                "Language identification is ambiguous: "
                f"{'; '.join(identified.conflicts)}"
            )
        language = LanguageIdentity(
            language_id=candidate.language_id,
            display_name=candidate.display_name,
            detection_method=candidate.detection_method,
            evidence=candidate.evidence,
            confidence=candidate.confidence,
            detected_at=started,
        )
        project_path = project_path.absolute()
        inspection = self.go_adapter.discover(project_path)
        sources = self.source_registry.for_language(language.language_id)
        retrieval_results = tuple(
            self.retriever.retrieve(source, network=network, refresh=refresh)
            for source in sources
        )
        retrieved = tuple(result[0] for result in retrieval_results)
        evidence = _evidence(inspection, sources, retrieved, language)
        findings = list(_findings(inspection))
        unresolved = list(inspection.unresolved_questions)
        conflicts = list(inspection.conflicts) + list(identified.conflicts)
        conflict_details: list[EvidenceConflict] = []
        if inspection.conflicts and inspection.installed_version:
            conflict_details.append(
                EvidenceConflict(
                    description=inspection.conflicts[0],
                    claims=(
                        f"Installed Go version is {inspection.installed_version}.",
                        f"go.mod declares Go {inspection.project['go_version']}.",
                    ),
                    evidence_ids=("go-version", "project-go-version"),
                    applicable_versions=(
                        inspection.installed_version,
                        str(inspection.project["go_version"]),
                    ),
                )
            )
        ai_references: tuple[dict[str, JsonValue], ...] = ()
        ai_stage_status = StageStatus.SKIPPED
        if analyze_ai:
            if self.analyzer is None:
                ai_stage_status = StageStatus.UNAVAILABLE
                unresolved.append(
                    "AI analysis was requested but no AgentRuntime-backed analyzer "
                    "is configured."
                )
                ai_references = (
                    {
                        "agent_id": "general_assistant",
                        "status": "unavailable",
                        "diagnostic": "No analyzer is configured.",
                    },
                )
            else:
                materials = {
                    item.source_id: content
                    for item, content in retrieval_results
                    if content
                }
                outcome = self.analyzer.analyze(
                    language_id=language.language_id,
                    language_version=inspection.installed_version,
                    objective=(
                        "Extract candidate language/toolchain claims from supplied "
                        "source excerpts, preserve evidence and uncertainty, and "
                        "identify unresolved or conflicting claims."
                    ),
                    sources=sources,
                    retrieved_sources=retrieved,
                    source_material=materials,
                )
                _apply_analysis(
                    outcome, findings, unresolved, conflicts, conflict_details
                )
                ai_stage_status = (
                    StageStatus.COMPLETE
                    if outcome.status == "completed"
                    else StageStatus.PARTIAL
                )
                ai_references = (cast(dict[str, JsonValue], outcome.reference()),)
        for item in retrieved:
            if item.retrieval_status in {
                RetrievalStatus.FAILED,
                RetrievalStatus.UNAVAILABLE,
            }:
                unresolved.append(
                    f"Documentation source {item.source_id} is unavailable: "
                    f"{item.diagnostic or 'no cached material'}"
                )
            if item.license is None:
                unresolved.append(f"License metadata is unknown for {item.source_id}.")
        stages = _stages(inspection, retrieved, started, ai_stage_status)
        complete = (
            inspection.installed_version is not None
            and any(
                item.tool_id == "go" and item.status == ToolStatus.AVAILABLE
                for item in inspection.toolchains
            )
            and bool(inspection.behavioral_verifications)
            and all(
                item.retrieval_status
                in {
                    RetrievalStatus.RETRIEVED,
                    RetrievalStatus.CACHED,
                    RetrievalStatus.NOT_MODIFIED,
                }
                for item in retrieved
            )
            and not conflicts
            and not unresolved
        )
        result = DiscoveryResult(
            schema_version=1,
            discovery_id=str(uuid4()),
            language=language,
            status=DiscoveryStatus.COMPLETE if complete else DiscoveryStatus.PARTIAL,
            installed_versions=inspection.installed_versions,
            project_declared_version=(
                str(inspection.project["go_version"])
                if inspection.project.get("go_version")
                else None
            ),
            toolchain_version=inspection.installed_version,
            toolchains=inspection.toolchains,
            environment=inspection.environment,
            project=cast(dict[str, JsonValue], inspection.project),
            documentation_sources=sources,
            retrieved_sources=retrieved,
            introspection=inspection.introspection,
            behavioral_verifications=inspection.behavioral_verifications,
            evidence=evidence,
            findings=tuple(findings),
            conflict_details=tuple(conflict_details),
            ai_analysis_references=ai_references,
            stages=stages,
            unresolved_questions=tuple(dict.fromkeys(unresolved)),
            conflicts=tuple(dict.fromkeys(conflicts)),
            started_at=started,
            completed_at=_now(),
            engine_version=__version__,
        )
        self.cache.save(language.language_id, result.to_dict())
        return result

    def documentation_sources(
        self, language_id: str
    ) -> tuple[DocumentationSource, ...]:
        if language_id != "go":
            raise InvalidInputError(
                f"No documentation source registry for {language_id!r}."
            )
        return self.source_registry.for_language(language_id)

    def refresh_documentation(self, language_id: str) -> tuple[RetrievedSource, ...]:
        if language_id != "go":
            raise InvalidInputError(
                f"No documentation source registry for {language_id!r}."
            )
        return tuple(
            self.retriever.retrieve(source, network=True, refresh=True)[0]
            for source in self.source_registry.for_language(language_id)
        )


def _evidence(
    inspection: GoInspection,
    sources: tuple[DocumentationSource, ...],
    retrieved: tuple[RetrievedSource, ...],
    identity: LanguageIdentity,
) -> tuple[EvidenceRecord, ...]:
    records: list[EvidenceRecord] = []
    if inspection.installed_version:
        records.append(
            EvidenceRecord(
                evidence_id="go-version",
                evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                description=f"go version reported {inspection.installed_version}.",
                source_id=None,
                source_url=None,
                applicable_version=inspection.installed_version,
                observed_at=identity.detected_at,
                confidence=1.0,
            )
        )
    if inspection.project.get("go_version"):
        records.append(
            EvidenceRecord(
                evidence_id="project-go-version",
                evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                description=f"go.mod declares Go {inspection.project['go_version']}.",
                source_id=None,
                source_url=None,
                applicable_version=str(inspection.project["go_version"]),
                observed_at=identity.detected_at,
                confidence=1.0,
            )
        )
    for tool in inspection.toolchains:
        if tool.tool_id.startswith("go-side-by-side-") and tool.version:
            records.append(
                EvidenceRecord(
                    evidence_id=f"versioned-{tool.tool_id}",
                    evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                    description=f"{tool.executable} reported Go {tool.version}.",
                    source_id=None,
                    source_url=None,
                    applicable_version=tool.version,
                    observed_at=tool.detected_at,
                    confidence=1.0,
                )
            )
    for source in sources:
        records.append(
            EvidenceRecord(
                evidence_id=f"source-{source.source_id}",
                evidence_type=(
                    EvidenceType.OFFICIAL_SPECIFICATION
                    if source.category == SourceCategory.SPECIFICATION
                    else EvidenceType.OFFICIAL_DOCUMENTATION
                ),
                description=f"Registered official source: {source.title}.",
                source_id=source.source_id,
                source_url=source.canonical_url,
                applicable_version=None,
                observed_at=source.last_verified_at,
                confidence=1.0 if source.authority == Authority.OFFICIAL else None,
            )
        )
    for item in retrieved:
        if item.content_hash:
            records.append(
                EvidenceRecord(
                    evidence_id=f"retrieval-{item.source_id}",
                    evidence_type=EvidenceType.OFFICIAL_DOCUMENTATION,
                    description=f"Retrieved source content hash {item.content_hash}.",
                    source_id=item.source_id,
                    source_url=item.canonical_url,
                    applicable_version=item.applicable_version,
                    observed_at=item.retrieved_at,
                    confidence=1.0,
                )
            )
    for finding in inspection.introspection:
        records.append(
            EvidenceRecord(
                evidence_id=finding.evidence_id or f"introspection-{finding.name}",
                evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                description=f"{finding.name} reported {finding.value!r}.",
                source_id=None,
                source_url=None,
                applicable_version=finding.applicable_version,
                observed_at=identity.detected_at,
                confidence=1.0 if finding.supported else None,
            )
        )
    for verification in inspection.behavioral_verifications:
        records.append(
            EvidenceRecord(
                evidence_id=verification.verification_id,
                evidence_type=EvidenceType.BEHAVIORAL_VERIFICATION,
                description=f"{verification.claim}: {verification.status.value}.",
                source_id=None,
                source_url=None,
                applicable_version=verification.language_version,
                observed_at=verification.observed_at,
                confidence=(
                    1.0 if verification.status.value != "indeterminate" else None
                ),
            )
        )
    return tuple(records)


def _findings(inspection: GoInspection) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    if inspection.installed_version:
        findings.append(
            Finding(
                claim=(
                    "The installed Go toolchain reports version "
                    f"{inspection.installed_version}."
                ),
                evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                evidence_ids=("go-version",),
                applicable_version=inspection.installed_version,
                confidence=1.0,
            )
        )
    if inspection.project.get("go_version"):
        findings.append(
            Finding(
                claim=(
                    "The project declares Go "
                    f"{inspection.project['go_version']} in go.mod."
                ),
                evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                evidence_ids=("project-go-version",),
                applicable_version=str(inspection.project["go_version"]),
                confidence=1.0,
            )
        )
    for tool in inspection.toolchains:
        if tool.tool_id.startswith("go-side-by-side-") and tool.version:
            findings.append(
                Finding(
                    claim=f"An installed Go toolchain reports version {tool.version}.",
                    evidence_type=EvidenceType.TOOLCHAIN_OBSERVATION,
                    evidence_ids=(f"versioned-{tool.tool_id}",),
                    applicable_version=tool.version,
                    confidence=1.0,
                )
            )
    for verification in inspection.behavioral_verifications:
        findings.append(
            Finding(
                claim=verification.claim,
                evidence_type=EvidenceType.BEHAVIORAL_VERIFICATION,
                evidence_ids=(verification.verification_id,),
                applicable_version=verification.language_version,
                confidence=(
                    1.0 if verification.status.value != "indeterminate" else None
                ),
                detail=verification.status.value,
            )
        )
    return tuple(findings)


def _apply_analysis(
    outcome: AnalysisOutcome,
    findings: list[Finding],
    unresolved: list[str],
    conflicts: list[str],
    conflict_details: list[EvidenceConflict],
) -> None:
    findings.extend(outcome.findings)
    unresolved.extend(outcome.unresolved_questions)
    conflicts.extend(outcome.conflicts)
    conflict_details.extend(outcome.conflict_details)


def _stages(
    inspection: GoInspection,
    retrieved: tuple[RetrievedSource, ...],
    started: str,
    ai_status: StageStatus,
) -> tuple[StageResult, ...]:
    now = _now()
    retrieval_complete = bool(retrieved) and all(
        item.retrieval_status
        in {
            RetrievalStatus.RETRIEVED,
            RetrievalStatus.CACHED,
            RetrievalStatus.NOT_MODIFIED,
        }
        for item in retrieved
    )
    return (
        StageResult(
            "language_identification",
            StageStatus.COMPLETE,
            started,
            now,
            "Language selected or identified.",
        ),
        StageResult(
            "toolchain_discovery",
            StageStatus.COMPLETE
            if inspection.installed_version
            else StageStatus.PARTIAL,
            started,
            now,
            "Go executable and version inspected.",
        ),
        StageResult(
            "environment_inspection",
            StageStatus.COMPLETE
            if inspection.environment.get("GOVERSION")
            else StageStatus.PARTIAL,
            started,
            now,
            "Allowlisted go env fields inspected.",
        ),
        StageResult(
            "documentation_source_discovery",
            StageStatus.COMPLETE,
            started,
            now,
            "Official Go sources registered.",
        ),
        StageResult(
            "documentation_retrieval",
            StageStatus.COMPLETE if retrieval_complete else StageStatus.PARTIAL,
            started,
            now,
            "Network retrieval is opt-in; metadata and hashes are retained.",
        ),
        StageResult(
            "compiler_introspection",
            StageStatus.COMPLETE if inspection.introspection else StageStatus.PARTIAL,
            started,
            now,
            "Supported Go introspection methods queried.",
        ),
        StageResult(
            "behavioral_verification",
            StageStatus.COMPLETE
            if inspection.behavioral_verifications
            else StageStatus.UNAVAILABLE,
            started,
            now,
            "Generated Go smoke fixture only.",
        ),
        StageResult(
            "ai_analysis",
            ai_status,
            started,
            now,
            (
                "No provider analysis was requested."
                if ai_status == StageStatus.SKIPPED
                else "Analysis uses the configured provider-independent agent runtime."
            ),
        ),
        StageResult(
            "evidence_validation",
            StageStatus.COMPLETE,
            started,
            now,
            "Discovery result uses typed evidence records.",
        ),
    )
