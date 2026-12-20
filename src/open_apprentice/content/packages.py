"""Local content packages: validate, install, upgrade, and load (FEATURE-036, ADR 0026).

A content package is a directory that mirrors the bundled content layout, with
``content-package.json`` at its root listing every file and its sha256 digest.
Package content is untrusted data (SECURITY-009): only JSON is read, nothing is
executed, and every check runs again each time an installed package is loaded.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, cast

from open_apprentice import __version__
from open_apprentice.environment import LocalEnvironment, safe_child, validate_document
from open_apprentice.errors import InvalidInputError, UnsupportedEnvironmentError

if TYPE_CHECKING:
    from open_apprentice.curriculum.models import Curriculum

MANIFEST = "content-package.json"
MAX_FILE_BYTES = 16 * 1024 * 1024
CONTENT_DIRECTORY = "content"

# The layout mirrors the bundled content folders. Order matters: snapshots and
# approvals live inside curricula/.
_KINDS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"knowledge/([a-z][a-z0-9_-]*)\.json"), "knowledge"),
    (re.compile(r"curricula/snapshots/([0-9a-f]{64})\.json"), "snapshot"),
    (re.compile(r"curricula/approvals/([a-z0-9][a-z0-9._-]*)\.json"), "approval"),
    (re.compile(r"curricula/([a-z0-9][a-z0-9._-]*)\.json"), "curriculum"),
    (re.compile(r"taxonomies/([a-z0-9][a-z0-9._-]*)\.json"), "taxonomy"),
    (re.compile(r"assessments/([a-z0-9][a-z0-9._-]*)\.json"), "assessment"),
)
_LAYOUT = (
    "knowledge/, curricula/, curricula/snapshots/, curricula/approvals/, "
    "taxonomies/, or assessments/"
)


@dataclass(frozen=True)
class ContentFile:
    """One validated content document of a package."""

    path: str
    kind: str
    stem: str
    document: dict[str, object]


@dataclass(frozen=True)
class ContentPackage:
    """A validated content package and its documents."""

    package_id: str
    version: str
    name: str
    license: str
    attribution: tuple[str, ...]
    root: Path
    files: tuple[ContentFile, ...]

    @property
    def label(self) -> str:
        return f"{self.package_id}@{self.version}"

    def documents(self, kind: str) -> tuple[ContentFile, ...]:
        return tuple(item for item in self.files if item.kind == kind)


@dataclass(frozen=True)
class InstalledContent:
    """Installed packages that passed their checks, and those skipped."""

    packages: tuple[ContentPackage, ...]
    skipped: tuple[tuple[str, str], ...]


class ContentPackageError(InvalidInputError):
    """A package failed validation; ``problems`` names every problem found."""

    def __init__(self, source: str, problems: Iterable[str]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            f"Content package {source} was refused:\n"
            + "\n".join(f"- {problem}" for problem in self.problems)
        )


def validate_package(
    path: Path, *, installed: Iterable[ContentPackage] = ()
) -> ContentPackage:
    """Check a package directory; raise ContentPackageError naming every problem.

    ``installed`` are packages already installed: content colliding with
    them, or with bundled content, is refused (Q-077).
    """
    root = Path(path)
    manifest = _read_manifest(root)
    problems: list[str] = []
    if _version_tuple(manifest["requires_open_apprentice"]) > _version_tuple(
        __version__
    ):
        problems.append(
            f"{MANIFEST}: requires OpenApprentice "
            f"{manifest['requires_open_apprentice']} or later; this is {__version__}"
        )
    listed = _listed_files(manifest, problems)
    problems.extend(_unlisted_entries(root, set(listed)))
    content_files: list[ContentFile] = []
    for relative, (kind, stem, digest) in listed.items():
        document = _read_listed(root, relative, digest, problems)
        if document is not None:
            content_files.append(ContentFile(relative, kind, stem, document))
    content_files = _check_documents(content_files, problems)
    package = ContentPackage(
        package_id=cast(str, manifest["package_id"]),
        version=cast(str, manifest["version"]),
        name=cast(str, manifest["name"]),
        license=cast(str, manifest["license"]),
        attribution=tuple(cast(list[str], manifest.get("attribution", []))),
        root=root,
        files=tuple(content_files),
    )
    installed = tuple(installed)
    problems.extend(_cross_reference_problems(package, installed))
    problems.extend(_collision_problems(package, installed))
    if problems:
        raise ContentPackageError(str(root), problems)
    return package


def install_package(environment: LocalEnvironment, source: Path) -> ContentPackage:
    """Validate a package and copy it to content/<package_id>/<version>/.

    The environment's mutation lock is held from the collision checks to the
    final check, so two installs cannot both pass against the same set.
    """
    from open_apprentice.local import mutation_lock

    source = Path(source)
    manifest = _read_manifest(source)
    label = f"{manifest['package_id']}@{manifest['version']}"
    content_root = safe_child(environment.control, CONTENT_DIRECTORY)
    target = safe_child(
        content_root, cast(str, manifest["package_id"]), cast(str, manifest["version"])
    )
    with mutation_lock(safe_child(environment.control, "tmp", "mutations.lock")):
        _sweep_leftovers(content_root)
        if target.exists() or target.is_symlink():
            raise ContentPackageError(str(source), [f"{label} is already installed"])
        current = installed_packages(environment)
        package = validate_package(source, installed=current.packages)
        _require_label(package, label, source)
        content_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        staging = safe_child(content_root, f".install-{uuid.uuid4().hex}")
        try:
            _stage_copy(source, manifest, package, staging)
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.rename(staging, target)
        finally:
            _delete(staging)
        try:
            copied = validate_package(target, installed=current.packages)
            _require_label(copied, label, source)
            return copied
        except BaseException:
            # The copy cannot be trusted or read: keep nothing, so a retry
            # is not refused as already installed.
            _discard(content_root, target)
            raise


def remove_package(environment: LocalEnvironment, label: str) -> str:
    """Remove an installed package that nothing uses (Q-080, Q-081).

    A record naming one of its curricula or languages, or another installed
    package that fails its checks without it, is a use. A package that
    already fails its checks is removed without the scan: its content is not
    loading, so nothing can rely on it.
    """
    from open_apprentice.local import mutation_lock

    match = re.fullmatch(r"([^@/\\]+)@([^@/\\]+)", label)
    if match is None:
        raise ContentPackageError(label, ["name the package as id@version"])
    content_root = safe_child(environment.control, CONTENT_DIRECTORY)
    with mutation_lock(safe_child(environment.control, "tmp", "mutations.lock")):
        _sweep_leftovers(content_root)
        current = installed_packages(environment)
        package = next((item for item in current.packages if item.label == label), None)
        if package is None and label not in dict(current.skipped):
            folder_problem = _unreadable_package(current, match.group(1))
            raise ContentPackageError(
                label, [folder_problem or f"{label} is not installed"]
            )
        target = safe_child(content_root, match.group(1), match.group(2))
        if package is not None:
            others = [item for item in current.packages if item is not package]
            curricula, languages = _used_keys(package)
            matches, unreadable = _scan_records(environment, curricula, languages)
            uses = (
                _dependent_packages(package, others)
                + [f"{record}: {key}" for record, key in matches]
                + unreadable
            )
            if uses:
                raise ContentPackageError(label, uses)
        removing = safe_child(content_root, f".remove-{uuid.uuid4().hex}")
        os.rename(target, removing)
        _delete(removing)
        try:
            target.parent.rmdir()
        except OSError:
            pass  # other versions are still installed
    return label


def _dependent_packages(
    package: ContentPackage, others: list[ContentPackage]
) -> list[str]:
    """Other packages that load now but would fail without ``package``."""
    remaining = _load_all([(item.label, item.root) for item in others], {})
    loaded = {item.label for item in remaining}
    return [
        f"package {item.label}: uses content from {package.label}"
        for item in others
        if item.label not in loaded
    ]


def _stage_copy(
    source: Path, manifest: dict[str, object], package: ContentPackage, staging: Path
) -> None:
    """Copy the validated package's files to ``staging``, rechecking digests."""
    for relative in (MANIFEST, *(item.path for item in package.files)):
        data = (source / relative).read_bytes()
        if relative != MANIFEST and hashlib.sha256(data).hexdigest() != (
            _digest_of(manifest, relative)
        ):
            raise ContentPackageError(
                str(source),
                [f"{relative}: changed while it was being installed"],
            )
        destination = staging / relative
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination.write_bytes(data)


