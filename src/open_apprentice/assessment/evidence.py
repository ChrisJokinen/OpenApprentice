"""Adapters for consuming assignment evidence without upgrading its reliability."""

from __future__ import annotations

from open_apprentice.assessment.models import (
    Assessment,
    AssessmentInstance,
    EvidenceKind,
    EvidenceRecord,
    EvidenceRelationship,
    EvidenceReliability,
)
from open_apprentice.assignments.models import (
    AssignmentEvidence,
)
from open_apprentice.assignments.models import (
    AssignmentInstance as LearningAssignmentInstance,
)
from open_apprentice.errors import InvalidInputError


def assignment_evidence_record(
    assessment: Assessment,
    instance: AssessmentInstance,
    assignment_instance: LearningAssignmentInstance,
    evidence: AssignmentEvidence,
    *,
    criterion_id: str,
) -> EvidenceRecord:
    """Reference a Section 12 evidence item as unverified assessment input."""
    criterion = next(
        (item for item in assessment.plan.rubric if item.criterion_id == criterion_id),
        None,
    )
    if criterion is None:
        raise InvalidInputError(f"Unknown assessment criterion {criterion_id!r}.")
    if assignment_instance.student_id != instance.learner_reference:
        raise InvalidInputError("Assignment evidence belongs to another learner.")
    if evidence.competency_id != criterion.competency_id:
        raise InvalidInputError(
            "Assignment evidence competency does not match the assessment criterion."
        )
    if evidence.objective_id not in assessment.plan.curriculum_objective_ids:
        raise InvalidInputError(
            "Assignment evidence objective is outside the assessment plan."
        )
    if assessment.language_id and evidence.language_id != assessment.language_id:
        raise InvalidInputError("Assignment evidence language does not match.")
    if (
        instance.language_version is not None
        and evidence.language_version != instance.language_version
    ):
        raise InvalidInputError("Assignment evidence language version does not match.")
    if not any(
        EvidenceKind.ASSIGNMENT_REFERENCE in item.accepted_kinds
        for item in assessment.plan.evidence_requirements
        if item.requirement_id in criterion.evidence_requirement_ids
    ):
        raise InvalidInputError(
            "Assessment criterion does not accept assignment-reference evidence."
        )
    owner_attempt = next(
        (
            attempt
            for attempt in assignment_instance.attempts
            if any(
                item.evidence_id == evidence.evidence_id for item in attempt.evidence
            )
        ),
        None,
    )
    if owner_attempt is None:
        raise InvalidInputError(
            "Assignment evidence is not present in the supplied assignment instance."
        )
    return EvidenceRecord(
        evidence_id=(
            f"assignment-evidence-{instance.current_attempt.attempt_id}-"
            f"{evidence.evidence_id}"
        ),
        kind=EvidenceKind.ASSIGNMENT_REFERENCE,
        reference=(
            f"{assignment_instance.instance_id}/{owner_attempt.attempt_id}/"
            f"{evidence.evidence_id}"
        ),
        origin="section_12_assignment",
        observed_at=evidence.observed_at,
        assessment_id=assessment.assessment_id,
        instance_id=instance.instance_id,
        attempt_id=instance.current_attempt.attempt_id,
        competency_id=criterion.competency_id,
        dimension=criterion.dimension,
        language_id=evidence.language_id,
        language_version=evidence.language_version,
        verifier_or_reviewer=None,
        verification_method=evidence.verification_method,
        assistance_level=evidence.assistance_level,
        reliability=EvidenceReliability.UNVERIFIED,
        relationship=EvidenceRelationship.ORIGINAL,
        limitations=tuple(
            dict.fromkeys(
                (
                    *evidence.limitations,
                    "Section 12 assignment completion is unverified and does not "
                    "establish correctness or independent capability.",
                )
            )
        ),
        observation=(
            "Reference to a Section 12 assignment completion evidence record; "
            "the assignment engine did not execute or verify submitted code."
        ),
    )
