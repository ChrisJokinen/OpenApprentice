"""Options, prompts, logging, and output shared by the command modules."""

from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from open_apprentice.environment import (
    LocalEnvironment,
)
from open_apprentice.errors import (
    UnsafePathError,
)
from open_apprentice.local import (
    LocalServices,
)

LOG = logging.getLogger("open_apprentice")


def add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--path", dest="environment_path", default=argparse.SUPPRESS)
    parser.add_argument(
        "--quiet", dest="quiet", action="store_true", default=argparse.SUPPRESS
    )
    parser.add_argument(
        "--verbose", dest="verbose", action="store_true", default=argparse.SUPPRESS
    )


def add_run_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--output", type=Path, help="also write the result JSON to this new file"
    )
    add_consent_options(parser)


def add_consent_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--provider", help="provider ID; default: the selected one")
    parser.add_argument(
        "--yes", action="store_true", help="send without asking (never approves)"
    )
    add_common_options(parser)


def is_interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def confirm(prompt: str, *, yes: bool, interactive: bool) -> bool:
    if yes:
        return True
    if not interactive:
        return False
    answer = input(f"{prompt} [y/N] ").strip().lower()
    return answer in {"y", "yes"}


def environment_path(args: argparse.Namespace) -> Path:
    explicit = getattr(args, "environment_path", None)
    selected = explicit or os.environ.get("OPEN_APPRENTICE_HOME") or os.getcwd()
    return Path(selected).expanduser()


def setup_logging(environment: LocalEnvironment, verbose: bool) -> None:
    logger = logging.getLogger("open_apprentice")
    for existing_handler in logger.handlers[:]:
        logger.removeHandler(existing_handler)
        existing_handler.close()
    if not environment.control.is_dir():
        return
    try:
        log_path = environment.logs_path
    except UnsafePathError:
        return
    if not log_path.parent.is_dir():
        return
    handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(
        logging.Formatter(
            '{"time":"%(asctime)s","level":"%(levelname)s",'
            '"event":"%(message)s","diagnostic_id":"%(diagnostic_id)s"}'
        )
    )
    logger.addHandler(handler)
    if os.name == "posix":
        os.chmod(log_path, 0o600)
    logger.setLevel(logging.DEBUG if verbose else logging.WARNING)
    logger.propagate = False


def log_failure(message: str) -> str:
    diagnostic_id = str(uuid4())
    if LOG.handlers:
        LOG.error(message, extra={"diagnostic_id": diagnostic_id})
    return diagnostic_id


def print_key_values(items: dict[str, object]) -> None:
    for key, value in items.items():
        if isinstance(value, list):
            value = ", ".join(str(entry) for entry in value) if value else "none"
        print(f"{key.replace('_', ' ').capitalize()}: {value}")


def json_text(value: object) -> str:
    return json.dumps(
        value,
        indent=2,
        ensure_ascii=False,
        default=lambda item: item.value if hasattr(item, "value") else str(item),
    )


def ask(prompt: str) -> bool:
    # Prompts go to standard error so standard output stays the result JSON.
    print(prompt, end="", file=sys.stderr, flush=True)
    try:
        answer = input()
    except EOFError:  # Ctrl-D is a no, so the decline or rejection path runs.
        print(file=sys.stderr)
        return False
    return answer.strip().lower() in {"y", "yes"}


CommandFactory = Callable[[str, str], argparse.ArgumentParser]


@dataclass(frozen=True)
class CommandContext:
    """What a command handler gets besides its arguments."""

    environment: LocalEnvironment
    services: LocalServices
    interactive: bool
    quiet: bool