def upgrade_package(environment: LocalEnvironment, source: Path) -> tuple[str, str]:
    """Replace the installed version of a package with a higher one (Q-082, Q-083).

    Returns (old label, new label). Nothing changes unless the new version
    passes its checks, keeps every curriculum revision and language the
    records use from the old one, with each such revision unchanged (Q-084),
    and leaves the other packages loading. A broken old version is replaced
    without the record and dependent checks.
    """
    from open_apprentice.local import mutation_lock

    source = Path(source)
    manifest = _read_manifest(source)
    package_id = cast(str, manifest["package_id"])
    new_label = f"{package_id}@{manifest['version']}"
    content_root = safe_child(environment.control, CONTENT_DIRECTORY)
    with mutation_lock(safe_child(environment.control, "tmp", "mutations.lock")):
        _sweep_leftovers(content_root)
        current = installed_packages(environment)
        old, old_label = _installed_version(current, package_id, new_label, source)
        target = safe_child(content_root, package_id, cast(str, manifest["version"]))
        others = [item for item in current.packages if item is not old]
        package = validate_package(source, installed=others)
        _require_label(package, new_label, source)
        if old is not None:
            problems = _upgrade_dependents(old, package, others)
            old_curricula, old_languages = _used_keys(old)
            new_curricula, new_languages = _used_keys(package)
            # Approved content is never edited in place (Q-084): a kept
            # revision whose content changed counts like a dropped one.
            changed = _changed_curricula(old, package)
            curricula = (old_curricula - new_curricula) | changed
            languages = old_languages - new_languages
            if curricula or languages:
                matches, unreadable = _scan_records(environment, curricula, languages)
                changed_keys = {f"{key[0]}@{key[1]}" for key in changed}
                problems.extend(
                    f"{record}: {key} changed in {new_label}"
                    if key in changed_keys
                    else f"{record}: {key} is not in {new_label}"
                    for record, key in matches
                )
                problems.extend(unreadable)
            if problems:
                raise ContentPackageError(str(source), problems)
        old_root = safe_child(
            content_root, package_id, old_label.removeprefix(f"{package_id}@")
        )
        staging = safe_child(content_root, f".install-{uuid.uuid4().hex}")
        # The old version is parked where the leftover sweep never looks: if
        # this command dies before putting it back, it is still recoverable.
        parked = safe_child(content_root, f".previous-{uuid.uuid4().hex}")
        try:
            _stage_copy(source, manifest, package, staging)
            os.rename(old_root, parked)
            moved_in = False
            try:
                os.rename(staging, target)
                moved_in = True
                copied = validate_package(target, installed=others)
                _require_label(copied, new_label, source)
            except BaseException:
                # Put the environment back as it was: the old version stays.
                if moved_in:
                    _discard(content_root, target)
                os.rename(parked, old_root)
                raise
        finally:
            _delete(staging)
        _discard(content_root, parked)
    return old_label, new_label


