"""`statistics` commands."""

from __future__ import annotations

import argparse
from pathlib import Path
from uuid import uuid4

from open_apprentice import __version__
from open_apprentice.cli._common import (
    CommandFactory,
    add_common_options,
    confirm,
    json_text,
)
from open_apprentice.environment import (
    LocalEnvironment,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.feedback.models import (
    AGGREGATE_CATEGORIES,
    AggregateType,
    aggregate_suppressed,
)
from open_apprentice.feedback.store import LocalFeedbackStore


def _parse_aggregate_counts(values: list[str]) -> dict[str, int]:
    result: dict[str, int] = {}
    for item in values:
        category, separator, raw_count = item.partition("=")
        if not separator or not category or not raw_count:
            raise InvalidInputError("Aggregate counts must use CATEGORY=INTEGER.")
        if category in result:
            raise InvalidInputError(f"Duplicate aggregate category {category!r}.")
        try:
            count = int(raw_count)
        except ValueError as exc:
            raise InvalidInputError(
                f"Aggregate count for {category!r} must be an integer."
            ) from exc
        if count < 0:
            raise InvalidInputError("Aggregate counts cannot be negative.")
        result[category] = count
    return result


def run_statistics(
    args: argparse.Namespace, environment: LocalEnvironment, interactive: bool
) -> int:
    store = LocalFeedbackStore(environment)
    if args.statistics_command == "export":
        document = store.aggregate_export()
        print(json_text(document))
        if not confirm(
            f"Write these aggregate statistics to {args.file} for manual "
            "submission? Nothing will be sent.",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Aggregate export cancelled.")
        store.write_aggregate_export(document, args.file)
        aggregates = document["aggregates"]
        assert isinstance(aggregates, list)
        print(
            f"Exported {len(aggregates)} aggregate(s) to {args.file} for manual "
            "submission; nothing was sent."
        )
        return 0
    if args.statistics_command == "record":
        event_type = AggregateType(args.event_type)
        counts = _parse_aggregate_counts(args.count)
        expected = set(AGGREGATE_CATEGORIES[event_type])
        if set(counts) != expected:
            raise InvalidInputError(
                f"Supply exactly one --count CATEGORY=INTEGER for each category: "
                f"{', '.join(sorted(expected))}."
            )
        if not args.confirm_independent_contributors:
            raise InvalidInputError(
                "Recording requires --confirm-independent-contributors. Counts are "
                "human-attested and cannot be verified by OpenApprentice."
            )
        event = store.create_aggregate(
            aggregate_id=str(uuid4()),
            event_type=event_type,
            framework_version=__version__,
            language_id=args.language_id,
            language_version=args.language_version,
            curriculum_id=args.curriculum_id,
            content_id=args.content_id,
            time_window=args.week,
            cohort_size=args.cohort_size,
            counts=counts,
        )
        print(
            f"Recorded local aggregate {event.aggregate_id} for "
            f"{event.time_window}; no individual records were read or transmitted."
        )
        return 0

    events = store.list_aggregates()
    filters: dict[str, set[AggregateType]] = {
        "language": {AggregateType.LANGUAGE_FEATURE_DIFFICULTY},
        "curriculum": {
            AggregateType.COMPETENCY_GAPS,
            AggregateType.INSTRUCTION_QUALITY,
        },
        "assignments": {
            AggregateType.ASSIGNMENT_OUTCOMES,
            AggregateType.ASSIGNMENT_DIFFICULTY,
        },
        "assessments": {AggregateType.ASSESSMENT_OUTCOMES},
    }
    if args.statistics_command != "summary":
        events = tuple(
            event
            for event in events
            if event.event_type in filters[args.statistics_command]
        )
    minimum = store.settings()["minimum_cohort_size"]
    if not events:
        print("No matching locally recorded aggregate statistics.")
        return 0
    reports = []
    for event in events:
        suppressed = aggregate_suppressed(event, minimum_cohort_size=minimum)
        reports.append(
            {
                "aggregate_id": event.aggregate_id,
                "event_type": event.event_type.value,
                "time_window": event.time_window,
                "language_id": event.language_id,
                "language_version": event.language_version,
                "curriculum_id": event.curriculum_id,
                "content_id": event.content_id,
                "status": "suppressed" if suppressed else "observed_aggregate",
                "cohort_size": None if suppressed else event.cohort_size,
                "counts": None if suppressed else event.counts,
                "interpretation": (
                    "This is an observation for human review, not evidence that "
                    "content is defective."
                ),
            }
        )
    print(json_text({"statistics": reports, "percentages": "not calculated"}))
    return 0


def add_statistics_parser(command: CommandFactory) -> None:
    statistics_parser = command(
        "statistics", "inspect and record local aggregate framework statistics"
    )
    statistics_commands = statistics_parser.add_subparsers(
        dest="statistics_command", required=True
    )
    statistics_record = statistics_commands.add_parser(
        "record",
        help="record a broad, human-entered cohort aggregate without learner records",
    )
    statistics_record.add_argument(
        "--type",
        dest="event_type",
        choices=[item.value for item in AggregateType],
        required=True,
    )
    statistics_record.add_argument(
        "--week", required=True, help="broad ISO week, YYYY-Www"
    )
    statistics_record.add_argument("--cohort-size", type=int, required=True)
    statistics_record.add_argument("--count", action="append", default=[])
    statistics_record.add_argument("--language-id")
    statistics_record.add_argument("--language-version")
    statistics_record.add_argument("--curriculum-id")
    statistics_record.add_argument("--content-id")
    statistics_record.add_argument(
        "--confirm-independent-contributors",
        action="store_true",
        help=(
            "attest that counts represent distinct contributors; "
            "not independently verified"
        ),
    )
    add_common_options(statistics_record)
    statistics_export = statistics_commands.add_parser(
        "export",
        help="write consented, unsuppressed aggregates to a file for manual submission",
    )
    statistics_export.add_argument("file", type=Path)
    statistics_export.add_argument("--yes", action="store_true")
    add_common_options(statistics_export)
    for action, help_text in (
        ("summary", "show recorded aggregate observations without percentages"),
        ("language", "show language-feature difficulty aggregates"),
        ("curriculum", "show curriculum and instruction aggregates"),
        ("assignments", "show assignment aggregates"),
        ("assessments", "show assessment aggregates"),
    ):
        leaf = statistics_commands.add_parser(action, help=help_text)
        add_common_options(leaf)
