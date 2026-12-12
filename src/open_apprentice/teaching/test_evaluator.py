"""The Test Evaluator agent on an assessment attempt (FEATURE-023, Q-040).

It explains the attempt's recorded test results and drafts criterion
findings. Drafts are strictly checked against the attempt before anything
is recorded, are marked as AI interpretations, and leave the result
requiring human review (BUSINESS-004, BUSINESS-010, Q-026).
"""

from __future__ import annotations

from typing import cast

from open_apprentice.agents.models import JsonObject
from open_apprentice.assessment.models import (
    Assessment,
    AssessmentInstance,
    Confidence,
    CriterionFinding,
    CriterionOutcome,
    InstanceStatus,
)
from open_apprentice.errors import InvalidInputError
from open_apprentice.providers.models import JsonValue

TEST_EVALUATOR_ID = "test_evaluator"
# evaluate_attempt treats an interpreter starting with "ai" as advisory.
INTERPRETER_PREFIX = "ai:test_evaluator"
EVALUABLE = frozenset({InstanceStatus.SUBMITTED, InstanceStatus.VERIFICATION_COMPLETE})


def require_evaluable(instance: AssessmentInstance) -> None:
    """Refuse before anything is sent if no result can be recorded."""
    if instance.current_attempt.result is not None:
        raise InvalidInputError(
            "This attempt already has an assessment result; use a retake."
        )
    if instance.status not in EVALUABLE:
        raise InvalidInputError(
            f"Assessment instance is {instance.status.value}; submit the attempt "
            "before asking the Test Evaluator."
        )


def evaluator_inputs(
    assessment: Assessment, instance: AssessmentInstance
) -> JsonObject:
    """Criteria, recorded verifications, and evidence; never learner files."""
    attempt = instance.current_attempt
    criteria: list[JsonValue] = [
        {
            "criterion_id": item.criterion_id,
            "title": item.title,
            "description": item.description,
            "competency_id": item.competency_id,
            "dimension": item.dimension.value,
            "observable_indicators": list(item.observable_indicators),
            "required": item.required,
        }
        for item in assessment.plan.rubric
    ]
    verifications: list[JsonValue] = [
        {
            "requirement_id": item.requirement_id,
            "method": item.method,
            "status": item.status.value,
            "diagnostics": item.diagnostics,
            "toolchain_version": item.toolchain_version,
        }
        for item in attempt.verifications
    ]
    evidence: list[JsonValue] = [
        {
            "evidence_id": item.evidence_id,
            "kind": item.kind.value,
            "competency_id": item.competency_id,
            "dimension": item.dimension.value,
            "reliability": item.reliability.value,
            "observation": item.observation,
        }
        for item in attempt.evidence
    ]
    return {
        "assessment": {"title": assessment.name, "criteria": criteria},
        "verifications": verifications,
        "evidence": evidence,
    }


def draft_findings(
    assessment: Assessment,
    instance: AssessmentInstance,
    output: JsonValue,
    agent_version: str,
) -> tuple[CriterionFinding, ...]:
    """The drafted findings, checked against this attempt; refused if any is wrong."""
    if not isinstance(output, dict) or not isinstance(output.get("findings"), list):
        raise InvalidInputError("The Test Evaluator returned no findings list.")
    criteria = {item.criterion_id: item for item in assessment.plan.rubric}
    evidence = {item.evidence_id: item for item in instance.current_attempt.evidence}
    interpreter = f"{INTERPRETER_PREFIX} {agent_version}"
    findings: list[CriterionFinding] = []
    seen: set[str] = set()
    for raw in cast(list[dict[str, JsonValue]], output["findings"]):
        criterion_id = str(raw["criterion_id"])
        criterion = criteria.get(criterion_id)
        if criterion is None:
            raise InvalidInputError(
                f"The Test Evaluator drafted a finding for unknown criterion "
                f"{criterion_id!r}; nothing was recorded."
            )
        if criterion_id in seen:
            raise InvalidInputError(
                f"The Test Evaluator drafted two findings for {criterion_id!r}; "
                "nothing was recorded."
            )
        seen.add(criterion_id)
        cited = tuple(str(item) for item in cast(list[JsonValue], raw["evidence_ids"]))
        for evidence_id in cited:
            record = evidence.get(evidence_id)
            if record is None:
                raise InvalidInputError(
                    f"The Test Evaluator cited unknown evidence {evidence_id!r}; "
                    "nothing was recorded."
                )
            if (
                record.competency_id != criterion.competency_id
                or record.dimension != criterion.dimension
            ):
                raise InvalidInputError(
                    f"The Test Evaluator cited evidence {evidence_id!r} for "
                    f"{criterion_id!r}, but it is for another competency or "
                    "dimension; nothing was recorded."
                )
        try:
            findings.append(
                CriterionFinding(
                    criterion_id=criterion_id,
                    outcome=CriterionOutcome(str(raw["outcome"])),
                    evidence_ids=cited,
                    explanation=str(raw["explanation"]),
                    confidence=Confidence(str(raw["confidence"])),
                    limitations=("Drafted by an AI agent; advisory until reviewed.",),
                    interpreted_by=interpreter,
                )
            )
        except InvalidInputError as exc:
            raise InvalidInputError(
                f"The Test Evaluator's finding for {criterion_id!r} is invalid "
                f"({exc}); nothing was recorded."
            ) from exc
    return tuple(findings)
