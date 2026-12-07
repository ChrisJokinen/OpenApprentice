"""Assessment-plan validation against the canonical competency profile."""

from __future__ import annotations

from open_apprentice.assessment.models import (
    Assessment,
    AssessmentInstance,
    AssessmentLifecycle,
)
from open_apprentice.competency.models import (
    CompetencyDimension,
    StudentCompetencyProfile,
)
from open_apprentice.errors import InvalidInputError


def validate_assessment(
    assessment: Assessment,
    competency_profile: StudentCompetencyProfile | None = None,
    *,
    curriculum_objective_ids: frozenset[str] | None = None,
    language_versions: frozenset[str] | None = None,
) -> tuple[str, ...]:
    """Return actionable plan issues; an empty tuple means references are valid."""
    issues: list[str] = []
    plan = assessment.plan
    competency_by_id = (
        {item.competency_id: item for item in competency_profile.competencies}
        if competency_profile is not None
        else {}
    )
    objective_ids = set(plan.curriculum_objective_ids)
    if competency_profile is None:
        issues.append(
            "A reviewed competency profile is required to validate competency "
            "and curriculum-objective references."
        )
    else:
        for target in plan.target_competencies:
            competency = competency_by_id.get(target.competency_id)
            if competency is None:
                issues.append(f"Unknown competency reference {target.competency_id!r}.")
                continue
            missing_dimensions = set(target.dimensions) - set(competency.dimensions)
            if missing_dimensions:
                issues.append(
                    f"Competency {target.competency_id!r} does not define dimensions: "
                    + ", ".join(sorted(item.value for item in missing_dimensions))
                    + "."
                )
            if assessment.language_id and competency.language_id not in {
                None,
                assessment.language_id,
            }:
                issues.append(
                    f"Competency {target.competency_id!r} has an incompatible language."
                )
            unsupported_versions = (
                set(assessment.language_versions) - set(competency.language_versions)
                if competency.language_versions
                else set()
            )
            if unsupported_versions:
                issues.append(
                    f"Competency {target.competency_id!r} does not cover language "
                    f"versions: {', '.join(sorted(unsupported_versions))}."
                )
        target_objectives = {
            objective_id
            for target in plan.target_competencies
            for competency in (competency_by_id.get(target.competency_id),)
            if competency is not None
            for objective_id in competency.curriculum_objective_ids
        }
        for objective_id in sorted(objective_ids - target_objectives):
            issues.append(
                f"Curriculum objective {objective_id!r} is not mapped to a targeted "
                "competency in the profile."
            )
    if curriculum_objective_ids is not None:
        for objective_id in sorted(objective_ids - curriculum_objective_ids):
            issues.append(f"Unknown curriculum objective {objective_id!r}.")
    if (
        language_versions is not None
        and not set(assessment.language_versions) <= language_versions
    ):
        unsupported = set(assessment.language_versions) - language_versions
        issues.append(
            "Unknown language version(s): " + ", ".join(sorted(unsupported)) + "."
        )
    if plan.pass_criteria.require_independent_assistance and not any(
        CompetencyDimension.INDEPENDENCE in target.dimensions
        for target in plan.target_competencies
    ):
        issues.append(
            "Independent pass criteria require an explicit independence competency "
            "dimension."
        )
    if assessment.lifecycle == AssessmentLifecycle.AVAILABLE and issues:
        issues.insert(
            0, "Assessment cannot be available until its references are validated."
        )
    return tuple(issues)


def require_valid_assessment(
    assessment: Assessment, competency_profile: StudentCompetencyProfile
) -> None:
    """Reject publishing or starting an assessment with unresolved references."""
    issues = validate_assessment(assessment, competency_profile)
    if issues:
        raise InvalidInputError("Invalid assessment plan: " + " ".join(issues))


