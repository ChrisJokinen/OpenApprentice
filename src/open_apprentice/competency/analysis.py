"""Deterministic, advisory interpretation of explicitly recorded evaluations."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from open_apprentice.competency.models import (
    AssistanceLevel,
    CompetencyDimension,
    CompetencyEvaluation,
    CompetencyEvidence,
    CompetencyScope,
    EvidenceOutcome,
    EvaluationStatus,
    HumanReviewStatus,
    IndependenceStatus,
    QualityRating,
    StudentCompetencyProfile,
    VerificationMethod,
)


class InsightKind(StrEnum):
    CONSISTENT_INDEPENDENT_PERFORMANCE = "consistent_independent_performance"
    CONCEPTUAL_STRENGTH = "conceptual_strength"
    IMPLEMENTATION_STRENGTH = "implementation_strength"
    TROUBLESHOOTING_STRENGTH = "troubleshooting_strength"
    REASONING_STRENGTH = "reasoning_strength"
    RETENTION_STRENGTH = "retention_strength"
    TRANSFER_STRENGTH = "transfer_strength"
    ASSISTED_IMPLEMENTATION_SUCCESS = "assisted_implementation_success"
    KNOWLEDGE_GAP = "knowledge_gap"
    IMPLEMENTATION_GAP = "implementation_gap"
    REASONING_GAP = "reasoning_gap"
    TESTING_GAP = "testing_gap"
    ENGINEERING_GAP = "engineering_gap"
    RETENTION_GAP = "retention_gap"
    INDEPENDENCE_GAP = "independence_gap"
    TROUBLESHOOTING_GAP = "troubleshooting_gap"
    VERSION_SPECIFIC_GAP = "version_specific_knowledge_gap"
    INCONSISTENT_PERFORMANCE = "inconsistent_performance"


class InsightConfidence(StrEnum):
    CONFIRMED_BY_EVIDENCE = "confirmed_by_evidence"
    STRONGLY_INDICATED = "strongly_indicated"
    POSSIBLE = "possible"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    CONFLICTING_EVIDENCE = "conflicting_evidence"


@dataclass(frozen=True)
class AnalysisThresholds:
    possible_distinct_tasks: int = 1
    strongly_indicated_distinct_tasks: int = 2
    confirmed_distinct_tasks: int = 2

    def __post_init__(self) -> None:
        if (
            self.possible_distinct_tasks < 1
            or self.strongly_indicated_distinct_tasks
            < self.possible_distinct_tasks
            or self.confirmed_distinct_tasks < self.strongly_indicated_distinct_tasks
        ):
            raise ValueError("Analysis task thresholds must be positive and ordered.")


@dataclass(frozen=True)
class CompetencyInsight:
    competency_id: str
    dimension: CompetencyDimension
    kind: InsightKind
    confidence: InsightConfidence
    evidence_ids: tuple[str, ...]
    distinct_task_count: int
    language_id: str | None
    language_version: str | None
    rationale: str


def analyze_profile(
    profile: StudentCompetencyProfile,
    *,
    thresholds: AnalysisThresholds = AnalysisThresholds(),
) -> tuple[CompetencyInsight, ...]:
    """Return advisory insights; never creates or changes evaluations."""
    evidence_by_id = {item.evidence_id: item for item in profile.evidence}
    competencies = {item.competency_id: item for item in profile.competencies}
    latest: dict[tuple[str, CompetencyDimension], CompetencyEvaluation] = {}
    for evaluation in profile.evaluations:
        key = (evaluation.competency_id, evaluation.dimension)
        previous = latest.get(key)
        if previous is None or evaluation.evaluated_at >= previous.evaluated_at:
            latest[key] = evaluation

    insights: list[CompetencyInsight] = []
    for (competency_id, dimension), evaluation in latest.items():
        evidence = tuple(
            evidence_by_id[evidence_id]
            for evidence_id in evaluation.evidence_ids
            if evidence_id in evidence_by_id
            and evidence_by_id[evidence_id].source_type.value
            not in {"lesson_completion", "self_report"}
        )
        if not evidence:
            continue
        competency = competencies[competency_id]
        task_count = len({item.source_reference for item in evidence})
        outcomes = {item.outcome for item in evidence}
        outcomes_by_version: dict[str, set[EvidenceOutcome]] = {}
        for item in evidence:
            if item.language_version is not None:
                outcomes_by_version.setdefault(item.language_version, set()).add(
                    item.outcome
                )
        if (
            len(outcomes_by_version) > 1
            and any(
                EvidenceOutcome.SUCCESS in value
                for value in outcomes_by_version.values()
            )
            and any(
                EvidenceOutcome.FAILURE in value or EvidenceOutcome.PARTIAL in value
                for value in outcomes_by_version.values()
            )
        ):
            insights.append(
                _insight(
                    competency_id,
                    dimension,
                    InsightKind.VERSION_SPECIFIC_GAP,
                    _confidence(
                        task_count,
                        evidence,
                        thresholds,
                        human_review_required=True,
                        evaluation_status=evaluation.status,
                    ),
                    evidence,
                    task_count,
                    "Observed outcomes differ across explicit "
                    "language-version contexts.",
                )
            )
            continue

        if EvidenceOutcome.CONFLICTING in outcomes or (
            EvidenceOutcome.SUCCESS in outcomes and EvidenceOutcome.FAILURE in outcomes
        ):
            insights.append(
                _insight(
                    competency_id,
                    dimension,
                    InsightKind.INCONSISTENT_PERFORMANCE,
                    InsightConfidence.CONFLICTING_EVIDENCE,
                    evidence,
                    task_count,
                    "Recorded evidence contains conflicting or inconsistent outcomes.",
                )
            )
            continue

        if EvidenceOutcome.FAILURE in outcomes or EvidenceOutcome.PARTIAL in outcomes:
            kind = _gap_kind(competency.scope, competency.tags, dimension)
            confidence = _confidence(
                task_count,
                evidence,
                thresholds,
                human_review_required=True,
                evaluation_status=evaluation.status,
            )
            insights.append(
                _insight(
                    competency_id,
                    dimension,
                    kind,
                    confidence,
                    evidence,
                    task_count,
                    "Observed difficulties are an advisory signal, not a "
                    "general skill judgment.",
                )
            )
            continue

        successful = tuple(
            item for item in evidence if item.outcome == EvidenceOutcome.SUCCESS
        )
        successful_languages = {
            item.language_id for item in successful if item.language_id is not None
        }
        assisted_implementation = tuple(
            item
            for item in successful
            if dimension in {
                CompetencyDimension.IMPLEMENTATION,
                CompetencyDimension.APPLICATION,
            }
            and item.assistance is not None
            and item.assistance.level
            in {AssistanceLevel.A2, AssistanceLevel.A3, AssistanceLevel.A4}
            and CompetencyDimension.INDEPENDENCE in competency.dimensions
        )
        if (
            assisted_implementation
            and evaluation.independence != IndependenceStatus.INDEPENDENT
        ):
            insights.append(
                _insight(
                    competency_id,
                    CompetencyDimension.INDEPENDENCE,
                    InsightKind.INDEPENDENCE_GAP,
                    _confidence(
                        len(
                            {
                                item.source_reference
                                for item in assisted_implementation
                            }
                        ),
                        assisted_implementation,
                        thresholds,
                        human_review_required=True,
                        evaluation_status=evaluation.status,
                    ),
                    assisted_implementation,
                    len({item.source_reference for item in assisted_implementation}),
                    "Successful implementation required substantial guidance; "
                    "independent ability remains unverified.",
                )
            )
        if successful:
            is_independent = evaluation.independence == IndependenceStatus.INDEPENDENT
            assisted_implementation = dimension in {
                CompetencyDimension.IMPLEMENTATION,
                CompetencyDimension.APPLICATION,
            } and any(
                item.assistance is not None
                and item.assistance.level
                in {AssistanceLevel.A2, AssistanceLevel.A3, AssistanceLevel.A4}
                for item in successful
            )
            if assisted_implementation and not is_independent:
                kind = InsightKind.ASSISTED_IMPLEMENTATION_SUCCESS
            elif competency.scope == CompetencyScope.SHARED and len(
                successful_languages
            ) > 1:
                kind = InsightKind.TRANSFER_STRENGTH
            else:
                kind = _strength_kind(dimension, is_independent)
            confidence = _confidence(
                task_count,
                successful,
                thresholds,
                human_review_required=True,
                evaluation_status=evaluation.status,
            )
            insights.append(
                _insight(
                    competency_id,
                    dimension,
                    kind,
                    confidence,
                    successful,
                    task_count,
                    "Observed successful performance is limited to the "
                    "cited evidence and dimension.",
                )
            )

    return tuple(insights)


def _gap_kind(
    scope: CompetencyScope,
    tags: tuple[str, ...],
    dimension: CompetencyDimension,
) -> InsightKind:
    if "testing" in tags or "test_design" in tags:
        return InsightKind.TESTING_GAP
    if scope == CompetencyScope.ENGINEERING:
        return InsightKind.ENGINEERING_GAP
    return {
        CompetencyDimension.UNDERSTANDING: InsightKind.KNOWLEDGE_GAP,
        CompetencyDimension.RECOGNITION: InsightKind.KNOWLEDGE_GAP,
        CompetencyDimension.RECALL: InsightKind.KNOWLEDGE_GAP,
        CompetencyDimension.IMPLEMENTATION: InsightKind.IMPLEMENTATION_GAP,
        CompetencyDimension.APPLICATION: InsightKind.IMPLEMENTATION_GAP,
        CompetencyDimension.REASONING: InsightKind.REASONING_GAP,
        CompetencyDimension.TROUBLESHOOTING: InsightKind.TROUBLESHOOTING_GAP,
        CompetencyDimension.INDEPENDENCE: InsightKind.INDEPENDENCE_GAP,
        CompetencyDimension.RETENTION: InsightKind.RETENTION_GAP,
    }[dimension]


def _strength_kind(
    dimension: CompetencyDimension, independent: bool
) -> InsightKind:
    if independent:
        return InsightKind.CONSISTENT_INDEPENDENT_PERFORMANCE
    return {
        CompetencyDimension.UNDERSTANDING: InsightKind.CONCEPTUAL_STRENGTH,
        CompetencyDimension.RECOGNITION: InsightKind.CONCEPTUAL_STRENGTH,
        CompetencyDimension.RECALL: InsightKind.CONCEPTUAL_STRENGTH,
        CompetencyDimension.IMPLEMENTATION: InsightKind.IMPLEMENTATION_STRENGTH,
        CompetencyDimension.APPLICATION: InsightKind.IMPLEMENTATION_STRENGTH,
        CompetencyDimension.TROUBLESHOOTING: InsightKind.TROUBLESHOOTING_STRENGTH,
        CompetencyDimension.REASONING: InsightKind.REASONING_STRENGTH,
        CompetencyDimension.INDEPENDENCE: (
            InsightKind.CONSISTENT_INDEPENDENT_PERFORMANCE
        ),
        CompetencyDimension.RETENTION: InsightKind.RETENTION_STRENGTH,
    }[dimension]


def _confidence(
    task_count: int,
    evidence: tuple[CompetencyEvidence, ...],
    thresholds: AnalysisThresholds,
    *,
    human_review_required: bool,
    evaluation_status: EvaluationStatus,
) -> InsightConfidence:
    if task_count < thresholds.possible_distinct_tasks:
        return InsightConfidence.INSUFFICIENT_EVIDENCE
    if task_count < thresholds.strongly_indicated_distinct_tasks:
        return InsightConfidence.POSSIBLE
    if task_count < thresholds.confirmed_distinct_tasks:
        return InsightConfidence.STRONGLY_INDICATED
    if human_review_required and not all(
        item.human_review == HumanReviewStatus.ACCEPTED for item in evidence
    ):
        return InsightConfidence.STRONGLY_INDICATED
    if evaluation_status == EvaluationStatus.ADVISORY:
        return InsightConfidence.STRONGLY_INDICATED
    if any(
        item.quality.directness != QualityRating.HIGH
        or item.quality.relevance != QualityRating.HIGH
        or item.quality.repeatability != QualityRating.HIGH
        or item.quality.verification != QualityRating.HIGH
        or item.quality.source_reliability != QualityRating.HIGH
        or item.verification_method == VerificationMethod.NONE
        for item in evidence
    ):
        return InsightConfidence.STRONGLY_INDICATED
    return InsightConfidence.CONFIRMED_BY_EVIDENCE


def _insight(
    competency_id: str,
    dimension: CompetencyDimension,
    kind: InsightKind,
    confidence: InsightConfidence,
    evidence: tuple[CompetencyEvidence, ...],
    task_count: int,
    rationale: str,
) -> CompetencyInsight:
    languages = {item.language_id for item in evidence if item.language_id is not None}
    versions = {
        item.language_version for item in evidence if item.language_version is not None
    }
    return CompetencyInsight(
        competency_id=competency_id,
        dimension=dimension,
        kind=kind,
        confidence=confidence,
        evidence_ids=tuple(item.evidence_id for item in evidence),
        distinct_task_count=task_count,
        language_id=next(iter(languages)) if len(languages) == 1 else None,
        language_version=next(iter(versions)) if len(versions) == 1 else None,
        rationale=rationale,
    )
