"""Reconcile Section 7 discovery evidence as reviewable knowledge proposals."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, replace
from datetime import date
from typing import cast

from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.knowledge.models import (
    KnowledgeEvidence,
    LanguageKnowledge,
    VerificationResult,
)
from open_apprentice.language_intelligence.models import EvidenceType


@dataclass(frozen=True)
class CandidateClaim:
    candidate_id: str
    claim: str
    evidence_refs: tuple[str, ...]
    evidence_type: EvidenceType
    applicable_version: str | None
    disposition: str


@dataclass(frozen=True)
class ReconciliationReport:
    discovery_id: str
    language_id: str
    added_evidence: tuple[KnowledgeEvidence, ...]
    unchanged_evidence: tuple[str, ...]
    candidate_claims: tuple[CandidateClaim, ...]
    conflicting_claims: tuple[CandidateClaim, ...]
    requires_human_review: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "discovery_id": self.discovery_id,
            "language_id": self.language_id,
            "added_evidence": [_evidence_dict(item) for item in self.added_evidence],
            "unchanged_evidence": list(self.unchanged_evidence),
            "candidate_claims": [
                _candidate_dict(item) for item in self.candidate_claims
            ],
            "conflicting_claims": [
                _candidate_dict(item) for item in self.conflicting_claims
            ],
            "requires_human_review": self.requires_human_review,
        }


def reconcile_discovery(
    knowledge: LanguageKnowledge, discovery: dict[str, object]
) -> ReconciliationReport:
    """Create an append-only evidence proposal; never rewrite canonical claims."""
    language = cast(dict[str, object], discovery.get("language", {}))
    language_id = language.get("language_id")
    if language_id != knowledge.language.language_id:
        raise InvalidInputError(
            "Discovery result language does not match the knowledge model."
        )
    discovery_id = discovery.get("discovery_id")
    if not isinstance(discovery_id, str) or not discovery_id:
        raise ConfigurationError("Discovery result has no stable discovery ID.")

    retrieved_by_source = {
        str(item["source_id"]): item
        for value in cast(list[object], discovery.get("retrieved_sources", []))
        if isinstance(value, dict)
        for item in [cast(dict[str, object], value)]
    }
    verification_by_id = {
        str(item["verification_id"]): item
        for value in cast(list[object], discovery.get("behavioral_verifications", []))
        if isinstance(value, dict)
        for item in [cast(dict[str, object], value)]
    }
    evidence_keys = {
        _evidence_key(
            item.source_type,
            item.source_identifier,
            item.applicable_version,
            item.content_hash,
        ): item.evidence_id
        for item in knowledge.evidence
    }
    added: list[KnowledgeEvidence] = []
    unchanged: list[str] = []
    evidence_id_map: dict[str, str] = {}
    for value in cast(list[object], discovery.get("evidence", [])):
        if not isinstance(value, dict):
            raise ConfigurationError("Discovery result contains invalid evidence.")
        raw = cast(dict[str, object], value)
        source_type = EvidenceType(cast(str, raw["evidence_type"]))
        source_identifier = str(raw.get("source_id") or raw["evidence_id"])
        observed_version = cast(str | None, raw.get("applicable_version"))
        toolchain_version = (
            observed_version
            if source_type
            in {
                EvidenceType.TOOLCHAIN_OBSERVATION,
                EvidenceType.BEHAVIORAL_VERIFICATION,
            }
            else None
        )
        applicable_version = None if toolchain_version is not None else observed_version
        retrieved = retrieved_by_source.get(source_identifier, {})
        content_hash = cast(str | None, retrieved.get("content_hash"))
        key = _evidence_key(
            source_type, source_identifier, applicable_version, content_hash
        )
        if key in evidence_keys:
            unchanged.append(str(raw["evidence_id"]))
            evidence_id_map[str(raw["evidence_id"])] = evidence_keys[key]
            continue
        result = VerificationResult.NOT_RUN
        verification = verification_by_id.get(str(raw["evidence_id"]))
        if verification is not None:
            result = {
                "passed": VerificationResult.PASSED,
                "failed": VerificationResult.FAILED,
                "indeterminate": VerificationResult.INDETERMINATE,
            }.get(str(verification["status"]), VerificationResult.NOT_RUN)
        source_url = cast(str | None, raw.get("source_url"))
        if retrieved:
            source_url = cast(str | None, retrieved.get("canonical_url")) or source_url
        identifier = _stable_id(discovery_id, str(raw["evidence_id"]))
        evidence_id_map[str(raw["evidence_id"])] = identifier
        added.append(
            KnowledgeEvidence(
                evidence_id=identifier,
                source_type=source_type,
                source_identifier=source_identifier,
                source_url=source_url,
                publisher=(
                    cast(str | None, retrieved.get("publisher"))
                    or (
                        str(language.get("display_name", ""))
                        if source_type == EvidenceType.TOOLCHAIN_OBSERVATION
                        else None
                    )
                ),
                applicable_version=applicable_version,
                toolchain_version=toolchain_version,
                retrieved_at=(
                    cast(str | None, retrieved.get("retrieved_at"))
                    or (
                        cast(str | None, raw.get("observed_at"))
                        if source_type
                        in {
                            EvidenceType.TOOLCHAIN_OBSERVATION,
                            EvidenceType.BEHAVIORAL_VERIFICATION,
                        }
                        else None
                    )
                ),
                publication_date=_date_or_none(retrieved.get("publication_revision")),
                content_hash=content_hash,
                excerpt_reference=(
                    "Section 7 generated fixture " + str(verification["fixture_id"])
                    if verification is not None
                    else None
                ),
                verification_method=(
                    str(verification["execution_method"])
                    if verification is not None
                    else "Section 7 discovery observation or registered source record"
                ),
                verification_result=result,
                license=cast(str | None, retrieved.get("license")),
            )
        )
        evidence_keys[key] = identifier

    known_claims = {_normalize(entity.name) for entity in knowledge.entities} | {
        _normalize(entity.description) for entity in knowledge.entities
    }
    conflict_claims = {
        _normalize(claim)
        for conflict in knowledge.conflicts
        if not conflict.resolved
        for claim in conflict.claims
    }
    candidates: list[CandidateClaim] = []
    conflicting: list[CandidateClaim] = []
    for value in cast(list[object], discovery.get("findings", [])):
        if not isinstance(value, dict):
            raise ConfigurationError("Discovery result contains an invalid finding.")
        finding = cast(dict[str, object], value)
        raw_refs = cast(list[str], finding.get("evidence_ids", []))
        if not raw_refs or any(
            reference not in evidence_id_map for reference in raw_refs
        ):
            raise ConfigurationError(
                "Discovery finding contains missing or unresolved evidence references."
            )
        refs = tuple(evidence_id_map[item] for item in raw_refs)
        claim = str(finding["claim"])
        candidate = CandidateClaim(
            candidate_id=_stable_id(discovery_id, claim),
            claim=claim,
            evidence_refs=refs,
            evidence_type=EvidenceType(cast(str, finding["evidence_type"])),
            applicable_version=cast(str | None, finding.get("applicable_version")),
            disposition="candidate",
        )
        normalized = _normalize(claim)
        if normalized in conflict_claims:
            conflicting.append(replace(candidate, disposition="conflicting"))
        elif normalized not in known_claims:
            candidates.append(candidate)

    for value in cast(list[object], discovery.get("conflict_details", [])):
        if not isinstance(value, dict):
            raise ConfigurationError("Discovery result contains an invalid conflict.")
        conflict = cast(dict[str, object], value)
        raw_refs = cast(list[str], conflict.get("evidence_ids", []))
        if not raw_refs or any(
            reference not in evidence_id_map for reference in raw_refs
        ):
            raise ConfigurationError(
                "Discovery conflict contains missing or unresolved evidence references."
            )
        refs = tuple(evidence_id_map[item] for item in raw_refs)
        for claim in cast(list[str], conflict.get("claims", [])):
            conflicting.append(
                CandidateClaim(
                    candidate_id=_stable_id(discovery_id, claim),
                    claim=claim,
                    evidence_refs=refs,
                    evidence_type=EvidenceType.UNKNOWN,
                    applicable_version=None,
                    disposition="conflicting",
                )
            )

    return ReconciliationReport(
        discovery_id=discovery_id,
        language_id=knowledge.language.language_id,
        added_evidence=tuple(added),
        unchanged_evidence=tuple(unchanged),
        candidate_claims=tuple(candidates),
        conflicting_claims=tuple(conflicting),
        requires_human_review=bool(candidates or conflicting),
    )


def append_approved_evidence(
    knowledge: LanguageKnowledge, approved_report: ReconciliationReport
) -> LanguageKnowledge:
    """Append provenance only; candidate claims are never silently promoted."""
    if approved_report.language_id != knowledge.language.language_id:
        raise InvalidInputError(
            "Reconciliation report language does not match the knowledge model."
        )
    existing_ids = {item.evidence_id for item in knowledge.evidence}
    additions = tuple(
        item
        for item in approved_report.added_evidence
        if item.evidence_id not in existing_ids
    )
    updated = replace(knowledge, evidence=knowledge.evidence + additions)
    from open_apprentice.knowledge.models import validate_knowledge_document

    validate_knowledge_document(cast(dict[str, object], updated.to_dict()))
    return updated


def _stable_id(discovery_id: str, value: str) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]
    prefix = re.sub(r"[^a-z0-9_-]+", "-", discovery_id.lower()).strip("-")
    return f"discovery-{prefix}-{digest}"


def _normalize(value: str) -> str:
    return " ".join(value.casefold().split())


def _evidence_key(
    source_type: EvidenceType,
    source_identifier: str,
    version: str | None,
    content_hash: str | None,
) -> tuple[str, str, str | None, str | None]:
    return source_type.value, source_identifier, version, content_hash


def _date_or_none(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return None


def _evidence_dict(item: KnowledgeEvidence) -> dict[str, object]:
    return {
        "evidence_id": item.evidence_id,
        "source_type": item.source_type.value,
        "source_identifier": item.source_identifier,
        "source_url": item.source_url,
        "publisher": item.publisher,
        "applicable_version": item.applicable_version,
        "toolchain_version": item.toolchain_version,
        "retrieved_at": item.retrieved_at,
        "publication_date": item.publication_date,
        "content_hash": item.content_hash,
        "excerpt_reference": item.excerpt_reference,
        "verification_method": item.verification_method,
        "verification_result": item.verification_result.value,
        "license": item.license,
    }


def _candidate_dict(item: CandidateClaim) -> dict[str, object]:
    return {
        "candidate_id": item.candidate_id,
        "claim": item.claim,
        "evidence_refs": list(item.evidence_refs),
        "evidence_type": item.evidence_type.value,
        "applicable_version": item.applicable_version,
        "disposition": item.disposition,
    }
