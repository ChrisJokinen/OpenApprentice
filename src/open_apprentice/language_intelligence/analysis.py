"""Provider-independent AI analysis through the existing AgentRuntime."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import cast

import jsonschema

from open_apprentice.agents.models import (
    AgentExecutionRequest,
    AgentPermission,
    ContextEntry,
    ContextSource,
)
from open_apprentice.agents.runtime import AgentRuntime
from open_apprentice.language_intelligence.models import (
    DocumentationSource,
    EvidenceConflict,
    EvidenceType,
    Finding,
    RetrievedSource,
)

ANALYSIS_SCHEMA: dict[str, object] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["findings", "unresolved_questions", "conflicts"],
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "claim",
                    "basis",
                    "source_ids",
                    "applicable_version",
                    "confidence",
                ],
                "properties": {
                    "claim": {"type": "string", "minLength": 1},
                    "basis": {
                        "enum": ["documented", "inferred", "observed", "unknown"]
                    },
                    "source_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "uniqueItems": True,
                    },
                    "applicable_version": {"type": ["string", "null"]},
                    "confidence": {
                        "type": ["number", "null"],
                        "minimum": 0,
                        "maximum": 1,
                    },
                },
                "additionalProperties": False,
            },
        },
        "unresolved_questions": {"type": "array", "items": {"type": "string"}},
        "conflicts": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["description", "source_ids"],
                "properties": {
                    "description": {"type": "string"},
                    "source_ids": {"type": "array", "items": {"type": "string"}},
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}


@dataclass(frozen=True)
class AnalysisOutcome:
    status: str
    execution_id: str | None
    findings: tuple[Finding, ...]
    unresolved_questions: tuple[str, ...]
    conflicts: tuple[str, ...]
    conflict_details: tuple[EvidenceConflict, ...]
    diagnostic: str | None

    def reference(self) -> dict[str, object]:
        return {
            "agent_id": "general_assistant",
            "execution_id": self.execution_id,
            "status": self.status,
            "finding_count": len(self.findings),
            "diagnostic": self.diagnostic,
        }


class AgentLanguageAnalyzer:
    """Request candidate analysis; all returned claims remain AI-inference evidence."""

    def __init__(
        self, runtime: AgentRuntime, *, provider_id: str | None = None
    ) -> None:
        self.runtime = runtime
        self.provider_id = provider_id

    def analyze(
        self,
        *,
        language_id: str,
        language_version: str | None,
        objective: str,
        sources: tuple[DocumentationSource, ...],
        retrieved_sources: tuple[RetrievedSource, ...],
        source_material: dict[str, str],
    ) -> AnalysisOutcome:
        source_ids = {source.source_id for source in sources}
        source_urls = {source.source_id: source.canonical_url for source in sources}
        context = tuple(
            ContextEntry(
                source=ContextSource.RETRIEVED_DOCUMENT,
                content=(
                    f"Source ID: {source_id}\n"
                    f"Provenance: {source_urls[source_id]}\n"
                    f"Applicable language version: {language_version or 'unknown'}\n"
                    f"Material:\n{material}"
                ),
                content_type="text/plain",
            )
            for source_id, material in sorted(source_material.items())
            if source_id in source_ids and material.strip()
        )
        task = json.dumps(
            {
                "analysis_objective": objective,
                "language_id": language_id,
                "applicable_version": language_version,
                "source_provenance": [
                    {
                        "source_id": source.source_id,
                        "url": source.canonical_url,
                        "title": source.title,
                        "publisher": source.publisher,
                        "authority": source.authority.value,
                        "license": source.license,
                    }
                    for source in sources
                ],
                "retrieved_source_status": [
                    {
                        "source_id": source.source_id,
                        "status": source.retrieval_status.value,
                        "content_hash": source.content_hash,
                    }
                    for source in retrieved_sources
                ],
                "output_schema": ANALYSIS_SCHEMA,
                "uncertainty_requirements": [
                    "Do not claim unavailable source material was read.",
                    "Cite source IDs for every factual candidate claim.",
                    "Label each candidate as documented, inferred, observed, "
                    "or unknown.",
                    "Keep conflicting claims separate and list unresolved questions.",
                    "Output only JSON matching output_schema.",
                ],
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        result = self.runtime.execute(
            AgentExecutionRequest(
                agent_id="general_assistant",
                task=task,
                context=context,
                provider_id=self.provider_id,
                caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
            )
        )
        if result.status.value != "completed" or not isinstance(result.output, dict):
            return AnalysisOutcome(
                status="unavailable",
                execution_id=result.execution_id,
                findings=(),
                unresolved_questions=("AI analysis did not complete successfully.",),
                conflicts=(),
                conflict_details=(),
                diagnostic=result.failure_kind or result.failure_message,
            )
        response = result.output.get("response")
        if not isinstance(response, str):
            return AnalysisOutcome(
                status="invalid_output",
                execution_id=result.execution_id,
                findings=(),
                unresolved_questions=("Agent response was not a JSON string.",),
                conflicts=(),
                conflict_details=(),
                diagnostic=(
                    "The provider response did not satisfy the agent output contract."
                ),
            )
        try:
            output = json.loads(response)
        except json.JSONDecodeError:
            return AnalysisOutcome(
                status="invalid_output",
                execution_id=result.execution_id,
                findings=(),
                unresolved_questions=("AI response was not valid JSON.",),
                conflicts=(),
                conflict_details=(),
                diagnostic="The agent returned malformed structured analysis.",
            )
        errors = sorted(
            jsonschema.Draft202012Validator(ANALYSIS_SCHEMA).iter_errors(output),
            key=lambda error: tuple(str(part) for part in error.path),
        )
        if errors:
            return AnalysisOutcome(
                status="invalid_output",
                execution_id=result.execution_id,
                findings=(),
                unresolved_questions=("AI output did not match the analysis schema.",),
                conflicts=(),
                conflict_details=(),
                diagnostic=errors[0].message,
            )
        document = cast(dict[str, object], output)
        findings: list[Finding] = []
        unresolved = [
            str(item) for item in cast(list[object], document["unresolved_questions"])
        ]
        for item in cast(list[dict[str, object]], document["findings"]):
            referenced = tuple(
                str(source_id)
                for source_id in cast(list[object], item["source_ids"])
                if str(source_id) in source_ids
            )
            invalid_refs = set(cast(list[str], item["source_ids"])) - source_ids
            if invalid_refs:
                unresolved.append(
                    "AI finding cited unknown source IDs: "
                    f"{', '.join(sorted(invalid_refs))}."
                )
            if not referenced:
                unresolved.append(
                    f"AI finding lacks a valid evidence reference: {item['claim']}"
                )
            findings.append(
                Finding(
                    claim=str(item["claim"]),
                    evidence_type=EvidenceType.AI_INFERENCE,
                    evidence_ids=tuple(
                        f"source-{source_id}" for source_id in referenced
                    ),
                    applicable_version=(
                        str(item["applicable_version"])
                        if item["applicable_version"] is not None
                        else language_version
                    ),
                    confidence=(
                        float(cast(int | float, item["confidence"]))
                        if item["confidence"] is not None
                        else None
                    ),
                    detail=f"AI candidate analysis; claimed basis={item['basis']}.",
                )
            )
        conflict_items = cast(list[dict[str, object]], document["conflicts"])
        conflict_details_list: list[EvidenceConflict] = []
        for item in conflict_items:
            ids = cast(list[str], item["source_ids"])
            referenced = tuple(
                source_id for source_id in ids if source_id in source_ids
            )
            invalid_refs = set(ids) - source_ids
            if invalid_refs:
                unresolved.append(
                    "AI conflict cited unknown source IDs: "
                    f"{', '.join(sorted(invalid_refs))}."
                )
            if not referenced:
                unresolved.append(
                    "AI conflict lacks a valid evidence reference: "
                    f"{item['description']}"
                )
            conflict_details_list.append(
                EvidenceConflict(
                    description=str(item["description"]),
                    claims=(),
                    evidence_ids=tuple(
                        f"source-{source_id}" for source_id in referenced
                    ),
                    applicable_versions=(language_version,) if language_version else (),
                )
            )
        conflict_details = tuple(conflict_details_list)
        conflicts = tuple(item.description for item in conflict_details)
        return AnalysisOutcome(
            status="completed",
            execution_id=result.execution_id,
            findings=tuple(findings),
            unresolved_questions=tuple(unresolved),
            conflicts=conflicts,
            conflict_details=conflict_details,
            diagnostic=None,
        )