def _unreadable_package(current: InstalledContent, package_id: str) -> str | None:
    """The problem for a package folder that could not be listed, if any."""
    reason = dict(current.skipped).get(package_id)
    if reason is not None and reason.startswith("unreadable:"):
        return f"{package_id}: {reason}"
    return None


_LEFTOVER_PREFIXES = (".remove-", ".install-")


def _sweep_leftovers(content_root: Path) -> None:
    """Delete stale .remove-* and .install-* entries (FEATURE-040).

    Only install, remove, and upgrade make them, and only while holding the
    mutation lock, so any found while the lock is held were left by a
    command that could not finish its cleanup.
    """
    try:
        entries = list(content_root.iterdir())
    except OSError:
        return  # missing or unreadable: nothing this sweep can clean
    for entry in entries:
        if entry.name.startswith(_LEFTOVER_PREFIXES):
            _delete(entry)


def _delete(path: Path) -> None:
    """Delete a file, link, or folder if possible; never follow a link.

    Cleanup is best effort: the change it follows has already taken effect,
    and the next install, remove, or upgrade sweeps what is left.
    """
    try:
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
    except OSError:
        pass


def _discard(content_root: Path, path: Path) -> None:
    """Move a folder out of its place at once, then delete it.

    A delete that stops partway then leaves a hidden leftover, never a
    half-deleted package version.
    """
    removing = safe_child(content_root, f".remove-{uuid.uuid4().hex}")
    try:
        os.rename(path, removing)
    except OSError:
        removing = path  # could not move it: delete what can be deleted
    _delete(removing)


def _installed_version(
    current: InstalledContent, package_id: str, new_label: str, source: Path
) -> tuple[ContentPackage | None, str]:
    """The one installed version an upgrade replaces, and its label.

    The package is None when that version is installed but fails its checks.
    """
    prefix = f"{package_id}@"
    loaded = [item for item in current.packages if item.package_id == package_id]
    labels = [item.label for item in loaded] + [
        label for label, _ in current.skipped if label.startswith(prefix)
    ]
    if not labels:
        unreadable = _unreadable_package(current, package_id)
        raise ContentPackageError(
            str(source),
            [unreadable or f"{package_id} is not installed; use content install"],
        )
    if len(labels) > 1:
        raise ContentPackageError(
            str(source),
            [
                f"several versions of {package_id} are installed "
                f"({', '.join(sorted(labels))}); remove all but one to upgrade"
            ],
        )
    old_label = labels[0]
    try:
        old_version = _version_tuple(old_label.removeprefix(prefix))
    except ValueError:
        raise ContentPackageError(
            str(source), [f"{old_label}: its version is not a version number"]
        ) from None
    new_version = _version_tuple(new_label.removeprefix(prefix))
    if new_version == old_version:
        raise ContentPackageError(str(source), [f"{new_label} is already installed"])
    if new_version < old_version:
        raise ContentPackageError(
            str(source),
            [
                f"{new_label} is lower than the installed {old_label}; "
                "downgrades are not supported"
            ],
        )
    return (loaded[0] if loaded else None), old_label


