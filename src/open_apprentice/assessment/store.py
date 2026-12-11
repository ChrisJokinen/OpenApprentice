"""Private local assessment definitions, attempts, and history."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import cast
from uuid import uuid4

from open_apprentice.assessment.evaluation import (
    append_review_decision,
    evaluate_attempt,
)
from open_apprentice.assessment.models import (
    Assessment,
    AssessmentAttempt,
    AssessmentInstance,
    AssessmentLifecycle,
    AssistanceEvent,
    AttemptStatus,
    CriterionFinding,
    EvidenceConflict,
    EvidenceRecord,
    InstanceStatus,
    ReviewDecision,
    VerificationResult,
    assessment_from_dict,
    instance_from_dict,
)
from open_apprentice.assessment.planning import (
    validate_assessment,
    validate_instance,
)
from open_apprentice.competency.models import StudentCompetencyProfile
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
    load_json,
    safe_child,
    utc_now,
    validate_document,
)
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.local import mutation_lock


class LocalAssessmentStore:
    """Keep definitions and learner attempts in private local JSON files."""

    def __init__(self, environment: LocalEnvironment) -> None:
        self.environment = environment
        self.root = safe_child(environment.control, "assessments")
        self.definitions = safe_child(self.root, "definitions")
        self.instances = safe_child(self.root, "instances")
        self.lock_path = safe_child(environment.control, "tmp", "mutations.lock")

    def list_assessments(self) -> tuple[Assessment, ...]:
        if not self.definitions.exists():
            return ()
        results: list[Assessment] = []
        for directory in sorted(self.definitions.iterdir()):
            if directory.is_symlink() or not directory.is_dir():
                raise InvalidInputError(
                    f"Unsafe assessment definition entry: {directory}"
                )
            for path in sorted(directory.glob("*.json")):
                if path.is_symlink():
                    raise InvalidInputError(f"Unsafe assessment definition: {path}")
                results.append(self._load_assessment(path))
        return tuple(results)

    def get_assessment(self, assessment_id: str, version: str) -> Assessment:
        path = self._assessment_path(assessment_id, version)
        if not path.is_file() or path.is_symlink():
            raise InvalidInputError(
                f"Assessment {assessment_id!r} version {version!r} was not found."
            )
        return self._load_assessment(path)

    def has_assessment(self, assessment_id: str, version: str) -> bool:
        """Whether this exact version is saved, without loading any definition."""
        path = self._assessment_path(assessment_id, version)
        return path.exists() or path.is_symlink()

    def save_assessment(self, assessment: Assessment) -> None:
        """Create a definition without replacing an earlier version."""
        if assessment.lifecycle == AssessmentLifecycle.AVAILABLE:
            raise InvalidInputError(
                "Save assessment definitions as drafts; publish after validation."
            )
        self._validate_definition_document(assessment)
        path = self._assessment_path(assessment.assessment_id, assessment.version)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with mutation_lock(self.lock_path):
            atomic_write(
                path,
                json.dumps(assessment.to_dict(), indent=2, ensure_ascii=False) + "\n",
                overwrite=False,
            )

    def validate_assessment(
        self,
        assessment_id: str,
        version: str,
        profile: StudentCompetencyProfile | None = None,
    ) -> tuple[str, ...]:
        return validate_assessment(self.get_assessment(assessment_id, version), profile)

    def publish_assessment(
        self,
        assessment_id: str,
        version: str,
        profile: StudentCompetencyProfile,
    ) -> Assessment:
        """Publish only a complete definition with valid competency references."""
        with mutation_lock(self.lock_path):
            assessment = self.get_assessment(assessment_id, version)
            if assessment.lifecycle != AssessmentLifecycle.DRAFT:
                raise InvalidInputError(
                    "Only a draft assessment can be published. Definitions marked "
                    "review_required need an explicit template-review workflow, "
                    "which is not implemented."
                )
            issues = validate_assessment(assessment, profile)
            if issues:
                raise InvalidInputError(
                    "Assessment validation failed: " + " ".join(issues)
                )
            published = replace(assessment, lifecycle=AssessmentLifecycle.AVAILABLE)
            self._write_assessment(published)
            return published

    def start(
        self,
        assessment_id: str,
        version: str,
        profile: StudentCompetencyProfile,
        *,
        environment_description: str,
        language_version: str | None = None,
    ) -> AssessmentInstance:
        assessment = self.get_assessment(assessment_id, version)
        if assessment.lifecycle != AssessmentLifecycle.AVAILABLE:
            raise InvalidInputError("Only available assessments can be started.")
        issues = validate_assessment(assessment, profile)
        if issues:
            raise InvalidInputError("Assessment validation failed: " + " ".join(issues))
        selected_version = language_version or (
            assessment.language_versions[0]
            if len(assessment.language_versions) == 1
            else None
        )
        if (
            assessment.language_versions
            and selected_version not in assessment.language_versions
        ):
            raise InvalidInputError(
                "Select a language version supported by this assessment."
            )
        now = utc_now()
        instance = AssessmentInstance(
            instance_id=f"assessment-instance-{uuid4()}",
            assessment_id=assessment_id,
            assessment_version=version,
            learner_reference=profile.student_id,
            language_id=assessment.language_id,
            language_version=selected_version,
            environment=environment_description,
            status=InstanceStatus.IN_PROGRESS,
            started_at=now,
            completed_at=None,
            attempts=(
                AssessmentAttempt(
                    attempt_id=f"assessment-attempt-{uuid4()}",
                    number=1,
                    started_at=now,
                    status=AttemptStatus.IN_PROGRESS,
                ),
            ),
        )
        path = self._instance_path(instance.instance_id)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with mutation_lock(self.lock_path):
            atomic_write(
                path,
                json.dumps(instance.to_dict(), indent=2, ensure_ascii=False) + "\n",
                overwrite=False,
            )
        return instance

    def list_instances(self) -> tuple[AssessmentInstance, ...]:
        if not self.instances.exists():
            return ()
        results: list[AssessmentInstance] = []
        for path in sorted(self.instances.glob("*.json")):
            if path.is_symlink():
                raise InvalidInputError(f"Unsafe assessment instance: {path}")
            results.append(self._load_instance(path))
        return tuple(results)

    def get_instance(self, instance_id: str) -> AssessmentInstance:
        path = self._instance_path(instance_id)
        if not path.is_file() or path.is_symlink():
            raise InvalidInputError(
                f"Assessment instance {instance_id!r} was not found."
            )
        return self._load_instance(path)

    def add_deliverable(
        self, instance_id: str, name: str, reference: str
    ) -> AssessmentInstance:
        _require_text(name, "deliverable name")
        _require_text(reference, "deliverable reference")

        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            existing = dict(instance.current_attempt.deliverables)
            if name in existing:
                raise InvalidInputError(
                    f"Deliverable {name!r} is already recorded for this attempt."
                )
            attempt = replace(
                instance.current_attempt,
                deliverables=(
                    *instance.current_attempt.deliverables,
                    (name, reference),
                ),
            )
            return _replace_current_attempt(instance, attempt)

        return self._mutate_instance(instance_id, update)

    def add_evidence(
        self, instance_id: str, evidence: EvidenceRecord
    ) -> AssessmentInstance:
        return self.add_evidence_records(instance_id, (evidence,))

    def add_evidence_records(
        self, instance_id: str, records: tuple[EvidenceRecord, ...]
    ) -> AssessmentInstance:
        """Append evidence records in one write: all are saved or none."""

        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            existing = {item.evidence_id for item in instance.current_attempt.evidence}
            for evidence in records:
                if (
                    evidence.assessment_id != instance.assessment_id
                    or evidence.instance_id != instance.instance_id
                    or evidence.attempt_id != instance.current_attempt.attempt_id
                ):
                    raise InvalidInputError(
                        "Evidence references a different assessment attempt."
                    )
                if evidence.evidence_id in existing:
                    raise InvalidInputError(
                        f"Evidence {evidence.evidence_id!r} already exists."
                    )
                existing.add(evidence.evidence_id)
            attempt = replace(
                instance.current_attempt,
                evidence=(*instance.current_attempt.evidence, *records),
            )
            return _replace_current_attempt(instance, attempt)

        return self._mutate_instance(instance_id, update)

    def record_conflict(
        self, instance_id: str, conflict: EvidenceConflict
    ) -> AssessmentInstance:
        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            evidence_ids = {
                item.evidence_id for item in instance.current_attempt.evidence
            }
            if not set(conflict.evidence_ids) <= evidence_ids:
                raise InvalidInputError("Conflict references missing evidence.")
            if conflict.conflict_id in {
                item.conflict_id for item in instance.current_attempt.conflicts
            }:
                raise InvalidInputError(
                    f"Conflict {conflict.conflict_id!r} already exists."
                )
            attempt = replace(
                instance.current_attempt,
                conflicts=(*instance.current_attempt.conflicts, conflict),
            )
            return _replace_current_attempt(instance, attempt)

        return self._mutate_instance(instance_id, update)

    def record_verification(
        self, instance_id: str, result: VerificationResult
    ) -> AssessmentInstance:
        assessment = self.get_assessment_for_instance(instance_id)
        requirements = {
            item.requirement_id: item
            for item in assessment.plan.verification_requirements
        }

        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            requirement = requirements.get(result.requirement_id)
            if requirement is None:
                raise InvalidInputError(
                    f"Unknown verification requirement {result.requirement_id!r}."
                )
            if requirement.method != result.method:
                raise InvalidInputError(
                    "Verification method does not match the assessment plan."
                )
            evidence_ids = {
                item.evidence_id for item in instance.current_attempt.evidence
            }
            if not set(result.evidence_ids) <= evidence_ids:
                raise InvalidInputError(
                    "Verification result references missing evidence."
                )
            if result.verification_id in {
                item.verification_id for item in instance.current_attempt.verifications
            }:
                raise InvalidInputError("Verification result ID already exists.")
            attempt = replace(
                instance.current_attempt,
                verifications=(*instance.current_attempt.verifications, result),
            )
            updated = _replace_current_attempt(instance, attempt)
            required_ids = {
                item.requirement_id
                for item in assessment.plan.verification_requirements
                if item.required
            }
            seen = {item.requirement_id for item in attempt.verifications}
            if (
                required_ids
                and required_ids <= seen
                and instance.status
                in {
                    InstanceStatus.SUBMITTED,
                    InstanceStatus.VERIFICATION_PENDING,
                    InstanceStatus.VERIFICATION_COMPLETE,
                }
            ):
                updated = replace(updated, status=InstanceStatus.VERIFICATION_COMPLETE)
            return updated

        return self._mutate_instance(instance_id, update)

    def record_assistance(
        self, instance_id: str, event: AssistanceEvent
    ) -> AssessmentInstance:
        assessment = self.get_assessment_for_instance(instance_id)
        tasks = {item.task_id: item for item in assessment.plan.tasks}
        criteria = {item.criterion_id for item in assessment.plan.rubric}

        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            if event.task_id is not None and event.task_id not in tasks:
                raise InvalidInputError(f"Unknown assessment task {event.task_id!r}.")
            if event.criterion_id is not None and event.criterion_id not in criteria:
                raise InvalidInputError(
                    f"Unknown assessment criterion {event.criterion_id!r}."
                )
            if event.task_id and event.level is not None:
                permitted = tasks[event.task_id].permitted_assistance
                if event.level not in permitted:
                    raise InvalidInputError(
                        f"Assistance {event.level.value} is not permitted for "
                        f"task {event.task_id!r}."
                    )
            if event.event_id in {
                item.event_id for item in instance.current_attempt.assistance_history
            }:
                raise InvalidInputError("Assistance event ID already exists.")
            attempt = replace(
                instance.current_attempt,
                assistance_history=(
                    *instance.current_attempt.assistance_history,
                    event,
                ),
            )
            return _replace_current_attempt(instance, attempt)

        return self._mutate_instance(instance_id, update)

    def record_explanation(
        self, instance_id: str, reference: str, explanation: str
    ) -> AssessmentInstance:
        _require_text(reference, "explanation reference")
        _require_text(explanation, "learner explanation")

        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            attempt = replace(
                instance.current_attempt,
                learner_explanations=(
                    *instance.current_attempt.learner_explanations,
                    (reference, explanation),
                ),
            )
            return _replace_current_attempt(instance, attempt)

        return self._mutate_instance(instance_id, update)

    def submit(self, instance_id: str) -> AssessmentInstance:
        assessment = self.get_assessment_for_instance(instance_id)

        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            if instance.current_attempt.status != AttemptStatus.IN_PROGRESS:
                raise InvalidInputError("Only an in-progress attempt can be submitted.")
            if not instance.current_attempt.deliverables:
                raise InvalidInputError(
                    "Record deliverable references before submitting the attempt."
                )
            required_verifications = {
                item.requirement_id
                for item in assessment.plan.verification_requirements
                if item.required
            }
            recorded_verifications = {
                item.requirement_id for item in instance.current_attempt.verifications
            }
            if not required_verifications:
                status = InstanceStatus.SUBMITTED
            elif required_verifications <= recorded_verifications:
                status = InstanceStatus.VERIFICATION_COMPLETE
            else:
                status = InstanceStatus.VERIFICATION_PENDING
            attempt = replace(
                instance.current_attempt,
                status=AttemptStatus.SUBMITTED,
                submitted_at=utc_now(),
            )
            return replace(
                _replace_current_attempt(instance, attempt),
                status=status,
            )

        return self._mutate_instance(instance_id, update)

    def evaluate(
        self,
        instance_id: str,
        findings: tuple[CriterionFinding, ...],
        *,
        decided_by: str = "deterministic_assessor",
    ) -> AssessmentInstance:
        from open_apprentice.assessment.models import AssessmentOutcome

        assessment = self.get_assessment_for_instance(instance_id)
        initial = self.get_instance(instance_id)
        result = evaluate_attempt(assessment, initial, findings, decided_by=decided_by)

        def update(instance: AssessmentInstance) -> AssessmentInstance:
            if instance.status not in {
                InstanceStatus.SUBMITTED,
                InstanceStatus.VERIFICATION_COMPLETE,
            }:
                raise InvalidInputError(
                    "Assessment evaluation requires submitted work and completed "
                    "required verifications."
                )
            if instance.current_attempt.attempt_id != result.attempt_id:
                raise InvalidInputError("Assessment attempt changed during evaluation.")
            if instance.current_attempt.result is not None:
                raise InvalidInputError(
                    "This attempt already has an assessment result; use a retake."
                )
            attempt = replace(
                instance.current_attempt,
                status=AttemptStatus.COMPLETED
                if result.outcome
                not in {
                    AssessmentOutcome.ADDITIONAL_EVIDENCE_REQUIRED,
                    AssessmentOutcome.REQUIRES_HUMAN_REVIEW,
                }
                else AttemptStatus.SUBMITTED,
                result=result,
            )
            status = (
                InstanceStatus.AWAITING_REVIEW
                if result.outcome == AssessmentOutcome.REQUIRES_HUMAN_REVIEW
                else InstanceStatus.ADDITIONAL_EVIDENCE_REQUIRED
                if result.outcome == AssessmentOutcome.ADDITIONAL_EVIDENCE_REQUIRED
                else InstanceStatus.COMPLETED
            )
            return replace(
                _replace_current_attempt(instance, attempt),
                status=status,
                completed_at=(
                    utc_now()
                    if status == InstanceStatus.COMPLETED
                    else instance.completed_at
                ),
            )

        return self._mutate_instance(instance_id, update)

    def append_review_decision(
        self, instance_id: str, decision: ReviewDecision
    ) -> AssessmentInstance:
        from open_apprentice.assessment.models import AssessmentOutcome

        def update(instance: AssessmentInstance) -> AssessmentInstance:
            result = instance.current_attempt.result
            if result is None:
                raise InvalidInputError("No assessment result is available for review.")
            updated_result = append_review_decision(
                result,
                decision,
                evidence_ids=frozenset(
                    item.evidence_id for item in instance.current_attempt.evidence
                ),
            )
            attempt = replace(instance.current_attempt, result=updated_result)
            updated = _replace_current_attempt(instance, attempt)
            if decision.final_outcome is not None:
                attempt = replace(attempt, status=AttemptStatus.COMPLETED)
                updated = _replace_current_attempt(instance, attempt)
                return replace(
                    updated,
                    status=(
                        InstanceStatus.ADDITIONAL_EVIDENCE_REQUIRED
                        if decision.final_outcome
                        == AssessmentOutcome.ADDITIONAL_EVIDENCE_REQUIRED
                        else InstanceStatus.COMPLETED
                    ),
                    completed_at=utc_now(),
                )
            return updated

        return self._mutate_instance(instance_id, update)

    def get_assessment_for_instance(self, instance_id: str) -> Assessment:
        instance = self.get_instance(instance_id)
        return self.get_assessment(instance.assessment_id, instance.assessment_version)

    def retake(self, instance_id: str) -> AssessmentInstance:
        def update(instance: AssessmentInstance) -> AssessmentInstance:
            if instance.status not in {
                InstanceStatus.COMPLETED,
                InstanceStatus.ADDITIONAL_EVIDENCE_REQUIRED,
                InstanceStatus.AWAITING_REVIEW,
            }:
                raise InvalidInputError(
                    "A retake is available only after an attempt is submitted."
                )
            now = utc_now()
            attempt = AssessmentAttempt(
                attempt_id=f"assessment-attempt-{uuid4()}",
                number=len(instance.attempts) + 1,
                started_at=now,
                status=AttemptStatus.IN_PROGRESS,
            )
            return replace(
                instance,
                status=InstanceStatus.IN_PROGRESS,
                completed_at=None,
                attempts=(*instance.attempts, attempt),
            )

        return self._mutate_instance(instance_id, update)

    def cancel(self, instance_id: str) -> AssessmentInstance:
        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            attempt = replace(instance.current_attempt, status=AttemptStatus.ABANDONED)
            return replace(
                _replace_current_attempt(instance, attempt),
                status=InstanceStatus.CANCELLED,
                completed_at=utc_now(),
            )

        return self._mutate_instance(instance_id, update)

    def abandon(self, instance_id: str) -> AssessmentInstance:
        def update(instance: AssessmentInstance) -> AssessmentInstance:
            self._require_active(instance)
            attempt = replace(instance.current_attempt, status=AttemptStatus.ABANDONED)
            return replace(
                _replace_current_attempt(instance, attempt),
                status=InstanceStatus.ABANDONED,
                completed_at=utc_now(),
            )

        return self._mutate_instance(instance_id, update)

    def export_instance(self, instance_id: str, destination: Path) -> None:
        instance = self.get_instance(instance_id)
        atomic_write(
            destination,
            json.dumps(instance.to_dict(), indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )

    def delete_instance(self, instance_id: str, *, confirmed: bool) -> None:
        if not confirmed:
            raise InvalidInputError(
                "Assessment deletion requires explicit confirmation."
            )
        path = self._instance_path(instance_id)
        with mutation_lock(self.lock_path):
            if not path.exists():
                raise InvalidInputError(
                    f"Assessment instance {instance_id!r} was not found."
                )
            if path.is_symlink():
                raise InvalidInputError(
                    "Refusing to delete a symbolic-link assessment."
                )
            path.unlink()

    def _validate_definition_document(self, assessment: Assessment) -> None:
        validate_document(assessment.to_dict(), "assessment_definition")

    def _write_assessment(self, assessment: Assessment) -> None:
        self._validate_definition_document(assessment)
        atomic_write(
            self._assessment_path(assessment.assessment_id, assessment.version),
            json.dumps(assessment.to_dict(), indent=2, ensure_ascii=False) + "\n",
        )

    def _load_assessment(self, path: Path) -> Assessment:
        raw = load_json(path, "assessment_definition")
        try:
            return assessment_from_dict(cast(dict[str, object], raw))
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError(
                f"Invalid assessment definition {path.name}."
            ) from exc

    def _load_instance(self, path: Path) -> AssessmentInstance:
        raw = load_json(path, "assessment_instance")
        try:
            instance = instance_from_dict(cast(dict[str, object], raw))
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError(
                f"Invalid assessment instance {path.name}."
            ) from exc
        assessment = self.get_assessment(
            instance.assessment_id, instance.assessment_version
        )
        issues = validate_instance(assessment, instance)
        if issues:
            raise ConfigurationError(
                f"Invalid assessment instance {path.name}: " + " ".join(issues)
            )
        return instance

    def _write_instance(self, instance: AssessmentInstance) -> None:
        validate_document(instance.to_dict(), "assessment_instance")
        assessment = self.get_assessment(
            instance.assessment_id, instance.assessment_version
        )
        issues = validate_instance(assessment, instance)
        if issues:
            raise InvalidInputError("Invalid assessment instance: " + " ".join(issues))
        atomic_write(
            self._instance_path(instance.instance_id),
            json.dumps(instance.to_dict(), indent=2, ensure_ascii=False) + "\n",
        )

    def _mutate_instance(
        self,
        instance_id: str,
        update: Callable[[AssessmentInstance], AssessmentInstance],
    ) -> AssessmentInstance:
        with mutation_lock(self.lock_path):
            current = self.get_instance(instance_id)
            updated = update(current)
            self._write_instance(updated)
            return updated

    @staticmethod
    def _require_active(instance: AssessmentInstance) -> None:
        if instance.status not in {
            InstanceStatus.IN_PROGRESS,
            InstanceStatus.SUBMITTED,
            InstanceStatus.VERIFICATION_PENDING,
            InstanceStatus.VERIFICATION_COMPLETE,
        }:
            raise InvalidInputError(
                f"Assessment instance is {instance.status.value}, not active."
            )

    def _assessment_path(self, assessment_id: str, version: str) -> Path:
        _validate_path_component(assessment_id)
        _validate_path_component(version)
        return safe_child(self.definitions, assessment_id, f"{version}.json")

    def _instance_path(self, instance_id: str) -> Path:
        _validate_path_component(instance_id)
        return safe_child(self.instances, f"{instance_id}.json")


def _replace_current_attempt(
    instance: AssessmentInstance, attempt: AssessmentAttempt
) -> AssessmentInstance:
    return replace(instance, attempts=(*instance.attempts[:-1], attempt))


def _validate_path_component(value: str) -> None:
    if not value or value in {".", ".."} or "/" in value or "\\" in value:
        raise InvalidInputError("Invalid assessment storage identifier.")


def _require_text(value: str, name: str) -> None:
    if not value.strip():
        raise InvalidInputError(f"{name} must not be empty.")
