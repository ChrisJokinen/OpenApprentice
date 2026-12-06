"""Private local persistence for minimized agent execution and approval metadata."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol, cast
from uuid import UUID, uuid4

from open_apprentice.agents.models import (
    AgentExecutionRecord,
    ApprovalRecord,
    ApprovalStatus,
)
from open_apprentice.environment import (
    LocalEnvironment,
    load_json,
    safe_child,
    utc_now,
    write_json,
)
from open_apprentice.errors import ApprovalError, ConfigurationError, UnsafePathError
from open_apprentice.local import mutation_lock


class ExecutionStore(Protocol):
    def create(self, record: AgentExecutionRecord) -> None: ...

    def get(self, execution_id: str) -> dict[str, object]: ...

    def update(self, execution_id: str, **fields: object) -> None: ...

    def append_event(
        self, execution_id: str, field: str, event: dict[str, object]
    ) -> None: ...


class LocalExecutionStore:
    """Atomic local records without prompts, source code, or provider responses."""

    def __init__(self, environment: LocalEnvironment) -> None:
        self.environment = environment

    def create(self, record: AgentExecutionRecord) -> None:
        document: dict[str, object] = {
            "schema_version": 1,
            "execution_id": record.execution_id,
            "agent_id": record.agent_id,
            "agent_version": record.agent_version,
            "provider_id": record.provider_id,
            "provider_version": record.provider_version,
            "status": record.status.value,
            "lifecycle_history": [
                {"status": record.status.value, "timestamp": record.requested_at}
            ],
            "requested_at": record.requested_at,
            "started_at": record.started_at,
            "completed_at": record.completed_at,
            "duration_seconds": record.duration_seconds,
            "failure_kind": record.failure_kind,
            "validation_errors": list(record.validation_errors),
            "effective_permissions": sorted(
                permission.value for permission in record.effective_permissions
            ),
            "handoff_history": list(record.handoff_history),
            "approval_history": list(record.approval_history),
            "workflow_id": record.workflow_id,
            "workflow_step_id": record.workflow_step_id,
            "configuration_version": 1,
        }
        write_json(
            self._path(record.execution_id),
            document,
            "agent_execution",
            overwrite=False,
        )

    def update(self, execution_id: str, **fields: object) -> None:
        with mutation_lock(self._lock_path()):
            allowed = {
                "agent_version",
                "provider_id",
                "provider_version",
                "status",
                "started_at",
                "completed_at",
                "duration_seconds",
                "failure_kind",
                "validation_errors",
                "effective_permissions",
                "workflow_id",
                "workflow_step_id",
            }
            if not fields.keys() <= allowed:
                raise ConfigurationError("Unsupported agent execution record field.")
            path = self._path(execution_id)
            document = load_json(path, "agent_execution")
            previous_status = document["status"]
            for key, value in fields.items():
                document[key] = value.value if hasattr(value, "value") else value
            if "status" in fields and document["status"] != previous_status:
                history = cast(list[dict[str, object]], document["lifecycle_history"])
                history.append(
                    {"status": str(document["status"]), "timestamp": utc_now()}
                )
            write_json(path, document, "agent_execution")

    def append_event(
        self, execution_id: str, field: str, event: dict[str, object]
    ) -> None:
        with mutation_lock(self._lock_path()):
            if field not in {"handoff_history", "approval_history"}:
                raise ConfigurationError("Unsupported agent execution event field.")
            path = self._path(execution_id)
            document = load_json(path, "agent_execution")
            events = cast(list[dict[str, object]], document[field])
            events.append(event)
            write_json(path, document, "agent_execution")

    def list(self) -> tuple[dict[str, object], ...]:
        directory = self.environment.agent_executions_path
        if not directory.exists():
            return ()
        records: list[dict[str, object]] = []
        for path in sorted(directory.glob("*.json")):
            if path.is_symlink():
                raise UnsafePathError(
                    f"Refusing symbolic link in agent execution records: {path}"
                )
            records.append(load_json(path, "agent_execution"))
        return tuple(records)

    def get(self, execution_id: str) -> dict[str, object]:
        return load_json(self._path(execution_id), "agent_execution")

    def _path(self, execution_id: str) -> Path:
        _validate_uuid(execution_id, "execution ID")
        return safe_child(
            self.environment.agent_executions_path, f"{execution_id}.json"
        )

    def _lock_path(self) -> Path:
        return safe_child(self.environment.control, "tmp", "agent-executions.lock")


class ApprovalStore:
    """Single-action approvals stored locally and consumed at most once."""

    def __init__(
        self,
        environment: LocalEnvironment,
        *,
        lifetime: timedelta = timedelta(minutes=15),
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if lifetime <= timedelta(0) or lifetime > timedelta(hours=24):
            raise ValueError("Approval lifetime must be between 0 and 24 hours.")
        self.environment = environment
        self.lifetime = lifetime
        self.clock = clock or (lambda: datetime.now(UTC))

    def request(
        self, execution_id: str, action: str, context_digest: str
    ) -> ApprovalRecord:
        with mutation_lock(self._lock_path()):
            return self._request(execution_id, action, context_digest)

    def _request(
        self, execution_id: str, action: str, context_digest: str
    ) -> ApprovalRecord:
        _validate_uuid(execution_id, "execution ID")
        if not action.strip() or not re.fullmatch(r"[a-f0-9]{64}", context_digest):
            raise ApprovalError("Approval action or context digest is invalid.")
        for record in self.list():
            if (
                record.execution_id == execution_id
                and record.action == action
                and record.context_digest == context_digest
            ):
                if record.status in {
                    ApprovalStatus.PENDING,
                    ApprovalStatus.APPROVED,
                    ApprovalStatus.REJECTED,
                }:
                    return self._expire_if_needed(record)
        now = self.clock()
        record = ApprovalRecord(
            approval_id=str(uuid4()),
            execution_id=execution_id,
            action=action,
            context_digest=context_digest,
            status=ApprovalStatus.PENDING,
            created_at=_format_time(now),
            expires_at=_format_time(now + self.lifetime),
            lifecycle_history=(
                {
                    "status": ApprovalStatus.PENDING.value,
                    "timestamp": _format_time(now),
                },
            ),
        )
        self._write(record)
        return record

    def get(self, approval_id: str) -> ApprovalRecord:
        with mutation_lock(self._lock_path()):
            return self._get(approval_id)

    def _get(self, approval_id: str) -> ApprovalRecord:
        _validate_uuid(approval_id, "approval ID")
        path = self._path(approval_id)
        document = load_json(path, "agent_approval")
        record = _record_from_document(document)
        return self._expire_if_needed(record)

    def resolve(self, approval_id: str, *, approved: bool) -> ApprovalRecord:
        with mutation_lock(self._lock_path()):
            record = self._get(approval_id)
            if record.status != ApprovalStatus.PENDING:
                raise ApprovalError(
                    f"Approval {approval_id} is {record.status.value} and cannot "
                    "be changed."
                )
            resolved = ApprovalRecord(
                **{
                    **record.__dict__,
                    "status": (
                        ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
                    ),
                    "resolved_at": _format_time(self.clock()),
                    "lifecycle_history": record.lifecycle_history
                    + (
                        {
                            "status": (
                                ApprovalStatus.APPROVED.value
                                if approved
                                else ApprovalStatus.REJECTED.value
                            ),
                            "timestamp": _format_time(self.clock()),
                        },
                    ),
                }
            )
            self._write(resolved)
            return resolved

    def consume(
        self,
        approval_id: str,
        *,
        execution_id: str,
        action: str,
        context_digest: str,
    ) -> ApprovalRecord:
        with mutation_lock(self._lock_path()):
            record = self._get(approval_id)
            if (
                record.execution_id != execution_id
                or record.action != action
                or record.context_digest != context_digest
            ):
                raise ApprovalError("Approval does not match this specific action.")
            if record.status != ApprovalStatus.APPROVED:
                raise ApprovalError(
                    f"Approval is {record.status.value}; the action cannot continue."
                )
            consumed = ApprovalRecord(
                **{
                    **record.__dict__,
                    "status": ApprovalStatus.CONSUMED,
                    "resolved_at": _format_time(self.clock()),
                    "lifecycle_history": record.lifecycle_history
                    + (
                        {
                            "status": ApprovalStatus.CONSUMED.value,
                            "timestamp": _format_time(self.clock()),
                        },
                    ),
                }
            )
            self._write(consumed)
            return consumed

    def list_pending(self) -> tuple[ApprovalRecord, ...]:
        with mutation_lock(self._lock_path()):
            return tuple(
                self._expire_if_needed(record)
                for record in self.list()
                if record.status == ApprovalStatus.PENDING
            )

    def list(self) -> tuple[ApprovalRecord, ...]:
        directory = self.environment.agent_approvals_path
        if not directory.exists():
            return ()
        records: list[ApprovalRecord] = []
        for path in sorted(directory.glob("*.json")):
            if path.is_symlink():
                raise UnsafePathError(f"Refusing symbolic link in approvals: {path}")
            records.append(_record_from_document(load_json(path, "agent_approval")))
        return tuple(records)

    def _expire_if_needed(self, record: ApprovalRecord) -> ApprovalRecord:
        if record.status == ApprovalStatus.PENDING and self.clock() >= _parse_time(
            record.expires_at
        ):
            expired = ApprovalRecord(
                **{
                    **record.__dict__,
                    "status": ApprovalStatus.EXPIRED,
                    "resolved_at": _format_time(self.clock()),
                    "lifecycle_history": record.lifecycle_history
                    + (
                        {
                            "status": ApprovalStatus.EXPIRED.value,
                            "timestamp": _format_time(self.clock()),
                        },
                    ),
                }
            )
            self._write(expired)
            return expired
        return record

    def _write(self, record: ApprovalRecord) -> None:
        write_json(
            self._path(record.approval_id),
            {
                "schema_version": 1,
                "approval_id": record.approval_id,
                "execution_id": record.execution_id,
                "action": record.action,
                "context_digest": record.context_digest,
                "status": record.status.value,
                "created_at": record.created_at,
                "expires_at": record.expires_at,
                "resolved_at": record.resolved_at,
                "lifecycle_history": list(record.lifecycle_history),
            },
            "agent_approval",
        )

    def _path(self, approval_id: str) -> Path:
        _validate_uuid(approval_id, "approval ID")
        return safe_child(self.environment.agent_approvals_path, f"{approval_id}.json")

    def _lock_path(self) -> Path:
        return safe_child(self.environment.control, "tmp", "agent-approvals.lock")


def _record_from_document(document: dict[str, object]) -> ApprovalRecord:
    return ApprovalRecord(
        approval_id=str(document["approval_id"]),
        execution_id=str(document["execution_id"]),
        action=str(document["action"]),
        context_digest=str(document["context_digest"]),
        status=ApprovalStatus(str(document["status"])),
        created_at=str(document["created_at"]),
        expires_at=str(document["expires_at"]),
        resolved_at=(
            str(document["resolved_at"])
            if document["resolved_at"] is not None
            else None
        ),
        lifecycle_history=tuple(
            {
                "status": str(entry["status"]),
                "timestamp": str(entry["timestamp"]),
            }
            for entry in cast(list[dict[str, object]], document["lifecycle_history"])
        ),
    )


def _validate_uuid(value: str, label: str) -> None:
    try:
        if str(UUID(value)) != value:
            raise ValueError
    except ValueError as exc:
        raise ConfigurationError(f"Invalid {label}.") from exc


def _format_time(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