def _upgrade_dependents(
    old: ContentPackage, new: ContentPackage, others: list[ContentPackage]
) -> list[str]:
    """Packages that would not load with ``new`` in place of ``old``.

    The new version loads beside the others as an equal, not first, so a
    dependency cycle that the next normal load could not resolve is refused.
    """
    skipped: dict[str, str] = {}
    remaining = _load_all(
        [*((item.label, item.root) for item in others), (new.label, new.root)],
        skipped,
    )
    loaded = {item.label for item in remaining}
    problems = [
        f"package {item.label}: would not load with {new.label} in place of {old.label}"
        for item in others
        if item.label not in loaded
    ]
    if new.label not in loaded:
        problems.append(
            f"{new.label}: would not load with the installed packages: "
            f"{skipped.get(new.label, 'unknown reason')}"
        )
    return problems


def _used_keys(package: ContentPackage) -> tuple[set[tuple[str, str]], set[str]]:
    """The curriculum (id, version) pairs and language ids a package provides."""
    curricula = {
        (
            cast(str, item.document["curriculum_id"]),
            cast(str, item.document["curriculum_version"]),
        )
        for item in package.documents("curriculum")
    }
    return curricula, {item.stem for item in package.documents("knowledge")}


def _changed_curricula(
    old: ContentPackage, new: ContentPackage
) -> set[tuple[str, str]]:
    """Curriculum revisions in both packages that differ (Q-084).

    A revision differs when its content, its starting status, or whether a
    package approval counts for it differs: each of these is what a learner's
    review history was checked against.
    """
    from open_apprentice.curriculum.models import Curriculum
    from open_apprentice.curriculum.store import _content_digest

    def digests(
        package: ContentPackage,
    ) -> dict[tuple[str, str], tuple[str, str, bool]]:
        approvals = {
            (
                item.document.get("curriculum_id"),
                item.document.get("curriculum_version"),
                item.document.get("content_digest"),
            )
            for item in package.documents("approval")
        }
        result: dict[tuple[str, str], tuple[str, str, bool]] = {}
        for item in package.documents("curriculum"):
            curriculum = Curriculum.from_dict(item.document)
            key = (curriculum.curriculum_id, curriculum.curriculum_version)
            digest = _content_digest(curriculum)
            result[key] = (digest, curriculum.status.value, (*key, digest) in approvals)
        return result

    before, after = digests(old), digests(new)
    return {key for key in before.keys() & after.keys() if before[key] != after[key]}


def _scan_records(
    environment: LocalEnvironment,
    curricula: set[tuple[str, str]],
    languages: set[str],
) -> tuple[list[tuple[str, str]], list[str]]:
    """Record files that name the curricula or languages.

    Returns the (record, key description) matches and the problems for record
    folders that could not be read.
    """
    import yaml

    from open_apprentice.records.migration import parse_record, walk_records

    matches: list[tuple[str, str]] = []
    errors: list[OSError] = []
    for relative in walk_records(environment, errors):
        if _is_copy(relative):
            continue
        path = environment.control.joinpath(*PurePosixPath(relative).parts)
        if path.is_symlink() or not path.is_file():
            continue
        try:
            document = parse_record(relative, path.read_bytes().decode("utf-8"))
        except (OSError, ValueError, yaml.YAMLError):
            continue  # unreadable records are reported by `records check`
        found: list[tuple[str, str]] = []
        for value in _mappings(document):
            # Records are not schema-checked here: compare strings only.
            curriculum_id = value.get("curriculum_id")
            curriculum_version = value.get("curriculum_version")
            if (
                isinstance(curriculum_id, str)
                and isinstance(curriculum_version, str)
                and (curriculum_id, curriculum_version) in curricula
            ):
                found.append((relative, f"{curriculum_id}@{curriculum_version}"))
            language_id = value.get("language_id")
            if isinstance(language_id, str) and language_id in languages:
                found.append((relative, f"language {language_id}"))
        matches.extend(dict.fromkeys(found))
    # A folder that cannot be read may hold a use: refuse rather than guess.
    unreadable: list[str] = []
    for error in errors:
        where = Path(str(error.filename))
        try:
            relative = where.relative_to(environment.control).as_posix()
        except ValueError:
            relative = str(where)
        unreadable.append(
            f"{relative}: could not be read, so its records were not checked"
        )
    return matches, unreadable


def _is_copy(relative: str) -> bool:
    """Records that hold their own copy of package content (Q-080, C-012)."""
    return relative == "competency/profile.json" or relative.startswith(
        "assessments/definitions/"
    )


def _mappings(value: object) -> Iterable[dict[str, object]]:
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _mappings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _mappings(item)


