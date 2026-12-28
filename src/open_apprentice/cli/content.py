"""`content` commands: local content packages (FEATURE-036, ADR 0026)."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from open_apprentice.cli._common import CommandFactory, add_common_options
from open_apprentice.competency.taxonomy import (
    taxonomy_document_from_dict,
    uncovered_engineering_areas,
)
from open_apprentice.content import (
    MANIFEST,
    ContentPackage,
    ContentPackageError,
    install_package,
    installed_packages,
    remove_package,
    upgrade_package,
    validate_package,
    write_manifest,
)
from open_apprentice.environment import LocalEnvironment


def _summary(package: ContentPackage) -> str:
    kinds = Counter(item.kind for item in package.files)
    return ", ".join(f"{count} {kind}" for kind, count in sorted(kinds.items()))


def _coverage_lines(package: ContentPackage) -> list[str]:
    """Report, per taxonomy, the engineering areas it does not cover yet."""
    lines = []
    for item in package.documents("taxonomy"):
        document = taxonomy_document_from_dict(item.document)
        missing = uncovered_engineering_areas(document)
        if missing:
            lines.append(
                f"{document.version_label}: engineering areas not covered: "
                + ", ".join(area.value for area in missing)
                + "."
            )
        else:
            lines.append(
                f"{document.version_label}: every engineering area is covered."
            )
    return lines


def _print_valid(package: ContentPackage) -> None:
    print(
        f"{package.label} is valid: {len(package.files)} files ({_summary(package)})."
    )
    for line in _coverage_lines(package):
        print(line)


def run_content_validate(args: argparse.Namespace) -> int:
    """Check a package without an environment; nothing is written."""
    package = validate_package(args.package)
    _print_valid(package)
    return 0


def run_content_manifest(args: argparse.Namespace) -> int:
    """Write the manifest's files list, then report the package's checks."""
    listed = write_manifest(args.package)
    print(f"Wrote {len(listed)} files to {args.package / MANIFEST}.")
    try:
        package = validate_package(args.package)
    except ContentPackageError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    _print_valid(package)
    return 0


def run_content(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    if args.content_command == "install":
        package = install_package(environment, args.package)
        print(f"Installed {package.label} to {package.root}.")
        return 0
    if args.content_command == "remove":
        print(f"Removed {remove_package(environment, args.label)}.")
        return 0
    if args.content_command == "upgrade":
        old_label, new_label = upgrade_package(environment, args.package)
        print(f"Upgraded {old_label} to {new_label}.")
        return 0
    installed = installed_packages(environment)
    if not installed.packages and not installed.skipped:
        print("No content packages are installed.")
    for package in installed.packages:
        print(
            f"{package.label}: {package.name} "
            f"({package.license}; {len(package.files)} files)"
        )
    for label, reason in installed.skipped:
        print(f"{label}: skipped: {reason}")
    return 0


def add_content_parser(command: CommandFactory) -> None:
    content_parser = command(
        "content",
        "validate, manifest, install, upgrade, remove, and list content packages",
    )
    content_commands = content_parser.add_subparsers(
        dest="content_command", required=True
    )
    validate = content_commands.add_parser(
        "validate", help="check a content package directory without installing it"
    )
    validate.add_argument("package", type=Path, help="content package directory")
    add_common_options(validate)
    manifest = content_commands.add_parser(
        "manifest", help="write a content package's file list and digests"
    )
    manifest.add_argument("package", type=Path, help="content package directory")
    add_common_options(manifest)
    install = content_commands.add_parser(
        "install", help="validate a content package and install a copy"
    )
    install.add_argument("package", type=Path, help="content package directory")
    add_common_options(install)
    remove = content_commands.add_parser(
        "remove", help="remove an installed content package that nothing uses"
    )
    remove.add_argument("label", help="installed package, as id@version")
    add_common_options(remove)
    upgrade = content_commands.add_parser(
        "upgrade", help="replace an installed content package with a higher version"
    )
    upgrade.add_argument("package", type=Path, help="content package directory")
    add_common_options(upgrade)
    listing = content_commands.add_parser(
        "list", help="list installed content packages"
    )
    add_common_options(listing)
