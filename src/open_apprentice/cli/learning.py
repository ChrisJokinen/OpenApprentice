"""`learning` and `retention` commands."""

from __future__ import annotations

import argparse
from datetime import UTC, date, datetime
from pathlib import Path
from typing import cast

from open_apprentice.adaptive_learning import (
    LocalAdaptiveLearningStore,
    RecommendationStatus,
    build_learning_state,
    learning_path_from_dict,
    retention_record_from_dict,
)
from open_apprentice.assessment import (
    LocalAssessmentStore,
)
from open_apprentice.assignments import (
    LocalAssignmentStore,
)
from open_apprentice.cli._common import CommandFactory, add_common_options
from open_apprentice.competency import (
    LocalCompetencyStore,
    analyze_profile,
)
from open_apprentice.curriculum.models import Curriculum
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import (
    MODES,
    LocalEnvironment,
    load_yaml,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.refresher import (
    LocalMigrationPlanStore,
    MigrationPlan,
    MigrationStatus,
)


def run_learning(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    store = LocalAdaptiveLearningStore(environment)
    action = args.learning_command
    profile = LocalCompetencyStore(environment).load()

    if action == "export":
        store.export_file(args.destination.expanduser())
        print(f"Exported local adaptive learning records to {args.destination}.")
        return 0
    if action == "import":
        store.import_file(args.source.expanduser())
        print(
            "Imported local adaptive learning records; existing records were preserved."
        )
        return 0

    if action in {"plan", "recommend"}:
        if profile is None:
            raise InvalidInputError(
                "Adaptive planning requires a local competency profile."
            )
        curricula = LocalCurriculumStore(environment)
        curriculum = curricula.get(args.curriculum_id, args.curriculum_version)
        document = store.load()
        stored_paths = cast(list[dict[str, object]], document["learning_paths"])
        previous_raw = next(
            (
                item
                for item in reversed(stored_paths)
                if item.get("learner_reference") == profile.student_id
                and item.get("curriculum_id") == curriculum.curriculum_id
            ),
            None,
        )
        previous = learning_path_from_dict(previous_raw) if previous_raw else None
        previous_retention = tuple(
            retention_record_from_dict(item)
            for item in cast(list[dict[str, object]], document["retention_records"])
            if item.get("learner_reference") == profile.student_id
        )

        assignment_store = LocalAssignmentStore(environment)
        assignment_definitions = {
            (item.assignment_id, item.version): item
            for item in assignment_store.list_assignments()
        }
        assignment_records = tuple(
            (
                assignment_definitions[
                    (instance.assignment_id, instance.assignment_version)
                ],
                instance,
            )
            for instance in assignment_store.list_instances()
            if (instance.assignment_id, instance.assignment_version)
            in assignment_definitions
        )
        assessment_store = LocalAssessmentStore(environment)
        assessment_definitions = {
            (item.assessment_id, item.version): item
            for item in assessment_store.list_assessments()
        }
        assessment_records = tuple(
            (
                assessment_definitions[
                    (instance.assessment_id, instance.assessment_version)
                ],
                instance,
            )
            for instance in assessment_store.list_instances()
            if (instance.assessment_id, instance.assessment_version)
            in assessment_definitions
        )
        # Q-047: an explicit --mode wins over the mode selected in config.yaml.
        learning_mode = args.learning_mode or cast(
            str | None, load_yaml(environment.config_path, "config")["learning_mode"]
        )
        migration_plan = (
            _active_migration_plan(environment, curriculum)
            if learning_mode == "version_upgrade"
            else None
        )
        state = build_learning_state(
            profile,
            curriculum,
            curriculum_path_id=args.curriculum_path,
            assignments=assignment_records,
            assessments=assessment_records,
            previous_path=previous,
            previous_retention=previous_retention,
            learning_mode=learning_mode,
            migration_plan=migration_plan,
            interventions=store.interventions(profile.student_id),
        )
        store.save_state(state)
        print(
            f"Proposed path {state.current_path.path_id} for "
            f"{curriculum.curriculum_id}@{curriculum.curriculum_version} "
            f"({curriculum.language_id} {curriculum.language_version})."
        )
        print(f"Learning mode: {learning_mode or 'not selected'}")
        for reason in state.current_path.reasons[1:]:
            print(f"  {reason}")
        if state.current_objective_ids:
            print(f"Next objective: {state.current_objective_ids[0]}")
        else:
            print("All required objectives have qualifying evidence.")
        if state.recommendations:
            print("Recommendations:")
            for recommendation in state.recommendations:
                print(
                    f"- {recommendation.recommendation_id}: "
                    f"{recommendation.kind.value} {recommendation.objective_id} "
                    f"[{recommendation.priority.value}; "
                    f"{recommendation.confidence.value}]"
                )
                print(f"  {recommendation.explanation}")
                if recommendation.recommended_difficulty:
                    print(
                        "  Suggested difficulty: "
                        f"{recommendation.recommended_difficulty}"
                    )
        else:
            print("No new recommendations; current evidence supports this path.")
        for intervention in state.interventions:
            print(
                f"Intervention {intervention.intervention_id} on "
                f"{intervention.objective_id}: {intervention.status.value}"
            )
        print("The path is a proposal; competency records were not changed.")
        return 0

    document = store.load()
    if profile is None:
        raise InvalidInputError("No local competency profile exists.")
    learner_id = profile.student_id
    if action == "path":
        paths = cast(list[dict[str, object]], document["learning_paths"])
        path = next(
            (
                item
                for item in reversed(paths)
                if item.get("learner_reference") == learner_id
            ),
            None,
        )
        if path is None:
            print("No proposed learning path; use `apprentice learning plan`.")
            return 0
        print(
            f"Path {path['path_id']}: {path['curriculum_id']}@"
            f"{path['curriculum_version']} ({path['language_id']} "
            f"{path['language_version']})"
        )
        print(f"Learning mode: {path.get('learning_mode') or 'not selected'}")
        for item in cast(list[dict[str, object]], path["activities"]):
            marker = "required" if item["required"] else "optional"
            print(f"- {item['objective_id']} [{item['state']}; {marker}]")
            print(f"  {item['explanation']}")
        return 0
    if action in {"next", "history"}:
        if action == "history":
            decisions = cast(list[dict[str, object]], document["adaptation_decisions"])
            learner_decisions = [
                item
                for item in decisions
                if item.get("learner_reference") == learner_id
            ]
            if not learner_decisions:
                print("No adaptation decisions have been recorded.")
                return 0
            for decision in learner_decisions:
                previous_path_ref = decision["previous_path_id"] or "initial"
                print(
                    f"{decision['decided_at']}: {previous_path_ref} -> "
                    f"{decision['new_path_id']} [{decision['confidence']}]"
                )
                print(f"  {decision['explanation']}")
                print(
                    "  Evidence: "
                    + (
                        ", ".join(cast(list[str], decision["trigger_evidence_refs"]))
                        or "none"
                    )
                )
            return 0
        recommendations = cast(list[dict[str, object]], document["recommendations"])
        learner_actions = cast(list[dict[str, object]], document["learner_actions"])
        latest_status = {
            str(item["recommendation_id"]): str(item["status"])
            for item in learner_actions
        }
        filtered = [
            item
            for item in recommendations
            if item.get("learner_reference") == learner_id
            and (
                action == "history"
                or item.get("status") != RecommendationStatus.SUPERSEDED.value
            )
            and (
                action == "history"
                or latest_status.get(
                    str(item["recommendation_id"]), str(item["status"])
                )
                not in {
                    RecommendationStatus.REJECTED.value,
                    RecommendationStatus.DEFERRED.value,
                    RecommendationStatus.COMPLETED.value,
                    RecommendationStatus.EXPIRED.value,
                }
            )
        ]
        if not filtered:
            print("No stored recommendations.")
            return 0
        for recommendation_entry in filtered:
            status = latest_status.get(
                str(recommendation_entry["recommendation_id"]),
                str(recommendation_entry["status"]),
            )
            print(
                f"{recommendation_entry['recommendation_id']}: "
                f"{recommendation_entry['kind']} "
                f"{recommendation_entry['objective_id']} "
                f"[{status}]"
            )
            print(f"  {recommendation_entry['explanation']}")
            if recommendation_entry.get("recommended_difficulty"):
                print(
                    "  Suggested difficulty: "
                    f"{recommendation_entry['recommended_difficulty']}"
                )
        return 0
    if action == "gaps":
        if profile is None:
            raise InvalidInputError("No local competency profile exists.")
        insights = analyze_profile(profile)
        if not insights:
            print("Insufficient evidence to identify a competency gap.")
            return 0
        for insight in insights:
            print(
                f"{insight.kind.value}: {insight.competency_id} / "
                f"{insight.dimension.value} [{insight.confidence.value}]"
            )
            print(f"  Evidence: {', '.join(insight.evidence_ids) or 'none'}")
            print(f"  {insight.rationale}")
        return 0
    if action == "explain":
        recommendation_id = args.recommendation_id
        recommendations = cast(list[dict[str, object]], document["recommendations"])
        recommendation_record = next(
            (
                value
                for value in recommendations
                if value.get("recommendation_id") == recommendation_id
                and value.get("learner_reference") == learner_id
            ),
            None,
        )
        if recommendation_record is None:
            raise InvalidInputError(f"Recommendation {recommendation_id!r} not found.")
        print(f"Recommendation: {recommendation_id}")
        print(f"Activity: {recommendation_record['activity_reference']}")
        print(f"Reason: {recommendation_record['explanation']}")
        print(
            "Evidence: "
            + (
                ", ".join(cast(list[str], recommendation_record["evidence_refs"]))
                or "none"
            )
        )
        print(f"Review condition: {recommendation_record['review_condition']}")
        if recommendation_record.get("recommended_difficulty"):
            print(
                "Suggested difficulty: "
                f"{recommendation_record['recommended_difficulty']}"
            )
            print(f"  {recommendation_record['difficulty_reason']}")
            refs = cast(list[str], recommendation_record.get("difficulty_refs", []))
            print("  Results used: " + (", ".join(refs) or "none"))
        return 0
    if action == "interventions":
        interventions = store.interventions(learner_id)
        if not interventions:
            print(
                "No interventions. Accepting a targeted-practice, independent-"
                "practice, or prerequisite-review recommendation records one."
            )
            return 0
        for intervention in interventions:
            print(
                f"{intervention.intervention_id}: {intervention.status.value} "
                f"{intervention.objective_id} ({intervention.requirement.value})"
            )
            print(f"  Activity: {intervention.selected_activity_reference}")
            print(f"  Outcome: {intervention.intended_outcome}")
            print("  Closes with: " + "; ".join(intervention.evidence_requirements))
            print("  Results: " + (", ".join(intervention.result_refs) or "none yet"))
        return 0
    if action in {"accept", "reject", "defer"}:
        status = {
            "accept": RecommendationStatus.ACCEPTED,
            "reject": RecommendationStatus.REJECTED,
            "defer": RecommendationStatus.DEFERRED,
        }[action]
        store.set_recommendation_status(
            args.recommendation_id,
            status,
            learner_reference=learner_id,
            explanation=args.note or f"Learner {action}ed this recommendation.",
        )
        print(f"Recorded learner decision: {status.value}.")
        if status == RecommendationStatus.ACCEPTED and any(
            item.recommendation_id == args.recommendation_id
            for item in store.interventions(learner_id)
        ):
            print("Recorded an intervention; see `apprentice learning interventions`.")
        return 0
    raise InvalidInputError(f"Unsupported learning command {action!r}.")


def run_retention(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    profile = LocalCompetencyStore(environment).load()
    if profile is None:
        print("No local competency profile exists.")
        return 0
    records = cast(
        list[dict[str, object]],
        LocalAdaptiveLearningStore(environment).load()["retention_records"],
    )
    learner_records = [
        item for item in records if item.get("learner_reference") == profile.student_id
    ]
    if args.retention_command == "status":
        print(f"Retention records: {len(learner_records)}")
        for item in learner_records:
            print(
                f"{item['competency_id']}: {item['status']}; "
                f"next review {item['next_review_at'] or 'not scheduled'}"
            )
        print("Retention status is separate from competency proficiency.")
        return 0
    today = datetime.now(UTC).date()
    selected = learner_records
    if args.retention_command == "due":
        selected = [
            item
            for item in learner_records
            if item.get("next_review_at") is not None
            and date.fromisoformat(str(item["next_review_at"])) <= today
        ]
    if not selected:
        print(
            "No retention reviews are due."
            if args.retention_command == "due"
            else "No retention records."
        )
        return 0
    for item in selected:
        due = item.get("next_review_at")
        overdue = due is not None and date.fromisoformat(str(due)) < today
        status = "overdue" if overdue else str(item["status"])
        print(
            f"{item['retention_id']}: {item['competency_id']} [{status}; "
            f"next review {due or 'not scheduled'}]"
        )
        print(f"  {item['explanation']}")
    return 0


def add_learning_parser(command: CommandFactory) -> None:
    learning_parser = command(
        "learning", "inspect and propose an adaptive learning path"
    )
    learning_commands = learning_parser.add_subparsers(
        dest="learning_command", required=True
    )
    for action, help_text in (
        ("path", "show the latest proposed learning path"),
        ("next", "show available next-activity recommendations"),
        ("gaps", "show evidence-backed potential competency gaps"),
        ("history", "show recorded adaptation decisions"),
        ("interventions", "show accepted interventions and their results"),
    ):
        leaf = learning_commands.add_parser(action, help=help_text)
        add_common_options(leaf)
    for action, help_text in (
        ("plan", "derive and save a proposed path from local evidence"),
        ("recommend", "generate recommendations for an approved curriculum"),
    ):
        leaf = learning_commands.add_parser(action, help=help_text)
        leaf.add_argument("curriculum_id")
        leaf.add_argument("--version", dest="curriculum_version")
        leaf.add_argument("--curriculum-path")
        leaf.add_argument(
            "--mode",
            dest="learning_mode",
            choices=MODES,
            help="shape the path for this learning mode instead of the selected one",
        )
        add_common_options(leaf)
    learning_export = learning_commands.add_parser(
        "export", help="export local adaptive records as JSON"
    )
    learning_export.add_argument("destination", type=Path)
    add_common_options(learning_export)
    learning_import = learning_commands.add_parser(
        "import", help="import local adaptive records without overwriting history"
    )
    learning_import.add_argument("source", type=Path)
    add_common_options(learning_import)
    for action, help_text in (
        ("explain", "explain a stored recommendation and its evidence"),
        ("accept", "accept a recommendation"),
        ("reject", "reject a recommendation"),
        ("defer", "defer a recommendation"),
    ):
        leaf = learning_commands.add_parser(action, help=help_text)
        leaf.add_argument("recommendation_id")
        if action in {"accept", "reject", "defer"}:
            leaf.add_argument("--note", help="optional learner decision note")
        add_common_options(leaf)


def add_retention_parser(command: CommandFactory) -> None:
    retention_parser = command("retention", "inspect local retention schedules")
    retention_commands = retention_parser.add_subparsers(
        dest="retention_command", required=True
    )
    for action, help_text in (
        ("status", "show retention state and due dates"),
        ("list", "list scheduled retention reviews"),
        ("due", "list retention reviews due today or overdue"),
    ):
        leaf = retention_commands.add_parser(action, help=help_text)
        add_common_options(leaf)


def _active_migration_plan(
    environment: LocalEnvironment, curriculum: Curriculum
) -> MigrationPlan | None:
    """The most recently updated unfinished plan to this curriculum's version."""
    candidates = [
        plan
        for plan in LocalMigrationPlanStore(environment).list()
        if plan.language_id == curriculum.language_id
        and plan.target_version == curriculum.language_version
        and plan.status not in {MigrationStatus.COMPLETED, MigrationStatus.ABANDONED}
    ]
    # Parsed, not compared as text: stored times may use different offsets.
    return max(
        candidates,
        key=lambda plan: datetime.fromisoformat(plan.updated_at),
        default=None,
    )