def write_manifest(path: Path) -> tuple[str, ...]:
    """Rewrite the manifest's files list from the package's content files.

    The other fields keep their values and order. Nothing is written when a
    file is a symbolic link, outside the layout, or too large.
    """
    from open_apprentice.environment import atomic_write

    root = Path(path)
    if root.is_symlink() or not root.is_dir():
        raise ContentPackageError(str(root), ["the package is not a directory"])
    manifest_path = root / MANIFEST
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ContentPackageError(str(root), [f"no {MANIFEST} at the package root"])
    try:
        with manifest_path.open("rb") as manifest_file:
            data = manifest_file.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise ContentPackageError(
                str(root), [f"{MANIFEST}: larger than {MAX_FILE_BYTES} bytes"]
            )
        manifest: object = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ContentPackageError(str(root), [f"{MANIFEST}: not valid JSON"]) from exc
    except OSError as exc:
        raise ContentPackageError(
            str(root), [f"{MANIFEST}: unreadable: {exc.strerror or exc}"]
        ) from exc
    if not isinstance(manifest, dict):
        raise ContentPackageError(str(root), [f"{MANIFEST}: not a JSON object"])
    problems: list[str] = []
    files: list[dict[str, str]] = []
    walk_errors: list[OSError] = []
    for directory, subdirectories, names in os.walk(
        root, onerror=walk_errors.append, followlinks=False
    ):
        base = Path(directory)
        subdirectories[:] = sorted(name for name in subdirectories if not _hidden(name))
        for name in sorted([*subdirectories, *names]):
            entry = base / name
            relative = entry.relative_to(root).as_posix()
            if _hidden(name) or relative == MANIFEST:
                continue
            if entry.is_symlink():
                problems.append(f"{relative}: symbolic link")
            elif entry.is_file():
                if not any(pattern.fullmatch(relative) for pattern, _ in _KINDS):
                    problems.append(f"{relative}: not a content file; use {_LAYOUT}")
                elif entry.stat().st_size > MAX_FILE_BYTES:
                    problems.append(f"{relative}: larger than {MAX_FILE_BYTES} bytes")
                else:
                    digest = hashlib.sha256(entry.read_bytes()).hexdigest()
                    files.append({"path": relative, "sha256": digest})
    for error in walk_errors:
        where = Path(str(error.filename))
        relative = (
            where.relative_to(root).as_posix()
            if where.is_relative_to(root)
            else str(where)
        )
        problems.append(f"{relative}: could not be read, so its files were not listed")
    if problems:
        raise ContentPackageError(str(root), problems)
    files.sort(key=lambda item: item["path"])
    manifest["files"] = files
    atomic_write(
        manifest_path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    return tuple(item["path"] for item in files)


def _require_label(package: ContentPackage, label: str, source: Path) -> None:
    if package.label != label:
        raise ContentPackageError(
            str(source),
            [
                f"{MANIFEST}: changed while it was being installed ({label} became "
                f"{package.label})"
            ],
        )


def installed_packages(environment: LocalEnvironment) -> InstalledContent:
    """Load every installed package, skipping any that fails its checks.

    A package may use content from another installed package, whatever their
    names, so packages that fail are retried until no more of them load.
    """
    content_root = safe_child(environment.control, CONTENT_DIRECTORY)
    if not content_root.is_dir():
        return InstalledContent((), ())
    pending: list[tuple[str, Path]] = []
    skipped: dict[str, str] = {}
    try:
        package_directories = sorted(content_root.iterdir())
    except OSError as exc:
        return InstalledContent(
            (), ((CONTENT_DIRECTORY, f"unreadable: {exc.strerror or exc}"),)
        )
    for package_directory in package_directories:
        if package_directory.name.startswith("."):
            continue
        if package_directory.is_symlink() or not package_directory.is_dir():
            skipped[package_directory.name] = "not a package directory"
            continue
        try:
            version_directories = sorted(package_directory.iterdir())
            # A folder that can be listed but not searched names its versions
            # without letting them be inspected: it is unreadable too.
            for version_directory in version_directories:
                try:
                    version_directory.lstat()
                except FileNotFoundError:
                    pass  # removed since it was listed; skipped below
        except OSError as exc:
            skipped[package_directory.name] = f"unreadable: {exc.strerror or exc}"
            continue
        for version_directory in version_directories:
            label = f"{package_directory.name}@{version_directory.name}"
            if version_directory.is_symlink() or not version_directory.is_dir():
                skipped[label] = "not a package directory"
                continue
            pending.append((label, version_directory))
    packages = _load_all(pending, skipped)
    return InstalledContent(tuple(packages), tuple(sorted(skipped.items())))


def _load_all(
    pending: list[tuple[str, Path]],
    skipped: dict[str, str],
    seed: Sequence[ContentPackage] = (),
) -> list[ContentPackage]:
    """Load package directories, retrying failures until no more load.

    ``seed`` packages count as loaded from the start.
    """
    packages: list[ContentPackage] = list(seed)
    progress = True
    while pending and progress:
        progress = False
        failed: list[tuple[str, Path]] = []
        for label, directory in pending:
            reason = _load_reason(directory, label, packages)
            if isinstance(reason, ContentPackage):
                packages.append(reason)
                skipped.pop(label, None)
                progress = True
            else:
                skipped[label] = reason
                failed.append((label, directory))
        pending = failed
    return packages


def _load_reason(
    directory: Path, label: str, packages: list[ContentPackage]
) -> ContentPackage | str:
    """The loaded package, or why it was skipped."""
    try:
        package = validate_package(directory, installed=packages)
    except ContentPackageError as exc:
        return "; ".join(exc.problems)
    except OSError as exc:
        return f"unreadable: {exc.strerror or exc}"
    if package.label != label:
        return f"its manifest declares {package.label}"
    return package


def content_sources(environment: LocalEnvironment) -> dict[tuple[str, ...], str]:
    """(kind, id[, version]) -> the label of the installed package that holds it.

    Bundled content is not listed; its source is the core package.
    """
    return {
        key: package.label
        for package in installed_packages(environment).packages
        for key in _content_keys(package)
    }


def installed_documents(
    environment: LocalEnvironment | None, kind: str
) -> tuple[tuple[ContentPackage, ContentFile], ...]:
    """Every document of one kind in the installed packages that load."""
    if environment is None:
        return ()
    return tuple(
        (package, item)
        for package in installed_packages(environment).packages
        for item in package.documents(kind)
    )


# --------------------------------------------------------------------- checks


def _read_manifest(root: Path) -> dict[str, object]:
    if root.is_symlink() or not root.is_dir():
        raise ContentPackageError(str(root), ["the package is not a directory"])
    path = root / MANIFEST
    if path.is_symlink() or not path.is_file():
        raise ContentPackageError(str(root), [f"no {MANIFEST} at the package root"])
    try:
        with path.open("rb") as manifest_file:
            data = manifest_file.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise ContentPackageError(
                str(root), [f"{MANIFEST}: larger than {MAX_FILE_BYTES} bytes"]
            )
        raw: object = json.loads(data.decode("utf-8"))
        validate_document(raw, "content_package")
    except UnicodeDecodeError as exc:
        raise ContentPackageError(str(root), [f"{MANIFEST}: not valid UTF-8"]) from exc
    except OSError as exc:
        raise ContentPackageError(
            str(root), [f"{MANIFEST}: unreadable: {exc.strerror or exc}"]
        ) from exc
    except json.JSONDecodeError as exc:
        raise ContentPackageError(
            str(root), [f"{MANIFEST}: not valid JSON: {exc.msg}"]
        ) from exc
    except (InvalidInputError, UnsupportedEnvironmentError) as exc:
        raise ContentPackageError(str(root), [f"{MANIFEST}: {exc}"]) from exc
    return cast(dict[str, object], raw)


def _listed_files(
    manifest: dict[str, object], problems: list[str]
) -> dict[str, tuple[str, str, str]]:
    """Listed path -> (kind, stem, digest), for the paths that are safe."""
    listed: dict[str, tuple[str, str, str]] = {}
    for entry in cast(list[dict[str, str]], manifest["files"]):
        relative = entry["path"]
        pure = PurePosixPath(relative)
        if (
            pure.is_absolute()
            or ".." in pure.parts
            or "\\" in relative
            or str(pure) != relative
        ):
            problems.append(f"{relative}: outside the package")
            continue
        if relative in listed:
            problems.append(f"{relative}: listed more than once")
            continue
        for pattern, kind in _KINDS:
            match = pattern.fullmatch(relative)
            if match:
                listed[relative] = (kind, match.group(1), entry["sha256"])
                break
        else:
            problems.append(f"{relative}: not a content file; use {_LAYOUT}")
    return listed


def _hidden(name: str) -> bool:
    """Hidden paths, such as .git/, are never read, listed, or installed."""
    return name.startswith(".")


def _unlisted_entries(root: Path, listed: set[str]) -> list[str]:
    problems: list[str] = []
    for directory, subdirectories, names in os.walk(root, followlinks=False):
        base = Path(directory)
        subdirectories[:] = [name for name in subdirectories if not _hidden(name)]
        for name in sorted([*subdirectories, *names]):
            if _hidden(name):
                continue
            path = base / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                if relative not in listed:
                    problems.append(f"{relative}: symbolic link")
                continue
            if path.is_file() and relative != MANIFEST and relative not in listed:
                problems.append(f"{relative}: not listed in {MANIFEST}")
    return problems


def _read_listed(
    root: Path, relative: str, digest: str, problems: list[str]
) -> dict[str, object] | None:
    path = root.joinpath(*PurePosixPath(relative).parts)
    if path.is_symlink():
        problems.append(f"{relative}: symbolic link")
        return None
    if not path.is_file():
        problems.append(f"{relative}: missing")
        return None
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            problems.append(f"{relative}: larger than {MAX_FILE_BYTES} bytes")
            return None
        data = path.read_bytes()
    except OSError as exc:
        problems.append(f"{relative}: unreadable: {exc.strerror or exc}")
        return None
    if hashlib.sha256(data).hexdigest() != digest:
        problems.append(f"{relative}: digest does not match {MANIFEST}")
        return None
    try:
        value: object = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        problems.append(f"{relative}: not valid JSON")
        return None
    if not isinstance(value, dict):
        problems.append(f"{relative}: must contain a JSON object")
        return None
    return cast(dict[str, object], value)


def _check_documents(
    content_files: list[ContentFile], problems: list[str]
) -> list[ContentFile]:
    """Validate each document for its kind; keep the ones that pass."""
    valid: list[ContentFile] = []
    for item in content_files:
        try:
            expected = _identity(item)
        except (InvalidInputError, UnsupportedEnvironmentError) as exc:
            problems.append(f"{item.path}: {exc}")
            continue
        if item.stem != expected:
            problems.append(
                f"{item.path}: declares {expected}; name it {expected}.json"
            )
            continue
        valid.append(item)
    return valid


def _identity(item: ContentFile) -> str:
    """Validate a document and return the file stem it must have."""
    from open_apprentice.assessment.models import assessment_from_dict
    from open_apprentice.competency.taxonomy import taxonomy_document_from_dict
    from open_apprentice.curriculum.generation import knowledge_fingerprint
    from open_apprentice.curriculum.models import Curriculum, CurriculumStatus
    from open_apprentice.knowledge.models import LanguageKnowledge

    document = item.document
    if item.kind == "knowledge":
        return LanguageKnowledge.from_dict(document).language.language_id
    if item.kind == "snapshot":
        fingerprint = knowledge_fingerprint(LanguageKnowledge.from_dict(document))
        return fingerprint.removeprefix("sha256:")
    if item.kind == "curriculum":
        curriculum = Curriculum.from_dict(document)
        if curriculum.status not in {
            CurriculumStatus.DRAFT,
            CurriculumStatus.GENERATED,
        }:
            raise InvalidInputError(
                "a packaged curriculum must be draft or generated; ship its "
                "approval as a record under curricula/approvals/"
            )
        return f"{curriculum.curriculum_id}-{curriculum.curriculum_version}"
    if item.kind == "approval":
        validate_document(document, "curriculum_approval")
        return f"{document['curriculum_id']}-{document['curriculum_version']}"
    if item.kind == "taxonomy":
        taxonomy = taxonomy_document_from_dict(document)
        return f"{taxonomy.taxonomy_id}-{taxonomy.taxonomy_version}"
    validate_document(document, "assessment_definition")
    assessment = assessment_from_dict(document)
    return f"{assessment.assessment_id}-{assessment.version}"


def _cross_reference_problems(
    package: ContentPackage, installed: tuple[ContentPackage, ...]
) -> list[str]:
    from open_apprentice.competency.taxonomy import (
        taxonomy_document_from_dict,
        validate_taxonomy_document,
    )
    from open_apprentice.curriculum.generation import knowledge_fingerprint
    from open_apprentice.curriculum.models import Curriculum
    from open_apprentice.curriculum.store import _content_digest
    from open_apprentice.knowledge.models import LanguageKnowledge

    problems: list[str] = []
    curricula = {
        (curriculum.curriculum_id, curriculum.curriculum_version): curriculum
        for curriculum in (
            Curriculum.from_dict(item.document)
            for item in package.documents("curriculum")
        )
    }
    for item in package.documents("curriculum"):
        curriculum = Curriculum.from_dict(item.document)
        snapshot = _snapshot_document(
            curriculum.knowledge_snapshot_ref, package, installed
        )
        if snapshot is None:
            problems.append(
                f"{item.path}: its knowledge snapshot "
                f"{curriculum.knowledge_snapshot_ref} is neither in the package "
                "nor bundled"
            )
        elif (
            knowledge_fingerprint(LanguageKnowledge.from_dict(snapshot))
            != curriculum.knowledge_model_fingerprint
        ):
            problems.append(
                f"{item.path}: its knowledge model fingerprint "
                f"{curriculum.knowledge_model_fingerprint} does not match its "
                "knowledge snapshot"
            )
    for item in package.documents("approval"):
        key = (
            cast(str, item.document["curriculum_id"]),
            cast(str, item.document["curriculum_version"]),
        )
        reference = f"{key[0]}@{key[1]}"
        if key not in curricula:
            problems.append(
                f"{item.path}: approves {reference}, which is not in this package"
            )
        elif item.document["content_digest"] != _content_digest(curricula[key]):
            problems.append(f"{item.path}: does not match the content of {reference}")
    for item in package.documents("taxonomy"):
        taxonomy = taxonomy_document_from_dict(item.document)
        key = (taxonomy.curriculum_id, taxonomy.curriculum_version)
        mapped = curricula.get(key) or _known_curriculum(key, installed)
        if mapped is None:
            problems.append(
                f"{item.path}: maps curriculum {key[0]}@{key[1]}, which is "
                "neither in the package, bundled, nor installed"
            )
            continue
        snapshot = _snapshot_document(mapped.knowledge_snapshot_ref, package, installed)
        if snapshot is None:
            continue
        try:
            validate_taxonomy_document(
                taxonomy, mapped, LanguageKnowledge.from_dict(snapshot)
            )
        except InvalidInputError as exc:
            problems.append(f"{item.path}: {exc}")
    return problems


def _snapshot_document(
    reference: str,
    package: ContentPackage,
    installed: tuple[ContentPackage, ...],
) -> dict[str, object] | None:
    stem = reference.removeprefix("sha256:")
    for candidate in (package, *installed):
        for item in candidate.documents("snapshot"):
            if item.stem == stem:
                return item.document
    resource = files("open_apprentice").joinpath(
        "curricula", "snapshots", f"{stem}.json"
    )
    if resource.is_file():
        return cast(dict[str, object], json.loads(resource.read_text("utf-8")))
    return None


def _known_curriculum(
    key: tuple[str, str], installed: tuple[ContentPackage, ...]
) -> Curriculum | None:
    from open_apprentice.curriculum.models import Curriculum

    for curriculum in _bundled_curricula():
        if (curriculum.curriculum_id, curriculum.curriculum_version) == key:
            return curriculum
    for package in installed:
        for item in package.documents("curriculum"):
            curriculum = Curriculum.from_dict(item.document)
            if (curriculum.curriculum_id, curriculum.curriculum_version) == key:
                return curriculum
    return None


@cache
def _bundled_curricula() -> list[Curriculum]:
    from open_apprentice.curriculum.models import Curriculum

    directory = files("open_apprentice").joinpath("curricula")
    return [
        Curriculum.from_dict(json.loads(resource.read_text("utf-8")))
        for resource in sorted(directory.iterdir(), key=lambda item: item.name)
        if resource.name.endswith(".json")
    ]


def _content_keys(package: ContentPackage) -> dict[tuple[str, ...], tuple[str, str]]:
    """Identity -> (file path, description) for the content a package adds."""
    keys: dict[tuple[str, ...], tuple[str, str]] = {}
    for item in package.files:
        if item.kind == "knowledge":
            keys[("knowledge", item.stem)] = (
                item.path,
                f"a knowledge model for {item.stem}",
            )
        elif item.kind in {"curriculum", "taxonomy", "assessment"}:
            identifier, version = _id_and_version(item)
            keys[(item.kind, identifier, version)] = (
                item.path,
                f"{item.kind} {identifier}@{version}",
            )
    return keys


def _id_and_version(item: ContentFile) -> tuple[str, str]:
    document = item.document
    if item.kind == "curriculum":
        return (
            cast(str, document["curriculum_id"]),
            cast(str, document["curriculum_version"]),
        )
    if item.kind == "taxonomy":
        return (
            cast(str, document["taxonomy_id"]),
            cast(str, document["taxonomy_version"]),
        )
    return cast(str, document["assessment_id"]), cast(str, document["version"])


@cache
def _bundled_keys() -> frozenset[tuple[str, ...]]:
    from open_apprentice.assessment.catalog import bundled_assessments
    from open_apprentice.competency.taxonomy import BundledTaxonomyStore

    keys: set[tuple[str, ...]] = set()
    knowledge = files("open_apprentice").joinpath("knowledge")
    keys.update(
        ("knowledge", resource.name.removesuffix(".json"))
        for resource in knowledge.iterdir()
        if resource.name.endswith(".json")
    )
    for curriculum in _bundled_curricula():
        keys.add(
            ("curriculum", curriculum.curriculum_id, curriculum.curriculum_version)
        )
    keys.update(
        ("taxonomy", item.taxonomy_id, item.taxonomy_version)
        for item in BundledTaxonomyStore().list()
    )
    keys.update(
        ("assessment", item.assessment_id, item.version)
        for item in bundled_assessments()
    )
    return frozenset(keys)


def _collision_problems(
    package: ContentPackage, installed: tuple[ContentPackage, ...]
) -> list[str]:
    problems: list[str] = []
    bundled = _bundled_keys()
    others = {
        key: other
        for other in installed
        if other.label != package.label
        for key in _content_keys(other)
    }
    for key, (path, description) in _content_keys(package).items():
        if key in bundled:
            problems.append(f"{path}: {description} is already bundled")
        elif key in others:
            problems.append(
                f"{path}: {description} is already in installed package "
                f"{others[key].label}"
            )
    for other in installed:
        if other.label == package.label and other.root != package.root:
            problems.append(f"{package.label} is already installed")
    return problems


def _digest_of(manifest: dict[str, object], relative: str) -> str:
    for entry in cast(list[dict[str, str]], manifest["files"]):
        if entry["path"] == relative:
            return entry["sha256"]
    return ""


def _version_tuple(value: object) -> tuple[int, int, int]:
    major, minor, patch = (int(part) for part in str(value).split("."))
    return major, minor, patch
