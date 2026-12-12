"""Private local storage and lifecycle operations for assignments and attempts."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from open_apprentice.assignments.models import (
    ASSIGNMENT_SCHEMA_VERSION,
    Assignment,
    AssignmentAttempt,
    AssignmentEvidence,
    AssignmentInstance,
    AssignmentStatus,
    AttemptStatus,
    EventType,
    InstanceStatus,
    InteractionEvent,
    new_event,
)
from open_apprentice.competency.models import AssistanceLevel
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
    safe_child,
    utc_now,
)
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.local import mutation_lock


class LocalAssignmentStore:
    """Keep assignment definitions, attempts, and evidence references locally."""

    def __init__(self, environment: LocalEnvironment) -> None:
        self.environment = environment
        self.root = safe_child(environment.control, "assignments")
        self.definitions = safe_child(self.root, "definitions")
        self.instances = safe_child(self.root, "instances")
        self.lock_path = safe_child(environment.control, "tmp", "mutations.lock")

    def list_assignments(self) -> tuple[Assignment, ...]:
        if not self.definitions.exists():
            return ()
        results: list[Assignment] = []
        for assignment_directory in sorted(self.definitions.iterdir()):
            if assignment_directory.is_symlink() or not assignment_directory.is_dir():
                raise InvalidInputError(
                    f"Unsafe assignment definition entry: {assignment_directory}"
                )
            for path in sorted(assignment_directory.glob("*.json")):
                if path.is_symlink():
                    raise InvalidInputError(f"Unsafe assignment definition: {path}")
                results.append(self._load_assignment(path))
        return tuple(results)

    def get_assignment(self, assignment_id: str, version: str) -> Assignment:
        path = self._assignment_path(assignment_id, version)
        if not path.is_file() or path.is_symlink():
            raise InvalidInputError(
                f"Assignment {assignment_id!r} version {version!r} was not found."
            )
        return self._load_assignment(path)

    def save_assignment(self, assignment: Assignment) -> None:
        if assignment.schema_version != ASSIGNMENT_SCHEMA_VERSION:
            raise InvalidInputError("Unsupported assignment schema version.")
        path = self._assignment_path(assignment.assignment_id, assignment.version)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with mutation_lock(self.lock_path):
            atomic_write(
                path,
                json.dumps(assignment.to_dict(), indent=2, ensure_ascii=False) + "\n",
                overwrite=False,
            )

    def approve_assignment(self, assignment_id: str, version: str) -> Assignment:
        with mutation_lock(self.lock_path):
            assignment = self.get_assignment(assignment_id, version)
            if assignment.status != AssignmentStatus.DRAFT:
                raise InvalidInputError("Only draft assignments can be approved.")
            approved = replace(assignment, status=AssignmentStatus.APPROVED)
            self._write_assignment(approved)
            return approved

    def start(
        self,
        assignment_id: str,
        version: str,
        student_id: str,
        workspace_reference: str | None = None,
    ) -> AssignmentInstance:
        assignment = self.get_assignment(assignment_id, version)
        if assignment.status != AssignmentStatus.APPROVED:
            raise InvalidInputError(
                "Only explicitly approved assignments can be started."
            )
        now = utc_now()
        instance = AssignmentInstance(
            instance_id=f"instance-{uuid4()}",
            assignment_id=assignment_id,
            assignment_version=version,
            student_id=student_id,
            started_at=now,
            status=InstanceStatus.IN_PROGRESS,
            workspace_reference=workspace_reference,
            attempts=(
                AssignmentAttempt(
                    attempt_id=f"attempt-{uuid4()}",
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

    def list_instances(self) -> tuple[AssignmentInstance, ...]:
        if not self.instances.exists():
            return ()
        values: list[AssignmentInstance] = []
        for path in sorted(self.instances.glob("*.json")):
            if path.is_symlink():
                raise InvalidInputError(f"Unsafe assignment instance: {path}")
            values.append(self._load_instance(path))
        return tuple(values)

    def get_instance(self, instance_id: str) -> AssignmentInstance:
        path = self._instance_path(instance_id)
        if not path.is_file() or path.is_symlink():
            raise InvalidInputError(
                f"Assignment instance {instance_id!r} was not found."
            )
        return self._load_instance(path)

    def add_event(
        self,
        instance_id: str,
        event_type: EventType,
        *,
        detail: str | None = None,
    ) -> AssignmentInstance:
        event = new_event(event_type, detail=detail, occurred_at=utc_now())

        def update(instance: AssignmentInstance) -> AssignmentInstance:
            self._require_active(instance)
            attempt = replace(
                instance.current_attempt,
                events=(*instance.current_attempt.events, event),
            )
            return _replace_current_attempt(instance, attempt)

        return self._mutate_instance(instance_id, update)

    def provide_next_hint(self, instance_id: str) -> tuple[str, AssistanceLevel]:
        with mutation_lock(self.lock_path):
            instance = self.get_instance(instance_id)
            self._require_active(instance)
            assignment = self.get_assignment(
                instance.assignment_id, instance.assignment_version
            )
            previous_level = max(
                (
                    int(event.assistance_level[1])
                    for event in instance.current_attempt.events
                    if event.assistance_level is not None
                ),
                default=0,
            )
            next_hint = next(
                (
                    hint
                    for hint in assignment.hints
                    if int(hint.level[1]) > previous_level
                ),
                None,
            )
            if next_hint is None:
                raise InvalidInputError(
                    "No further staged hint is available. You can ask for a "
                    "conceptual explanation or continue independently."
                )
            now = utc_now()
            events = (
                *instance.current_attempt.events,
                new_event(EventType.HINT_REQUESTED, occurred_at=now),
                new_event(
                    EventType.HINT_PROVIDED,
                    detail=next_hint.content,
                    assistance_level=next_hint.level,
                    assistance_source=(
                        "documentation"
                        if next_hint.level == AssistanceLevel.A1
                        else "instructor"
                    ),
                    occurred_at=now,
                ),
                new_event(
                    EventType.ASSISTANCE_RECORDED,
                    detail="Progressive assignment hint",
                    assistance_level=next_hint.level,
                    assistance_source=(
                        "documentation"
                        if next_hint.level == AssistanceLevel.A1
                        else "instructor"
                    ),
                    occurred_at=now,
                ),
            )
            attempt = replace(instance.current_attempt, events=events)
            updated = _replace_current_attempt(instance, attempt)
            self._write_instance(updated)
            return next_hint.content, next_hint.level

    def record_assistance(
        self,
        instance_id: str,
        level: AssistanceLevel,
        source: str,
        detail: str,
        *,
        ai_generated_code: bool = False,
        ai_modified_code: bool = False,
        learner_implemented_independently: bool | None = None,
    ) -> AssignmentInstance:
        event = new_event(
            EventType.ASSISTANCE_RECORDED,
            detail=detail,
            assistance_level=level,
            assistance_source=source,
            ai_generated_code=ai_generated_code,
            ai_modified_code=ai_modified_code,
            learner_implemented_independently=learner_implemented_independently,
            occurred_at=utc_now(),
        )

        def update(instance: AssignmentInstance) -> AssignmentInstance:
            self._require_active(instance)
            attempt = replace(
                instance.current_attempt,
                events=(*instance.current_attempt.events, event),
            )
            return _replace_current_attempt(instance, attempt)

        return self._mutate_instance(instance_id, update)

    def record_ai_guidance(
        self,
        instance_id: str,
        question: str,
        guidance: str,
        level: AssistanceLevel,
        *,
        agent: str,
        expected_attempt_id: str,
        expected_replies: int,
    ) -> AssignmentInstance:
        """Record a learner question and an AI reply as AI-provided assistance.

        The level is chosen by the caller, never by the AI (Q-038), from the
        attempt as it was when the question was sent. The reply is refused if
        that attempt was replaced or got another AI reply meanwhile, since
        the level would then be wrong or the reply would land on a new
        attempt.
        """
        now = utc_now()
        events = (
            new_event(EventType.QUESTION, detail=question, occurred_at=now),
            new_event(
                EventType.HINT_PROVIDED,
                detail=guidance,
                assistance_level=level,
                assistance_source="ai_provider",
                occurred_at=now,
            ),
            new_event(
                EventType.ASSISTANCE_RECORDED,
                detail=f"AI guidance from {agent}",
                assistance_level=level,
                assistance_source="ai_provider",
                occurred_at=now,
            ),
        )

        def update(instance: AssignmentInstance) -> AssignmentInstance:
            self._require_active(instance)
            current = instance.current_attempt
            if (
                current.attempt_id != expected_attempt_id
                or current.ai_guidance_count != expected_replies
            ):
                raise InvalidInputError(
                    "The attempt changed while the AI was answering, so the reply "
                    "was not recorded. Ask again."
                )
            attempt = replace(
                current,
                events=(*current.events, *events),
            )
            return _replace_current_attempt(instance, attempt)

        return self._mutate_instance(instance_id, update)

    def submit(self, instance_id: str, work_reference: str) -> AssignmentInstance:
        if not work_reference.strip():
            raise InvalidInputError("A submitted work reference is required.")

        def update(instance: AssignmentInstance) -> AssignmentInstance:
            self._require_active(instance)
            now = utc_now()
            attempt = replace(
                instance.current_attempt,
                status=AttemptStatus.SUBMITTED,
                submitted_work_reference=work_reference,
                events=(
                    *instance.current_attempt.events,
                    new_event(
                        EventType.WORK_SUBMITTED,
                        detail=work_reference,
                        occurred_at=now,
                    ),
                ),
            )
            return replace(
                _replace_current_attempt(instance, attempt),
                status=InstanceStatus.SUBMITTED,
            )

        return self._mutate_instance(instance_id, update)

    def complete(self, instance_id: str) -> AssignmentInstance:
        def update(instance: AssignmentInstance) -> AssignmentInstance:
            if instance.status != InstanceStatus.SUBMITTED:
                raise InvalidInputError(
                    "Only a submitted attempt can be marked complete. Completion "
                    "records learner workflow state; it does not verify work or "
                    "award competency."
                )
            assignment = self.get_assignment(
                instance.assignment_id, instance.assignment_version
            )
            attempt = instance.current_attempt
            assert attempt.submitted_work_reference is not None
            assistance_level = _highest_assistance(attempt.events)
            evidence = tuple(
                AssignmentEvidence(
                    evidence_id=f"evidence-{uuid4()}",
                    source="learner_submission",
                    source_reference=attempt.submitted_work_reference,
                    observed_at=utc_now(),
                    competency_id=competency_id,
                    objective_id=objective_id,
                    language_id=assignment.language_id,
                    language_version=assignment.language_version,
                    verification_method="none",
                    independently_verified=False,
                    assistance_level=assistance_level,
                    limitations=(
                        "Learner-reported completion only; no code execution, "
                        "deterministic verification, or competency evaluation "
                        "was performed.",
                    ),
                )
                for objective_id in assignment.objective_ids
                for competency_id in assignment.competency_ids
            )
            now = utc_now()
            completed_attempt = replace(
                attempt,
                status=AttemptStatus.COMPLETED,
                completed_at=now,
                evidence=(*attempt.evidence, *evidence),
                events=(
                    *attempt.events,
                    new_event(EventType.COMPLETED, occurred_at=now),
                ),
            )
            return replace(
                _replace_current_attempt(instance, completed_attempt),
                status=InstanceStatus.COMPLETED,
                completed_at=now,
            )

        return self._mutate_instance(instance_id, update)

    def pause(self, instance_id: str) -> AssignmentInstance:
        def update(instance: AssignmentInstance) -> AssignmentInstance:
            self._require_active(instance)
            attempt = replace(
                instance.current_attempt,
                events=(
                    *instance.current_attempt.events,
                    new_event(EventType.PAUSED, occurred_at=utc_now()),
                ),
            )
            return replace(
                _replace_current_attempt(instance, attempt),
                status=InstanceStatus.PAUSED,
            )

        return self._mutate_instance(instance_id, update)

    def resume(self, instance_id: str) -> AssignmentInstance:
        def update(instance: AssignmentInstance) -> AssignmentInstance:
            if instance.status != InstanceStatus.PAUSED:
                raise InvalidInputError("Only a paused assignment can be resumed.")
            attempt = replace(
                instance.current_attempt,
                events=(
                    *instance.current_attempt.events,
                    new_event(EventType.RESUMED, occurred_at=utc_now()),
                ),
            )
            return replace(
                _replace_current_attempt(instance, attempt),
                status=InstanceStatus.IN_PROGRESS,
            )

        return self._mutate_instance(instance_id, update)

    def retry(self, instance_id: str) -> AssignmentInstance:
        def update(instance: AssignmentInstance) -> AssignmentInstance:
            if instance.status not in {
                InstanceStatus.SUBMITTED,
                InstanceStatus.COMPLETED,
                InstanceStatus.ABANDONED,
            }:
                raise InvalidInputError(
                    "Retry requires a submitted, completed, or abandoned attempt."
                )
            now = utc_now()
            previous = instance.current_attempt
            if previous.status in {AttemptStatus.IN_PROGRESS, AttemptStatus.SUBMITTED}:
                previous = replace(previous, status=AttemptStatus.ABANDONED)
            new_attempt = AssignmentAttempt(
                attempt_id=f"attempt-{uuid4()}",
                number=len(instance.attempts) + 1,
                started_at=now,
                status=AttemptStatus.IN_PROGRESS,
            )
            return replace(
                instance,
                status=InstanceStatus.IN_PROGRESS,
                completed_at=None,
                attempts=(*instance.attempts[:-1], previous, new_attempt),
            )

        return self._mutate_instance(instance_id, update)

    def abandon(self, instance_id: str) -> AssignmentInstance:
        def update(instance: AssignmentInstance) -> AssignmentInstance:
            if instance.status not in {
                InstanceStatus.IN_PROGRESS,
                InstanceStatus.PAUSED,
            }:
                raise InvalidInputError(
                    "Only an in-progress or paused assignment can be abandoned."
                )
            attempt = replace(
                instance.current_attempt,
                status=AttemptStatus.ABANDONED,
                events=(
                    *instance.current_attempt.events,
                    new_event(EventType.ABANDONED, occurred_at=utc_now()),
                ),
            )
            return replace(
                _replace_current_attempt(instance, attempt),
                status=InstanceStatus.ABANDONED,
            )

        return self._mutate_instance(instance_id, update)

    def _mutate_instance(
        self,
        instance_id: str,
        transform: Callable[[AssignmentInstance], AssignmentInstance],
    ) -> AssignmentInstance:
        with mutation_lock(self.lock_path):
            updated = transform(self.get_instance(instance_id))
            self._write_instance(updated)
            return updated

    def require_active(self, instance: AssignmentInstance) -> None:
        """Refuse unless the instance and its current attempt are in progress."""
        self._require_active(instance)

    def _require_active(self, instance: AssignmentInstance) -> None:
        if instance.status != InstanceStatus.IN_PROGRESS:
            raise InvalidInputError(
                f"Assignment instance is {instance.status.value}, not in progress."
            )
        if instance.current_attempt.status != AttemptStatus.IN_PROGRESS:
            raise InvalidInputError("The current assignment attempt is not active.")

    def _assignment_path(self, assignment_id: str, version: str) -> Path:
        return safe_child(self.definitions, assignment_id, f"{version}.json")

    def _instance_path(self, instance_id: str) -> Path:
        if not instance_id or any(
            character not in "abcdefghijklmnopqrstuvwxyz"
            "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
            for character in instance_id
        ):
            raise InvalidInputError("Invalid assignment instance identifier.")
        return safe_child(self.instances, f"{instance_id}.json")

    def _load_assignment(self, path: Path) -> Assignment:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConfigurationError(
                f"Could not read assignment definition {path}: {exc}"
            ) from exc
        if not isinstance(raw, dict):
            raise InvalidInputError(f"Invalid assignment document: {path}")
        try:
            return Assignment.from_dict(raw)
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError(
                f"Invalid assignment definition {path}: {exc}"
            ) from exc

    def _load_instance(self, path: Path) -> AssignmentInstance:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConfigurationError(
                f"Could not read assignment instance {path}: {exc}"
            ) from exc
        if not isinstance(raw, dict):
            raise InvalidInputError(f"Invalid assignment instance: {path}")
        try:
            return AssignmentInstance.from_dict(raw)
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError(
                f"Invalid assignment instance {path}: {exc}"
            ) from exc

    def _write_assignment(self, assignment: Assignment) -> None:
        path = self._assignment_path(assignment.assignment_id, assignment.version)
        atomic_write(
            path,
            json.dumps(assignment.to_dict(), indent=2, ensure_ascii=False) + "\n",
        )

    def _write_instance(self, instance: AssignmentInstance) -> None:
        atomic_write(
            self._instance_path(instance.instance_id),
            json.dumps(instance.to_dict(), indent=2, ensure_ascii=False) + "\n",
        )


def _replace_current_attempt(
    instance: AssignmentInstance, attempt: AssignmentAttempt
) -> AssignmentInstance:
    return replace(instance, attempts=(*instance.attempts[:-1], attempt))


def _highest_assistance(
    events: tuple[InteractionEvent, ...],
) -> AssistanceLevel | None:
    levels = [
        event.assistance_level for event in events if event.assistance_level is not None
    ]
    if not levels:
        return None
    return max(levels, key=lambda level: int(level[1]))
