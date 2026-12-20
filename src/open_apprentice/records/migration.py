"""Check local records against this OpenApprentice and migrate old ones.

FEATURE-025 (Q-042..Q-045). Nothing is migrated automatically: the check
only reads, and a migration runs only when the learner asks for it. Every
migrated record is validated in memory first, the originals are copied to a
backup folder, and either every record is migrated or none is. Records from
a newer OpenApprentice are never downgraded.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import cast

import jsonschema
import yaml

from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
    safe_child,
    utc_now,
    yaml_text,
)
from open_apprentice.errors import (
    ConfigurationError,
    InvalidInputError,
    OpenApprenticeError,
    UnsupportedEnvironmentError,
)
from open_apprentice.local import mutation_lock
from open_apprentice.records.kinds import (
    EXCLUDED_DIRECTORIES,
    Document,
    kind_for,
    kind_named,
)

BACKUP_DIRECTORY = "backups"
MANIFEST_SCHEMA_VERSION = 1
# Every lock a store takes, in one fixed order, so no record changes while
# a migration writes.
_LOCKS = (
    "mutations.lock",
    "agent-executions.lock",
    "agent-approvals.lock",
    "migration-plans.lock",
)


@dataclass(frozen=True)
class MigrationStep:
    """One schema change for one record kind, from one version to a later one.

    A step must keep recorded history (docs/ARCHITECTURE.md section 8.1): it
    may remove only the top-level fields it names in `removed_fields`.
    """

    kind: str
    from_version: int
    to_version: int
    description: str
    migrate: Callable[[Document], Document]
    removed_fields: frozenset[str] = frozenset()


# No record schema has changed yet, so no step exists (Q-042). A schema
# change adds its step here, with tests, in the same change.
STEPS: tuple[MigrationStep, ...] = ()


class RecordStatus(StrEnum):
    CURRENT = "current"
    MIGRATABLE = "migratable"
    NEWER = "newer"
    NO_PATH = "no_path"
    INVALID = "invalid"
    UNRECOGNIZED = "unrecognized"


PROBLEMS = frozenset({RecordStatus.NEWER, RecordStatus.NO_PATH, RecordStatus.INVALID})


@dataclass(frozen=True)
class RecordReport:
    path: str  # relative to .apprentice/, with forward slashes
    status: RecordStatus
    detail: str
    kind: str | None = None
    version: int | None = None
    current_version: int | None = None
    digest: str | None = None
    steps: tuple[MigrationStep, ...] = ()


@dataclass(frozen=True)
class CompatibilityReport:
    records: tuple[RecordReport, ...]

    def with_status(self, *statuses: RecordStatus) -> tuple[RecordReport, ...]:
        return tuple(item for item in self.records if item.status in statuses)

    @property
    def problems(self) -> tuple[RecordReport, ...]:
        return self.with_status(*PROBLEMS)

    @property
    def migratable(self) -> tuple[RecordReport, ...]:
        return self.with_status(RecordStatus.MIGRATABLE)

    @property
    def exit_status(self) -> int:
        """4 if a version is unusable here, else 1 if a record is invalid."""
        if self.with_status(
            RecordStatus.NEWER, RecordStatus.NO_PATH, RecordStatus.MIGRATABLE
        ):
            return UnsupportedEnvironmentError.exit_code
        if self.with_status(RecordStatus.INVALID):
            return 1
        return 0


@dataclass(frozen=True)
class PreparedRecord:
    report: RecordReport
    original_text: str
    migrated: Document = field(repr=False)


def check_records(
    environment: LocalEnvironment, steps: Sequence[MigrationStep] | None = None
) -> CompatibilityReport:
    """Read every local record and report whether this CLI can use it."""
    index = _index(STEPS if steps is None else steps)
    errors: list[OSError] = []
    records = [
        _check(environment, relative, index)
        for relative in walk_records(environment, errors)
    ]
    # A directory that cannot be listed hides its records; never report it clean.
    records.extend(
        RecordReport(
            _relative(environment, error),
            RecordStatus.INVALID,
            f"directory not readable: {_reason(error)}; its records were not checked",
        )
        for error in errors
    )
    return CompatibilityReport(tuple(records))


def prepare_migration(
    environment: LocalEnvironment,
    report: CompatibilityReport,
) -> tuple[PreparedRecord, ...]:
    """Migrate and validate every record in memory; refuse if any cannot be."""
    problems = report.problems
    if problems:
        listed = "; ".join(
            f"{item.path} ({item.status.value})" for item in problems[:5]
        )
        more = f" and {len(problems) - 5} more" if len(problems) > 5 else ""
        raise UnsupportedEnvironmentError(
            f"{len(problems)} record(s) cannot be migrated: {listed}{more}. "
            "Nothing was changed; see `apprentice records check`."
        )
    prepared = []
    for item in report.migratable:
        text = _read_text(environment, item.path)
        document = cast(Document, parse_record(item.path, text))
        prepared.append(
            PreparedRecord(item, text, _run_steps(environment, item, document))
        )
    return tuple(prepared)


def apply_migration(
    environment: LocalEnvironment,
    report: CompatibilityReport,
    prepared: Sequence[PreparedRecord],
    steps: Sequence[MigrationStep] | None = None,
) -> Path:
    """Back up the originals and write the migrated records; return the backup.

    `report` is the check the migration was planned from: if any record was
    added, removed, or changed since then, nothing is written.
    """
    with _locked(environment):
        again = check_records(environment, steps)
        if again.problems or _snapshot(again) != _snapshot(report):
            raise InvalidInputError(
                "Local records changed since the migration was planned. Nothing "
                "was changed; run `apprentice records migrate` again."
            )
        backup = _backup(environment, prepared)
        # Tracked before each write: atomic_write can fail after replacing.
        attempted: list[PreparedRecord] = []
        try:
            for item in prepared:
                attempted.append(item)
                atomic_write(_path(environment, item.report.path), _text(item))
        except BaseException:
            _restore(environment, attempted)
            raise
    return backup


def _snapshot(report: CompatibilityReport) -> set[tuple[str, RecordStatus, str | None]]:
    return {(item.path, item.status, item.digest) for item in report.records}


def _restore(
    environment: LocalEnvironment, attempted: Sequence[PreparedRecord]
) -> None:
    """Put back every original; keep going past one that fails."""
    failures: list[str] = []
    for item in attempted:
        try:
            atomic_write(_path(environment, item.report.path), item.original_text)
        except Exception as exc:  # noqa: BLE001 - restore the rest regardless
            failures.append(f"{item.report.path} ({_reason(exc)})")
    if failures:
        raise ConfigurationError(
            "The migration failed and these records could not be restored: "
            + "; ".join(failures)
            + ". Their originals are in the migration backup folder."
        )


# Checking ------------------------------------------------------------------


def walk_records(environment: LocalEnvironment, errors: list[OSError]) -> Iterator[str]:
    control = environment.control
    if not control.is_dir() or control.is_symlink():
        return
    for directory, directories, files in os.walk(
        control, onerror=errors.append, followlinks=False
    ):
        here = Path(directory)
        if here == control:
            directories[:] = [d for d in directories if d not in EXCLUDED_DIRECTORIES]
        # A linked directory is reported, not entered.
        for name in sorted(d for d in directories if (here / d).is_symlink()):
            yield (here / name).relative_to(control).as_posix()
        directories[:] = sorted(d for d in directories if not (here / d).is_symlink())
        for name in sorted(files):
            yield (here / name).relative_to(control).as_posix()


def _check(
    environment: LocalEnvironment,
    relative: str,
    index: dict[tuple[str, int], MigrationStep],
) -> RecordReport:
    record_kind = kind_for(relative)
    name = record_kind.kind if record_kind else None
    # Tested before safe_child, which refuses links.
    if environment.control.joinpath(*PurePosixPath(relative).parts).is_symlink():
        return RecordReport(
            relative, RecordStatus.INVALID, "a symbolic link; not read", kind=name
        )
    if record_kind is None:
        return RecordReport(
            relative,
            RecordStatus.UNRECOGNIZED,
            "not a known kind of record; not checked",
        )
    try:
        raw = _path(environment, relative).read_bytes()
        document = parse_record(relative, raw.decode("utf-8"))
    except (OSError, OpenApprenticeError, ValueError, yaml.YAMLError) as exc:
        return RecordReport(
            relative, RecordStatus.INVALID, f"unreadable: {_reason(exc)}", kind=name
        )
    digest = hashlib.sha256(raw).hexdigest()
    if not isinstance(document, dict):
        return RecordReport(
            relative, RecordStatus.INVALID, "not an object", kind=name, digest=digest
        )
    version = document.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        return RecordReport(
            relative,
            RecordStatus.INVALID,
            "no schema version",
            kind=name,
            digest=digest,
        )
    current = record_kind.current_version

    def report(
        status: RecordStatus, detail: str, steps: tuple[MigrationStep, ...] = ()
    ) -> RecordReport:
        return RecordReport(
            relative, status, detail, name, version, current, digest, steps
        )

    if version > current:
        return report(
            RecordStatus.NEWER,
            f"version {version} is from a newer OpenApprentice; this one reads "
            f"version {current} and never downgrades",
        )
    if version < current:
        chain = _steps_between(index, record_kind.kind, version, current)
        if chain is None:
            return report(
                RecordStatus.NO_PATH,
                f"version {version} has no migration to version {current}",
            )
        return report(
            RecordStatus.MIGRATABLE,
            f"version {version} can migrate to version {current}",
            chain,
        )
    try:
        record_kind.validate(cast(Document, document), environment)
    except _VALIDATION_ERRORS as exc:
        return report(RecordStatus.INVALID, f"fails validation: {_reason(exc)}")
    return report(RecordStatus.CURRENT, "current")


# Model loaders report a bad record in several ways.
_VALIDATION_ERRORS = (
    OpenApprenticeError,
    jsonschema.ValidationError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
)


def _index(steps: Sequence[MigrationStep]) -> dict[tuple[str, int], MigrationStep]:
    index: dict[tuple[str, int], MigrationStep] = {}
    for step in steps:
        kind_named(step.kind)  # an unknown kind is a programming error
        if step.to_version <= step.from_version:
            raise ConfigurationError(
                f"Migration step for {step.kind} must move to a later version."
            )
        key = (step.kind, step.from_version)
        if key in index:
            raise ConfigurationError(
                f"Two migration steps start from {step.kind} version "
                f"{step.from_version}."
            )
        index[key] = step
    return index


def _steps_between(
    index: dict[tuple[str, int], MigrationStep], kind: str, version: int, current: int
) -> tuple[MigrationStep, ...] | None:
    chain: list[MigrationStep] = []
    while version < current:
        step = index.get((kind, version))
        if step is None or step.to_version > current:
            return None
        chain.append(step)
        version = step.to_version
    return tuple(chain)


# Migrating -----------------------------------------------------------------


def _run_steps(
    environment: LocalEnvironment, item: RecordReport, document: Document
) -> Document:
    for step in item.steps:
        before = document
        try:
            result = step.migrate(copy.deepcopy(before))
        except Exception as exc:
            raise _step_error(item, step, f"failed: {_reason(exc)}") from exc
        if not isinstance(result, dict):
            raise _step_error(item, step, "did not produce an object")
        if result.get("schema_version") != step.to_version:
            raise _step_error(
                item, step, f"did not set schema_version to {step.to_version}"
            )
        removed = set(before) - set(result) - step.removed_fields
        if removed:
            raise _step_error(
                item, step, f"removed fields it does not declare: {sorted(removed)}"
            )
        document = result
    record_kind = kind_named(cast(str, item.kind))
    try:
        record_kind.validate(document, environment)
    except _VALIDATION_ERRORS as exc:
        raise ConfigurationError(
            f"{item.path} does not validate after migration: {_reason(exc)}. "
            "Nothing was changed."
        ) from exc
    return document


def _step_error(item: RecordReport, step: MigrationStep, problem: str) -> Exception:
    return ConfigurationError(
        f"The migration step {step.kind} {step.from_version}->{step.to_version} "
        f"({step.description}) {problem} for {item.path}. Nothing was changed."
    )


def _backup(environment: LocalEnvironment, prepared: Sequence[PreparedRecord]) -> Path:
    root = safe_child(environment.control, BACKUP_DIRECTORY)
    root.mkdir(mode=0o700, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = safe_child(root, f"migration-{stamp}")
    suffix = 1
    while backup.exists():
        suffix += 1
        backup = safe_child(root, f"migration-{stamp}-{suffix}")
    backup.mkdir(mode=0o700)
    try:
        for item in prepared:
            destination = safe_child(backup, *PurePosixPath(item.report.path).parts)
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            shutil.copyfile(_path(environment, item.report.path), destination)
            os.chmod(destination, 0o600)
        manifest = {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "created_at": utc_now(),
            "records": [
                {
                    "path": item.report.path,
                    "kind": item.report.kind,
                    "from_version": item.report.version,
                    "to_version": item.report.current_version,
                    "steps": [step.description for step in item.report.steps],
                    "sha256": item.report.digest,
                }
                for item in prepared
            ],
        }
        atomic_write(
            safe_child(backup, "manifest.json"),
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )
    except BaseException:
        shutil.rmtree(backup, ignore_errors=True)
        raise
    return backup


def _text(item: PreparedRecord) -> str:
    record_kind = kind_named(cast(str, item.report.kind))
    if record_kind.format == "yaml":
        return yaml_text(item.migrated)
    return json.dumps(item.migrated, indent=2, ensure_ascii=False) + "\n"


# Helpers -------------------------------------------------------------------


def _locked(environment: LocalEnvironment) -> ExitStack:
    stack = ExitStack()
    try:
        for name in _LOCKS:
            stack.enter_context(
                mutation_lock(safe_child(environment.control, "tmp", name))
            )
    except BaseException:
        stack.close()
        raise
    return stack


def _relative(environment: LocalEnvironment, error: OSError) -> str:
    if error.filename is None:
        return "."
    return Path(error.filename).relative_to(environment.control).as_posix()


def _path(environment: LocalEnvironment, relative: str) -> Path:
    return safe_child(environment.control, *PurePosixPath(relative).parts)


def _read_text(environment: LocalEnvironment, relative: str) -> str:
    return _path(environment, relative).read_bytes().decode("utf-8")


MAX_RECORD_DEPTH = 100  # far deeper than any record this CLI writes (FEATURE-040)


def parse_record(relative: str, text: str) -> object:
    """Parse a record, refusing one nested too deeply to handle safely."""
    try:
        document: object = (
            yaml.safe_load(text) if relative.endswith(".yaml") else json.loads(text)
        )
    except RecursionError:
        raise ValueError("too deeply nested") from None
    if _depth_exceeds(document, MAX_RECORD_DEPTH):
        raise ValueError("too deeply nested")
    return document


def _depth_exceeds(document: object, limit: int) -> bool:
    """Whether lists and objects nest more than limit levels, without recursion."""
    stack: list[tuple[object, int]] = [(document, 0)]
    while stack:
        value, depth = stack.pop()
        if isinstance(value, dict):
            children: Iterable[object] = value.values()
        elif isinstance(value, list):
            children = value
        else:
            continue
        if depth + 1 > limit:
            return True
        stack.extend((child, depth + 1) for child in children)
    return False


def _reason(exc: BaseException) -> str:
    message = str(exc).strip() or type(exc).__name__
    return message.splitlines()[0]
