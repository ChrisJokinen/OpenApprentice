"""`refresh` and `migrate` commands."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

from open_apprentice.adaptive_learning import competency_familiarity
from open_apprentice.cli._common import (
    CommandFactory,
    add_common_options,
    confirm,
    environment_path,
)
from open_apprentice.competency.store import LocalCompetencyStore
from open_apprentice.curriculum.generation import (
    GenerationRequest,
    generate_curriculum,
    knowledge_fingerprint,
)
from open_apprentice.curriculum.models import (
    LearningMode,
    ProficiencyLevel,
)
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore
from open_apprentice.refresher import (
    LocalMigrationPlanStore,
    MigrationGoal,
    MigrationStatus,
    RefresherMode,
    RefresherRequest,
    RefresherScope,
    TaskStatus,
    generate_migration_plan,
    generate_refresher_plan,
    revise_migration_task,
)


def run_refresher(args: argparse.Namespace) -> None:
    knowledge = JsonKnowledgeStore().get(args.language_id)
    target_version = args.target_version or (
        knowledge.language.current_versions[-1]
        if knowledge.language.current_versions
        else None
    )
    if target_version is None:
        raise InvalidInputError(
            f"No target language version is declared for {args.language_id}."
        )
    environment = LocalEnvironment(environment_path(args))
    curriculum_store = LocalCurriculumStore(environment)
    curriculum = next(
        (
            item
            for item in curriculum_store.list()
            if item.language_id == args.language_id
            and item.language_version == target_version
        ),
        None,
    )
    default_level = (
        ProficiencyLevel.ADVANCED.value
        if args.mode == RefresherMode.ADVANCED.value
        else (
            curriculum.proficiency_target.value
            if curriculum
            else ProficiencyLevel.BEGINNER.value
        )
    )
    target_level = ProficiencyLevel(args.level or default_level)
    if curriculum is None or curriculum.proficiency_target != target_level:
        curriculum = generate_curriculum(
            knowledge,
            GenerationRequest(
                language_id=args.language_id,
                language_version=target_version,
                proficiency_target=target_level,
                learning_mode=LearningMode.REFRESHER,
            ),
        )
    request = RefresherRequest(
        language_id=args.language_id,
        target_version=target_version,
        previous_versions=tuple(args.previous_version or ()),
        last_used=args.last_used,
        prior_experience=args.experience,
        familiar_areas=tuple(args.familiar or ()),
        strong_areas=tuple(args.strong or ()),
        topics=tuple(args.topic or ()),
        target_proficiency=target_level,
        study_time_minutes=args.study_time_minutes,
        mode=RefresherMode(args.mode),
        scope=RefresherScope(args.scope),
    )
    # Q-046: recorded competency verifies or suggests familiarity.
    profile = LocalCompetencyStore(environment).load()
    evidence = (
        competency_familiarity(
            profile,
            curriculum,
            {entity.entity_id for entity in knowledge.entities},
        )
        if profile is not None
        else ()
    )
    plan = generate_refresher_plan(knowledge, curriculum, request, evidence=evidence)
    print(json.dumps(asdict(plan), indent=2, ensure_ascii=False))


def run_migration(args: argparse.Namespace, environment: LocalEnvironment) -> None:
    store = LocalMigrationPlanStore(environment)
    action = args.migrate_action
    if action == "plan":
        knowledge = JsonKnowledgeStore().get(args.language_id)
        curriculum = next(
            (
                item
                for item in LocalCurriculumStore(environment).list()
                if item.language_id == args.language_id
                and item.language_version == args.to_version
            ),
            None,
        )
        plan = generate_migration_plan(
            knowledge,
            args.from_version,
            args.to_version,
            MigrationGoal(args.goal),
            curriculum=curriculum,
            targeted_topics=tuple(args.topic or ()),
        )
        path = store.save_new(plan)
        print(
            f"Created migration plan {plan.plan_id}@{plan.revision}: {path}\n"
            f"{plan.language_id} {plan.source_version} → {plan.target_version}; "
            f"{len(plan.changes)} recorded changes; {len(plan.tasks)} tasks.\n"
            "Plan is a proposal; project compatibility has not been verified."
        )
        return

    if action == "list":
        plans = store.list()
        if not plans:
            print("No local migration plans.")
        for plan in plans:
            print(
                f"{plan.plan_id}@{plan.revision}: {plan.language_id} "
                f"{plan.source_version} → {plan.target_version} "
                f"[{plan.goal.value}; {plan.status.value}]"
            )
        return

    if action == "show":
        plan = store.get(args.plan_id, args.revision)
        print(json.dumps(plan.to_dict(), indent=2, ensure_ascii=False))
        return

    if action == "status":
        plan = store.get(args.plan_id, args.revision)
        completed = sum(task.status == TaskStatus.COMPLETED for task in plan.tasks)
        print(f"Plan: {plan.plan_id}@{plan.revision}")
        print(f"Status: {plan.status.value}")
        print(
            f"Tasks recorded complete: {completed}/{len(plan.tasks)} "
            "(not a migration-success or mastery determination)"
        )
        print(f"Unresolved questions: {len(plan.unresolved_questions)}")
        return

    if action == "diff":
        print(
            json.dumps(
                store.diff(args.plan_id, args.from_revision, args.to_revision),
                indent=2,
                ensure_ascii=False,
            )
        )
        return

    if action == "validate":
        plan = store.get(args.plan_id, args.revision)
        knowledge = JsonKnowledgeStore().get(plan.language_id)
        current = plan.knowledge_fingerprint == knowledge_fingerprint(knowledge)
        print(
            f"Plan schema and references: valid\n"
            f"Knowledge snapshot matches current model: {current}\n"
            "Validation does not establish project compatibility or migration success."
        )
        return

    if action == "export":
        plan = store.get(args.plan_id, args.revision)
        atomic_write(
            args.destination,
            json.dumps(plan.to_dict(), indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )
        print(f"Exported migration plan revision to {args.destination}.")
        return

    if action == "update":
        plan = store.get(args.plan_id)
        updated = plan
        if args.decision and not args.reviewer:
            raise InvalidInputError("--reviewer is required with --decision.")
        if args.status == MigrationStatus.APPROVED.value:
            if not args.reviewer or not args.decision:
                raise InvalidInputError(
                    "Approving a migration plan requires --reviewer and --decision."
                )
            if not confirm(
                f"Record approval for migration plan {plan.plan_id}@{plan.revision}?",
                yes=args.yes,
                interactive=sys.stdin.isatty() and sys.stdout.isatty(),
            ):
                raise InvalidInputError(
                    "Approval cancelled; use `--yes` to confirm "
                    "noninteractive operation."
                )
        if args.task_status:
            if not args.task_id:
                raise InvalidInputError("--task is required with --task-status.")
            updated = revise_migration_task(
                updated,
                args.task_id,
                TaskStatus(args.task_status),
                reference=args.reference,
            )
        elif args.task_id or args.reference:
            raise InvalidInputError("--task and --reference require --task-status.")
        if args.status:
            updated = replace(updated, status=MigrationStatus(args.status))
        if args.decision:
            updated = replace(
                updated,
                human_decisions=(
                    *updated.human_decisions,
                    f"{args.reviewer}: {args.decision}",
                ),
            )
        if not (args.task_status or args.status or args.decision):
            raise InvalidInputError(
                "Supply --status, --task with --task-status, or --decision."
            )
        updated = replace(
            updated,
            revision=plan.revision + 1,
            previous_revision=plan.revision,
        )
        path = store.save_revision(updated)
        print(f"Recorded migration plan {updated.plan_id}@{updated.revision}: {path}")
        return

    raise InvalidInputError(f"Unsupported migration command {action!r}.")


def add_refresh_parser(command: CommandFactory) -> None:
    refresher_parser = command("refresh", "create a language refresher plan")
    refresher_parser.add_argument(
        "language_id",
        nargs="?",
        choices=JsonKnowledgeStore().list_languages(),
        default="go",
    )
    refresher_parser.add_argument("--target-version")
    refresher_parser.add_argument("--previous-version", action="append", default=[])
    refresher_parser.add_argument("--last-used")
    refresher_parser.add_argument("--experience")
    refresher_parser.add_argument("--familiar", action="append", default=[])
    refresher_parser.add_argument("--strong", action="append", default=[])
    refresher_parser.add_argument("--topic", action="append", default=[])
    refresher_parser.add_argument(
        "--level",
        choices=[item.value for item in ProficiencyLevel],
    )
    refresher_parser.add_argument("--study-time-minutes", type=int)
    refresher_parser.add_argument(
        "--scope",
        choices=[item.value for item in RefresherScope],
        default=RefresherScope.COMPLETE.value,
    )
    refresher_parser.add_argument(
        "--mode",
        choices=[item.value for item in RefresherMode],
        default=RefresherMode.COMPREHENSIVE.value,
    )


def add_migrate_parser(command: CommandFactory) -> None:
    migration_parser = command("migrate", "compare versions and manage migration plans")
    migration_commands = migration_parser.add_subparsers(
        dest="migrate_action", required=True
    )
    migration_plan = migration_commands.add_parser(
        "plan", help="create a local, reviewable migration plan"
    )
    migration_plan.add_argument(
        "language_id", choices=JsonKnowledgeStore().list_languages()
    )
    migration_plan.add_argument("--from", dest="from_version", required=True)
    migration_plan.add_argument("--to", dest="to_version", required=True)
    migration_plan.add_argument(
        "--goal",
        choices=[item.value for item in MigrationGoal],
        required=True,
    )
    migration_plan.add_argument("--topic", action="append", default=[])
    add_common_options(migration_plan)

    migration_list = migration_commands.add_parser(
        "list", help="list saved local migration plans"
    )
    add_common_options(migration_list)
    for action, help_text in (
        ("show", "show a saved migration plan revision"),
        ("status", "show migration plan status and recorded task progress"),
        ("validate", "validate a saved migration plan record"),
    ):
        leaf = migration_commands.add_parser(action, help=help_text)
        leaf.add_argument("plan_id")
        leaf.add_argument("--revision", type=int)
        add_common_options(leaf)
    migration_diff = migration_commands.add_parser(
        "diff", help="compare two immutable migration plan revisions"
    )
    migration_diff.add_argument("plan_id")
    migration_diff.add_argument("--from-revision", type=int, required=True)
    migration_diff.add_argument("--to-revision", type=int, required=True)
    add_common_options(migration_diff)
    migration_export = migration_commands.add_parser(
        "export", help="export a saved migration plan without overwriting a file"
    )
    migration_export.add_argument("plan_id")
    migration_export.add_argument("destination", type=Path)
    migration_export.add_argument("--revision", type=int)
    add_common_options(migration_export)
    migration_update = migration_commands.add_parser(
        "update", help="append progress or review notes as a new plan revision"
    )
    migration_update.add_argument("plan_id")
    migration_update.add_argument(
        "--status",
        choices=[item.value for item in MigrationStatus],
    )
    migration_update.add_argument("--task", dest="task_id")
    migration_update.add_argument(
        "--task-status",
        choices=[item.value for item in TaskStatus],
    )
    migration_update.add_argument("--reference")
    migration_update.add_argument("--reviewer")
    migration_update.add_argument("--decision")
    migration_update.add_argument("--yes", action="store_true")
    add_common_options(migration_update)
