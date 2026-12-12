"""`sandbox` commands: the container sandbox for learner tests."""

from __future__ import annotations

import argparse
from typing import cast

from open_apprentice.cli._common import CommandFactory, add_common_options
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.language_intelligence.contract import (
    AdapterCapability,
    TestExecutionAdapter,
)
from open_apprentice.language_intelligence.registry import language_registry
from open_apprentice.sandbox import DEFAULT_LIMITS, ContainerSandbox, detect_runtime


def run_sandbox(args: argparse.Namespace) -> int:
    """Report or prepare the sandbox; needs no local environment (AC-9)."""
    detection = detect_runtime()
    registry = language_registry()
    if args.sandbox_command == "pull":
        adapter = registry.require(
            args.language_id, AdapterCapability.TEST_EXECUTION, "test execution"
        )
        if detection.runtime is None:
            raise InvalidInputError(
                "No usable container runtime: " + " ".join(detection.notes)
            )
        sandbox = ContainerSandbox(detection.runtime)
        for image in cast(TestExecutionAdapter, adapter).sandbox_images():
            print(f"Pulling {image.label} ...")
            sandbox.pull(image)
            print(f"Pulled {image.label} for {image.toolchain_version}.")
        return 0
    runtime = detection.runtime
    print(f"Runtime: {runtime.describe() if runtime else 'none usable'}")
    for note in detection.notes:
        print(f"  {note}")
    print(f"Limits: {DEFAULT_LIMITS.describe()}")
    print("Tests run with no network, a read-only root filesystem, all capabilities")
    print("dropped, and only a disposable copy of the project mounted.")
    inspector = ContainerSandbox(runtime) if runtime else None
    for adapter in registry.adapters():
        if AdapterCapability.TEST_EXECUTION not in adapter.capabilities:
            continue
        for image in cast(TestExecutionAdapter, adapter).sandbox_images():
            present = (
                "present"
                if inspector and inspector.image_present(image)
                else "not present"
                if inspector
                else "unknown"
            )
            print(
                f"{adapter.language_id} {image.toolchain_version}: {image.label} "
                f"({present})"
            )
    return 0


def add_sandbox_parser(command: CommandFactory) -> None:
    sandbox_parser = command(
        "sandbox", "inspect the container sandbox that runs learner tests"
    )
    sandbox_commands = sandbox_parser.add_subparsers(
        dest="sandbox_command", required=True
    )
    sandbox_status = sandbox_commands.add_parser(
        "status", help="show the container runtime, limits, and pinned images"
    )
    add_common_options(sandbox_status)
    sandbox_pull = sandbox_commands.add_parser(
        "pull", help="download a language's pinned sandbox images (uses network)"
    )
    sandbox_pull.add_argument("language_id")
    add_common_options(sandbox_pull)
