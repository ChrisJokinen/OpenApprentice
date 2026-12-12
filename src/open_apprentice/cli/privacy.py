"""`privacy` commands."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from open_apprentice.cli._common import (
    CommandFactory,
    add_common_options,
    confirm,
    json_text,
)
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.feedback.models import (
    ConsentPurpose,
    aggregate_suppressed,
)
from open_apprentice.feedback.store import LocalFeedbackStore


def run_privacy(
    args: argparse.Namespace, environment: LocalEnvironment, interactive: bool
) -> int:
    store = LocalFeedbackStore(environment)
    action = args.privacy_command
    if action == "status":
        settings = store.settings()
        print(
            json_text(
                {
                    "telemetry_enabled": settings["telemetry_enabled"],
                    "purposes": settings["purposes"],
                    "minimum_cohort_size": settings["minimum_cohort_size"],
                    "transmission_available": False,
                    "automatic_uploads": False,
                }
            )
        )
        return 0
    if action == "inspect":
        print(json_text(store.inventory()))
        return 0
    if action == "settings":
        if args.purpose is None and args.minimum_cohort_size is None:
            print(json_text(store.settings()))
            return 0
        if args.purpose is not None and args.enable == args.disable:
            raise InvalidInputError(
                "Choose exactly one of --enable or --disable when changing a purpose."
            )
        if args.purpose is None and (args.enable or args.disable):
            raise InvalidInputError("--enable/--disable requires --purpose.")
        if args.purpose is not None:
            purpose = ConsentPurpose(args.purpose)
            enabled = args.enable
            purpose_disclosure = {
                ConsentPurpose.FRAMEWORK_DIAGNOSTICS: (
                    "This purpose covers structured framework diagnostic reports; "
                    "the user must inspect and manually export each report."
                ),
                ConsentPurpose.CURRICULUM_FEEDBACK: (
                    "This purpose covers reviewed feedback about public curriculum "
                    "content; no learner history is read."
                ),
                ConsentPurpose.LEARNING_STATISTICS: (
                    "This purpose covers fixed-category cohort aggregates with a "
                    "broad week and public IDs; contributor counts are unverified."
                ),
                ConsentPurpose.LANGUAGE_KNOWLEDGE: (
                    "This purpose covers reviewed language-knowledge correction "
                    "proposals and their public source references."
                ),
                ConsentPurpose.FEATURE_USAGE: (
                    "Feature-usage collection is not implemented and no such data "
                    "is currently recorded."
                ),
            }[purpose]
            print(purpose_disclosure)
            if not confirm(
                f"Record {purpose.value} consent as "
                f"{'enabled' if enabled else 'disabled'}? "
                "This does not authorize an automatic upload.",
                yes=args.yes,
                interactive=interactive,
            ):
                raise InvalidInputError("Purpose consent update cancelled.")
            store.set_purpose(purpose, enabled)
        if args.minimum_cohort_size is not None:
            store.set_minimum_cohort_size(args.minimum_cohort_size)
        print(json_text(store.settings()))
        return 0
    if action == "telemetry":
        enabled = args.state == "enable"
        if not confirm(
            (
                "Enable the local telemetry consent switch? No sender or destination "
                "is configured, so no information will be transmitted."
                if enabled
                else "Disable telemetry consent? Locally retained aggregates will "
                "remain blocked and can be deleted with privacy clear-pending."
            ),
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Telemetry consent update cancelled.")
        store.set_telemetry(enabled)
        print(
            f"Telemetry consent {'enabled' if enabled else 'disabled'}. "
            "No external sender or destination is implemented."
        )
        return 0
    if action == "pending":
        pending = []
        settings = store.settings()
        for event in store.list_aggregates():
            preview = store.aggregate_payload(event)
            suppressed = aggregate_suppressed(
                event,
                minimum_cohort_size=settings["minimum_cohort_size"],
            )
            pending.append(
                {
                    "aggregate_id": event.aggregate_id,
                    "event_type": event.event_type.value,
                    "time_window": event.time_window,
                    "cohort_size": None if suppressed else event.cohort_size,
                    "status": "suppressed" if suppressed else "pending_local_review",
                    "purpose": event.purpose.value,
                    "purpose_consent_enabled": settings["purposes"][
                        event.purpose.value
                    ]["enabled"],
                    "telemetry_enabled": settings["telemetry_enabled"],
                    "will_transmit": preview["will_transmit"],
                }
            )
        print(json_text({"pending_local_aggregates": pending}))
        return 0
    if action == "preview":
        events = store.list_aggregates()
        if args.aggregate_id:
            events = tuple(
                item for item in events if item.aggregate_id == args.aggregate_id
            )
            if not events:
                raise InvalidInputError(
                    f"No aggregate event exists with ID {args.aggregate_id!r}."
                )
        print(
            json_text(
                {"previews": [store.aggregate_payload(event) for event in events]}
            )
        )
        return 0
    if action == "clear-pending":
        if not confirm(
            "Delete all locally stored aggregate feedback candidates? Student records "
            "and feedback drafts will not be changed.",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Pending aggregate deletion cancelled.")
        count = store.clear_aggregates(confirmed=True)
        print(
            f"Deleted {count} local aggregate candidate(s); student records unchanged."
        )
        return 0
    if action == "export":
        settings = store.settings()
        payload = {
            "schema_version": 1,
            "privacy_settings": settings,
            "aggregate_candidates": [
                event.to_dict()
                for event in store.list_aggregates()
                if not aggregate_suppressed(
                    event,
                    minimum_cohort_size=settings["minimum_cohort_size"],
                )
            ],
            "student_records_included": False,
            "external_submissions_included": False,
        }
        destination = args.destination.expanduser()
        if destination.exists():
            raise InvalidInputError(
                f"Refusing to overwrite existing export: {destination}"
            )
        atomic_write(
            destination,
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )
        print(
            f"Exported privacy settings and aggregate candidates to "
            f"{args.destination}; student records were not included."
        )
        return 0
    raise InvalidInputError(f"Unsupported privacy command {action!r}.")


def add_privacy_parser(command: CommandFactory) -> None:
    privacy_parser = command("privacy", "inspect local privacy settings and controls")
    privacy_commands = privacy_parser.add_subparsers(
        dest="privacy_command", required=True
    )
    for action, help_text in (
        ("status", "show telemetry state and purpose-specific consent"),
        ("inspect", "show local data locations and sharing boundaries"),
        ("pending", "list local aggregate candidates awaiting review"),
        ("clear-pending", "delete all local aggregate candidates"),
    ):
        leaf = privacy_commands.add_parser(action, help=help_text)
        if action == "clear-pending":
            leaf.add_argument("--yes", action="store_true")
        add_common_options(leaf)
    privacy_settings = privacy_commands.add_parser(
        "settings", help="inspect or change purpose-specific consent and threshold"
    )
    privacy_settings.add_argument(
        "--purpose", choices=[item.value for item in ConsentPurpose]
    )
    privacy_settings_choice = privacy_settings.add_mutually_exclusive_group()
    privacy_settings_choice.add_argument("--enable", action="store_true")
    privacy_settings_choice.add_argument("--disable", action="store_true")
    privacy_settings.add_argument("--minimum-cohort-size", type=int)
    privacy_settings.add_argument("--yes", action="store_true")
    add_common_options(privacy_settings)
    privacy_telemetry = privacy_commands.add_parser(
        "telemetry",
        help="explicitly enable or disable the local telemetry consent switch",
    )
    privacy_telemetry.add_argument("state", choices=["enable", "disable"])
    privacy_telemetry.add_argument("--yes", action="store_true")
    add_common_options(privacy_telemetry)
    privacy_preview = privacy_commands.add_parser(
        "preview", help="show the exact aggregate payload and transmission blockers"
    )
    privacy_preview.add_argument("aggregate_id", nargs="?")
    add_common_options(privacy_preview)
    privacy_export = privacy_commands.add_parser(
        "export", help="export privacy settings and aggregate candidates locally"
    )
    privacy_export.add_argument("destination", type=Path)
    add_common_options(privacy_export)
