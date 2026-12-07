"""Criterion-level assessment decisions and competency-evidence submission."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

from open_apprentice.assessment.models import (
    Assessment,
    AssessmentInstance,
    AssessmentOutcome,
    AssessmentResult,
    AssistanceEvent,
    AttemptStatus,
    Confidence,
    CriterionFinding,
    CriterionOutcome,
    EvidenceRecord,
    EvidenceReliability,
    ReviewDecision,
    RubricCriterion,
    VerificationStatus,
)
from open_apprentice.competency.models import (
    AssistanceKind,
    AssistanceLevel,
    AssistanceRecord,
    AssistanceSource,
    CompetencyEvidence,
    EvidenceOutcome,
    EvidenceQuality,
    EvidenceSourceType,
    HumanReviewStatus,
    ProficiencyConfidence,
    QualityRating,
    VerificationMethod,
)
from open_apprentice.competency.store import LocalCompetencyStore
from open_apprentice.environment import utc_now
from open_apprentice.errors import InvalidInputError

_SUCCESSFUL_CRITERIA = {
    CriterionOutcome.DEMONSTRATED,
    CriterionOutcome.EXCEEDED_EXPECTATIONS,
}
_CONFIDENCE_ORDER = {
    Confidence.INSUFFICIENT: 0,
    Confidence.LOW: 1,
    Confidence.MODERATE: 2,
    Confidence.HIGH: 3,
}


def evaluate_attempt(
    assessment: Assessment,
    instance: AssessmentInstance,
    findings: tuple[CriterionFinding, ...],
    *,
    decided_by: str = "deterministic_assessor",
    decided_at: str | None = None,
) -> AssessmentResult:
    """Evaluate explicit evidence against the plan without assigning proficiency."""
    attempt = instance.current_attempt
    if attempt.status not in {AttemptStatus.SUBMITTED, AttemptStatus.COMPLETED}:
        raise InvalidInputError(
            "An assessment attempt must be submitted before evaluation."
        )
    if (
        instance.assessment_id != assessment.assessment_id
        or instance.assessment_version != assessment.version
    ):
        raise InvalidInputError(
            "Assessment instance references a different definition."
        )
    _require_id_text(decided_by, "decision source")
    criteria = {item.criterion_id: item for item in assessment.plan.rubric}
    finding_map: dict[str, CriterionFinding] = {}
    for supplied_finding in findings:
        if supplied_finding.criterion_id not in criteria:
            raise InvalidInputError(
                f"Finding references unknown criterion "
                f"{supplied_finding.criterion_id!r}."
            )
        if supplied_finding.criterion_id in finding_map:
            raise InvalidInputError(
                f"Duplicate finding for criterion {supplied_finding.criterion_id!r}."
            )
        if not set(supplied_finding.evidence_ids) <= {
            item.evidence_id for item in attempt.evidence
        }:
            raise InvalidInputError(
                f"Finding {supplied_finding.criterion_id!r} references missing "
                "evidence."
            )
        finding_map[supplied_finding.criterion_id] = supplied_finding

    evidence_by_id = {item.evidence_id: item for item in attempt.evidence}
    complete_findings: list[CriterionFinding] = []
    for criterion in assessment.plan.rubric:
        finding = finding_map.get(criterion.criterion_id)
        if finding is None:
            finding = CriterionFinding(
                criterion_id=criterion.criterion_id,
                outcome=CriterionOutcome.NOT_EVALUATED,
                evidence_ids=(),
                explanation="No criterion evaluation was supplied.",
                confidence=Confidence.INSUFFICIENT,
            )
        for evidence_id in finding.evidence_ids:
            evidence = evidence_by_id[evidence_id]
            if (
                evidence.competency_id != criterion.competency_id
                or evidence.dimension != criterion.dimension
            ):
                raise InvalidInputError(
                    f"Evidence {evidence_id!r} does not match criterion "
                    f"{criterion.criterion_id!r}."
                )
        if finding.outcome in _SUCCESSFUL_CRITERIA:
            _validate_criterion_evidence(assessment, criterion, finding, evidence_by_id)
        complete_findings.append(finding)

    required_evidence_missing: list[str] = []
    for requirement in assessment.plan.evidence_requirements:
        if not requirement.required:
            continue
        if not any(
            item.kind in requirement.accepted_kinds for item in attempt.evidence
        ):
            required_evidence_missing.append(requirement.requirement_id)

    required_verifications = tuple(
        item for item in assessment.plan.verification_requirements if item.required
    )
    verifications_by_requirement = {
        item.requirement_id: item for item in attempt.verifications
    }
    missing_verifications = [
        requirement.requirement_id
        for requirement in required_verifications
        if requirement.requirement_id not in verifications_by_requirement
        or verifications_by_requirement[requirement.requirement_id].status
        in {
            VerificationStatus.NOT_RUN,
            VerificationStatus.UNSUPPORTED,
            VerificationStatus.INFRASTRUCTURE_FAILURE,
            VerificationStatus.TIMED_OUT,
            VerificationStatus.RESOURCE_LIMITED,
            VerificationStatus.EXECUTION_FAILURE,
        }
    ]
    failed_verifications = [
        item
        for item in required_verifications
        if (
            item.requirement_id in verifications_by_requirement
            and verifications_by_requirement[item.requirement_id].status
            == VerificationStatus.FAILED
        )
    ]
    if assessment.plan.pass_criteria.require_required_verifications_pass:
        missing_verifications.extend(
            item.requirement_id
            for item in required_verifications
            if (
                item.requirement_id in verifications_by_requirement
                and verifications_by_requirement[item.requirement_id].status
                != VerificationStatus.PASSED
                and item.requirement_id not in missing_verifications
                and item not in failed_verifications
            )
        )

    criterion_map = {item.criterion_id: item for item in complete_findings}
    required_findings = tuple(
        criterion_map[item]
        for item in assessment.plan.pass_criteria.required_criterion_ids
    )
    unresolved = [
        item.criterion_id
        for item in required_findings
        if item.outcome
        in {
            CriterionOutcome.NOT_EVALUATED,
            CriterionOutcome.INSUFFICIENT_EVIDENCE,
            CriterionOutcome.REQUIRES_HUMAN_REVIEW,
        }
    ]
    failed = [
        item.criterion_id
        for item in required_findings
        if item.outcome == CriterionOutcome.NOT_DEMONSTRATED
    ]
    partial = [
        item.criterion_id
        for item in required_findings
        if item.outcome == CriterionOutcome.PARTIALLY_DEMONSTRATED
    ]
    conflict_ids = [
        conflict.conflict_id
        for conflict in attempt.conflicts
        if conflict.requires_review
    ]
    ai_interpretations = [
        item.criterion_id
        for item in complete_findings
        if item.interpreted_by.lower().startswith("ai")
        or any(
            evidence_by_id[evidence_id].reliability
            == EvidenceReliability.AI_INTERPRETATION
            for evidence_id in item.evidence_ids
        )
    ]
    independent_issues: list[str] = []
    if assessment.plan.pass_criteria.require_independent_assistance:
        if not attempt.assistance_history or any(
            item.level is None for item in attempt.assistance_history
        ):
            independent_issues.append(
                "Assistance history is missing or incomplete; independence is unknown."
            )
        elif any(
            item.level not in {AssistanceLevel.A0, AssistanceLevel.A1}
            for item in attempt.assistance_history
        ):
            independent_issues.append(
                "Recorded A2-A4 assistance does not establish independent performance."
            )
        elif not any(
            item.later_independent_demonstration is True
            for item in attempt.assistance_history
        ):
            independent_issues.append(
                "No subsequent independent reproduction is recorded."
            )

    required_passed = all(
        item.outcome in _SUCCESSFUL_CRITERIA for item in required_findings
    )
    review_required = (
        assessment.plan.pass_criteria.require_human_review
        or any(
            item.outcome == CriterionOutcome.REQUIRES_HUMAN_REVIEW
            for item in complete_findings
        )
        or bool(conflict_ids)
        or bool(ai_interpretations)
        or any(
            item.confidence in {Confidence.LOW, Confidence.INSUFFICIENT}
            for item in required_findings
        )
    )
    limitations = list(assessment.plan.limitations)
    if not attempt.assistance_history:
        limitations.append(
            "No assistance history was recorded; independence is unknown."
        )
    if missing_verifications:
        limitations.append(
            "Required verification was not completed successfully: "
            + ", ".join(sorted(set(missing_verifications)))
            + "."
        )
    if conflict_ids:
        limitations.append(
            "Conflicting evidence requires review: " + ", ".join(conflict_ids) + "."
        )
    if ai_interpretations:
        limitations.append(
            "AI interpretations are advisory and require human review: "
            + ", ".join(ai_interpretations)
            + "."
        )

    if review_required:
        outcome = AssessmentOutcome.REQUIRES_HUMAN_REVIEW
    elif failed_verifications or failed:
        outcome = AssessmentOutcome.FAILED
    elif (
        unresolved
        or required_evidence_missing
        or missing_verifications
        or independent_issues
    ):
        outcome = AssessmentOutcome.ADDITIONAL_EVIDENCE_REQUIRED
    elif partial:
        outcome = AssessmentOutcome.PARTIALLY_PASSED
    elif required_passed:
        outcome = AssessmentOutcome.PASSED
    else:
        outcome = AssessmentOutcome.INSUFFICIENT_EVIDENCE

    if required_evidence_missing:
        limitations.append(
            "Required evidence is absent for: "
            + ", ".join(required_evidence_missing)
            + "."
        )
    if independent_issues:
        limitations.extend(independent_issues)
    confidence = min(
        (item.confidence for item in required_findings),
        key=lambda item: _CONFIDENCE_ORDER[item],
        default=Confidence.INSUFFICIENT,
    )
    if outcome == AssessmentOutcome.REQUIRES_HUMAN_REVIEW:
        explanation = (
            "The evidence cannot be finalized automatically; review is required."
        )
    elif outcome == AssessmentOutcome.PASSED:
        explanation = (
            "All required criteria are supported by referenced evidence and the "
            "declared pass conditions were met. This is not a competency mastery award."
        )
    elif outcome == AssessmentOutcome.FAILED:
        explanation = (
            "At least one required criterion was not demonstrated or a required "
            "verification actually failed."
        )
    elif outcome == AssessmentOutcome.PARTIALLY_PASSED:
        explanation = (
            "Some required criteria were demonstrated and others partially "
            "demonstrated."
        )
    else:
        explanation = (
            "The available evidence does not establish the defined pass conditions."
        )
    return AssessmentResult(
        result_id=f"result-{uuid4()}",
        assessment_id=assessment.assessment_id,
        assessment_version=assessment.version,
        instance_id=instance.instance_id,
        attempt_id=attempt.attempt_id,
        outcome=outcome,
        criterion_findings=tuple(complete_findings),
        verification_ids=tuple(item.verification_id for item in attempt.verifications),
        evidence_ids=tuple(item.evidence_id for item in attempt.evidence),
        assistance_classification=_assistance_summary(attempt.assistance_history),
        confidence=confidence,
        limitations=tuple(dict.fromkeys(limitations)),
        unresolved_issues=tuple(
            [
                *unresolved,
                *required_evidence_missing,
                *missing_verifications,
                *independent_issues,
            ]
        ),
        explanation=explanation,
        recommendations=(
            ("Provide missing evidence or complete unrun verification.",)
            if outcome
            in {
                AssessmentOutcome.ADDITIONAL_EVIDENCE_REQUIRED,
                AssessmentOutcome.INSUFFICIENT_EVIDENCE,
            }
            else ()
        ),
        decided_by=decided_by,
        decided_at=decided_at or utc_now(),
        human_review_required=outcome == AssessmentOutcome.REQUIRES_HUMAN_REVIEW,
    )


def append_review_decision(
    result: AssessmentResult,
    decision: ReviewDecision,
    *,
    evidence_ids: frozenset[str],
) -> AssessmentResult:
    """Append a human decision without changing the cited findings or rationale."""
    if decision.decision_id in {item.decision_id for item in result.review_decisions}:
        raise InvalidInputError("Review decision ID already exists.")
    if not set(decision.evidence_ids) <= evidence_ids:
        raise InvalidInputError("Review decision references unavailable evidence.")
    if decision.criterion_id is not None and decision.criterion_id not in {
        item.criterion_id for item in result.criterion_findings
    }:
        raise InvalidInputError("Review decision references an unknown criterion.")
    if decision.decision.value in {"accept_finding", "reject_finding", "finalize"} and (
        result.human_review_required and decision.override_rationale is None
    ):
        raise InvalidInputError(
            "Accepting or finalizing a reviewed result requires an override rationale."
        )
    return replace(result, review_decisions=(*result.review_decisions, decision))


def submit_competency_evidence(
    assessment: Assessment,
    instance: AssessmentInstance,
    result: AssessmentResult,
    store: LocalCompetencyStore,
) -> tuple[CompetencyEvidence, ...]:
    """Append validated criterion evidence without creating proficiency evaluations."""
    if result.human_review_required and not any(
        item.decision.value == "finalize" for item in result.review_decisions
    ):
        raise InvalidInputError(
            "Human review must finalize this result before competency evidence "
            "is submitted."
        )
    attempt = next(
        (item for item in instance.attempts if item.attempt_id == result.attempt_id),
        None,
    )
    if attempt is None:
        raise InvalidInputError("Assessment result refers to an unknown attempt.")
    evidence_by_id = {item.evidence_id: item for item in attempt.evidence}
    criteria = {item.criterion_id: item for item in assessment.plan.rubric}
    profile = store.load()
    if profile is None:
        raise InvalidInputError(
            "Create a competency profile before submitting evidence."
        )
    competency_ids = {item.competency_id for item in profile.competencies}
    competency_evidence: list[CompetencyEvidence] = []
    finalized = any(
        item.decision.value == "finalize" for item in result.review_decisions
    )
    for finding in result.criterion_findings:
        if finding.outcome not in {
            CriterionOutcome.DEMONSTRATED,
            CriterionOutcome.EXCEEDED_EXPECTATIONS,
            CriterionOutcome.PARTIALLY_DEMONSTRATED,
            CriterionOutcome.NOT_DEMONSTRATED,
        }:
            continue
        criterion = criteria.get(finding.criterion_id)
        if criterion is None or criterion.competency_id not in competency_ids:
            raise InvalidInputError(
                f"Criterion {finding.criterion_id!r} does not map to a profile "
                "competency."
            )
        cited = tuple(evidence_by_id[item] for item in finding.evidence_ids)
        if any(
            item.reliability == EvidenceReliability.AI_INTERPRETATION for item in cited
        ) or finding.interpreted_by.lower().startswith("ai"):
            raise InvalidInputError(
                "AI interpretation cannot be submitted as demonstrated "
                "competency evidence."
            )
        if finding.outcome in _SUCCESSFUL_CRITERIA and not cited:
            raise InvalidInputError(
                "Demonstrated competency evidence requires supporting references."
            )
        if not cited:
            continue
        assistance = _assistance_record(
            attempt.assistance_history, criterion.criterion_id
        )
        competency_evidence.append(
            CompetencyEvidence(
                evidence_id=f"assessment-{result.result_id}-{criterion.criterion_id}",
                competency_id=criterion.competency_id,
                dimension=criterion.dimension,
                source_type=EvidenceSourceType.EXAMINATION,
                source_reference=f"{instance.instance_id}/{attempt.attempt_id}",
                observed_at=result.decided_at,
                outcome=_competency_outcome(finding.outcome),
                verification_method=VerificationMethod.STRUCTURED_ASSESSMENT,
                confidence=_competency_confidence(finding.confidence),
                provenance=(
                    f"Assessment {assessment.assessment_id}@{assessment.version}; "
                    f"result {result.result_id}; evidence "
                    + ", ".join(finding.evidence_ids)
                ),
                quality=EvidenceQuality(
                    directness=QualityRating.HIGH
                    if any(
                        item.reliability == EvidenceReliability.DIRECT_DEMONSTRATION
                        for item in cited
                    )
                    else QualityRating.MODERATE,
                    independence=(
                        QualityRating.UNKNOWN
                        if assistance is None
                        else QualityRating.HIGH
                        if assistance.level in {AssistanceLevel.A0, AssistanceLevel.A1}
                        else QualityRating.LOW
                    ),
                    relevance=QualityRating.HIGH,
                    repeatability=QualityRating.UNKNOWN,
                    verification=(
                        QualityRating.HIGH
                        if any(
                            item.reliability
                            == EvidenceReliability.DETERMINISTIC_MACHINE
                            for item in cited
                        )
                        else QualityRating.MODERATE
                    ),
                    source_reliability=QualityRating.MODERATE,
                ),
                assistance=assistance,
                language_id=instance.language_id,
                language_version=instance.language_version,
                curriculum_objective_id=assessment.plan.curriculum_objective_ids[0],
                assessment_reference=result.result_id,
                human_review=(
                    HumanReviewStatus.ACCEPTED
                    if finalized
                    else HumanReviewStatus.NOT_REVIEWED
                ),
                limitations=tuple(
                    dict.fromkeys(
                        (
                            *finding.limitations,
                            *(
                                limitation
                                for item in cited
                                for limitation in item.limitations
                            ),
                        )
                    )
                ),
            )
        )
    if not competency_evidence:
        raise InvalidInputError(
            "No criterion findings contain validated competency evidence to submit."
        )
    for evidence in competency_evidence:
        store.append_evidence(evidence)
    return tuple(competency_evidence)


def _validate_criterion_evidence(
    assessment: Assessment,
    criterion: RubricCriterion,
    finding: CriterionFinding,
    evidence_by_id: dict[str, EvidenceRecord],
) -> None:
    required_ids = criterion.evidence_requirement_ids
    requirements = {
        item.requirement_id: item for item in assessment.plan.evidence_requirements
    }
    accepted_kinds = {
        kind
        for requirement_id in required_ids
        for kind in requirements[requirement_id].accepted_kinds
    }
    if not any(
        evidence_by_id[item].kind in accepted_kinds for item in finding.evidence_ids
    ):
        raise InvalidInputError(
            f"Finding {finding.criterion_id!r} lacks evidence of an accepted kind."
        )


def _assistance_summary(events: tuple[AssistanceEvent, ...]) -> str:
    if not events or any(item.level is None for item in events):
        return "unknown"
    levels = sorted(
        {item.level for item in events if item.level is not None},
        key=lambda x: int(x.value[1]),
    )
    return ",".join(item.value for item in levels) if levels else "unknown"


def _competency_outcome(outcome: CriterionOutcome) -> EvidenceOutcome:
    return {
        CriterionOutcome.DEMONSTRATED: EvidenceOutcome.SUCCESS,
        CriterionOutcome.EXCEEDED_EXPECTATIONS: EvidenceOutcome.SUCCESS,
        CriterionOutcome.PARTIALLY_DEMONSTRATED: EvidenceOutcome.PARTIAL,
        CriterionOutcome.NOT_DEMONSTRATED: EvidenceOutcome.FAILURE,
    }[outcome]


def _competency_confidence(confidence: Confidence) -> ProficiencyConfidence:
    return ProficiencyConfidence(confidence.value)


def _assistance_record(
    events: tuple[AssistanceEvent, ...], criterion_id: str
) -> AssistanceRecord | None:
    selected = tuple(
        item for item in events if item.criterion_id in {None, criterion_id}
    )
    if not selected or any(item.level is None for item in selected):
        return None
    level = max(
        (item.level for item in selected if item.level is not None),
        key=lambda item: int(item.value[1]),
    )
    relevant = tuple(item for item in selected if item.level == level)
    if level == AssistanceLevel.A0:
        return AssistanceRecord(
            level=level,
            sources=(AssistanceSource.NONE,),
            kinds=(AssistanceKind.NONE,),
            ai_generated_code=False,
            learner_modified_generated_code=False,
            learner_explained_result=None,
            independently_reproduced_later=(
                True
                if any(item.later_independent_demonstration for item in relevant)
                else None
            ),
            external_human_help=False,
        )
    source_map = {item.value: item for item in AssistanceSource}
    sources = tuple(
        sorted(
            {source_map.get(item.source, AssistanceSource.OTHER) for item in relevant},
            key=lambda item: item.value,
        )
    )
    if level == AssistanceLevel.A4 and AssistanceSource.AI_PROVIDER not in sources:
        sources = (*sources, AssistanceSource.AI_PROVIDER)
    kinds = (
        (AssistanceKind.GENERATED_IMPLEMENTATION,)
        if any(item.code_generated_or_modified for item in relevant)
        else (AssistanceKind.REFERENCE,)
        if level == AssistanceLevel.A1
        else (AssistanceKind.HINT,)
        if level in {AssistanceLevel.A2, AssistanceLevel.A3}
        else (AssistanceKind.OTHER,)
    )
    return AssistanceRecord(
        level=level,
        sources=sources,
        kinds=kinds,
        ai_generated_code=any(item.code_generated_or_modified for item in relevant),
        learner_modified_generated_code=any(
            item.code_generated_or_modified for item in relevant
        ),
        learner_explained_result=None,
        independently_reproduced_later=(
            True
            if any(item.later_independent_demonstration is True for item in relevant)
            else False
            if any(item.later_independent_demonstration is False for item in relevant)
            else None
        ),
        external_human_help=any(
            item.source in {"instructor", "peer"} for item in relevant
        ),
    )


def _require_id_text(value: str, label: str) -> None:
    if not value.strip():
        raise InvalidInputError(f"{label} must not be empty.")
