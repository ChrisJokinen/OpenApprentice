"""`curriculum` commands."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from open_apprentice.cli._common import CommandFactory, add_common_options, confirm
from open_apprentice.curriculum.generation import (
    GenerationRequest,
    generate_curriculum,
)
from open_apprentice.curriculum.models import (
    LearningMode,
    ProficiencyLevel,
)
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import (
    LocalEnvironment,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore


def run_curriculum(args: argparse.Namespace, environment: LocalEnvironment) -> None:
    store = LocalCurriculumStore(environment)
    action = args.curriculum_command
    revision = getattr(args, "curriculum_revision", None)
    if action == "list":
        curricula = store.list()
        if not curricula:
            print("No curricula are available.")
        for curriculum in curricula:
            print(
                f"{curriculum.curriculum_id}@{curriculum.curriculum_version}: "
                f"{curriculum.name} — {curriculum.status.value}"
            )
        return
    if action == "generate":
        knowledge = JsonKnowledgeStore(environment).get(args.language_id)
        language_version = args.language_version or (
            knowledge.language.current_versions[-1]
            if knowledge.language.current_versions
            else ""
        )
        if not language_version:
            raise InvalidInputError(
                f"No default language version is declared for {args.language_id}."
            )
        language_slug = language_version.lower().replace(".", "-")
        curriculum_id = f"{args.language_id}-{language_slug}-curriculum"
        curriculum_version, previous_version = store.next_version(curriculum_id)
        curriculum = generate_curriculum(
            knowledge,
            GenerationRequest(
                language_id=args.language_id,
                language_version=language_version,
                proficiency_target=ProficiencyLevel(args.level),
                learning_mode=LearningMode(args.mode),
                audience=args.audience,
                included_categories=tuple(args.include_category or ()),
                excluded_categories=tuple(args.exclude_category or ()),
                source_language_version=args.from_version,
                study_time_minutes=args.study_time_minutes,
                license=args.license,
                attribution=tuple(args.attribution or ()),
            ),
            curriculum_version=curriculum_version,
            previous_version=previous_version,
        )
        proposal_path = store.save_proposal(curriculum, knowledge)
        validation_report = store.validate(curriculum)
        print(
            f"Generated proposal {curriculum.curriculum_id}"
            f"@{curriculum.curriculum_version}: {proposal_path}"
        )
        print(
            f"Objectives: {len(curriculum.objectives)}; "
            f"topics: {len(curriculum.topics)}; "
            f"modules: {len(curriculum.modules)}; "
            f"learning paths: {len(curriculum.learning_paths)}."
        )
        print(f"Validation: {validation_report.status}; human review required.")
        return
    if action == "import":
        imported = store.import_file(args.source)
        print(
            f"Imported as unreviewed draft "
            f"{imported.curriculum_id}@{imported.curriculum_version}."
        )
        return
    if action == "export":
        store.export_file(args.curriculum_id, args.destination, revision)
        print(f"Exported curriculum to {args.destination}.")
        return

    curriculum = store.get(args.curriculum_id, revision)
    if action == "show":
        print(f"ID: {curriculum.curriculum_id}")
        print(f"Name: {curriculum.name}")
        print(f"Version: {curriculum.curriculum_version}")
        print(f"Status: {curriculum.status.value}")
        print(f"Language: {curriculum.language_id} {curriculum.language_version}")
        print(f"Target: {curriculum.proficiency_target.value}")
        print(f"Mode: {curriculum.learning_mode.value}")
        print(f"Knowledge snapshot: {curriculum.knowledge_model_fingerprint}")
        print(f"Objectives: {len(curriculum.objectives)}")
        print(f"Modules: {len(curriculum.modules)}")
        print(f"Learning paths: {len(curriculum.learning_paths)}")
        print(f"License: {curriculum.license or 'not declared'}")
        print(f"Source: {store.source(curriculum)}")
        approval = store.project_approval(curriculum)
        if approval is not None and approval.source is not None:
            # A package's approval is never shown as the project's (Q-076).
            print(
                f"Package approval: approved by {approval.reviewer} on "
                f"{approval.reviewed_on} ({approval.method}; package "
                f"{approval.source}, not a project approval)"
            )
            return
        print(
            "Project approval: "
            + (
                f"approved by {approval.reviewer} on {approval.reviewed_on} "
                f"({approval.method})"
                if approval
                else "none"
            )
        )
        return
    if action == "objectives":
        for objective in curriculum.objectives:
            references = ", ".join(item.entity_id for item in objective.knowledge_refs)
            print(
                f"{objective.objective_id}: {objective.title} "
                f"[{objective.proficiency_level.value}; {objective.importance.value}]"
            )
            print(f"  Outcome: {objective.outcome}")
            print(f"  Knowledge: {references}")
            print(
                "  Evidence: "
                + ", ".join(
                    evidence_id
                    for reference in objective.knowledge_refs
                    for evidence_id in reference.evidence_ids
                )
            )
            print(f"  Prerequisites: {', '.join(objective.prerequisites) or 'none'}")
        return
    if action == "paths":
        for learning_path in curriculum.learning_paths:
            print(
                f"{learning_path.path_id}: {learning_path.title} "
                f"({len(learning_path.objective_ids)} objectives; "
                f"{len(learning_path.module_ids)} modules)"
            )
            print(f"  {learning_path.description}")
        return
    if action in {"validate", "completeness"}:
        validation_report = store.validate(curriculum, current_model=True)
        print(json.dumps(validation_report.to_dict(), indent=2, ensure_ascii=False))
        if validation_report.status == "invalid":
            raise InvalidInputError(
                "Curriculum validation failed; see the report above."
            )
        return
    if action == "diff":
        diff_document = store.diff(args.curriculum_id, args.version_a, args.version_b)
        print(json.dumps(diff_document, indent=2, ensure_ascii=False))
        return
    if action == "impact":
        knowledge = JsonKnowledgeStore(environment).get(curriculum.language_id)
        impact_report = store.change_impact(curriculum, knowledge)
        print(json.dumps(impact_report, indent=2, ensure_ascii=False))
        return
    if action == "history":
        local_events = store.review_history(
            curriculum.curriculum_id, curriculum.curriculum_version
        )
        approval = store.project_approval(curriculum)
        project_approval: dict[str, object] | None = None
        if approval is not None:
            # A local history that starts from `generated` governs (ADR 0024).
            project_approval = {
                **approval.to_dict(),
                "applies": not local_events
                or local_events[0]["from_status"] == "approved",
            }
        print(
            json.dumps(
                {"project_approval": project_approval, "local_events": local_events},
                indent=2,
                ensure_ascii=False,
            )
        )
        return
    if action in {
        "approve",
        "reject",
        "publish",
        "deprecate",
        "archive",
    } and not confirm(
        f"Confirm {action} for {curriculum.curriculum_id}"
        f"@{curriculum.curriculum_version}?",
        yes=args.yes,
        interactive=sys.stdin.isatty() and sys.stdout.isatty(),
    ):
        raise InvalidInputError(
            "Action cancelled; use `--yes` to confirm noninteractive operation."
        )
    if action == "review":
        updated_curriculum = store.review(
            args.curriculum_id,
            version=revision,
            reviewer_id=args.reviewer,
            comment=args.comment,
        )
    elif action == "approve":
        updated_curriculum = store.approve(
            args.curriculum_id,
            version=revision,
            reviewer_id=args.reviewer,
            comment=args.comment,
        )
    elif action == "reject":
        updated_curriculum = store.reject(
            args.curriculum_id,
            version=revision,
            reviewer_id=args.reviewer,
            comment=args.comment,
        )
    elif action == "publish":
        updated_curriculum = store.publish(
            args.curriculum_id,
            version=revision,
            reviewer_id=args.reviewer,
            comment=args.comment,
        )
    elif action == "deprecate":
        updated_curriculum = store.deprecate(
            args.curriculum_id,
            version=revision,
            reviewer_id=args.reviewer,
            comment=args.comment,
        )
    elif action == "archive":
        updated_curriculum = store.archive(
            args.curriculum_id,
            version=revision,
            reviewer_id=args.reviewer,
            comment=args.comment,
        )
    else:
        raise InvalidInputError(f"Unsupported curriculum command {action!r}.")
    print(
        f"Curriculum {updated_curriculum.curriculum_id}"
        f"@{updated_curriculum.curriculum_version} "
        f"is now {updated_curriculum.status.value}."
    )


def add_curriculum_parser(command: CommandFactory) -> None:
    curriculum_parser = command("curriculum", "generate and manage curricula")
    curriculum_commands = curriculum_parser.add_subparsers(
        dest="curriculum_command", required=True
    )
    curriculum_list = curriculum_commands.add_parser(
        "list", help="list bundled and local curriculum revisions"
    )
    add_common_options(curriculum_list)
    curriculum_generate = curriculum_commands.add_parser(
        "generate", help="generate a deterministic curriculum proposal from knowledge"
    )
    curriculum_generate.add_argument(
        "--language",
        dest="language_id",
        choices=JsonKnowledgeStore().list_languages(),
        default="go",
    )
    curriculum_generate.add_argument("--language-version")
    curriculum_generate.add_argument(
        "--level",
        choices=[item.value for item in ProficiencyLevel],
        default=ProficiencyLevel.BEGINNER.value,
    )
    curriculum_generate.add_argument(
        "--mode",
        choices=[item.value for item in LearningMode],
        default=LearningMode.LEARN_FROM_SCRATCH.value,
    )
    curriculum_generate.add_argument(
        "--audience",
        default="Learners studying the declared language scope",
    )
    curriculum_generate.add_argument("--include-category", action="append", default=[])
    curriculum_generate.add_argument("--exclude-category", action="append", default=[])
    curriculum_generate.add_argument(
        "--from-version",
        help="source language version for a version-upgrade curriculum",
    )
    curriculum_generate.add_argument("--study-time-minutes", type=int)
    curriculum_generate.add_argument(
        "--license",
        help="explicit license for original curriculum content; no default is assigned",
    )
    curriculum_generate.add_argument("--attribution", action="append", default=[])
    add_common_options(curriculum_generate)
    for action, help_text in (
        ("show", "show curriculum metadata"),
        ("validate", "validate curriculum structure and knowledge references"),
        ("completeness", "report scoped knowledge coverage and gaps"),
        ("paths", "list available learning paths"),
        ("objectives", "list stable learning objective identifiers"),
        ("impact", "report changes to referenced knowledge entities"),
        ("history", "show local review events for a curriculum revision"),
    ):
        leaf = curriculum_commands.add_parser(action, help=help_text)
        leaf.add_argument("curriculum_id")
        leaf.add_argument("--version", dest="curriculum_revision")
        add_common_options(leaf)
    curriculum_diff = curriculum_commands.add_parser(
        "diff", help="compare two immutable curriculum revisions"
    )
    curriculum_diff.add_argument("curriculum_id")
    curriculum_diff.add_argument("version_a")
    curriculum_diff.add_argument("version_b")
    add_common_options(curriculum_diff)
    for action, help_text in (
        ("review", "submit a review comment and move a proposal under review"),
        ("approve", "approve a validated proposal as a named local reviewer"),
        ("reject", "reject a proposal under review"),
        ("publish", "mark an approved, licensed revision available for distribution"),
        ("deprecate", "deprecate a published revision"),
        ("archive", "archive a published or deprecated revision"),
    ):
        leaf = curriculum_commands.add_parser(action, help=help_text)
        leaf.add_argument("curriculum_id")
        leaf.add_argument("--version", dest="curriculum_revision")
        leaf.add_argument("--reviewer", required=True)
        leaf.add_argument("--comment", required=True)
        if action != "review":
            leaf.add_argument("--yes", action="store_true")
        add_common_options(leaf)
    curriculum_export = curriculum_commands.add_parser(
        "export", help="export a curriculum package without overwriting a file"
    )
    curriculum_export.add_argument("curriculum_id")
    curriculum_export.add_argument("destination", type=Path)
    curriculum_export.add_argument("--version", dest="curriculum_revision")
    add_common_options(curriculum_export)
    curriculum_import = curriculum_commands.add_parser(
        "import", help="validate and import an untrusted curriculum package as a draft"
    )
    curriculum_import.add_argument("source", type=Path)
    add_common_options(curriculum_import)
