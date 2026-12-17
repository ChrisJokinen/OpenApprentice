"""`student`, `competency`, and strengths, weaknesses, and gaps commands."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from open_apprentice.cli._common import (
    CommandFactory,
    add_common_options,
    confirm,
    json_text,
)
from open_apprentice.competency import (
    LocalCompetencyStore,
    StudentCompetencyProfile,
    analyze_profile,
)
from open_apprentice.competency.models import (
    PROFILE_SCHEMA_VERSION,
    TAXONOMY_VERSION,
    CompetencyEvaluation,
)
from open_apprentice.competency.taxonomy import (
    BundledTaxonomyStore,
    TaxonomyDocument,
    apply_taxonomy,
    validate_taxonomy_document,
)
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import (
    LocalEnvironment,
    utc_now,
)
from open_apprentice.errors import (
    InvalidInputError,
)


def run_student(
    args: argparse.Namespace, environment: LocalEnvironment, interactive: bool
) -> int:
    store = LocalCompetencyStore(environment)
    action = args.student_profile_command
    profile: StudentCompetencyProfile | None
    if action == "init":
        student_id = args.student_id or f"local-{uuid4().hex}"
        profile = StudentCompetencyProfile(
            student_id=student_id,
            created_at=utc_now(),
            display_name=args.display_name,
            competencies=(),
            schema_version=PROFILE_SCHEMA_VERSION,
            taxonomy_version=TAXONOMY_VERSION,
        )
        if args.taxonomy:
            document = _validated_taxonomy(environment, args.taxonomy)
            profile = apply_taxonomy(profile, document)
        store.create(profile)
        print(f"Created local competency profile {student_id}.")
        if args.taxonomy:
            print(
                f"Loaded {len(profile.competencies)} competencies from "
                f"{profile.taxonomy_version}."
            )
    elif action == "show":
        profile = store.load()
        if profile is None:
            print(
                "No competency profile exists. Use `apprentice student profile init`."
            )
            return 1
        print(json.dumps(profile.to_dict(), indent=2, ensure_ascii=False))
    elif action == "validate":
        profile = store.load()
        if profile is None:
            print("No competency profile exists.", file=sys.stderr)
            return 1
        print(
            f"Valid competency profile {profile.student_id}: "
            f"{len(profile.competencies)} competencies, "
            f"{len(profile.evidence)} evidence records, "
            f"{len(profile.evaluations)} evaluations."
        )
    elif action == "export":
        include_evidence = args.include_evidence
        store.export_file(
            args.destination.expanduser(), include_evidence=include_evidence
        )
        if include_evidence:
            print(f"Exported profile and evidence records to {args.destination}.")
        else:
            print(
                f"Exported profile without evidence or evaluations to "
                f"{args.destination}; this privacy-reduced export cannot be imported."
            )
    elif action == "import":
        profile = store.import_file(args.source.expanduser())
        print(f"Imported local competency profile {profile.student_id}.")
    elif action == "delete":
        if not confirm(
            "Delete this local competency profile, evidence, and evaluations?",
            yes=args.yes,
            interactive=interactive,
        ):
            print("Deletion not confirmed; profile was preserved.", file=sys.stderr)
            return 2
        store.delete()
        print("Deleted only the local competency profile and its evidence history.")
    return 0


def _validated_taxonomy(
    environment: LocalEnvironment, taxonomy_id: str
) -> TaxonomyDocument:
    """Load a bundled taxonomy and check it against the curriculum it names."""
    document = BundledTaxonomyStore(environment).get(taxonomy_id)
    curricula = LocalCurriculumStore(environment)
    curriculum = curricula.get(document.curriculum_id, document.curriculum_version)
    validate_taxonomy_document(
        document, curriculum, curricula.knowledge_snapshot(curriculum)
    )
    return document


def _run_taxonomy(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    action = args.taxonomy_command
    if action == "list":
        documents = BundledTaxonomyStore(environment).list()
        if not documents:
            print("No bundled competency taxonomies.")
        for item in documents:
            print(
                f"{item.version_label}: {item.name} "
                f"[{item.language_id} {item.language_version}; "
                f"curriculum {item.curriculum_id}@{item.curriculum_version}; "
                f"{len(item.competencies)} competencies; "
                f"review {item.review.status.value}; {item.license}]"
            )
        return 0
    if action == "show":
        document = BundledTaxonomyStore(environment).get(args.taxonomy_id)
        print(f"Taxonomy: {document.version_label}")
        print(f"Name: {document.name}")
        print(f"Language: {document.language_id} {document.language_version}")
        print(f"Curriculum: {document.curriculum_id}@{document.curriculum_version}")
        review = document.review
        reviewed = (
            f" by {review.reviewer} on {review.reviewed_on}" if review.reviewer else ""
        )
        print(f"Review: {review.status.value}{reviewed} ({review.method})")
        print(f"License: {document.license}")
        print(f"Provenance: {document.provenance}")
        for competency in document.competencies:
            print(
                f"\n{competency.competency_id}: {competency.name} "
                f"[{competency.criticality.value}]"
            )
            print(f"  {competency.description}")
            print(
                "  Dimensions: "
                + ", ".join(item.value for item in competency.dimensions)
            )
            print(f"  Objectives: {', '.join(competency.curriculum_objective_ids)}")
            print(
                "  Prerequisites: " + (", ".join(competency.prerequisite_ids) or "none")
            )
        return 0
    document = _validated_taxonomy(environment, args.taxonomy_id)
    profile = LocalCompetencyStore(environment).apply_taxonomy(document)
    print(
        f"Applied taxonomy {document.version_label}: "
        f"{len(profile.competencies)} competencies added to profile "
        f"{profile.student_id}."
    )
    return 0


def run_competency(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    if args.competency_command == "taxonomy":
        return _run_taxonomy(args, environment)
    profile = LocalCompetencyStore(environment).load()
    if profile is None:
        print("No competency profile; insufficient evidence is available.")
        return 0
    action = args.competency_command
    if action == "list":
        if not profile.competencies:
            print("No competency definitions are registered in this profile.")
            return 0
        for listed_competency in profile.competencies:
            print(
                f"{listed_competency.competency_id}: {listed_competency.name} "
                f"[{listed_competency.category.value}; {listed_competency.scope.value}]"
            )
    elif action == "show":
        competency = next(
            (
                item
                for item in profile.competencies
                if item.competency_id == args.competency_id
            ),
            None,
        )
        if competency is None:
            raise InvalidInputError(
                f"Competency {args.competency_id!r} was not found in this profile."
            )
        print(json_text(asdict(competency)))
    elif action == "status":
        if not profile.evaluations:
            print("Insufficient evidence: no competency evaluations are recorded.")
            return 0
        latest: dict[tuple[str, str], CompetencyEvaluation] = {}
        for evaluation in profile.evaluations:
            latest[(evaluation.competency_id, evaluation.dimension.value)] = evaluation
        for evaluation in latest.values():
            print(
                f"{evaluation.competency_id} / {evaluation.dimension.value}: "
                f"level {evaluation.level.value} ({evaluation.level.name.lower()}), "
                f"confidence {evaluation.confidence.value}, "
                f"{evaluation.independence.value}; "
                f"{evaluation.status.value}, "
                f"{len(evaluation.evidence_ids)} evidence item(s)"
            )
    elif action == "history":
        history = [
            item
            for item in profile.evaluations
            if item.competency_id == args.competency_id
        ]
        if not history:
            print(f"No evaluation history for {args.competency_id}.")
            return 0
        for evaluation in history:
            print(
                f"{evaluation.evaluated_at}: {evaluation.dimension.value} level "
                f"{evaluation.level.value}, {evaluation.confidence.value}, "
                f"{evaluation.status.value}; evidence: "
                f"{', '.join(evaluation.evidence_ids)}"
            )
            if evaluation.previous_evaluation_id:
                print(f"  supersedes: {evaluation.previous_evaluation_id}")
            print(f"  rationale: {evaluation.rationale}")
    elif action == "evidence":
        evidence = [
            item
            for item in profile.evidence
            if item.competency_id == args.competency_id
        ]
        if not evidence:
            print(f"No evidence for {args.competency_id}.")
            return 0
        print(json_text([asdict(item) for item in evidence]))
    return 0


def run_insights(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    profile = LocalCompetencyStore(environment).load()
    if profile is None:
        print("Insufficient evidence: no competency profile exists.")
        return 0
    insights = analyze_profile(profile)
    if args.command == "strengths":
        insights = tuple(
            item
            for item in insights
            if item.kind.value.endswith("_strength")
            or item.kind.value == "consistent_independent_performance"
        )
    else:
        insights = tuple(
            item
            for item in insights
            if item.kind.value.endswith("_gap")
            or item.kind.value == "inconsistent_performance"
        )
    if not insights:
        print("Insufficient evidence for a strength or weakness conclusion.")
        return 0
    for insight in insights:
        print(
            f"{insight.kind.value}: {insight.competency_id} / "
            f"{insight.dimension.value} [{insight.confidence.value}; "
            f"{insight.distinct_task_count} distinct task(s)]"
        )
        print(f"  evidence: {', '.join(insight.evidence_ids)}")
        print(f"  {insight.rationale}")
    return 0


def add_student_parser(command: CommandFactory) -> None:
    student_parser = command("student", "manage the local competency profile")
    student_commands = student_parser.add_subparsers(
        dest="student_command", required=True
    )
    student_profile = student_commands.add_parser(
        "profile", help="inspect and manage competency profile data"
    )
    add_common_options(student_profile)
    student_profile_commands = student_profile.add_subparsers(
        dest="student_profile_command", required=False
    )
    student_profile.set_defaults(student_profile_command="show")
    student_init = student_profile_commands.add_parser(
        "init", help="create an empty local competency profile"
    )
    student_init.add_argument("--student-id")
    student_init.add_argument("--display-name")
    student_init.add_argument(
        "--taxonomy",
        metavar="TAXONOMY_ID[@VERSION]",
        help=(
            "start the profile with an approved bundled competency taxonomy; "
            "the latest version unless @VERSION is given"
        ),
    )
    add_common_options(student_init)
    for action, help_text in (
        ("show", "show the local competency profile"),
        ("validate", "validate the local competency profile"),
    ):
        leaf = student_profile_commands.add_parser(action, help=help_text)
        add_common_options(leaf)
    student_export = student_profile_commands.add_parser(
        "export", help="export the local competency profile as JSON"
    )
    student_export.add_argument("destination", type=Path)
    student_export.add_argument(
        "--include-evidence",
        action="store_true",
        help="include evidence and evaluation records; omit them by default",
    )
    add_common_options(student_export)
    student_import = student_profile_commands.add_parser(
        "import", help="import a complete competency profile export"
    )
    student_import.add_argument("source", type=Path)
    add_common_options(student_import)
    student_delete = student_profile_commands.add_parser(
        "delete", help="delete only the local competency profile and history"
    )
    student_delete.add_argument("--yes", action="store_true")
    add_common_options(student_delete)


def add_competency_parser(command: CommandFactory) -> None:
    competency_parser = command(
        "competency", "inspect competency definitions and history"
    )
    competency_commands = competency_parser.add_subparsers(
        dest="competency_command", required=True
    )
    for action, help_text in (
        ("list", "list registered competencies"),
        ("status", "show current dimension-level evaluations"),
    ):
        leaf = competency_commands.add_parser(action, help=help_text)
        add_common_options(leaf)
    for action, help_text in (
        ("show", "show one competency definition"),
        ("history", "show evaluation history for a competency"),
        ("evidence", "show evidence for a competency"),
    ):
        leaf = competency_commands.add_parser(action, help=help_text)
        leaf.add_argument("competency_id")
        add_common_options(leaf)
    taxonomy_parser = competency_commands.add_parser(
        "taxonomy", help="list, inspect, and apply bundled competency taxonomies"
    )
    add_common_options(taxonomy_parser)
    taxonomy_commands = taxonomy_parser.add_subparsers(
        dest="taxonomy_command", required=True
    )
    leaf = taxonomy_commands.add_parser("list", help="list bundled taxonomies")
    add_common_options(leaf)
    for action, help_text in (
        ("show", "show a taxonomy's competencies and objective mappings"),
        ("apply", "add an approved taxonomy to an empty competency profile"),
    ):
        leaf = taxonomy_commands.add_parser(action, help=help_text)
        leaf.add_argument(
            "taxonomy_id",
            metavar="TAXONOMY_ID[@VERSION]",
            help="a bundled taxonomy; the latest version unless @VERSION is given",
        )
        add_common_options(leaf)


def add_insight_parsers(command: CommandFactory) -> None:
    for action, help_text in (
        ("strengths", "identify evidence-backed strengths"),
        ("weaknesses", "identify potential evidence-backed weaknesses"),
        ("gaps", "show potential competency gaps"),
    ):
        command(action, help_text)
