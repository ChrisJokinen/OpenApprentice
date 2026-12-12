"""Local, append-only migration plan revision storage."""

from __future__ import annotations

import builtins
import json
import re
from dataclasses import replace
from datetime import UTC, datetime
from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
from pathlib import Path
from typing import cast

import jsonschema

from open_apprentice.environment import LocalEnvironment, atomic_write, safe_child
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.local import mutation_lock
from open_apprentice.refresher.models import MigrationPlan


class LocalMigrationPlanStore:
    """Persist immutable migration plan revisions inside a local environment."""

    def __init__(self, environment: LocalEnvironment) -> None:
        self.environment = environment
        self.root = safe_child(environment.control, "migrations")
        self._schema = json.loads(
            files("open_apprentice")
            .joinpath("schemas", "migration-plan.schema.json")
            .read_text(encoding="utf-8")
        )

    def list(self) -> tuple[MigrationPlan, ...]:
        if not self.root.exists():
            return ()
        results: list[MigrationPlan] = []
        for directory in sorted(self.root.iterdir()):
            if directory.is_symlink() or not directory.is_dir():
                raise InvalidInputError(f"Unsafe migration plan entry: {directory}")
            revisions = self._revision_paths(directory.name)
            if revisions:
                results.append(self._load(revisions[-1]))
        return tuple(results)

    def get(self, plan_id: str, revision: int | None = None) -> MigrationPlan:
        paths = self._revision_paths(plan_id)
        if not paths:
            raise InvalidInputError(f"Migration plan {plan_id!r} was not found.")
        if revision is None:
            return self._load(paths[-1])
        selected = self._revision_path(plan_id, revision)
        if not selected.is_file():
            raise InvalidInputError(
                f"Migration plan {plan_id!r} revision {revision} was not found."
            )
        return self._load(selected)

    def save_new(self, plan: MigrationPlan) -> Path:
        if plan.revision != 1 or plan.previous_revision is not None:
            raise InvalidInputError("A new migration plan must start at revision 1.")
        path = self._revision_path(plan.plan_id, plan.revision)
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "migration-plans.lock")
        ):
            if path.exists():
                raise InvalidInputError(
                    f"Migration plan revision already exists: {plan.plan_id}@1."
                )
            return self._write(plan, path)

    def save_revision(self, plan: MigrationPlan) -> Path:
        with mutation_lock(
            safe_child(self.environment.control, "tmp", "migration-plans.lock")
        ):
            latest = self.get(plan.plan_id)
            if (
                plan.revision != latest.revision + 1
                or plan.previous_revision != latest.revision
            ):
                raise InvalidInputError(
                    "Migration plan revisions must append to the current latest "
                    "revision; reload before saving."
                )
            if (
                plan.language_id != latest.language_id
                or plan.source_version != latest.source_version
                or plan.target_version != latest.target_version
            ):
                raise InvalidInputError(
                    "A revision cannot change the language or version range."
                )
            updated = replace(
                plan,
                updated_at=datetime.now(UTC).isoformat(),
            )
            return self._write(
                updated, self._revision_path(updated.plan_id, updated.revision)
            )

    def diff(
        self, plan_id: str, from_revision: int, to_revision: int
    ) -> dict[str, object]:
        before = self.get(plan_id, from_revision)
        after = self.get(plan_id, to_revision)
        before_changes = {item.change_id for item in before.changes}
        after_changes = {item.change_id for item in after.changes}
        before_tasks = {item.task_id for item in before.tasks}
        after_tasks = {item.task_id for item in after.tasks}
        return {
            "plan_id": plan_id,
            "from_revision": from_revision,
            "to_revision": to_revision,
            "status": {"from": before.status.value, "to": after.status.value},
            "added_changes": sorted(after_changes - before_changes),
            "removed_changes": sorted(before_changes - after_changes),
            "added_tasks": sorted(after_tasks - before_tasks),
            "removed_tasks": sorted(before_tasks - after_tasks),
            "changed_tasks": sorted(
                task_id
                for task_id in before_tasks & after_tasks
                if next(item for item in before.tasks if item.task_id == task_id)
                != next(item for item in after.tasks if item.task_id == task_id)
            ),
        }

    def _write(self, plan: MigrationPlan, path: Path) -> Path:
        document = plan.to_dict()
        self._validate(cast(dict[str, object], document))
        atomic_write(
            path,
            json.dumps(document, indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )
        return path

    def _load(self, path: Path) -> MigrationPlan:
        if path.is_symlink() or not path.is_file():
            raise InvalidInputError(f"Unsafe migration plan revision: {path}")
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigurationError(
                f"Invalid migration plan JSON in {path.name}: {exc.msg}."
            ) from exc
        if not isinstance(value, dict):
            raise ConfigurationError("Migration plan must contain a JSON object.")
        document = cast(dict[str, object], value)
        self._validate(document)
        plan = MigrationPlan.from_dict(document)
        if path.parent.name != plan.plan_id or path.name != f"{plan.revision}.json":
            raise ConfigurationError("Migration plan path and revision do not match.")
        return plan

    def validate_document(self, document: dict[str, object]) -> None:
        """Refuse a plan revision document this store would not load."""
        self._validate(document)

    def _validate(self, document: dict[str, object]) -> None:
        try:
            jsonschema.validate(document, self._schema)
        except jsonschema.ValidationError as exc:
            location = ".".join(str(item) for item in exc.absolute_path) or "root"
            raise ConfigurationError(
                f"Invalid migration plan at {location}: {exc.message}."
            ) from exc
        MigrationPlan.from_dict(document)
        task_ids = {
            cast(dict[str, object], task)["task_id"]
            for task in cast(list[object], document["tasks"])
        }
        if len(task_ids) != len(cast(list[object], document["tasks"])):
            raise ConfigurationError("Migration plan contains duplicate task IDs.")
        for item in cast(list[object], document["tasks"]):
            task = cast(dict[str, object], item)
            if not set(cast(list[str], task["prerequisites"])) <= task_ids:
                raise ConfigurationError(
                    f"Migration task {task['task_id']!r} has an unknown prerequisite."
                )
            if task["task_id"] in cast(list[str], task["prerequisites"]):
                raise ConfigurationError(
                    f"Migration task {task['task_id']!r} depends on itself."
                )
        prerequisites = {
            cast(str, cast(dict[str, object], task)["task_id"]): set(
                cast(list[str], cast(dict[str, object], task)["prerequisites"])
            )
            for task in cast(list[object], document["tasks"])
        }
        try:
            tuple(TopologicalSorter(prerequisites).static_order())
        except CycleError as exc:
            raise ConfigurationError(
                "Migration plan task prerequisites contain a cycle."
            ) from exc

    def _revision_paths(self, plan_id: str) -> builtins.list[Path]:
        directory = safe_child(self.root, _validate_plan_id(plan_id))
        if not directory.exists():
            return []
        if directory.is_symlink() or not directory.is_dir():
            raise InvalidInputError(f"Unsafe migration plan directory: {directory}")
        paths = sorted(
            directory.glob("*.json"),
            key=lambda item: int(item.stem) if item.stem.isdigit() else -1,
        )
        for path in paths:
            if path.is_symlink() or not path.is_file() or not path.stem.isdigit():
                raise InvalidInputError(f"Unsafe migration plan revision: {path}")
        return paths

    def _revision_path(self, plan_id: str, revision: int) -> Path:
        if revision < 1:
            raise InvalidInputError("Migration plan revision must be positive.")
        return safe_child(self.root, _validate_plan_id(plan_id), f"{revision}.json")


def _validate_plan_id(plan_id: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", plan_id):
        raise InvalidInputError(f"Invalid migration plan identifier {plan_id!r}.")
    return plan_id