def validate_instance(
    assessment: Assessment, instance: AssessmentInstance
) -> tuple[str, ...]:
    """Validate cross-record references between a definition and its attempts."""
    issues: list[str] = []
    if (
        instance.assessment_id != assessment.assessment_id
        or instance.assessment_version != assessment.version
    ):
        return ("Assessment instance references a different definition version.",)
    criteria = {item.criterion_id: item for item in assessment.plan.rubric}
    requirements = {
        item.requirement_id: item for item in assessment.plan.verification_requirements
    }
    task_map = {item.task_id: item for item in assessment.plan.tasks}
    for attempt in instance.attempts:
        evidence = {item.evidence_id: item for item in attempt.evidence}
        verifications = {item.verification_id: item for item in attempt.verifications}
        for item in attempt.evidence:
            if (
                item.assessment_id != assessment.assessment_id
                or item.instance_id != instance.instance_id
                or item.attempt_id != attempt.attempt_id
            ):
                issues.append(
                    f"Evidence {item.evidence_id!r} references a different assessment "
                    "attempt."
                )
            if not any(
                item.competency_id == target.competency_id
                and item.dimension in target.dimensions
                for target in assessment.plan.target_competencies
            ):
                issues.append(
                    f"Evidence {item.evidence_id!r} targets an undeclared "
                    "competency dimension."
                )
        for conflict in attempt.conflicts:
            if not set(conflict.evidence_ids) <= evidence.keys():
                issues.append(
                    f"Conflict {conflict.conflict_id!r} references missing evidence."
                )
        for verification in attempt.verifications:
            requirement = requirements.get(verification.requirement_id)
            if requirement is None or requirement.method != verification.method:
                issues.append(
                    f"Verification {verification.verification_id!r} does not match "
                    "a declared verification requirement."
                )
            if not set(verification.evidence_ids) <= evidence.keys():
                issues.append(
                    f"Verification {verification.verification_id!r} references "
                    "missing evidence."
                )
        for event in attempt.assistance_history:
            if event.task_id is not None:
                task = task_map.get(event.task_id)
                if task is None:
                    issues.append(
                        f"Assistance event {event.event_id!r} references an "
                        "unknown task."
                    )
                elif (
                    event.level is not None
                    and event.level not in task.permitted_assistance
                ):
                    issues.append(
                        f"Assistance event {event.event_id!r} violates the task "
                        "assistance policy."
                    )
            if event.criterion_id is not None and event.criterion_id not in criteria:
                issues.append(
                    f"Assistance event {event.event_id!r} references an "
                    "unknown criterion."
                )
        result = attempt.result
        if result is None:
            continue
        if (
            result.assessment_id != assessment.assessment_id
            or result.assessment_version != assessment.version
            or result.instance_id != instance.instance_id
            or result.attempt_id != attempt.attempt_id
        ):
            issues.append(f"Result {result.result_id!r} references another attempt.")
        if not set(result.evidence_ids) <= evidence.keys():
            issues.append(f"Result {result.result_id!r} references missing evidence.")
        if not set(result.verification_ids) <= verifications.keys():
            issues.append(
                f"Result {result.result_id!r} references missing verification."
            )
        for finding in result.criterion_findings:
            criterion = criteria.get(finding.criterion_id)
            if criterion is None:
                issues.append(
                    f"Finding references unknown criterion {finding.criterion_id!r}."
                )
                continue
            for evidence_id in finding.evidence_ids:
                record = evidence.get(evidence_id)
                if record is None:
                    issues.append(
                        f"Finding {finding.criterion_id!r} references missing evidence."
                    )
                elif (
                    record.competency_id != criterion.competency_id
                    or record.dimension != criterion.dimension
                ):
                    issues.append(
                        f"Finding {finding.criterion_id!r} cites evidence for "
                        "another competency dimension."
                    )
        for decision in result.review_decisions:
            if not set(decision.evidence_ids) <= evidence.keys():
                issues.append(
                    f"Review decision {decision.decision_id!r} references missing "
                    "evidence."
                )
            if (
                decision.criterion_id is not None
                and decision.criterion_id not in criteria
            ):
                issues.append(
                    f"Review decision {decision.decision_id!r} references an "
                    "unknown criterion."
                )
    return tuple(dict.fromkeys(issues))
