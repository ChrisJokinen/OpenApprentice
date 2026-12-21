"""Build attempt records from an assessment plan for CLI entry (FEATURE-020).

Evidence is written once per distinct (competency, dimension) among the
rubric criteria that cite the requirement, because the evaluator matches
evidence to a criterion by competency and dimension. Assistance is never
assumed: a record without an explicit level stays unknown.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from open_apprentice.assessment.gotest import GoTestRun
from open_apprentice.assessment.models import (
    Assessment,
    AssessmentInstance,
    EvidenceKind,
    EvidenceRecord,
    EvidenceRelationship,
    EvidenceReliability,
    EvidenceRequirement,
    VerificationRequirement,
    VerificationResult,
)
from open_apprentice.competency.models import AssistanceLevel, CompetencyDimension
from open_apprentice.environment import utc_now
from open_apprentice.errors import InvalidInputError
from open_apprentice.sandbox.runner import SandboxRun

GO_TEST_METHOD = "go test"
LEARNER_ORIGIN = "learner_cli"
LEARNER_RUN_ENVIRONMENT = "learner's machine; not sandboxed"
LEARNER_RUN_LIMITATIONS = (
    "Learner-run and not sandboxed: OpenApprentice read the go test -json "
    "output file but did not run the tests or confirm which code they tested.",
)
_RELIABILITY = {
    EvidenceKind.LEARNER_EXPLANATION: EvidenceReliability.LEARNER_EXPLANATION,
    EvidenceKind.HUMAN_OBSERVATION: EvidenceReliability.HUMAN_OBSERVATION,
    EvidenceKind.PRIOR_ASSESSMENT: EvidenceReliability.HISTORICAL,
    EvidenceKind.ASSIGNMENT_REFERENCE: EvidenceReliability.UNVERIFIED,
    EvidenceKind.OTHER: EvidenceReliability.UNVERIFIED,
}
# Records from tools or other routes; `evidence add` refuses these kinds.
TOOL_KINDS = frozenset(
    {
        EvidenceKind.TEST_RESULT,
        EvidenceKind.COMPILER_RESULT,
        EvidenceKind.STATIC_ANALYSIS_RESULT,
        EvidenceKind.RUNTIME_RESULT,
        EvidenceKind.LEARNER_EXPLANATION,
    }
)


def evidence_requirement(
    assessment: Assessment, requirement_id: str
) -> EvidenceRequirement:
    for item in assessment.plan.evidence_requirements:
        if item.requirement_id == requirement_id:
            return item
    known = ", ".join(
        item.requirement_id for item in assessment.plan.evidence_requirements
    )
    raise InvalidInputError(
        f"Unknown evidence requirement {requirement_id!r}; this assessment has: "
        f"{known}."
    )


def verification_requirement(
    assessment: Assessment, requirement_id: str
) -> VerificationRequirement:
    for item in assessment.plan.verification_requirements:
        if item.requirement_id == requirement_id:
            return item
    known = ", ".join(
        item.requirement_id for item in assessment.plan.verification_requirements
    )
    raise InvalidInputError(
        f"Unknown verification requirement {requirement_id!r}; this assessment "
        f"has: {known or 'none'}."
    )


def resolve_kind(
    requirement: EvidenceRequirement, kind: EvidenceKind | None
) -> EvidenceKind:
    accepted = requirement.accepted_kinds
    if kind is None:
        if len(accepted) != 1:
            raise InvalidInputError(
                f"Requirement {requirement.requirement_id!r} accepts "
                f"{', '.join(item.value for item in accepted)}; choose one with "
                "--kind."
            )
        return accepted[0]
    if kind not in accepted:
        raise InvalidInputError(
            f"Requirement {requirement.requirement_id!r} does not accept "
            f"{kind.value} evidence."
        )
    return kind


def evidence_records(
    assessment: Assessment,
    instance: AssessmentInstance,
    requirement: EvidenceRequirement,
    *,
    kind: EvidenceKind,
    reference: str,
    observation: str,
    assistance: AssistanceLevel | None,
    reliability: EvidenceReliability | None = None,
    verifier: str | None = None,
    verification_method: str = "not_run",
    limitations: tuple[str, ...] = (),
) -> tuple[EvidenceRecord, ...]:
    """One record per (competency, dimension) of the criteria citing the requirement."""
    targets = sorted(
        {
            (criterion.competency_id, criterion.dimension)
            for criterion in assessment.plan.rubric
            if requirement.requirement_id in criterion.evidence_requirement_ids
        },
        key=lambda item: (item[0], item[1].value),
    )
    if not targets:
        raise InvalidInputError(
            f"No rubric criterion uses requirement {requirement.requirement_id!r}, "
            "so its evidence would match nothing."
        )
    attempt = instance.current_attempt
    sequence = next_sequence(
        (item.evidence_id for item in attempt.evidence), requirement.requirement_id
    )
    observed_at = utc_now()
    # Name the competency too when the targets span more than one, so ids stay
    # unique per (competency, dimension).
    qualify = len({competency_id for competency_id, _ in targets}) > 1
    return tuple(
        EvidenceRecord(
            evidence_id=_evidence_id(
                requirement.requirement_id,
                sequence,
                dimension,
                competency_id if qualify else None,
            ),
            kind=kind,
            reference=reference,
            origin=LEARNER_ORIGIN,
            observed_at=observed_at,
            assessment_id=instance.assessment_id,
            instance_id=instance.instance_id,
            attempt_id=attempt.attempt_id,
            competency_id=competency_id,
            dimension=dimension,
            language_id=instance.language_id,
            language_version=instance.language_version,
            verifier_or_reviewer=verifier,
            verification_method=verification_method,
            assistance_level=assistance,
            reliability=reliability
            or _RELIABILITY.get(kind, EvidenceReliability.DIRECT_DEMONSTRATION),
            relationship=EvidenceRelationship.ORIGINAL,
            limitations=limitations,
            observation=observation,
        )
        for competency_id, dimension in targets
    )


def go_test_verification(
    instance: AssessmentInstance,
    requirement: VerificationRequirement,
    run: GoTestRun,
    *,
    go_version: str,
    output_reference: str,
    evidence_ids: tuple[str, ...],
) -> VerificationResult:
    sequence = next_sequence(
        (item.verification_id for item in instance.current_attempt.verifications),
        requirement.requirement_id,
    )
    return VerificationResult(
        verification_id=f"{requirement.requirement_id}-{sequence}",
        requirement_id=requirement.requirement_id,
        method=requirement.method,
        verifier_id="learner-run go test -json, read by apprentice",
        toolchain=GO_TEST_METHOD,
        toolchain_version=go_version,
        input_references=(output_reference, *run.packages),
        environment=LEARNER_RUN_ENVIRONMENT,
        status=run.status,
        diagnostics=run.diagnostics,
        occurred_at=run.occurred_at or utc_now(),
        exit_status=run.exit_status,
        timed_out=run.timed_out,
        resource_limited=False,
        reproducible=None,
        evidence_ids=evidence_ids,
        limitations=LEARNER_RUN_LIMITATIONS,
    )


def test_result_requirement(
    assessment: Assessment, requirement_id: str | None
) -> EvidenceRequirement:
    """The evidence requirement that takes test results, named or the only one."""
    if requirement_id is not None:
        requirement = evidence_requirement(assessment, requirement_id)
        if EvidenceKind.TEST_RESULT not in requirement.accepted_kinds:
            raise InvalidInputError(
                f"Requirement {requirement.requirement_id!r} does not accept "
                "test_result evidence."
            )
        return requirement
    candidates = [
        item
        for item in assessment.plan.evidence_requirements
        if EvidenceKind.TEST_RESULT in item.accepted_kinds
    ]
    if len(candidates) != 1:
        raise InvalidInputError(
            "Choose the evidence requirement for the test result with "
            "--evidence-requirement."
        )
    return candidates[0]


def version_covered(version: str, supported: tuple[str, ...]) -> bool:
    """Whether a version such as go1.27.5 is covered by go1.27 or go1.27.5.

    Only the numeric part is compared, so a prefix such as ``go`` may differ.
    """
    number = _numeric(version)
    return not supported or any(
        number == _numeric(item) or number.startswith(_numeric(item) + ".")
        for item in supported
    )


def _numeric(version: str) -> str:
    """The version from its first digit: go1.27.5 and PHP 8.3.6 become 1.27.5, 8.3.6."""
    return re.sub(r"^\D+", "", version)


def sandbox_verification(
    instance: AssessmentInstance,
    requirement: VerificationRequirement,
    run: SandboxRun,
    *,
    verifier_id: str,
    toolchain: str,
    input_references: tuple[str, ...],
    evidence_ids: tuple[str, ...],
) -> VerificationResult:
    """A run OpenApprentice performed, in the sandbox or unisolated (FEATURE-021)."""
    sequence = next_sequence(
        (item.verification_id for item in instance.current_attempt.verifications),
        requirement.requirement_id,
    )
    return VerificationResult(
        verification_id=f"{requirement.requirement_id}-{sequence}",
        requirement_id=requirement.requirement_id,
        method=requirement.method,
        verifier_id=verifier_id,
        toolchain=toolchain,
        toolchain_version=run.toolchain_version,
        input_references=input_references,
        environment=run.environment,
        status=run.status,
        diagnostics=run.diagnostics,
        occurred_at=run.occurred_at,
        exit_status=run.exit_status,
        timed_out=run.timed_out,
        resource_limited=run.resource_limited,
        reproducible=None,
        evidence_ids=evidence_ids,
        limitations=run.limitations,
        isolation=run.isolation,
    )


def next_sequence(existing_ids: Iterable[str], prefix: str) -> int:
    """The next free number for ids shaped ``<prefix>-<n>`` or ``<prefix>-<n>-…``."""
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)(?:-|$)")
    used = [
        int(match.group(1)) for value in existing_ids if (match := pattern.match(value))
    ]
    return max(used, default=0) + 1


def _evidence_id(
    requirement_id: str,
    sequence: int,
    dimension: CompetencyDimension,
    competency_id: str | None,
) -> str:
    target = f"{competency_id}-{dimension.value}" if competency_id else dimension.value
    return f"{requirement_id}-{sequence}-{target}"
