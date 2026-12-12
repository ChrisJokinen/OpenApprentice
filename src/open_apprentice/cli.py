"""Command-line entry point for OpenApprentice."""

from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import os
import platform
import re
import sys
import traceback
from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

from open_apprentice import __version__
from open_apprentice.adaptive_learning import (
    LocalAdaptiveLearningStore,
    RecommendationStatus,
    build_learning_state,
    learning_path_from_dict,
    retention_record_from_dict,
)
from open_apprentice.agents import console as agent_console
from open_apprentice.agents.models import (
    AgentExecutionRequest,
    AgentExecutionResult,
    ExecutionStatus,
    HandoffResult,
    PendingAction,
)
from open_apprentice.agents.orchestration import OrchestrationEngine
from open_apprentice.agents.registry import AgentRegistry, WorkflowRegistry
from open_apprentice.agents.runtime import AgentRuntime
from open_apprentice.agents.storage import ApprovalStore, LocalExecutionStore
from open_apprentice.assessment import (
    AssessmentLifecycle,
    AssessmentOutcome,
    LocalAssessmentStore,
    ReviewDecision,
    ReviewDecisionKind,
)
from open_apprentice.assessment.catalog import bundled_assessment, bundled_assessments
from open_apprentice.assessment.execution import run_verification
from open_apprentice.assessment.gotest import parse_go_test_json
from open_apprentice.assessment.models import (
    Assessment,
    AssistanceEvent,
    EvidenceKind,
    EvidenceReliability,
    assessment_from_dict,
)
from open_apprentice.assessment.recording import (
    GO_TEST_METHOD,
    LEARNER_RUN_LIMITATIONS,
    TOOL_KINDS,
    evidence_records,
    evidence_requirement,
    go_test_verification,
    next_sequence,
    resolve_kind,
    test_result_requirement,
    verification_requirement,
    version_covered,
)
from open_apprentice.assignments import (
    AssignmentRequest,
    AssignmentType,
    LocalAssignmentStore,
    generate_assignment,
)
from open_apprentice.assignments.models import (
    AssignmentDifficulty,
    EventType,
)
from open_apprentice.competency import (
    LocalCompetencyStore,
    StudentCompetencyProfile,
    analyze_profile,
)
from open_apprentice.competency.models import (
    PROFILE_SCHEMA_VERSION,
    TAXONOMY_VERSION,
    AssistanceLevel,
    CompetencyEvaluation,
)
from open_apprentice.competency.taxonomy import (
    BundledTaxonomyStore,
    TaxonomyDocument,
    apply_taxonomy,
    validate_taxonomy_document,
)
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
    MODE_LABELS,
    MODES,
    LocalEnvironment,
    atomic_write,
    detect_environment,
    detect_language,
    initialize_environment,
    language_ids,
    language_metadata,
    provider_metadata,
    safe_child,
    tool_detections,
    utc_now,
    validate_document,
)
from open_apprentice.errors import (
    AgentFrameworkError,
    ConfigurationError,
    ExternalCommandError,
    InvalidInputError,
    OpenApprenticeError,
    UnsafePathError,
)
from open_apprentice.feedback.models import (
    AGGREGATE_CATEGORIES,
    AggregateType,
    ConsentPurpose,
    FeedbackCategory,
    FeedbackStatus,
    ProposalType,
    aggregate_suppressed,
    new_content_proposal,
    new_feedback_report,
)
from open_apprentice.feedback.store import LocalFeedbackStore
from open_apprentice.knowledge.models import EntityKind, VersionState
from open_apprentice.knowledge.reconciliation import reconcile_discovery
from open_apprentice.knowledge.store import JsonKnowledgeStore
from open_apprentice.language_intelligence import LanguageDiscoveryEngine
from open_apprentice.language_intelligence.contract import (
    AdapterCapability,
    TestExecutionAdapter,
)
from open_apprentice.language_intelligence.registry import language_registry
from open_apprentice.local import (
    LocalServices,
    export_session_records,
    format_yaml,
    language_adapter_report,
)
from open_apprentice.providers.registry import ProviderRegistry, provider_configuration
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
from open_apprentice.sandbox import DEFAULT_LIMITS, ContainerSandbox, detect_runtime
from open_apprentice.teaching.code_check import code_in_reply
from open_apprentice.teaching.instructor import (
    INSTRUCTOR_ID,
    LEVEL_NAMES,
    guidance_text,
    instructor_inputs,
    tutoring_level,
)
from open_apprentice.teaching.test_evaluator import (
    INTERPRETER_PREFIX,
    TEST_EVALUATOR_ID,
    draft_findings,
    evaluator_inputs,
    require_evaluable,
)

LOG = logging.getLogger("open_apprentice")


def _add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--path", dest="environment_path", default=argparse.SUPPRESS)
    parser.add_argument(
        "--quiet", dest="quiet", action="store_true", default=argparse.SUPPRESS
    )
    parser.add_argument(
        "--verbose", dest="verbose", action="store_true", default=argparse.SUPPRESS
    )


def _add_run_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--output", type=Path, help="also write the result JSON to this new file"
    )
    _add_consent_options(parser)


def _add_consent_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--provider", help="provider ID; default: the selected one")
    parser.add_argument(
        "--yes", action="store_true", help="send without asking (never approves)"
    )
    _add_common_options(parser)


def _interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _confirm(prompt: str, *, yes: bool, interactive: bool) -> bool:
    if yes:
        return True
    if not interactive:
        return False
    answer = input(f"{prompt} [y/N] ").strip().lower()
    return answer in {"y", "yes"}


def _run_knowledge(args: argparse.Namespace, environment: LocalEnvironment) -> None:
    store = JsonKnowledgeStore()
    action = args.knowledge_command
    if action == "list":
        language_ids = store.list_languages()
        if not language_ids:
            print("No bundled language knowledge models.")
        for language_id in language_ids:
            knowledge = store.get(language_id)
            print(
                f"{language_id}: {knowledge.language.name} "
                f"(knowledge schema {knowledge.schema_version}; "
                f"{len(knowledge.versions)} version snapshots)"
            )
        return

    knowledge = store.get(args.language_id)
    if action == "show":
        print(f"Language: {knowledge.language.name} ({knowledge.language.language_id})")
        print(f"Description: {knowledge.language.description}")
        print(f"Metadata version: {knowledge.language.metadata_version}")
        print(f"Specification: {knowledge.language.specification_status}")
        print(f"Version scheme: {knowledge.language.version_scheme}")
        print(
            "Known versions: "
            + (", ".join(item.version_id for item in knowledge.versions) or "none")
        )
        print("Declared scope:")
        for area in knowledge.scope.declared_scope:
            print(f"- {area}")
        return
    if action == "validate":
        print(
            f"Validated {knowledge.language.language_id}: "
            f"{len(knowledge.entities)} entities, "
            f"{len(knowledge.evidence)} evidence records, "
            f"{len(knowledge.relationships)} relationships."
        )
        return
    if action == "completeness":
        completeness = knowledge.completeness_report()
        known_coverage = cast(dict[str, int], completeness["known_coverage"])
        print(f"Language: {completeness['language_id']}")
        print("Coverage areas:")
        for coverage_area in cast(list[dict[str, Any]], completeness["areas"]):
            print(
                f"- {coverage_area['area_id']}: {coverage_area['status']} "
                f"— {coverage_area['notes']}"
            )
        print(f"Known versions: {known_coverage['versions']}")
        print(f"Known entities: {known_coverage['entities']}")
        for label in (
            "unverified_claims",
            "conflicts",
            "stale_sources",
            "sources_without_retrieval_date",
        ):
            items = cast(list[str], completeness[label])
            print(f"{label.replace('_', ' ').title()}: {', '.join(items) or 'none'}")
        print(
            "Complete for declared scope: "
            f"{completeness['complete_for_declared_scope']}"
        )
        print("Limitations:")
        for limitation in cast(list[str], completeness["limitations"]):
            print(f"- {limitation}")
        return
    if action == "versions":
        for version in knowledge.versions:
            print(
                f"{version.version_id}: {version.support_status.value}"
                + (f"; released {version.release_date}" if version.release_date else "")
            )
        return
    if action == "features":
        requested_version = getattr(args, "knowledge_version", None)
        if requested_version is not None:
            states = knowledge.entities_at(requested_version, kind=EntityKind.FEATURE)
            known_count = 0
            unknown_count = 0
            for entity, state in states:
                if state == VersionState.UNKNOWN:
                    unknown_count += 1
                else:
                    known_count += 1
                    print(f"{entity.entity_id}: {entity.name} [{state.value}]")
            print(
                f"Version {requested_version}: {known_count} known feature states; "
                f"{unknown_count} feature states unknown."
            )
        else:
            for entity in knowledge.entities:
                if entity.kind == EntityKind.FEATURE:
                    print(
                        f"{entity.entity_id}: {entity.name} "
                        f"({entity.assertion_status.value})"
                    )
        return
    if action == "feature":
        entity = knowledge.feature(args.feature_id)
        print(f"Feature: {entity.name} ({entity.entity_id})")
        print(f"Description: {entity.description}")
        print(f"Assertion status: {entity.assertion_status.value}")
        if args.knowledge_version:
            state = next(
                (
                    item.state
                    for item in entity.versions
                    if item.version_id == args.knowledge_version
                ),
                VersionState.UNKNOWN,
            )
            knowledge.version(args.knowledge_version)
            print(f"State in {args.knowledge_version}: {state.value}")
        print("Version history:")
        for version_state in entity.versions:
            print(
                f"- {version_state.version_id}: {version_state.state.value}"
                + (f" — {version_state.notes}" if version_state.notes else "")
            )
        print("Evidence:")
        for evidence in knowledge.evidence_for_entity(entity.entity_id):
            print(
                f"- {evidence.evidence_id}: {evidence.source_type.value}; "
                f"{evidence.source_url or evidence.source_identifier}"
            )
        relationships = [
            item
            for item in knowledge.relationships
            if entity.entity_id in {item.source_id, item.target_id}
        ]
        print("Relationships:")
        for relation in relationships:
            other = (
                relation.target_id
                if relation.source_id == entity.entity_id
                else relation.source_id
            )
            print(f"- {relation.relationship_type.value}: {other}")
        return
    if action == "changes":
        for change in knowledge.changes:
            previous = change.previous_version or "earlier history"
            print(
                f"{previous} -> {change.target_version}: "
                f"{change.affected_entity} [{change.change_type.value}] "
                f"{change.description}"
            )
        return
    if action == "diff":
        from_version = knowledge.version(args.from_version)
        to_version = knowledge.version(args.to_version)
        before = {
            entity.entity_id: state
            for entity, state in knowledge.entities_at(args.from_version)
        }
        after = {
            entity.entity_id: state
            for entity, state in knowledge.entities_at(args.to_version)
        }
        recorded = knowledge.changes_between(
            from_version.version_id, to_version.version_id
        )
        if recorded:
            for change in recorded:
                print(
                    f"{change.affected_entity}: {change.change_type.value} — "
                    f"{change.description}"
                )
        recorded_entities = {change.affected_entity for change in recorded}
        changed = [
            entity_id
            for entity_id in before.keys() & after.keys()
            if before[entity_id] != after[entity_id]
            and entity_id not in recorded_entities
        ]
        for entity_id in sorted(changed):
            print(f"{entity_id}: {before[entity_id].value} -> {after[entity_id].value}")
        if not recorded and not changed:
            print(
                "No recorded state differences for this pair; this is not "
                "evidence that the versions are identical."
            )
        return
    if action == "refresh":
        discovery = LanguageDiscoveryEngine(environment).cache.load(args.language_id)
        if discovery is None:
            raise InvalidInputError(
                f"No cached discovery for {args.language_id}; run "
                f"`apprentice language discover {args.language_id}` first."
            )
        report = reconcile_discovery(knowledge, discovery)
        proposal_path = safe_child(
            environment.control,
            "cache",
            "language-knowledge",
            "proposals",
            f"{args.language_id}-{report.discovery_id}.json",
        )
        atomic_write(
            proposal_path,
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )
        print(f"Reconciliation proposal: {proposal_path}")
        print(f"New evidence: {len(report.added_evidence)}")
        print(f"Unchanged evidence: {len(report.unchanged_evidence)}")
        print(f"Candidate claims: {len(report.candidate_claims)}")
        print(f"Conflicting claims: {len(report.conflicting_claims)}")
        print(
            "Human review required: "
            + ("yes" if report.requires_human_review else "no")
        )


def _run_curriculum(args: argparse.Namespace, environment: LocalEnvironment) -> None:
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
        knowledge = JsonKnowledgeStore().get(args.language_id)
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
        approval = store.project_approval(curriculum)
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
        knowledge = JsonKnowledgeStore().get(curriculum.language_id)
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
    } and not _confirm(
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


def _run_assignment(
    args: argparse.Namespace, environment: LocalEnvironment, interactive: bool
) -> int:
    store = LocalAssignmentStore(environment)
    action = args.assignment_command
    if action == "list":
        assignments = store.list_assignments()
        if not assignments:
            print("No local assignment definitions.")
        for item in assignments:
            print(
                f"{item.assignment_id}@{item.version}: {item.title} "
                f"({item.status.value}; {item.assignment_type.value})"
            )
        return 0
    if action == "generate":
        profile = LocalCompetencyStore(environment).load()
        if profile is None:
            raise InvalidInputError(
                "Assignment generation requires a reviewed local competency profile."
            )
        curriculum_store = LocalCurriculumStore(environment)
        curriculum = curriculum_store.get(args.curriculum_id, args.curriculum_version)
        knowledge = curriculum_store.knowledge_snapshot(curriculum)
        assignment = generate_assignment(
            curriculum,
            knowledge,
            profile,
            AssignmentRequest(
                objective_id=args.objective_id,
                competency_ids=tuple(args.competency_id or ()),
                assignment_type=AssignmentType(args.assignment_type),
                difficulty=AssignmentDifficulty(args.difficulty),
                expected_assistance=AssistanceLevel(args.expected_assistance),
                estimated_effort_minutes=args.effort_minutes,
            ),
        )
        store.save_assignment(assignment)
        print(
            f"Saved draft {assignment.assignment_id}@{assignment.version}. "
            "Review it before explicit approval; no learner code was generated."
        )
        return 0

    assignment_id = cast(str, getattr(args, "assignment_id", None))
    version = cast(str, getattr(args, "assignment_version", None))
    if action == "show":
        assignment = store.get_assignment(assignment_id, version)
        print(f"ID: {assignment.assignment_id}@{assignment.version}")
        print(f"Title: {assignment.title}")
        print(f"Status: {assignment.status.value}")
        print(
            f"Type/difficulty: {assignment.assignment_type.value}/"
            f"{assignment.difficulty.value}"
        )
        print(f"Language: {assignment.language_id} {assignment.language_version}")
        print(f"Curriculum: {assignment.curriculum_id}@{assignment.curriculum_version}")
        print(f"Objectives: {', '.join(assignment.objective_ids)}")
        print(f"Competencies: {', '.join(assignment.competency_ids)}")
        print("Instructions:")
        for instruction in assignment.instructions:
            print(f"- {instruction}")
        print("Deliverables:")
        for deliverable in assignment.deliverables:
            print(f"- {deliverable}")
        print("Acceptance criteria:")
        for criterion in assignment.acceptance_criteria:
            print(f"- {criterion}")
        return 0
    if action == "approve":
        if not _confirm(
            f"Approve assignment {assignment_id}@{version}?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Assignment approval was not confirmed.")
        approved = store.approve_assignment(assignment_id, version)
        print(f"Approved {approved.assignment_id}@{approved.version}.")
        return 0
    if action == "start":
        profile = LocalCompetencyStore(environment).load()
        if profile is None:
            raise InvalidInputError(
                "Create a local competency profile before starting."
            )
        instance = store.start(
            assignment_id,
            version,
            profile.student_id,
            workspace_reference=args.workspace_reference,
        )
        print(
            f"Started {instance.assignment_id}@{instance.assignment_version}; "
            f"instance {instance.instance_id}, attempt 1."
        )
        return 0
    if action in {"status", "history"}:
        instance_id = getattr(args, "instance_id", None)
        instances = (
            (store.get_instance(instance_id),)
            if instance_id
            else tuple(
                item
                for item in store.list_instances()
                if action == "status" or item.assignment_id == assignment_id
            )
        )
        if not instances:
            print("No assignment instances.")
        for instance in instances:
            print(
                f"Instance {instance.instance_id}: {instance.status.value}; "
                f"attempt {instance.current_attempt.number} "
                f"({instance.current_attempt.status.value})"
            )
            if action == "history":
                for attempt in instance.attempts:
                    print(
                        f"  Attempt {attempt.number}: {attempt.status.value}; "
                        f"events={len(attempt.events)}; "
                        f"evidence={len(attempt.evidence)}"
                    )
                    for event in attempt.events:
                        assistance = (
                            f", assistance={event.assistance_level}"
                            if event.assistance_level
                            else ""
                        )
                        print(
                            f"    {event.occurred_at}: {event.event_type.value}"
                            f"{assistance}"
                        )
        return 0
    instance_id = cast(str, getattr(args, "instance_id", None))
    if action == "hint":
        content, level = store.provide_next_hint(instance_id)
        print(f"Hint ({level.value}): {content}")
        return 0
    if action in {"question", "explain"}:
        event_type = (
            EventType.QUESTION if action == "question" else EventType.EXPLANATION
        )
        store.add_event(instance_id, event_type, detail=args.text)
        if action == "question":
            print(
                "Question recorded. For AI guidance, use `apprentice assignment tutor`."
            )
        else:
            print("Learner explanation recorded.")
        return 0
    if action == "assistance":
        store.record_assistance(
            instance_id,
            AssistanceLevel(args.level),
            args.source,
            args.detail,
            ai_generated_code=args.ai_generated_code,
            ai_modified_code=args.ai_modified_code,
            learner_implemented_independently={
                "true": True,
                "false": False,
                "unknown": None,
            }[args.implemented_independently],
        )
        print("Assistance recorded for the current attempt.")
        return 0
    if action == "submit":
        instance = store.submit(instance_id, args.work_reference)
        print(
            f"Submitted attempt {instance.current_attempt.number}; "
            "no execution or verification was performed."
        )
        return 0
    if action == "complete":
        instance = store.complete(instance_id)
        print(
            f"Marked assignment instance {instance.instance_id} complete. "
            "Evidence is learner-reported and unverified; no competency was awarded."
        )
        return 0
    if action == "pause":
        store.pause(instance_id)
        print(f"Paused assignment instance {instance_id}.")
        return 0
    if action == "resume":
        store.resume(instance_id)
        print(f"Resumed assignment instance {instance_id}.")
        return 0
    if action == "retry":
        instance = store.retry(instance_id)
        print(
            f"Started attempt {instance.current_attempt.number}; earlier attempts "
            "remain preserved."
        )
        return 0
    if action == "abandon":
        store.abandon(instance_id)
        print(f"Abandoned assignment instance {instance_id}; history was preserved.")
        return 0
    raise InvalidInputError(f"Unsupported assignment command {action!r}.")


def _run_learning(args: argparse.Namespace, environment: LocalEnvironment) -> int:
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
        state = build_learning_state(
            profile,
            curriculum,
            curriculum_path_id=args.curriculum_path,
            assignments=assignment_records,
            assessments=assessment_records,
            previous_path=previous,
            previous_retention=previous_retention,
        )
        store.save_state(state)
        print(
            f"Proposed path {state.current_path.path_id} for "
            f"{curriculum.curriculum_id}@{curriculum.curriculum_version} "
            f"({curriculum.language_id} {curriculum.language_version})."
        )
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
        else:
            print("No new recommendations; current evidence supports this path.")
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
        return 0
    raise InvalidInputError(f"Unsupported learning command {action!r}.")


def _run_retention(args: argparse.Namespace, environment: LocalEnvironment) -> int:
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


def _assessment_verification_run(
    store: LocalAssessmentStore, args: argparse.Namespace
) -> int:
    """Run tests in the sandbox, or unisolated by opt-in (FEATURE-021 AC-7, AC-8)."""
    outcome = run_verification(
        store,
        args.instance_id,
        args.requirement,
        args.project,
        registry=language_registry(),
        detection=detect_runtime(),
        evidence_requirement_id=args.evidence_requirement,
        unisolated=args.unisolated,
    )
    result, run = outcome.result, outcome.run
    first_line = run.diagnostics.splitlines()[0] if run.diagnostics else ""
    print(f"Recorded {result.verification_id}: {result.status.value}. {first_line}")
    print(f"Ran {result.toolchain} with {result.toolchain_version}; {run.environment}.")
    for limitation in run.limitations:
        print(f"Note: {limitation}")
    return 0


def _run_sandbox(args: argparse.Namespace) -> int:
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


def _print_assessment_catalog() -> int:
    """List packaged definitions; needs no local environment (FEATURE-019 AC-1)."""
    shipped = bundled_assessments()
    if not shipped:
        print("No assessment definitions ship with this version.")
    for item in shipped:
        types = ", ".join(
            assessment_type.value for assessment_type in item.assessment_types
        )
        competencies = ", ".join(
            target.competency_id for target in item.plan.target_competencies
        )
        print(
            f"{item.assessment_id}@{item.version}: {item.name} "
            f"({item.lifecycle.value}; {types})"
        )
        print(f"  Competencies: {competencies}")
    return 0


_EXPLANATION_LIMIT = 64 * 1024
_GO_TEST_JSON_LIMIT = 16 * 1024 * 1024
_GO_VERSION = re.compile(r"^go\d+\.\d+(?:\.\d+)?$")


def _read_learner_file(path: Path, label: str, limit: int) -> str:
    if path.is_symlink() or not path.is_file():
        raise InvalidInputError(f"{label} must be a regular, non-symlink file.")
    try:
        if path.stat().st_size > limit:
            raise InvalidInputError(f"{label} exceeds {limit // 1024} KiB.")
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise InvalidInputError(f"Could not read {label}: {exc}") from exc


def _assessment_evidence_add(
    store: LocalAssessmentStore, args: argparse.Namespace
) -> int:
    instance = store.get_instance(args.instance_id)
    assessment = store.get_assessment_for_instance(args.instance_id)
    requirement = evidence_requirement(assessment, args.requirement)
    kind = resolve_kind(
        requirement, EvidenceKind(args.kind) if args.kind is not None else None
    )
    if kind == EvidenceKind.TEST_RESULT:
        raise InvalidInputError(
            "Test results come from `apprentice assessment verification add`."
        )
    if kind == EvidenceKind.LEARNER_EXPLANATION:
        raise InvalidInputError(
            "Explanations are recorded with `apprentice assessment explain`."
        )
    if kind in TOOL_KINDS:
        raise InvalidInputError(
            f"{kind.value} evidence comes from a tool and cannot be entered by hand."
        )
    records = evidence_records(
        assessment,
        instance,
        requirement,
        kind=kind,
        reference=args.reference,
        observation=args.observation
        or f"Learner-submitted {kind.value} for {requirement.requirement_id}.",
        assistance=(
            AssistanceLevel(args.assistance) if args.assistance is not None else None
        ),
    )
    store.add_evidence_records(args.instance_id, records)
    print(
        "Recorded evidence "
        + ", ".join(item.evidence_id for item in records)
        + ". It is a reference; nothing was opened or verified."
    )
    return 0


def _assessment_explain(store: LocalAssessmentStore, args: argparse.Namespace) -> int:
    if (args.text is None) == (args.file is None):
        raise InvalidInputError("Give the explanation with either --text or --file.")
    text = (
        args.text
        if args.text is not None
        else _read_learner_file(args.file, "Explanation file", _EXPLANATION_LIMIT)
    )
    if not text.strip():
        raise InvalidInputError("The explanation is empty.")
    instance = store.get_instance(args.instance_id)
    assessment = store.get_assessment_for_instance(args.instance_id)
    requirement = evidence_requirement(assessment, args.requirement)
    # A requirement may accept other kinds too; an explanation is always this one.
    kind = EvidenceKind.LEARNER_EXPLANATION
    if kind not in requirement.accepted_kinds:
        raise InvalidInputError(
            f"Requirement {requirement.requirement_id!r} does not accept "
            "learner_explanation evidence."
        )
    reference = f"{requirement.requirement_id}-" + str(
        next_sequence(
            (ref for ref, _ in instance.current_attempt.learner_explanations),
            requirement.requirement_id,
        )
    )
    records = evidence_records(
        assessment,
        instance,
        requirement,
        kind=kind,
        reference=reference,
        observation="Learner's written explanation; the text is stored with "
        "the attempt.",
        assistance=None,
    )
    store.record_explanation(args.instance_id, reference, text)
    store.add_evidence_records(args.instance_id, records)
    print(
        f"Recorded explanation {reference} with evidence "
        + ", ".join(item.evidence_id for item in records)
        + "."
    )
    return 0


def _assessment_assistance_add(
    store: LocalAssessmentStore, args: argparse.Namespace
) -> int:
    instance = store.get_instance(args.instance_id)
    sequence = next_sequence(
        (item.event_id for item in instance.current_attempt.assistance_history),
        "assistance",
    )
    event = AssistanceEvent(
        event_id=f"assistance-{sequence}",
        occurred_at=utc_now(),
        task_id=args.task,
        criterion_id=args.criterion,
        level=AssistanceLevel(args.level),
        source=args.source,
        description=args.description,
        code_generated_or_modified=args.code_generated,
        accepted_suggestion=None,
        later_independent_demonstration=None,
    )
    store.record_assistance(args.instance_id, event)
    print(f"Recorded {event.event_id}: {args.level} for task {args.task}.")
    return 0


def _assessment_verification_add(
    store: LocalAssessmentStore, args: argparse.Namespace
) -> int:
    instance = store.get_instance(args.instance_id)
    assessment = store.get_assessment_for_instance(args.instance_id)
    requirement = verification_requirement(assessment, args.requirement)
    if requirement.method != GO_TEST_METHOD:
        raise InvalidInputError(
            f"Requirement {requirement.requirement_id!r} uses {requirement.method!r}; "
            "only go test results can be entered from the CLI."
        )
    version = args.go_version
    supported = assessment.language_versions
    if not _GO_VERSION.fullmatch(version) or not version_covered(version, supported):
        raise InvalidInputError(
            f"Go version {version!r} is not one this assessment covers "
            f"({', '.join(supported) or 'any'}); give it like go1.27.5."
        )
    run = parse_go_test_json(
        _read_learner_file(args.go_test_json, "go test -json file", _GO_TEST_JSON_LIMIT)
    )
    test_requirement = test_result_requirement(assessment, args.evidence_requirement)
    records = evidence_records(
        assessment,
        instance,
        test_requirement,
        kind=EvidenceKind.TEST_RESULT,
        reference=str(args.go_test_json),
        observation=f"go test -json output: {run.status.value}. "
        + run.diagnostics.splitlines()[0],
        assistance=None,
        reliability=EvidenceReliability.DETERMINISTIC_MACHINE,
        verifier="learner-run go test -json, read by apprentice",
        verification_method=GO_TEST_METHOD,
        limitations=LEARNER_RUN_LIMITATIONS,
    )
    result = go_test_verification(
        instance,
        requirement,
        run,
        go_version=version,
        output_reference=str(args.go_test_json),
        evidence_ids=tuple(item.evidence_id for item in records),
    )
    store.add_evidence_records(args.instance_id, records)
    store.record_verification(args.instance_id, result)
    print(
        f"Recorded {result.verification_id}: {run.status.value}. "
        f"{run.diagnostics.splitlines()[0]} The run was learner-run and not "
        "sandboxed."
    )
    return 0


def _save_imported_assessment(
    store: LocalAssessmentStore, assessment: Assessment
) -> None:
    if assessment.lifecycle == AssessmentLifecycle.AVAILABLE:
        raise InvalidInputError(
            "Imported assessments must be drafts or require review."
        )
    reference = f"{assessment.assessment_id}@{assessment.version}"
    if store.has_assessment(assessment.assessment_id, assessment.version):
        raise InvalidInputError(
            f"Assessment {reference} already exists locally; a saved version is "
            "never replaced."
        )
    store.save_assessment(assessment)
    print(
        f"Imported {assessment.lifecycle.value} "
        f"{assessment.assessment_id}@{assessment.version}; "
        "it is not available until validated and published."
    )


def _run_assessment(
    args: argparse.Namespace, environment: LocalEnvironment, interactive: bool
) -> int:
    store = LocalAssessmentStore(environment)
    action = args.assessment_command
    if action == "import" and (args.source is None) == (args.bundled is None):
        raise InvalidInputError(
            "Give either a file or --bundled ASSESSMENT_ID to import."
        )
    if action == "import" and args.bundled is not None:
        assessment = bundled_assessment(args.bundled, args.version)
        _save_imported_assessment(store, assessment)
        return 0
    if action == "import" and args.version is not None:
        raise InvalidInputError("--version applies only with --bundled.")
    if action == "import":
        source = args.source
        if source.is_symlink() or not source.is_file():
            raise InvalidInputError(
                "Assessment source must be a regular, non-symlink file."
            )
        try:
            if source.stat().st_size > 2 * 1024 * 1024:
                raise InvalidInputError("Assessment definition exceeds 2 MiB.")
            raw: object = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConfigurationError(
                f"Could not read assessment definition: {exc}"
            ) from exc
        if not isinstance(raw, dict):
            raise ConfigurationError("Assessment definition must be a JSON object.")
        validate_document(raw, "assessment_definition")
        assessment = assessment_from_dict(cast(dict[str, object], raw))
        _save_imported_assessment(store, assessment)
        return 0
    if action == "list":
        definitions = store.list_assessments()
        if not definitions:
            print("No local assessment definitions.")
        for item in definitions:
            types = ", ".join(
                assessment_type.value for assessment_type in item.assessment_types
            )
            print(
                f"{item.assessment_id}@{item.version}: {item.name} "
                f"({item.lifecycle.value}; {types})"
            )
        return 0
    if action in {"show", "plan", "validate", "publish"}:
        assessment = store.get_assessment(args.assessment_id, args.version)
        if action == "show":
            print(f"Assessment: {assessment.assessment_id}@{assessment.version}")
            print(f"Name: {assessment.name}")
            print(f"Lifecycle: {assessment.lifecycle.value}")
            print(
                "Types: "
                + ", ".join(item.value for item in assessment.assessment_types)
            )
            print(f"Language: {assessment.language_id or 'not language-specific'}")
            print(f"Objectives: {', '.join(assessment.plan.curriculum_objective_ids)}")
            print(
                "Competencies: "
                + ", ".join(
                    item.competency_id for item in assessment.plan.target_competencies
                )
            )
            print("Instructions:")
            for instruction in assessment.instructions:
                print(f"- {instruction}")
            print(f"Deliverables: {', '.join(assessment.deliverables)}")
            return 0
        if action == "plan":
            print(f"Assessment plan: {assessment.assessment_id}@{assessment.version}")
            for task in assessment.plan.tasks:
                print(f"Task {task.task_id}: {task.description}")
            print("Rubric:")
            for criterion in assessment.plan.rubric:
                print(
                    f"- {criterion.criterion_id}: {criterion.title} "
                    f"({criterion.competency_id}/{criterion.dimension.value})"
                )
                print(f"  Measures: {criterion.measures}")
                print(f"  Observable: {'; '.join(criterion.observable_indicators)}")
            print(
                "Required pass criteria: "
                + ", ".join(assessment.plan.pass_criteria.required_criterion_ids)
            )
            print(
                "Limitations: "
                + ("; ".join(assessment.plan.limitations) or "none declared")
            )
            return 0
        if action == "validate":
            profile = LocalCompetencyStore(environment).load()
            issues = store.validate_assessment(
                assessment.assessment_id, assessment.version, profile
            )
            if issues:
                raise InvalidInputError(
                    "Assessment validation failed: " + " ".join(issues)
                )
            print(
                f"Validated {assessment.assessment_id}@{assessment.version}; "
                "competency and objective references are available."
            )
            return 0
        if not _confirm(
            f"Publish assessment {assessment.assessment_id}@{assessment.version}?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Assessment publication was not confirmed.")
        profile = LocalCompetencyStore(environment).load()
        if profile is None:
            raise InvalidInputError(
                "Publishing an assessment requires a reviewed competency profile."
            )
        published = store.publish_assessment(
            assessment.assessment_id, assessment.version, profile
        )
        print(f"Published {published.assessment_id}@{published.version}.")
        return 0
    if action == "start":
        profile = LocalCompetencyStore(environment).load()
        if profile is None:
            raise InvalidInputError(
                "Starting an assessment requires a local competency profile."
            )
        instance = store.start(
            args.assessment_id,
            args.version,
            profile,
            environment_description=(
                f"{platform.system()} {platform.machine()}; "
                f"Python {platform.python_version()}"
            ),
            language_version=args.language_version,
        )
        print(
            f"Started {instance.assessment_id}@{instance.assessment_version}; "
            f"instance {instance.instance_id}, attempt 1."
        )
        return 0
    if action == "submit":
        parsed: list[tuple[str, str]] = []
        for value in args.deliverable:
            name, separator, reference = value.partition("=")
            if not separator or not name.strip() or not reference.strip():
                raise InvalidInputError("Deliverables must use name=reference syntax.")
            parsed.append((name.strip(), reference.strip()))
        if len({name for name, _ in parsed}) != len(parsed):
            raise InvalidInputError("Deliverable names must be unique.")
        for name, reference in parsed:
            store.add_deliverable(args.instance_id, name, reference)
        instance = store.submit(args.instance_id)
        print(
            f"Submitted assessment attempt {instance.current_attempt.number}. "
            "References were recorded; no code was executed or verified."
        )
        return 0
    if action == "evidence":
        return _assessment_evidence_add(store, args)
    if action == "explain":
        return _assessment_explain(store, args)
    if action == "assistance":
        return _assessment_assistance_add(store, args)
    if action == "verification":
        if args.verification_command == "run":
            return _assessment_verification_run(store, args)
        return _assessment_verification_add(store, args)
    if action == "status":
        instances = (
            (store.get_instance(args.instance_id),)
            if args.instance_id
            else store.list_instances()
        )
        if not instances:
            print("No local assessment instances.")
        for instance in instances:
            result = instance.current_attempt.result
            print(
                f"{instance.instance_id}: {instance.status.value}; "
                f"assessment={instance.assessment_id}@{instance.assessment_version}; "
                f"attempt={instance.current_attempt.number}; "
                f"outcome={result.outcome.value if result else 'not evaluated'}"
            )
        return 0
    if action == "history":
        instances = store.list_instances()
        if args.assessment_id:
            instances = tuple(
                item for item in instances if item.assessment_id == args.assessment_id
            )
        if not instances:
            print("No matching assessment history.")
        for instance in instances:
            print(
                f"{instance.assessment_id}@{instance.assessment_version}: "
                f"{instance.instance_id} ({instance.status.value})"
            )
            for attempt in instance.attempts:
                result = attempt.result
                print(
                    f"  Attempt {attempt.number}: {attempt.status.value}; "
                    f"evidence={len(attempt.evidence)}; "
                    f"verifications={len(attempt.verifications)}; "
                    f"outcome={result.outcome.value if result else 'not evaluated'}"
                )
        return 0
    if action == "results":
        instance = store.get_instance(args.instance_id)
        for attempt in instance.attempts:
            result = attempt.result
            if result is None:
                print(f"Attempt {attempt.number}: no assessment result recorded.")
                continue
            print(
                f"Attempt {attempt.number}: {result.outcome.value} "
                f"(confidence: {result.confidence.value})"
            )
            print(result.explanation)
            for finding in result.criterion_findings:
                print(
                    f"- {finding.criterion_id}: {finding.outcome.value}; "
                    f"evidence={', '.join(finding.evidence_ids) or 'none'}"
                )
                print(f"  {finding.explanation}")
            if result.limitations:
                print("Limitations:")
                for limitation in result.limitations:
                    print(f"- {limitation}")
            if result.review_decisions:
                print("Human review decisions:")
                for decision in result.review_decisions:
                    print(
                        f"- {decision.reviewer_id}: {decision.decision.value}"
                        + (
                            f" -> {decision.final_outcome.value}"
                            if decision.final_outcome
                            else ""
                        )
                    )
        return 0
    if action == "review":
        instance = store.get_instance(args.instance_id)
        result = instance.current_attempt.result
        if result is None:
            raise InvalidInputError("No assessment result is available for review.")
        decision_kind = ReviewDecisionKind(args.decision)
        final_outcome = (
            AssessmentOutcome(args.outcome) if args.outcome is not None else None
        )
        decision = ReviewDecision(
            decision_id=f"review-{uuid4()}",
            reviewer_id=args.reviewer,
            decided_at=utc_now(),
            decision=decision_kind,
            explanation=args.explanation,
            evidence_ids=tuple(args.evidence_id or ()),
            criterion_id=args.criterion,
            override_rationale=args.override_rationale,
            final_outcome=final_outcome,
        )
        updated = store.append_review_decision(args.instance_id, decision)
        print(
            f"Recorded {decision_kind.value} by {args.reviewer}. "
            "Original assessment findings and outcome remain in history."
        )
        if updated.current_attempt.result is not None:
            final_decisions = [
                item
                for item in updated.current_attempt.result.review_decisions
                if item.final_outcome is not None
            ]
            if final_decisions:
                final_outcome = final_decisions[-1].final_outcome
                if final_outcome is not None:
                    print(f"Human-finalized outcome: {final_outcome.value}")
        return 0
    if action == "retake":
        instance = store.retake(args.instance_id)
        print(
            f"Started attempt {instance.current_attempt.number}; earlier assessment "
            "attempts and results remain preserved."
        )
        return 0
    if action == "export":
        store.export_instance(args.instance_id, args.destination)
        print(f"Exported assessment instance to {args.destination}.")
        return 0
    if action == "delete":
        if not _confirm(
            f"Delete assessment instance {args.instance_id}?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Assessment deletion was not confirmed.")
        store.delete_instance(args.instance_id, confirmed=True)
        print(f"Deleted assessment instance {args.instance_id}.")
        return 0
    raise InvalidInputError(f"Unsupported assessment command {action!r}.")


def _run_refresher(args: argparse.Namespace) -> None:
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
    curriculum_store = LocalCurriculumStore(LocalEnvironment(_environment_path(args)))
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
    plan = generate_refresher_plan(knowledge, curriculum, request)
    print(json.dumps(asdict(plan), indent=2, ensure_ascii=False))


def _run_migration(args: argparse.Namespace, environment: LocalEnvironment) -> None:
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
            if not _confirm(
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


def _run_feedback(
    args: argparse.Namespace, environment: LocalEnvironment, interactive: bool
) -> int:
    store = LocalFeedbackStore(environment)
    action = args.feedback_command
    if action == "proposal":
        return _run_content_proposal(args, store, interactive)
    if action == "create":
        diagnostics = {
            key: value
            for key, value in {
                "os_family": args.os_family,
                "python_version": args.python_version,
                "toolchain_id": args.toolchain_id,
                "toolchain_version": args.toolchain_version,
                "provider_id": args.provider_id,
                "provider_version": args.provider_version,
            }.items()
            if value is not None
        }
        report = new_feedback_report(
            feedback_id=str(uuid4()),
            category=FeedbackCategory(args.category),
            component=args.component,
            public_reference=args.public_reference,
            language_id=args.language_id,
            language_version=args.language_version,
            description=args.description,
            expected_behavior=args.expected,
            actual_behavior=args.actual,
            reproduction_steps=tuple(args.step),
            diagnostics=diagnostics,
        )
        store.create_report(report)
        print(
            f"Created local feedback draft {report.feedback_id}; nothing was submitted."
        )
        return 0
    if action == "list":
        reports = store.list_reports()
        if not reports:
            print("No local repository feedback reports.")
            return 0
        for report in reports:
            print(
                f"{report.feedback_id}  {report.category.value}  "
                f"{report.status.value}  {report.component}"
            )
        return 0
    if action == "show":
        print(_json_text(store.get_report(args.feedback_id).to_dict()))
        return 0
    if action == "edit":
        report = store.edit_report(
            args.feedback_id,
            description=args.description,
            component=args.component,
            expected_behavior=args.expected,
            actual_behavior=args.actual,
            reproduction_steps=tuple(args.step) if args.step else None,
        )
        print(
            f"Updated local feedback {report.feedback_id}; validate it again "
            "before review."
        )
        return 0
    if action == "validate":
        report, findings = store.validate_report(args.feedback_id)
        print(_json_text(report.to_dict()))
        if findings:
            print("Known privacy findings:")
            for finding in findings:
                print(f"- {finding.field}: {finding.reason}")
            print("Remove the finding and validate again.")
        else:
            print(
                "No known identifier, credential, or local-path pattern was found. "
                "Manual review is still required; this is not an anonymity guarantee."
            )
        return 0
    if action == "approve":
        report = store.get_report(args.feedback_id)
        print("Review the complete report before approving this export:")
        print(_json_text(report.to_dict()))
        if not _confirm(
            "Confirm this report contains no student data, submissions, conversations, "
            "private learning history, personal identifiers, or secrets?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError(
                "Feedback approval cancelled; inspect and validate the report first."
            )
        approved = store.approve_report(
            args.feedback_id, confirmed_no_private_data=True
        )
        print(
            f"Approved {approved.feedback_id} for user-controlled export only; "
            "no external submission occurred."
        )
        return 0
    if action == "export":
        report = store.get_report(args.feedback_id)
        print("Exact feedback document to be written:")
        print(_json_text(report.to_dict()))
        if not _confirm(
            "Export this reviewed document to the specified local path?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Feedback export cancelled.")
        exported = store.export_report(
            args.feedback_id, args.destination, confirmed=True
        )
        print(
            f"Exported {exported.feedback_id} to {args.destination}; "
            "this did not submit it."
        )
        return 0
    if action == "delete":
        if not _confirm(
            f"Delete local feedback draft {args.feedback_id}?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Feedback deletion cancelled.")
        store.delete_report(args.feedback_id, confirmed=True)
        print(
            f"Deleted local feedback {args.feedback_id}. Any external copy, if "
            "previously submitted, is unaffected."
        )
        return 0
    if action == "record-status":
        status = FeedbackStatus(args.status)
        if not _confirm(
            "Confirm this status reflects an action that already occurred at the "
            "external destination? OpenApprentice will not contact that destination.",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("External status update cancelled.")
        report = store.update_submission_status(
            args.feedback_id,
            status,
            destination=args.destination,
            external_reference=args.reference,
        )
        print(
            f"Recorded {report.status.value} for {report.feedback_id}; "
            "no external service was contacted."
        )
        return 0
    raise InvalidInputError(f"Unsupported feedback command {action!r}.")


def _run_content_proposal(
    args: argparse.Namespace,
    store: LocalFeedbackStore,
    interactive: bool,
) -> int:
    action = args.proposal_command
    if action == "create":
        evidence = []
        for item in args.evidence:
            claim, separator, reference = item.partition("=")
            if not separator or not reference:
                raise InvalidInputError(
                    "Proposal evidence must use CLAIM_CLASSIFICATION=PUBLIC_REFERENCE."
                )
            evidence.append({"claim_classification": claim, "reference": reference})
        proposal = new_content_proposal(
            proposal_id=str(uuid4()),
            proposal_type=ProposalType(args.proposal_type),
            affected_id=args.affected_id,
            language_id=args.language_id,
            language_version=args.language_version,
            current_knowledge_version=args.knowledge_version,
            curriculum_id=args.curriculum_id,
            curriculum_version=args.curriculum_version,
            objective_id=args.objective_id,
            problem=args.problem,
            proposed_change=args.proposed_change,
            supporting_evidence=tuple(evidence),
            authoritative_sources=tuple(args.source),
            expected_benefit=args.expected_benefit,
            potential_consequences=args.potential_consequences,
            validation_requirements=args.validation_requirements,
        )
        store.create_proposal(proposal)
        print(
            f"Created local {proposal.proposal_type.value} proposal "
            f"{proposal.proposal_id}; no curriculum or knowledge file was changed."
        )
        return 0
    if action == "list":
        proposals = store.list_proposals()
        if not proposals:
            print("No local curriculum or knowledge proposals.")
            return 0
        for proposal in proposals:
            print(
                f"{proposal.proposal_id}  {proposal.proposal_type.value}  "
                f"{proposal.status.value}  {proposal.affected_id}"
            )
        return 0
    if action == "show":
        print(_json_text(store.get_proposal(args.proposal_id).to_dict()))
        return 0
    if action == "edit":
        proposal = store.edit_proposal(
            args.proposal_id,
            problem=args.problem,
            proposed_change=args.proposed_change,
            expected_benefit=args.expected_benefit,
            potential_consequences=args.potential_consequences,
            validation_requirements=args.validation_requirements,
        )
        print(
            f"Updated proposal {proposal.proposal_id}; validate it again before review."
        )
        return 0
    if action == "validate":
        proposal, findings = store.validate_proposal(args.proposal_id)
        print(_json_text(proposal.to_dict()))
        if findings:
            for finding in findings:
                print(f"Privacy finding: {finding.field}: {finding.reason}")
        else:
            print(
                "No known privacy patterns found. Human review remains mandatory; "
                "validation does not establish factual correctness."
            )
        return 0
    if action == "approve":
        proposal = store.get_proposal(args.proposal_id)
        print("Review the complete proposal before approving its local export:")
        print(_json_text(proposal.to_dict()))
        if not _confirm(
            "Confirm this proposal contains no student-specific information and "
            "that the evidence and sources have been reviewed?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Proposal approval cancelled.")
        approved = store.approve_proposal(
            args.proposal_id, confirmed_no_private_data=True
        )
        print(
            f"Approved {approved.proposal_id} for reviewed local export only; "
            "no authoritative content changed."
        )
        return 0
    if action == "export":
        proposal = store.get_proposal(args.proposal_id)
        print("Exact proposal to be written:")
        print(_json_text(proposal.to_dict()))
        if not _confirm(
            "Export this reviewed proposal to the specified local path?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Proposal export cancelled.")
        exported = store.export_proposal(
            args.proposal_id, args.destination, confirmed=True
        )
        print(
            f"Exported proposal {exported.proposal_id}; no repository submission "
            "or content change occurred."
        )
        return 0
    if action == "delete":
        if not _confirm(
            f"Delete local proposal {args.proposal_id}?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Proposal deletion cancelled.")
        store.delete_proposal(args.proposal_id, confirmed=True)
        print(f"Deleted local proposal {args.proposal_id}.")
        return 0
    raise InvalidInputError(f"Unsupported proposal command {action!r}.")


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


def _run_statistics(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    store = LocalFeedbackStore(environment)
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
    print(_json_text({"statistics": reports, "percentages": "not calculated"}))
    return 0


def _run_privacy(
    args: argparse.Namespace, environment: LocalEnvironment, interactive: bool
) -> int:
    store = LocalFeedbackStore(environment)
    action = args.privacy_command
    if action == "status":
        settings = store.settings()
        print(
            _json_text(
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
        print(_json_text(store.inventory()))
        return 0
    if action == "settings":
        if args.purpose is None and args.minimum_cohort_size is None:
            print(_json_text(store.settings()))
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
            if not _confirm(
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
        print(_json_text(store.settings()))
        return 0
    if action == "telemetry":
        enabled = args.state == "enable"
        if not _confirm(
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
        print(_json_text({"pending_local_aggregates": pending}))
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
            _json_text(
                {"previews": [store.aggregate_payload(event) for event in events]}
            )
        )
        return 0
    if action == "clear-pending":
        if not _confirm(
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


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="apprentice",
        description=(
            "Initialize and manage a local OpenApprentice learning environment."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument("--path", dest="environment_path", default=None)
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def command(name: str, help_text: str) -> argparse.ArgumentParser:
        subparser = subparsers.add_parser(name, help=help_text)
        _add_common_options(subparser)
        return subparser

    init_parser = command("init", "create or resume a local environment")
    init_parser.add_argument("--workspace", type=Path)
    init_parser.add_argument("--language", choices=language_ids())
    init_parser.add_argument(
        "--provider", choices=[str(p["id"]) for p in provider_metadata()]
    )
    init_parser.add_argument("--mode", choices=MODES)
    init_parser.add_argument("--yes", action="store_true")

    command("status", "show local environment status")
    command("doctor", "check the local environment and available tools")
    sandbox_parser = command(
        "sandbox", "inspect the container sandbox that runs learner tests"
    )
    sandbox_commands = sandbox_parser.add_subparsers(
        dest="sandbox_command", required=True
    )
    sandbox_status = sandbox_commands.add_parser(
        "status", help="show the container runtime, limits, and pinned images"
    )
    _add_common_options(sandbox_status)
    sandbox_pull = sandbox_commands.add_parser(
        "pull", help="download a language's pinned sandbox images (uses network)"
    )
    sandbox_pull.add_argument("language_id")
    _add_common_options(sandbox_pull)
    command("progress", "show local registrations and session history")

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
    ):
        leaf = learning_commands.add_parser(action, help=help_text)
        _add_common_options(leaf)
    for action, help_text in (
        ("plan", "derive and save a proposed path from local evidence"),
        ("recommend", "generate recommendations for an approved curriculum"),
    ):
        leaf = learning_commands.add_parser(action, help=help_text)
        leaf.add_argument("curriculum_id")
        leaf.add_argument("--version", dest="curriculum_version")
        leaf.add_argument("--curriculum-path")
        _add_common_options(leaf)
    learning_export = learning_commands.add_parser(
        "export", help="export local adaptive records as JSON"
    )
    learning_export.add_argument("destination", type=Path)
    _add_common_options(learning_export)
    learning_import = learning_commands.add_parser(
        "import", help="import local adaptive records without overwriting history"
    )
    learning_import.add_argument("source", type=Path)
    _add_common_options(learning_import)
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
        _add_common_options(leaf)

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
        _add_common_options(leaf)

    feedback_parser = command("feedback", "create and manage local repository feedback")
    feedback_commands = feedback_parser.add_subparsers(
        dest="feedback_command", required=True
    )
    feedback_create = feedback_commands.add_parser(
        "create", help="record a local framework feedback draft"
    )
    feedback_create.add_argument(
        "--category", choices=[item.value for item in FeedbackCategory], required=True
    )
    feedback_create.add_argument("--component", required=True)
    feedback_create.add_argument("--description", required=True)
    feedback_create.add_argument("--public-reference")
    feedback_create.add_argument("--language-id")
    feedback_create.add_argument("--language-version")
    feedback_create.add_argument("--expected")
    feedback_create.add_argument("--actual")
    feedback_create.add_argument("--step", action="append", default=[])
    feedback_create.add_argument(
        "--os-family", choices=["linux", "macos", "windows", "other"]
    )
    feedback_create.add_argument("--python-version")
    feedback_create.add_argument("--toolchain-id")
    feedback_create.add_argument("--toolchain-version")
    feedback_create.add_argument("--provider-id")
    feedback_create.add_argument("--provider-version")
    _add_common_options(feedback_create)
    for action, help_text in (
        ("list", "list local feedback reports"),
        ("show", "show the complete local feedback report"),
        ("edit", "edit a local feedback report before export"),
        ("validate", "check known privacy patterns and prepare user review"),
        ("approve", "approve a report for explicit local export after review"),
        ("delete", "delete one local feedback report"),
    ):
        leaf = feedback_commands.add_parser(action, help=help_text)
        if action != "list":
            leaf.add_argument("feedback_id")
        if action == "edit":
            leaf.add_argument("--description")
            leaf.add_argument("--component")
            leaf.add_argument("--expected")
            leaf.add_argument("--actual")
            leaf.add_argument("--step", action="append")
        if action in {"approve", "delete"}:
            leaf.add_argument("--yes", action="store_true")
        _add_common_options(leaf)
    feedback_export = feedback_commands.add_parser(
        "export", help="export a reviewed report to a local JSON file"
    )
    feedback_export.add_argument("feedback_id")
    feedback_export.add_argument("destination", type=Path)
    feedback_export.add_argument("--yes", action="store_true")
    _add_common_options(feedback_export)
    feedback_status = feedback_commands.add_parser(
        "record-status",
        help="record a status confirmed to have occurred at an external destination",
    )
    feedback_status.add_argument("feedback_id")
    feedback_status.add_argument(
        "--status",
        choices=[
            item.value
            for item in FeedbackStatus
            if item
            in {
                FeedbackStatus.SUBMITTED,
                FeedbackStatus.UNDER_REVIEW,
                FeedbackStatus.ACCEPTED,
                FeedbackStatus.REJECTED,
                FeedbackStatus.NEEDS_ADDITIONAL_INFORMATION,
                FeedbackStatus.RESOLVED,
                FeedbackStatus.WITHDRAWN,
            }
        ],
        required=True,
    )
    feedback_status.add_argument("--destination", choices=["github_issue"])
    feedback_status.add_argument("--reference")
    feedback_status.add_argument("--yes", action="store_true")
    _add_common_options(feedback_status)

    proposal_parser = feedback_commands.add_parser(
        "proposal", help="create and review curriculum or language knowledge proposals"
    )
    proposal_commands = proposal_parser.add_subparsers(
        dest="proposal_command", required=True
    )
    proposal_create = proposal_commands.add_parser(
        "create", help="record a structured local content-improvement proposal"
    )
    proposal_create.add_argument(
        "--type",
        dest="proposal_type",
        choices=[item.value for item in ProposalType],
        required=True,
    )
    proposal_create.add_argument("--affected-id", required=True)
    proposal_create.add_argument("--problem", required=True)
    proposal_create.add_argument("--proposed-change", required=True)
    proposal_create.add_argument("--evidence", action="append", default=[])
    proposal_create.add_argument("--source", action="append", default=[])
    proposal_create.add_argument("--language-id")
    proposal_create.add_argument("--language-version")
    proposal_create.add_argument("--knowledge-version")
    proposal_create.add_argument("--curriculum-id")
    proposal_create.add_argument("--curriculum-version")
    proposal_create.add_argument("--objective-id")
    proposal_create.add_argument("--expected-benefit", required=True)
    proposal_create.add_argument("--potential-consequences", required=True)
    proposal_create.add_argument("--validation-requirements", required=True)
    _add_common_options(proposal_create)
    for action, help_text in (
        ("list", "list local content proposals"),
        ("show", "show a complete local content proposal"),
        ("validate", "validate proposal structure and known privacy patterns"),
        ("approve", "approve a proposal for reviewed local export"),
        ("delete", "delete one local content proposal"),
    ):
        leaf = proposal_commands.add_parser(action, help=help_text)
        if action != "list":
            leaf.add_argument("proposal_id")
        if action in {"approve", "delete"}:
            leaf.add_argument("--yes", action="store_true")
        _add_common_options(leaf)
    proposal_edit = proposal_commands.add_parser(
        "edit", help="edit a draft proposal before approval"
    )
    proposal_edit.add_argument("proposal_id")
    proposal_edit.add_argument("--problem")
    proposal_edit.add_argument("--proposed-change")
    proposal_edit.add_argument("--expected-benefit")
    proposal_edit.add_argument("--potential-consequences")
    proposal_edit.add_argument("--validation-requirements")
    _add_common_options(proposal_edit)
    proposal_export = proposal_commands.add_parser(
        "export", help="export an approved proposal to a local JSON file"
    )
    proposal_export.add_argument("proposal_id")
    proposal_export.add_argument("destination", type=Path)
    proposal_export.add_argument("--yes", action="store_true")
    _add_common_options(proposal_export)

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
    _add_common_options(statistics_record)
    for action, help_text in (
        ("summary", "show recorded aggregate observations without percentages"),
        ("language", "show language-feature difficulty aggregates"),
        ("curriculum", "show curriculum and instruction aggregates"),
        ("assignments", "show assignment aggregates"),
        ("assessments", "show assessment aggregates"),
    ):
        leaf = statistics_commands.add_parser(action, help=help_text)
        _add_common_options(leaf)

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
        _add_common_options(leaf)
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
    _add_common_options(privacy_settings)
    privacy_telemetry = privacy_commands.add_parser(
        "telemetry",
        help="explicitly enable or disable the local telemetry consent switch",
    )
    privacy_telemetry.add_argument("state", choices=["enable", "disable"])
    privacy_telemetry.add_argument("--yes", action="store_true")
    _add_common_options(privacy_telemetry)
    privacy_preview = privacy_commands.add_parser(
        "preview", help="show the exact aggregate payload and transmission blockers"
    )
    privacy_preview.add_argument("aggregate_id", nargs="?")
    _add_common_options(privacy_preview)
    privacy_export = privacy_commands.add_parser(
        "export", help="export privacy settings and aggregate candidates locally"
    )
    privacy_export.add_argument("destination", type=Path)
    _add_common_options(privacy_export)

    agent_parser = command("agent", "inspect, run, and approve agents")
    agent_commands = agent_parser.add_subparsers(dest="agent_command", required=True)
    for action, help_text in (
        ("list", "list registered agents"),
        ("validate", "validate registered agent definitions"),
        ("history", "show local agent execution history"),
    ):
        leaf = agent_commands.add_parser(action, help=help_text)
        _add_common_options(leaf)
    agent_show = agent_commands.add_parser("show", help="show agent metadata")
    agent_show.add_argument("agent_id")
    _add_common_options(agent_show)
    agent_run = agent_commands.add_parser(
        "run", help="run an agent with the selected AI provider (asks first)"
    )
    agent_run.add_argument("agent_id")
    agent_run.add_argument("--task", required=True)
    agent_run.add_argument(
        "--input-file", type=Path, help="JSON object of further agent inputs"
    )
    agent_run.add_argument(
        "--context-file",
        type=Path,
        action="append",
        default=[],
        help="a text file to send as untrusted context (repeatable)",
    )
    _add_run_options(agent_run)
    agent_approval = agent_commands.add_parser(
        "approval", help="inspect or reject handoff and workflow-step approvals"
    )
    approval_commands = agent_approval.add_subparsers(
        dest="approval_command", required=True
    )
    approval_list = approval_commands.add_parser("list", help="list approvals")
    _add_common_options(approval_list)
    for action, help_text in (
        ("show", "show one approval"),
        ("reject", "reject a pending approval"),
    ):
        leaf = approval_commands.add_parser(action, help=help_text)
        leaf.add_argument("approval_id")
        _add_common_options(leaf)

    workflow_parser = command("workflow", "inspect and run registered workflows")
    workflow_commands = workflow_parser.add_subparsers(
        dest="workflow_command", required=True
    )
    for action, help_text in (
        ("list", "list registered sequential workflows"),
        ("validate", "validate registered workflow definitions"),
    ):
        leaf = workflow_commands.add_parser(action, help=help_text)
        _add_common_options(leaf)
    workflow_run = workflow_commands.add_parser(
        "run", help="run a workflow with the selected AI provider (asks first)"
    )
    workflow_run.add_argument("workflow_id")
    workflow_run.add_argument(
        "--input-file", type=Path, required=True, help="JSON object of inputs"
    )
    _add_run_options(workflow_run)

    provider_parser = command("provider", "manage provider selection")
    provider_commands = provider_parser.add_subparsers(
        dest="provider_command", required=True
    )
    for action, help_text in (
        ("list", "list registered providers and availability"),
        ("show", "show the selected provider"),
    ):
        leaf = provider_commands.add_parser(action, help=help_text)
        _add_common_options(leaf)
    provider_select = provider_commands.add_parser(
        "select", help="select a registered provider"
    )
    provider_select.add_argument(
        "provider_id", choices=["none", *[str(p["id"]) for p in provider_metadata()]]
    )
    _add_common_options(provider_select)

    language_parser = command("language", "manage language registrations")
    language_commands = language_parser.add_subparsers(
        dest="language_command", required=True
    )
    for action in ("list",):
        leaf = language_commands.add_parser(action, help="list registered languages")
        _add_common_options(leaf)
    language_add = language_commands.add_parser("add", help="register a language")
    language_add.add_argument("language_id", choices=language_ids())
    language_add.add_argument("--version", dest="language_version")
    _add_common_options(language_add)
    language_show = language_commands.add_parser("show", help="show a language")
    language_show.add_argument("language_id")
    _add_common_options(language_show)
    language_remove = language_commands.add_parser(
        "remove", help="remove a registration"
    )
    language_remove.add_argument("language_id")
    language_remove.add_argument("--yes", action="store_true")
    _add_common_options(language_remove)
    language_select = language_commands.add_parser(
        "select", help="select the active language"
    )
    language_select.add_argument("language_id")
    _add_common_options(language_select)
    language_discover = language_commands.add_parser(
        "discover", help="discover a language and installed toolchains"
    )
    language_discover.add_argument("language_id", nargs="?", choices=language_ids())
    language_discover.add_argument(
        "--project",
        type=Path,
        help="project directory to inspect (default: current directory)",
    )
    language_discover.add_argument(
        "--network",
        action="store_true",
        help="retrieve public official documentation over the network",
    )
    _add_common_options(language_discover)
    for action, help_text in (
        ("inspect", "show a cached language discovery result"),
        ("sources", "list registered documentation sources"),
        ("evidence", "show cached discovery evidence"),
        ("status", "show discovery completeness and gaps"),
    ):
        leaf = language_commands.add_parser(action, help=help_text)
        leaf.add_argument("language_id", choices=language_ids())
        _add_common_options(leaf)
    language_refresh = language_commands.add_parser(
        "refresh", help="refresh discovery and public documentation"
    )
    language_refresh.add_argument("language_id", choices=language_ids())
    language_refresh.add_argument(
        "--project",
        type=Path,
        help="project directory to inspect (default: current directory)",
    )
    _add_common_options(language_refresh)

    knowledge_parser = command("knowledge", "inspect canonical language knowledge")
    knowledge_commands = knowledge_parser.add_subparsers(
        dest="knowledge_command", required=True
    )
    for action, help_text in (
        ("list", "list bundled language knowledge models"),
        ("show", "show language knowledge metadata"),
        ("validate", "validate a language knowledge model"),
        ("completeness", "show declared knowledge coverage and gaps"),
        ("versions", "list language versions in the model"),
        ("features", "list features, optionally for a version"),
        ("changes", "list version-specific knowledge changes"),
    ):
        leaf = knowledge_commands.add_parser(action, help=help_text)
        if action != "list":
            leaf.add_argument("language_id")
        if action == "features":
            leaf.add_argument("--version", dest="knowledge_version")
        _add_common_options(leaf)
    knowledge_feature = knowledge_commands.add_parser(
        "feature", help="show a feature, its evidence, versions, and relationships"
    )
    knowledge_feature.add_argument("language_id")
    knowledge_feature.add_argument("feature_id")
    knowledge_feature.add_argument("--version", dest="knowledge_version")
    _add_common_options(knowledge_feature)
    knowledge_diff = knowledge_commands.add_parser(
        "diff", help="compare model knowledge between two known language versions"
    )
    knowledge_diff.add_argument("language_id")
    knowledge_diff.add_argument("from_version")
    knowledge_diff.add_argument("to_version")
    _add_common_options(knowledge_diff)
    knowledge_refresh = knowledge_commands.add_parser(
        "refresh", help="reconcile cached discovery evidence as a review proposal"
    )
    knowledge_refresh.add_argument("language_id")
    _add_common_options(knowledge_refresh)

    curriculum_parser = command("curriculum", "generate and manage curricula")
    curriculum_commands = curriculum_parser.add_subparsers(
        dest="curriculum_command", required=True
    )
    curriculum_list = curriculum_commands.add_parser(
        "list", help="list bundled and local curriculum revisions"
    )
    _add_common_options(curriculum_list)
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
    _add_common_options(curriculum_generate)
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
        _add_common_options(leaf)
    curriculum_diff = curriculum_commands.add_parser(
        "diff", help="compare two immutable curriculum revisions"
    )
    curriculum_diff.add_argument("curriculum_id")
    curriculum_diff.add_argument("version_a")
    curriculum_diff.add_argument("version_b")
    _add_common_options(curriculum_diff)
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
        _add_common_options(leaf)
    curriculum_export = curriculum_commands.add_parser(
        "export", help="export a curriculum package without overwriting a file"
    )
    curriculum_export.add_argument("curriculum_id")
    curriculum_export.add_argument("destination", type=Path)
    curriculum_export.add_argument("--version", dest="curriculum_revision")
    _add_common_options(curriculum_export)
    curriculum_import = curriculum_commands.add_parser(
        "import", help="validate and import an untrusted curriculum package as a draft"
    )
    curriculum_import.add_argument("source", type=Path)
    _add_common_options(curriculum_import)

    assignment_parser = command("assignment", "generate and manage local assignments")
    assignment_commands = assignment_parser.add_subparsers(
        dest="assignment_command", required=True
    )
    assignment_list = assignment_commands.add_parser(
        "list", help="list local assignment definitions"
    )
    _add_common_options(assignment_list)
    assignment_generate = assignment_commands.add_parser(
        "generate", help="create an unapproved proposal from reviewed local references"
    )
    assignment_generate.add_argument("curriculum_id")
    assignment_generate.add_argument("objective_id")
    assignment_generate.add_argument("--curriculum-version")
    assignment_generate.add_argument(
        "--competency", dest="competency_id", action="append"
    )
    assignment_generate.add_argument(
        "--type",
        dest="assignment_type",
        choices=[item.value for item in AssignmentType],
        default=AssignmentType.GUIDED_EXERCISE.value,
    )
    assignment_generate.add_argument(
        "--difficulty",
        choices=[item.value for item in AssignmentDifficulty],
        default=AssignmentDifficulty.INTRODUCTORY.value,
    )
    assignment_generate.add_argument(
        "--expected-assistance",
        choices=[item.value for item in AssistanceLevel],
        default=AssistanceLevel.A2.value,
    )
    assignment_generate.add_argument("--effort-minutes", type=int)
    _add_common_options(assignment_generate)
    for action, help_text in (
        ("show", "show assignment instructions and requirements"),
        ("approve", "explicitly approve a reviewed draft locally"),
        ("start", "start an approved assignment"),
    ):
        leaf = assignment_commands.add_parser(action, help=help_text)
        leaf.add_argument("assignment_id")
        leaf.add_argument("--version", dest="assignment_version", default="1.0.0")
        if action == "approve":
            leaf.add_argument("--yes", action="store_true")
        if action == "start":
            leaf.add_argument(
                "--workspace-reference",
                help="optional reference to a learner-managed workspace; not created",
            )
        _add_common_options(leaf)
    assignment_status = assignment_commands.add_parser(
        "status", help="show one instance or all local assignment instances"
    )
    assignment_status.add_argument("instance_id", nargs="?")
    _add_common_options(assignment_status)
    assignment_history = assignment_commands.add_parser(
        "history", help="show attempts, events, and evidence references"
    )
    assignment_history.add_argument("assignment_id")
    _add_common_options(assignment_history)
    for action, help_text in (
        ("hint", "request the next staged, non-solution hint"),
        ("question", "record a learner question without a live provider response"),
        ("explain", "record a learner explanation"),
        ("assistance", "record assistance used during this attempt"),
        ("submit", "record a learner submission reference"),
        ("complete", "mark a submitted assignment complete, without assessing it"),
        ("pause", "pause an active assignment instance"),
        ("resume", "resume a paused assignment instance"),
        ("retry", "start a new attempt and preserve previous attempts"),
        ("abandon", "abandon an active assignment instance"),
    ):
        leaf = assignment_commands.add_parser(action, help=help_text)
        leaf.add_argument("instance_id")
        if action in {"question", "explain"}:
            leaf.add_argument("text")
        elif action == "assistance":
            leaf.add_argument(
                "--level",
                choices=[item.value for item in AssistanceLevel],
                required=True,
            )
            leaf.add_argument("--source", required=True)
            leaf.add_argument("--detail", required=True)
            leaf.add_argument("--ai-generated-code", action="store_true")
            leaf.add_argument("--ai-modified-code", action="store_true")
            leaf.add_argument(
                "--implemented-independently",
                choices=("true", "false", "unknown"),
                default="unknown",
            )
        elif action == "submit":
            leaf.add_argument("work_reference")
        _add_common_options(leaf)

    assignment_tutor = assignment_commands.add_parser(
        "tutor", help="ask the AI Instructor for guidance, never code (asks first)"
    )
    assignment_tutor.add_argument("instance_id")
    assignment_tutor.add_argument("--question", required=True)
    assignment_tutor.add_argument(
        "--context-file",
        type=Path,
        action="append",
        default=[],
        help="a file of yours, such as your code, to send as context (repeatable)",
    )
    _add_consent_options(assignment_tutor)

    assessment_parser = command(
        "assessment", "manage local assessment definitions and learner attempts"
    )
    assessment_commands = assessment_parser.add_subparsers(
        dest="assessment_command", required=True
    )
    assessment_list = assessment_commands.add_parser(
        "list", help="list local assessment definitions"
    )
    _add_common_options(assessment_list)
    assessment_catalog = assessment_commands.add_parser(
        "catalog", help="list assessment definitions shipped with OpenApprentice"
    )
    _add_common_options(assessment_catalog)
    assessment_import = assessment_commands.add_parser(
        "import",
        help="import a JSON assessment definition, or a shipped one with --bundled",
    )
    assessment_import.add_argument("source", type=Path, nargs="?")
    assessment_import.add_argument(
        "--bundled", metavar="ASSESSMENT_ID", help="import a shipped definition"
    )
    assessment_import.add_argument(
        "--version", help="shipped version to import (default: the highest)"
    )
    _add_common_options(assessment_import)
    for action, help_text in (
        ("show", "show assessment metadata and instructions"),
        ("plan", "show assessment objectives, tasks, evidence, and rubric"),
        ("validate", "validate assessment references against the local profile"),
        ("publish", "publish a validated draft assessment"),
    ):
        leaf = assessment_commands.add_parser(action, help=help_text)
        leaf.add_argument("assessment_id")
        leaf.add_argument("--version", default="1.0.0")
        if action == "publish":
            leaf.add_argument("--yes", action="store_true")
        _add_common_options(leaf)
    assessment_start = assessment_commands.add_parser(
        "start", help="start an available assessment for the local learner"
    )
    assessment_start.add_argument("assessment_id")
    assessment_start.add_argument("--version", default="1.0.0")
    assessment_start.add_argument("--language-version")
    _add_common_options(assessment_start)
    assessment_submit = assessment_commands.add_parser(
        "submit", help="record deliverable references and submit the current attempt"
    )
    assessment_submit.add_argument("instance_id")
    assessment_submit.add_argument(
        "--deliverable", action="append", required=True, metavar="NAME=REFERENCE"
    )
    _add_common_options(assessment_submit)
    assessment_evidence = assessment_commands.add_parser(
        "evidence", help="record evidence for the current attempt"
    )
    evidence_commands = assessment_evidence.add_subparsers(
        dest="evidence_command", required=True
    )
    evidence_add = evidence_commands.add_parser(
        "add", help="record a reference to submitted work for an evidence requirement"
    )
    evidence_add.add_argument("instance_id")
    evidence_add.add_argument("--requirement", required=True)
    evidence_add.add_argument("--reference", required=True)
    evidence_add.add_argument("--kind", choices=[item.value for item in EvidenceKind])
    evidence_add.add_argument("--observation")
    evidence_add.add_argument(
        "--assistance",
        choices=[item.value for item in AssistanceLevel],
        help="assistance level for this work; unknown when omitted",
    )
    _add_common_options(evidence_add)
    assessment_explain = assessment_commands.add_parser(
        "explain", help="record the learner's written explanation"
    )
    assessment_explain.add_argument("instance_id")
    assessment_explain.add_argument("--requirement", required=True)
    assessment_explain.add_argument("--text")
    assessment_explain.add_argument("--file", type=Path)
    _add_common_options(assessment_explain)
    assessment_assistance = assessment_commands.add_parser(
        "assistance", help="record assistance used on the current attempt"
    )
    assistance_commands = assessment_assistance.add_subparsers(
        dest="assistance_command", required=True
    )
    assistance_add = assistance_commands.add_parser(
        "add", help="declare the assistance used for a task (A0 for none)"
    )
    assistance_add.add_argument("instance_id")
    assistance_add.add_argument("--task", required=True)
    assistance_add.add_argument(
        "--level", required=True, choices=[item.value for item in AssistanceLevel]
    )
    assistance_add.add_argument(
        "--source", required=True, help="for example none, documentation, mentor"
    )
    assistance_add.add_argument("--description", required=True)
    assistance_add.add_argument("--criterion")
    assistance_add.add_argument("--code-generated", action="store_true")
    _add_common_options(assistance_add)
    assessment_verification = assessment_commands.add_parser(
        "verification", help="record a verification result for the current attempt"
    )
    verification_commands = assessment_verification.add_subparsers(
        dest="verification_command", required=True
    )
    verification_add = verification_commands.add_parser(
        "add", help="record a go test result from `go test -json` output"
    )
    verification_add.add_argument("instance_id")
    verification_add.add_argument("--requirement", required=True)
    verification_add.add_argument(
        "--go-test-json", type=Path, required=True, metavar="FILE"
    )
    verification_add.add_argument(
        "--go-version", required=True, help="the go version that ran the tests"
    )
    verification_add.add_argument(
        "--evidence-requirement",
        help="evidence requirement for the test result (default: the one "
        "accepting test_result)",
    )
    _add_common_options(verification_add)
    verification_run = verification_commands.add_parser(
        "run",
        help="run the tests for a verification requirement in the sandbox and "
        "record the result",
    )
    verification_run.add_argument("instance_id")
    verification_run.add_argument("--requirement", required=True)
    verification_run.add_argument(
        "--project",
        type=Path,
        default=Path("."),
        metavar="DIR",
        help="the project to test; a disposable copy is used (default: .)",
    )
    verification_run.add_argument(
        "--evidence-requirement",
        help="evidence requirement for the test result (default: the one "
        "accepting test_result)",
    )
    verification_run.add_argument(
        "--unisolated",
        action="store_true",
        help="without a container runtime only: run your own code on this machine "
        "with no isolation, recorded as isolation none",
    )
    _add_common_options(verification_run)
    assessment_status = assessment_commands.add_parser(
        "status", help="show assessment instance states"
    )
    assessment_status.add_argument("instance_id", nargs="?")
    _add_common_options(assessment_status)
    assessment_history = assessment_commands.add_parser(
        "history", help="show attempts and results, optionally filtered by assessment"
    )
    assessment_history.add_argument("assessment_id", nargs="?")
    _add_common_options(assessment_history)
    assessment_results = assessment_commands.add_parser(
        "results", help="show criterion results, evidence, and limitations"
    )
    assessment_results.add_argument("instance_id")
    _add_common_options(assessment_results)
    assessment_evaluate = assessment_commands.add_parser(
        "evaluate",
        help="have the AI Test Evaluator explain results and draft findings "
        "for human review (asks first)",
    )
    assessment_evaluate.add_argument("instance_id")
    _add_consent_options(assessment_evaluate)
    assessment_review = assessment_commands.add_parser(
        "review", help="append an explicit local human review decision"
    )
    assessment_review.add_argument("instance_id")
    assessment_review.add_argument("--reviewer", required=True)
    assessment_review.add_argument(
        "--decision",
        choices=[item.value for item in ReviewDecisionKind],
        required=True,
    )
    assessment_review.add_argument("--explanation", required=True)
    assessment_review.add_argument("--criterion")
    assessment_review.add_argument("--evidence-id", action="append", default=[])
    assessment_review.add_argument("--override-rationale")
    assessment_review.add_argument(
        "--outcome", choices=[item.value for item in AssessmentOutcome]
    )
    _add_common_options(assessment_review)
    assessment_retake = assessment_commands.add_parser(
        "retake", help="start a new attempt without replacing earlier results"
    )
    assessment_retake.add_argument("instance_id")
    _add_common_options(assessment_retake)
    assessment_export = assessment_commands.add_parser(
        "export", help="export a local assessment instance without overwriting"
    )
    assessment_export.add_argument("instance_id")
    assessment_export.add_argument("destination", type=Path)
    _add_common_options(assessment_export)
    assessment_delete = assessment_commands.add_parser(
        "delete", help="delete one local assessment instance"
    )
    assessment_delete.add_argument("instance_id")
    assessment_delete.add_argument("--yes", action="store_true")
    _add_common_options(assessment_delete)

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
    _add_common_options(migration_plan)

    migration_list = migration_commands.add_parser(
        "list", help="list saved local migration plans"
    )
    _add_common_options(migration_list)
    for action, help_text in (
        ("show", "show a saved migration plan revision"),
        ("status", "show migration plan status and recorded task progress"),
        ("validate", "validate a saved migration plan record"),
    ):
        leaf = migration_commands.add_parser(action, help=help_text)
        leaf.add_argument("plan_id")
        leaf.add_argument("--revision", type=int)
        _add_common_options(leaf)
    migration_diff = migration_commands.add_parser(
        "diff", help="compare two immutable migration plan revisions"
    )
    migration_diff.add_argument("plan_id")
    migration_diff.add_argument("--from-revision", type=int, required=True)
    migration_diff.add_argument("--to-revision", type=int, required=True)
    _add_common_options(migration_diff)
    migration_export = migration_commands.add_parser(
        "export", help="export a saved migration plan without overwriting a file"
    )
    migration_export.add_argument("plan_id")
    migration_export.add_argument("destination", type=Path)
    migration_export.add_argument("--revision", type=int)
    _add_common_options(migration_export)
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
    _add_common_options(migration_update)

    course_parser = command("course", "manage local course registrations")
    course_commands = course_parser.add_subparsers(dest="course_command", required=True)
    course_list = course_commands.add_parser("list", help="list registered courses")
    _add_common_options(course_list)
    course_add = course_commands.add_parser(
        "add", help="register a local course directory"
    )
    course_add.add_argument(
        "path", type=Path, help="existing directory containing course.yaml"
    )
    _add_common_options(course_add)
    course_show = course_commands.add_parser("show", help="show a registered course")
    course_show.add_argument("course_id")
    _add_common_options(course_show)
    course_remove = course_commands.add_parser(
        "remove", help="remove a course registration"
    )
    course_remove.add_argument("course_id")
    course_remove.add_argument("--yes", action="store_true")
    _add_common_options(course_remove)
    course_switch = course_commands.add_parser(
        "switch", help="select the active course"
    )
    course_switch.add_argument("course_id")
    _add_common_options(course_switch)

    mode_parser = command("mode", "select a learning mode")
    mode_commands = mode_parser.add_subparsers(dest="mode_command", required=True)
    mode_list = mode_commands.add_parser("list", help="list supported learning modes")
    _add_common_options(mode_list)
    mode_select = mode_commands.add_parser("select", help="select a learning mode")
    mode_select.add_argument("mode", choices=MODES)
    _add_common_options(mode_select)

    command("start", "start a local learning session")
    stop_parser = command("stop", "end or recover the active session")
    stop_parser.add_argument(
        "--interrupted", action="store_true", help="record the session as interrupted"
    )
    profile_parser = command("profile", "inspect the local student profile")
    profile_commands = profile_parser.add_subparsers(
        dest="profile_command", required=True
    )
    profile_show = profile_commands.add_parser("show", help="show the student profile")
    _add_common_options(profile_show)

    student_parser = command("student", "manage the local competency profile")
    student_commands = student_parser.add_subparsers(
        dest="student_command", required=True
    )
    student_profile = student_commands.add_parser(
        "profile", help="inspect and manage competency profile data"
    )
    _add_common_options(student_profile)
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
        metavar="TAXONOMY_ID",
        help="start the profile with an approved bundled competency taxonomy",
    )
    _add_common_options(student_init)
    for action, help_text in (
        ("show", "show the local competency profile"),
        ("validate", "validate the local competency profile"),
    ):
        leaf = student_profile_commands.add_parser(action, help=help_text)
        _add_common_options(leaf)
    student_export = student_profile_commands.add_parser(
        "export", help="export the local competency profile as JSON"
    )
    student_export.add_argument("destination", type=Path)
    student_export.add_argument(
        "--include-evidence",
        action="store_true",
        help="include evidence and evaluation records; omit them by default",
    )
    _add_common_options(student_export)
    student_import = student_profile_commands.add_parser(
        "import", help="import a complete competency profile export"
    )
    student_import.add_argument("source", type=Path)
    _add_common_options(student_import)
    student_delete = student_profile_commands.add_parser(
        "delete", help="delete only the local competency profile and history"
    )
    student_delete.add_argument("--yes", action="store_true")
    _add_common_options(student_delete)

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
        _add_common_options(leaf)
    for action, help_text in (
        ("show", "show one competency definition"),
        ("history", "show evaluation history for a competency"),
        ("evidence", "show evidence for a competency"),
    ):
        leaf = competency_commands.add_parser(action, help=help_text)
        leaf.add_argument("competency_id")
        _add_common_options(leaf)
    taxonomy_parser = competency_commands.add_parser(
        "taxonomy", help="list, inspect, and apply bundled competency taxonomies"
    )
    _add_common_options(taxonomy_parser)
    taxonomy_commands = taxonomy_parser.add_subparsers(
        dest="taxonomy_command", required=True
    )
    leaf = taxonomy_commands.add_parser("list", help="list bundled taxonomies")
    _add_common_options(leaf)
    for action, help_text in (
        ("show", "show a taxonomy's competencies and objective mappings"),
        ("apply", "add an approved taxonomy to an empty competency profile"),
    ):
        leaf = taxonomy_commands.add_parser(action, help=help_text)
        leaf.add_argument("taxonomy_id")
        _add_common_options(leaf)

    for action, help_text in (
        ("strengths", "identify evidence-backed strengths"),
        ("weaknesses", "identify potential evidence-backed weaknesses"),
        ("gaps", "show potential competency gaps"),
    ):
        command(action, help_text)

    config_parser = command("config", "inspect or validate configuration")
    config_commands = config_parser.add_subparsers(dest="config_command", required=True)
    for action, help_text in (
        ("show", "show non-sensitive user configuration"),
        ("validate", "validate all local configuration and records"),
    ):
        leaf = config_commands.add_parser(action, help=help_text)
        _add_common_options(leaf)
    config_export = config_commands.add_parser(
        "export", help="export sanitized user configuration as YAML"
    )
    config_export.add_argument("destination", type=Path)
    _add_common_options(config_export)

    records_parser = command("records", "inspect or export local records")
    records_commands = records_parser.add_subparsers(
        dest="records_command", required=True
    )
    records_export = records_commands.add_parser(
        "export", help="export local session records as JSON"
    )
    records_export.add_argument("destination", type=Path)
    _add_common_options(records_export)

    workspace_parser = command("workspace", "inspect or change the student workspace")
    workspace_commands = workspace_parser.add_subparsers(
        dest="workspace_command", required=True
    )
    workspace_show = workspace_commands.add_parser(
        "show", help="show the configured student workspace"
    )
    _add_common_options(workspace_show)
    workspace_set = workspace_commands.add_parser(
        "set", help="change the student workspace"
    )
    workspace_set.add_argument("workspace_path", type=Path)
    workspace_set.add_argument(
        "--yes", action="store_true", help="approve updating an existing .gitignore"
    )
    _add_common_options(workspace_set)
    return parser


def _environment_path(args: argparse.Namespace) -> Path:
    explicit = getattr(args, "environment_path", None)
    selected = explicit or os.environ.get("OPEN_APPRENTICE_HOME") or os.getcwd()
    return Path(selected).expanduser()


def _setup_logging(environment: LocalEnvironment, verbose: bool) -> None:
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


def _log_failure(message: str) -> str:
    diagnostic_id = str(uuid4())
    if LOG.handlers:
        LOG.error(message, extra={"diagnostic_id": diagnostic_id})
    return diagnostic_id


def _print_key_values(items: dict[str, object]) -> None:
    for key, value in items.items():
        if isinstance(value, list):
            value = ", ".join(str(entry) for entry in value) if value else "none"
        print(f"{key.replace('_', ' ').capitalize()}: {value}")


def _print_detection(report: dict[str, object]) -> None:
    for key in ("operating_system", "architecture", "python"):
        print(f"{key.replace('_', ' ').capitalize()}: {report[key]}")
    for name, result in tool_detections(report):
        state = "available" if result["available"] else "not found"
        version = f" — {result['version']}" if result.get("version") else ""
        print(f"{name.capitalize()}: {state}{version}")
    adapters = report.get("language_adapters")
    if isinstance(adapters, list):
        _print_language_adapters(
            adapters, report.get("language_adapter_failures") or []
        )


def _print_language_adapters(adapters: object, failures: object) -> None:
    """Show loaded language adapters and those skipped because they failed."""
    print("Language adapters:")
    for adapter in adapters if isinstance(adapters, list) else []:
        version = adapter["version"] or "unknown version"
        print(
            f"  {adapter['language_id']}: {adapter['display_name']} — "
            f"{adapter['distribution']} {version} ({adapter['origin']})"
        )
    for failure in failures if isinstance(failures, list) else []:
        print(
            f"  failed: {failure['entry_point']} from "
            f"{failure['distribution'] or 'unknown distribution'} — "
            f"{failure['reason']} (skipped)"
        )


def _print_provider_status(provider: dict[str, object]) -> None:
    for key in (
        "id",
        "name",
        "installed",
        "executable_available",
        "compatible_version",
        "executable_path",
        "version",
        "authentication_status",
        "operational_status",
        "diagnostic",
    ):
        value = provider.get(key)
        if value is not None:
            print(f"{key.replace('_', ' ').capitalize()}: {value}")
    capabilities = provider.get("capabilities")
    if isinstance(capabilities, list):
        print("Capabilities:")
        for capability in capabilities:
            if not isinstance(capability, dict):
                continue
            print(f"  {capability['id']}: {capability['status']}")
            print(f"    Evidence: {capability['evidence']}")
            if capability.get("limitations"):
                print(f"    Limitation: {capability['limitations']}")


def _run_init(args: argparse.Namespace, interactive: bool, quiet: bool) -> int:
    chosen_path = getattr(args, "environment_path", None)
    if chosen_path is None:
        if not interactive:
            raise InvalidInputError(
                "Noninteractive initialization requires `--path PATH`."
            )
        response = input(
            f"Environment directory [{Path.cwd() / 'my-learning'}]: "
        ).strip()
        chosen_path = response or str(Path.cwd() / "my-learning")
    root = Path(chosen_path).expanduser()
    already_initialized = (root / ".apprentice" / "config.yaml").is_file()
    environment = initialize_environment(root, getattr(args, "workspace", None))
    _setup_logging(environment, getattr(args, "verbose", False))
    services = LocalServices(environment)

    language = getattr(args, "language", None)
    if language is None and interactive:
        for language_id in language_ids():
            metadata = language_metadata(language_id) or {}
            if _confirm(
                f"Register {metadata.get('name', language_id)} now?",
                yes=False,
                interactive=True,
            ):
                language = language_id
                break
    if language:
        services.add_language(language)

    provider = getattr(args, "provider", None)
    if provider is None and interactive:
        provider_ids = [str(item["id"]) for item in provider_metadata()]
        provider_choice = (
            input(f"Initial provider [none/{'/'.join(provider_ids)}] (default none): ")
            .strip()
            .lower()
        )
        if provider_choice:
            if provider_choice not in provider_ids:
                choices = ", ".join(f"`{item}`" for item in provider_ids)
                raise InvalidInputError(
                    f"Provider must be one of {choices}, or left blank."
                )
            provider = provider_choice
    if provider:
        services.select_provider(provider)

    mode = getattr(args, "mode", None)
    if mode:
        services.select_mode(mode)

    config = services.config()
    workspace_path = Path(str(config["workspace"]))
    ignore_warning = services.ensure_gitignore(
        workspace_path,
        approve_existing=getattr(args, "yes", False),
        confirm=lambda: _confirm(
            "Append local environment rules to the existing .gitignore?",
            yes=False,
            interactive=interactive,
        ),
    )
    if ignore_warning:
        print(f"Warning: {ignore_warning}", file=sys.stderr)
    services.validate_all()
    detection = detect_environment()
    if not quiet:
        action = "Resumed" if already_initialized else "Initialized"
        print(f"{action} OpenApprentice environment at {environment.root}")
        print(f"Workspace: {config['workspace']}")
        available_tools: list[str] = []
        for tool, result in tool_detections(detection):
            if result.get("available"):
                available_tools.append(tool)
        print(f"Detected tools: {', '.join(available_tools) or 'none'}")
        if not language and not already_initialized:
            print(
                "No language selected; register one later with "
                "`apprentice language add`."
            )
        if not provider and not already_initialized:
            print("No AI provider selected.")
    return 0


def _run_student(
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
        if not _confirm(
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
    document = BundledTaxonomyStore().get(taxonomy_id)
    curricula = LocalCurriculumStore(environment)
    curriculum = curricula.get(document.curriculum_id, document.curriculum_version)
    validate_taxonomy_document(
        document, curriculum, curricula.knowledge_snapshot(curriculum)
    )
    return document


def _run_taxonomy(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    action = args.taxonomy_command
    if action == "list":
        documents = BundledTaxonomyStore().list()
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
        document = BundledTaxonomyStore().get(args.taxonomy_id)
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


def _run_competency(args: argparse.Namespace, environment: LocalEnvironment) -> int:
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
        print(_json_text(asdict(competency)))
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
        print(_json_text([asdict(item) for item in evidence]))
    return 0


def _run_insights(args: argparse.Namespace, environment: LocalEnvironment) -> int:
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


class _AgentSession:
    """The runtime and engine for one CLI run, with the provider resolved."""

    def __init__(
        self,
        args: argparse.Namespace,
        environment: LocalEnvironment,
        services: LocalServices,
    ) -> None:
        if getattr(args, "output", None) is not None and args.output.exists():
            raise InvalidInputError(f"Output file {args.output} already exists.")
        document = services.providers()
        providers = ProviderRegistry()
        provider_id = args.provider or document.get("selected_provider")
        if not provider_id:
            raise InvalidInputError(
                "No provider is selected; run `apprentice provider select ID` "
                "or pass --provider."
            )
        configured = {item["id"] for item in document["providers"]}
        if provider_id not in providers.identifiers() or provider_id not in configured:
            raise InvalidInputError(
                f"Provider {provider_id!r} is not available; see "
                "`apprentice provider list`."
            )
        self.provider_id = str(provider_id)
        name = providers.get(self.provider_id).metadata.name
        self.provider_label = f"{self.provider_id} ({name})"
        self.args = args
        self.agents = AgentRegistry()
        self.workflows = WorkflowRegistry(self.agents)
        self.store = LocalExecutionStore(environment)
        self.approvals = ApprovalStore(environment)
        self.runtime = AgentRuntime(
            self.agents,
            providers,
            {self.provider_id: provider_configuration(document, self.provider_id)},
            self.store,
            default_provider_id=self.provider_id,
        )
        self.engine = OrchestrationEngine(
            self.runtime, self.agents, self.workflows, self.store, self.approvals
        )
        # Questions and answers use stdin and stderr, so stdout (the result
        # JSON) may be redirected without losing them.
        self.interactive = sys.stdin.isatty() and sys.stderr.isatty()

    def consent(self, summary: str) -> None:
        """Ask before anything is sent (Q-034); --yes answers for scripts."""
        print(summary, file=sys.stderr)
        if self.args.yes:
            return
        if not self.interactive:
            raise InvalidInputError(
                "Sending to an AI provider needs your confirmation; run this in a "
                "terminal or pass --yes."
            )
        if not _ask("Send? [y/N] "):
            raise InvalidInputError("Nothing was sent.")

    def approver(self, action: PendingAction) -> bool:
        """Show the exact action and ask (Q-035); --yes never answers this."""
        print(
            agent_console.describe_action(action, self.provider_label), file=sys.stderr
        )
        return _ask("Approve? [y/N] ")

    def finish(self, document: Mapping[str, object], succeeded: bool) -> int:
        """Print the result first; it exists nowhere else (records are metadata)."""
        text = _json_text(document)
        print(text, flush=True)
        if self.args.output is not None:
            try:
                atomic_write(self.args.output, text + "\n", overwrite=False)
            except OSError as exc:
                raise InvalidInputError(
                    f"Could not write {self.args.output} "
                    f"({exc.strerror or exc}); the result is printed above."
                ) from exc
        return 0 if succeeded else 1


def _ask(prompt: str) -> bool:
    # Prompts go to standard error so standard output stays the result JSON.
    print(prompt, end="", file=sys.stderr, flush=True)
    try:
        answer = input()
    except EOFError:  # Ctrl-D is a no, so the decline or rejection path runs.
        print(file=sys.stderr)
        return False
    return answer.strip().lower() in {"y", "yes"}


def _run_agent(
    args: argparse.Namespace, environment: LocalEnvironment, services: LocalServices
) -> int:
    definition = AgentRegistry().get(args.agent_id)
    inputs = agent_console.load_input_file(args.input_file)
    agent_console.check_agent_inputs(definition, args.task, inputs)
    context = agent_console.load_context_files(args.context_file)
    session = _AgentSession(args, environment, services)
    session.consent(
        agent_console.agent_consent(
            session.provider_label, definition, args.task, inputs, context
        )
    )
    result = session.runtime.execute(
        AgentExecutionRequest(
            agent_id=definition.agent_id,
            task=args.task,
            inputs=inputs,
            context=context,
            provider_id=session.provider_id,
            caller_permissions=definition.permissions,
        )
    )
    if definition.agent_id == INSTRUCTOR_ID:
        _refuse_instructor_code(session, result)
    handoffs: list[HandoffResult] = []
    dispatched = True
    if result.status == ExecutionStatus.COMPLETED and definition.handoffs:
        # One at a time, so a refused later handoff keeps earlier results,
        # which exist nowhere else.
        try:
            for proposal in session.engine.proposed_handoffs(result):
                handoffs.append(
                    session.engine.execute_handoff(
                        result,
                        proposal,
                        caller_permissions=definition.permissions,
                        provider_id=session.provider_id,
                        approver=session.approver if session.interactive else None,
                    )
                )
        except AgentFrameworkError as exc:
            # The validated plan is still the learner's result; print it.
            dispatched = False
            print(f"The handoff plan could not be dispatched: {exc}", file=sys.stderr)
        for handoff in handoffs:
            if handoff.status == ExecutionStatus.PENDING_APPROVAL:
                print(
                    f"Approval {handoff.approval_id} is pending and nothing was "
                    "dispatched for it. It cannot be resumed later; reject it with "
                    f"`apprentice agent approval reject {handoff.approval_id}`.",
                    file=sys.stderr,
                )
    succeeded = (
        result.status == ExecutionStatus.COMPLETED
        and dispatched
        and all(item.status == ExecutionStatus.COMPLETED for item in handoffs)
    )
    return session.finish(
        agent_console.agent_document(result, tuple(handoffs)), succeeded
    )


def _refuse_instructor_code(
    session: _AgentSession, result: AgentExecutionResult
) -> None:
    """Never show an Instructor reply that contains code (BUSINESS-003, Q-039).

    Applied wherever the Instructor runs, so `agent run instructor` cannot
    bypass it. The run is recorded as failed and the reply is not printed.
    """
    if result.status != ExecutionStatus.COMPLETED:
        return
    reason = code_in_reply(result.output)
    if reason is None:
        return
    session.store.update(
        result.execution_id,
        status=ExecutionStatus.FAILED,
        failure_kind="code_in_reply",
    )
    kind = reason.split(" (", 1)[0]
    raise ExternalCommandError(
        f"The Instructor's reply contained code ({kind}), so it was not shown "
        "and nothing was recorded. Ask again, perhaps about a smaller step."
    )


def _assignment_tutor(
    args: argparse.Namespace, environment: LocalEnvironment, services: LocalServices
) -> int:
    """Guidance from the Instructor, recorded as AI assistance (FEATURE-023)."""
    store = LocalAssignmentStore(environment)
    instance = store.get_instance(args.instance_id)
    store.require_active(instance)
    assignment = store.get_assignment(
        instance.assignment_id, instance.assignment_version
    )
    level = tutoring_level(instance)
    attempt = instance.current_attempt
    inputs = instructor_inputs(assignment, instance, level)
    definition = AgentRegistry().get(INSTRUCTOR_ID)
    agent_console.check_agent_inputs(definition, args.question, inputs)
    context = agent_console.load_context_files(args.context_file)
    session = _AgentSession(args, environment, services)
    session.consent(
        agent_console.agent_consent(
            session.provider_label, definition, args.question, inputs, context
        )
        + f"\nThe reply is recorded on your attempt as {LEVEL_NAMES[level]}, "
        "from an AI provider."
    )
    result = session.runtime.execute(
        AgentExecutionRequest(
            agent_id=definition.agent_id,
            task=args.question,
            inputs=inputs,
            context=context,
            provider_id=session.provider_id,
            caller_permissions=definition.permissions,
        )
    )
    if result.status != ExecutionStatus.COMPLETED:
        raise ExternalCommandError(
            f"The Instructor did not reply ({result.status.value}): "
            f"{result.failure_message or 'no detail'}. Nothing was recorded."
        )
    _refuse_instructor_code(session, result)
    guidance = guidance_text(result.output)
    store.record_ai_guidance(
        instance.instance_id,
        args.question,
        guidance,
        level,
        agent=f"{definition.agent_id} {definition.version} via {session.provider_id}",
        expected_attempt_id=attempt.attempt_id,
        expected_replies=attempt.ai_guidance_count,
    )
    print(guidance)
    print(
        f"\nRecorded as {LEVEL_NAMES[level]} from an AI provider.",
        file=sys.stderr,
    )
    return 0


def _assessment_evaluate(
    args: argparse.Namespace, environment: LocalEnvironment, services: LocalServices
) -> int:
    """Test results explained and findings drafted for human review (Q-040)."""
    store = LocalAssessmentStore(environment)
    instance = store.get_instance(args.instance_id)
    require_evaluable(instance)
    assessment = store.get_assessment_for_instance(instance.instance_id)
    inputs = evaluator_inputs(assessment, instance)
    definition = AgentRegistry().get(TEST_EVALUATOR_ID)
    task = (
        "Explain the recorded test results for this assessment attempt and draft "
        "findings for the rubric criteria they let you judge."
    )
    agent_console.check_agent_inputs(definition, task, inputs)
    session = _AgentSession(args, environment, services)
    session.consent(
        agent_console.agent_consent(
            session.provider_label, definition, task, inputs, ()
        )
        + "\nNo files are sent. Drafted findings are recorded as AI "
        "interpretations, and the result then needs human review."
    )
    result = session.runtime.execute(
        AgentExecutionRequest(
            agent_id=definition.agent_id,
            task=task,
            inputs=inputs,
            provider_id=session.provider_id,
            caller_permissions=definition.permissions,
        )
    )
    if result.status != ExecutionStatus.COMPLETED:
        raise ExternalCommandError(
            f"The Test Evaluator did not reply ({result.status.value}): "
            f"{result.failure_message or 'no detail'}. Nothing was recorded."
        )
    findings = draft_findings(assessment, instance, result.output, definition.version)
    updated = store.evaluate(
        instance.instance_id,
        findings,
        decided_by=f"{INTERPRETER_PREFIX} {definition.version}",
    )
    outcome = updated.current_attempt.result
    assert outcome is not None
    output = cast(dict[str, object], result.output)
    print(str(output["explanation"]).strip())
    print("\nDraft findings (AI interpretations, advisory):")
    if not findings:
        print("  none; the evidence did not let it judge any criterion")
    for finding in findings:
        print(
            f"  {finding.criterion_id}: {finding.outcome.value} "
            f"({finding.confidence.value} confidence) — {finding.explanation}"
        )
    print(f"\nOutcome: {outcome.outcome.value}")
    for limitation in outcome.limitations:
        print(f"  - {limitation}")
    print(
        "\nAccept or reject each finding with `apprentice assessment review "
        f"{instance.instance_id} --reviewer NAME --decision accept_finding|"
        "reject_finding --criterion ID --explanation TEXT "
        "--override-rationale TEXT`."
    )
    return 0


def _run_workflow(
    args: argparse.Namespace, environment: LocalEnvironment, services: LocalServices
) -> int:
    agents = AgentRegistry()
    workflow = WorkflowRegistry(agents).get(args.workflow_id)
    inputs = agent_console.load_input_file(args.input_file)
    agent_console.check_workflow_inputs(workflow.input_schema, inputs)
    session = _AgentSession(args, environment, services)
    session.consent(
        agent_console.workflow_consent(
            session.provider_label,
            workflow.workflow_id,
            workflow.version,
            [step.agent_id for step in workflow.steps],
            inputs,
        )
    )
    permissions = frozenset(
        permission for step in workflow.steps for permission in step.permissions
    )
    result = session.engine.run_workflow(
        workflow.workflow_id,
        inputs,
        caller_permissions=permissions,
        provider_id=session.provider_id,
        approver=session.approver if session.interactive else None,
    )
    if result.status == ExecutionStatus.PENDING_APPROVAL:
        print(
            f"Approval {result.approval_id} for step {result.failure_step_id} is "
            "pending; the workflow stopped and cannot be resumed later. Reject it "
            f"with `apprentice agent approval reject {result.approval_id}`.",
            file=sys.stderr,
        )
    return session.finish(
        agent_console.workflow_document(workflow, result),
        result.status == ExecutionStatus.COMPLETED,
    )


def _run_approval(args: argparse.Namespace, environment: LocalEnvironment) -> int:
    approvals = ApprovalStore(environment)
    if args.approval_command == "list":
        records = approvals.list()
        if not records:
            print("No approvals recorded.")
        for record in records:
            current = approvals.get(record.approval_id)
            print(
                f"{current.approval_id}: {current.status.value} — {current.action}; "
                f"execution {current.execution_id}; expires {current.expires_at}"
            )
        return 0
    if args.approval_command == "reject":
        record = approvals.resolve(args.approval_id, approved=False)
        print(f"Approval {record.approval_id} is {record.status.value}.")
        return 0
    record = approvals.get(args.approval_id)
    print(f"ID: {record.approval_id}")
    print(f"Status: {record.status.value}")
    print(f"Action: {record.action}")
    print(f"Execution: {record.execution_id}")
    print(f"Created: {record.created_at}")
    print(f"Expires: {record.expires_at}")
    print(f"Resolved: {record.resolved_at or 'not yet'}")
    print(f"Context digest: {record.context_digest}")
    return 0


def _json_text(value: object) -> str:
    return json.dumps(
        value,
        indent=2,
        ensure_ascii=False,
        default=lambda item: item.value if hasattr(item, "value") else str(item),
    )


def _run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    command_name = args.command
    quiet = getattr(args, "quiet", False)
    verbose = getattr(args, "verbose", False)
    interactive = _interactive()

    if command_name == "init":
        return _run_init(args, interactive, quiet)
    if command_name == "assessment" and args.assessment_command == "catalog":
        return _print_assessment_catalog()
    if command_name == "sandbox":
        return _run_sandbox(args)

    environment = LocalEnvironment(_environment_path(args))
    if command_name not in {"doctor", "knowledge"}:
        environment.require_initialized()
    if command_name == "knowledge" and args.knowledge_command == "refresh":
        environment.require_initialized()
    _setup_logging(environment, verbose)
    services = LocalServices(environment)

    if command_name == "knowledge":
        _run_knowledge(args, environment)
    elif command_name == "learning":
        return _run_learning(args, environment)
    elif command_name == "retention":
        return _run_retention(args, environment)
    elif command_name == "feedback":
        return _run_feedback(args, environment, interactive)
    elif command_name == "statistics":
        return _run_statistics(args, environment)
    elif command_name == "privacy":
        return _run_privacy(args, environment, interactive)
    elif command_name == "assignment" and args.assignment_command == "tutor":
        return _assignment_tutor(args, environment, services)
    elif command_name == "assessment" and args.assessment_command == "evaluate":
        return _assessment_evaluate(args, environment, services)
    elif command_name == "assignment":
        return _run_assignment(args, environment, interactive)
    elif command_name == "assessment":
        return _run_assessment(args, environment, interactive)
    elif command_name == "curriculum":
        _run_curriculum(args, environment)
    elif command_name == "refresh":
        _run_refresher(args)
    elif command_name == "migrate":
        _run_migration(args, environment)
    elif command_name == "student":
        return _run_student(args, environment, interactive)
    elif command_name == "competency":
        return _run_competency(args, environment)
    elif command_name in {"strengths", "weaknesses", "gaps"}:
        return _run_insights(args, environment)
    elif command_name == "status":
        status = services.status()
        _print_key_values(status)
        return 0 if status["configuration"] == "valid" else 1
    elif command_name == "doctor":
        report, errors, warnings = services.doctor()
        _print_detection(report)
        for warning in warnings:
            print(f"WARNING: {warning}")
        for error in errors:
            print(f"ERROR: {error}")
        if not errors and not quiet:
            print("Environment diagnostics completed.")
        return 1 if errors else 0
    elif command_name == "agent" and args.agent_command == "run":
        return _run_agent(args, environment, services)
    elif command_name == "agent" and args.agent_command == "approval":
        return _run_approval(args, environment)
    elif command_name == "workflow" and args.workflow_command == "run":
        return _run_workflow(args, environment, services)
    elif command_name == "agent":
        registry = AgentRegistry()
        if args.agent_command == "list":
            for definition in registry.list():
                print(
                    f"{definition.agent_id}: {definition.name} ({definition.version})"
                )
        elif args.agent_command == "show":
            definition = registry.get(args.agent_id)
            print(f"ID: {definition.agent_id}")
            print(f"Name: {definition.name}")
            print(f"Version: {definition.version}")
            print(f"Description: {definition.description}")
            print(f"Purpose: {definition.purpose}")
            print(f"Capabilities: {', '.join(definition.capabilities) or 'none'}")
            permissions = (
                ", ".join(sorted(item.value for item in definition.permissions))
                or "none"
            )
            print(f"Permissions: {permissions}")
            print(f"Handoffs: {', '.join(sorted(definition.handoffs)) or 'none'}")
            print("Constraints:")
            for constraint in definition.constraints:
                print(f"- {constraint}")
        elif args.agent_command == "validate":
            agent_definitions = registry.validate()
            print(f"Validated {len(agent_definitions)} agent definitions.")
        else:
            records = LocalExecutionStore(environment).list()
            if not records:
                print("No agent executions recorded.")
            for record in records:
                print(
                    f"{record['execution_id']}: {record['agent_id']} "
                    f"({record['agent_version'] or 'unknown'}) — "
                    f"{record['status']}; provider "
                    f"{record['provider_id'] or 'not selected'}"
                )
    elif command_name == "workflow":
        agents = AgentRegistry()
        workflows = WorkflowRegistry(agents)
        if args.workflow_command == "validate":
            workflow_definitions = workflows.validate()
            print(f"Validated {len(workflow_definitions)} workflow definitions.")
        else:
            for workflow in workflows.list():
                print(f"{workflow.workflow_id}: {workflow.name} ({workflow.version})")
    elif command_name == "provider":
        providers = services.provider_status()
        selected = services.providers()["selected_provider"]
        if args.provider_command == "list":
            for provider_item in providers:
                marker = " (selected)" if provider_item["id"] == selected else ""
                installed = (
                    "installed" if provider_item["installed"] else "not installed"
                )
                executable = (
                    "executable available"
                    if provider_item["executable_available"]
                    else "executable unavailable"
                )
                print(
                    f"{provider_item['id']}: {provider_item['name']} — "
                    f"{installed}; {executable}; authentication "
                    f"{provider_item['authentication_status']}; operational "
                    f"{provider_item['operational_status']}{marker}"
                )
        elif args.provider_command == "show":
            selected_item: dict[str, object] | None = None
            for candidate in providers:
                if candidate["id"] == selected:
                    selected_item = candidate
                    break
            if selected_item is None:
                print("No AI provider selected.")
            else:
                _print_provider_status(selected_item)
        else:
            provider_id = None if args.provider_id == "none" else args.provider_id
            services.select_provider(provider_id)
            if not quiet:
                if provider_id is None:
                    print("Cleared provider selection.")
                else:
                    print(f"Selected provider {provider_id}.")
    elif command_name == "language":
        if args.language_command == "list":
            entries = services.languages()["languages"]
            if not entries:
                print("No languages registered.")
            for language_list_item in entries:
                language_id = str(language_list_item["id"])
                metadata = language_metadata(language_id) or {}
                tool_availability = detect_language(
                    language_id,
                    str(language_list_item["version"])
                    if language_list_item.get("version")
                    else None,
                )
                state = (
                    "toolchain detection not supported"
                    if not tool_availability.get("detection_supported", True)
                    else "available"
                    if tool_availability["available"]
                    else "unavailable"
                )
                if tool_availability["version_compatible"] is False:
                    state += f"; version conflict ({tool_availability['version']})"
                version = (
                    f" version={language_list_item['version']}"
                    if language_list_item.get("version")
                    else ""
                )
                print(
                    f"{language_id}: {metadata.get('name', language_id)} — "
                    f"{state}{version}"
                )
            adapters, failures = language_adapter_report()
            _print_language_adapters(adapters, failures)
        elif args.language_command == "add":
            services.add_language(args.language_id, args.language_version)
            if not quiet:
                print(f"Registered language {args.language_id}.")
        elif args.language_command == "show":
            selected_language_entry: dict[str, object] | None = None
            for entry in services.languages()["languages"]:
                if entry["id"] == args.language_id:
                    selected_language_entry = entry
                    break
            if selected_language_entry is None:
                raise InvalidInputError(
                    f"Language {args.language_id!r} is not registered."
                )
            config = services.config()
            print(f"ID: {selected_language_entry['id']}")
            language_id = str(selected_language_entry["id"])
            language_name = str(
                (language_metadata(language_id) or {}).get("name", language_id)
            )
            print(f"Name: {language_name}")
            print(
                f"Version: {selected_language_entry.get('version') or 'not specified'}"
            )
            detection = detect_language(
                language_id,
                str(selected_language_entry["version"])
                if selected_language_entry.get("version")
                else None,
            )
            integration = (
                "toolchain detection not supported"
                if not detection.get("detection_supported", True)
                else "available"
                if detection["available"]
                else "unavailable"
            )
            print(f"Integration: {integration}")
            if detection.get("version"):
                print(f"Installed version: {detection['version']}")
            if detection["version_compatible"] is False:
                print("Warning: selected and installed versions conflict.")
            selected = config["selected_language"] == selected_language_entry["id"]
            print(f"Selected: {'yes' if selected else 'no'}")
        elif args.language_command == "select":
            services.select_language(args.language_id)
            if not quiet:
                print(f"Selected language {args.language_id}.")
        elif args.language_command == "discover":
            project_path = args.project or Path.cwd()
            registered = tuple(
                str(item["id"]) for item in services.languages()["languages"]
            )
            result = LanguageDiscoveryEngine(environment).discover(
                project_path=project_path,
                language_id=args.language_id,
                registered_language_ids=registered,
                network=args.network,
            )
            _print_language_discovery(cast(dict[str, Any], result.to_dict()))
            if args.network:
                print("Network retrieval was explicitly enabled.")
        elif args.language_command == "refresh":
            print("Refreshing official documentation over the network.")
            registered = tuple(
                str(item["id"]) for item in services.languages()["languages"]
            )
            result = LanguageDiscoveryEngine(environment).discover(
                project_path=args.project or Path.cwd(),
                language_id=args.language_id,
                registered_language_ids=registered,
                network=True,
                refresh=True,
            )
            _print_language_discovery(cast(dict[str, Any], result.to_dict()))
        elif args.language_command == "sources":
            engine = LanguageDiscoveryEngine(environment)
            for source in engine.documentation_sources(args.language_id):
                print(
                    f"{source.source_id}: {source.title} "
                    f"({source.category.value}; {source.authority.value})"
                )
                print(f"  URL: {source.canonical_url}")
                print(f"  License: {source.license or 'unknown'}")
        elif args.language_command in {"inspect", "evidence", "status"}:
            cached = LanguageDiscoveryEngine(environment).cache.load(args.language_id)
            is_registered = any(
                item["id"] == args.language_id
                for item in services.languages()["languages"]
            )
            if args.language_command == "status":
                print(f"Language: {args.language_id}")
                print(f"Registered: {'yes' if is_registered else 'no'}")
                if cached is None:
                    probe = detect_language(args.language_id)
                    detected = (
                        "not supported by the adapter"
                        if not probe["detection_supported"]
                        else "yes"
                        if probe["available"]
                        else "no"
                    )
                    print(f"Detected toolchain executable: {detected}")
                    print("Discovery: not yet performed")
                    print("Outstanding gaps: no cached discovery evidence")
                else:
                    print(f"Discovery: {cached['status']}")
                    print(
                        "Installed version: "
                        f"{cached.get('toolchain_version') or 'unknown'}"
                    )
                    gaps = cached.get("unresolved_questions", [])
                    print(
                        "Outstanding gaps: "
                        + ("; ".join(str(item) for item in gaps) if gaps else "none")
                    )
            elif cached is None:
                raise InvalidInputError(
                    f"No cached discovery for {args.language_id}; run "
                    f"`apprentice language discover {args.language_id}` first."
                )
            elif args.language_command == "evidence":
                evidence = cached.get("evidence", [])
                if not evidence:
                    print("No evidence has been recorded.")
                for item in evidence:
                    print(
                        f"{item['evidence_id']}: {item['evidence_type']} — "
                        f"{item['description']}"
                    )
                    if item.get("source_url"):
                        print(f"  Source: {item['source_url']}")
            else:
                _print_language_discovery(cached)
        else:
            if not any(
                item["id"] == args.language_id
                for item in services.languages()["languages"]
            ):
                raise InvalidInputError(
                    f"Language {args.language_id!r} is not registered."
                )
            confirmed = _confirm(
                f"Remove the {args.language_id} registration? "
                "Source and history will be preserved.",
                yes=args.yes,
                interactive=interactive,
            )
            if not confirmed:
                raise InvalidInputError(
                    "Removal cancelled; use `--yes` to approve automation."
                )
            services.remove_language(args.language_id)
            if not quiet:
                print(
                    f"Removed language registration {args.language_id}; "
                    "records were preserved."
                )
    elif command_name == "course":
        courses = services.courses()["courses"]
        if args.course_command == "list":
            if not courses:
                print("No courses registered.")
            for course in courses:
                print(
                    f"{course['id']}: {course['name']} "
                    f"({course['language_id']}) — {course['path']}"
                )
        elif args.course_command == "add":
            course = services.add_course(args.path)
            if not quiet:
                print(f"Registered course {course['id']} from {course['path']}.")
        elif args.course_command == "show":
            course = next(
                (item for item in courses if item["id"] == args.course_id), None
            )
            if course is None:
                raise InvalidInputError(f"Course {args.course_id!r} is not registered.")
            print(format_yaml(course), end="")
        elif args.course_command == "switch":
            services.switch_course(args.course_id)
            if not quiet:
                print(f"Selected course {args.course_id}.")
        else:
            if not any(item["id"] == args.course_id for item in courses):
                raise InvalidInputError(f"Course {args.course_id!r} is not registered.")
            confirmed = _confirm(
                f"Remove course registration {args.course_id}? "
                "Course files and student history will be preserved.",
                yes=args.yes,
                interactive=interactive,
            )
            if not confirmed:
                raise InvalidInputError(
                    "Removal cancelled; use `--yes` to approve automation."
                )
            services.remove_course(args.course_id)
            if not quiet:
                print(
                    f"Removed course registration {args.course_id}; "
                    "files and history were preserved."
                )
    elif command_name == "mode":
        if args.mode_command == "list":
            selected = services.config()["learning_mode"]
            for mode in MODES:
                marker = " (selected)" if mode == selected else ""
                print(f"{mode}: {MODE_LABELS[mode]}{marker}")
        else:
            services.select_mode(args.mode)
            if not quiet:
                print(f"Selected learning mode {args.mode}.")
    elif command_name == "start":
        session = services.start_session()
        print(f"Started session {session['session_id']} for {session['language_id']}.")
        if session["course_id"] is None:
            print("No course selected; this is a local session record only.")
    elif command_name == "stop":
        session = services.stop_session(args.interrupted)
        print(f"Session {session['session_id']} recorded as {session['status']}.")
    elif command_name == "progress":
        config = services.config()
        sessions, last_session = services.sessions_summary()
        language_ids = (
            ", ".join(str(item["id"]) for item in services.languages()["languages"])
            or "none"
        )
        course_ids = (
            ", ".join(str(item["id"]) for item in services.courses()["courses"])
            or "none"
        )
        print(f"Languages: {language_ids}")
        print(f"Courses: {course_ids}")
        print(f"Learning mode: {config['learning_mode'] or 'not selected'}")
        print(f"Recorded sessions: {sessions}")
        print(f"Last session: {last_session}")
        print(
            "Student record: "
            f"{'available' if environment.profile_path.is_file() else 'missing'}"
        )
        competency_profile = LocalCompetencyStore(environment).load()
        if competency_profile is None:
            print("Competency evidence: not yet recorded")
        else:
            print(f"Registered competencies: {len(competency_profile.competencies)}")
            print(f"Dimension evaluations: {len(competency_profile.evaluations)}")
            print("No aggregate language proficiency score is calculated.")
    elif command_name == "profile":
        print(format_yaml(services.profile()), end="")
    elif command_name == "config":
        if args.config_command == "show":
            print("User configuration:")
            print(format_yaml(services.config()), end="")
            print("Framework defaults:")
            print(f"  schema_version: 1\n  workspace: {environment.root / 'workspace'}")
            print("Environment-specific settings:")
            print(f"  environment_root: {environment.root}")
        elif args.config_command == "validate":
            services.validate_all()
            LocalCompetencyStore(environment).load()
            LocalExecutionStore(environment).list()
            ApprovalStore(environment).list()
            if not quiet:
                print(
                    "Configuration, registries, student profile, competency records, "
                    "session, agent execution, and approval records are valid."
                )
        else:
            config = services.config()
            destination = args.destination.expanduser()
            atomic_write(
                destination,
                format_yaml(config),
                overwrite=False,
            )
            if not quiet:
                print(f"Exported sanitized user configuration to {destination}.")
    elif command_name == "records":
        export_session_records(environment, args.destination.expanduser())
        if not quiet:
            print(f"Exported local session records to {args.destination}.")
    elif command_name == "workspace":
        if args.workspace_command == "show":
            print(f"Workspace: {services.config()['workspace']}")
        else:
            workspace_path, workspace_warning = services.set_workspace(
                args.workspace_path,
                approve_ignore_update=args.yes,
                confirm_ignore_update=lambda: _confirm(
                    "Append workspace protection to the existing .gitignore?",
                    yes=False,
                    interactive=interactive,
                ),
            )
            if workspace_warning:
                print(f"Warning: {workspace_warning}", file=sys.stderr)
            if not quiet:
                print(f"Workspace set to {workspace_path}.")
    else:
        parser.print_help()
        return 2
    return 0


def _print_language_discovery(result: dict[str, Any]) -> None:
    language = result["language"]
    print(f"Language: {language['display_name']} ({language['language_id']})")
    print(f"Discovery: {result['status']}")
    print(f"Detection method: {language['detection_method']}")
    print(
        f"Installed toolchain version: {result['toolchain_version'] or 'not detected'}"
    )
    print(
        "Project-declared version: "
        f"{result['project_declared_version'] or 'not declared'}"
    )
    for tool in result["toolchains"]:
        print(
            f"Tool: {tool['name']} — {tool['status']}"
            + (f" version {tool['version']}" if tool.get("version") else "")
        )
    print(f"Documentation sources registered: {len(result['documentation_sources'])}")
    retrieved = result["retrieved_sources"]
    print(
        "Documentation retrieval: "
        + (
            ", ".join(
                f"{item['source_id']}={item['retrieval_status']}" for item in retrieved
            )
            if retrieved
            else "none"
        )
    )
    print(f"Behavioral checks: {len(result['behavioral_verifications'])}")
    gaps = result["unresolved_questions"]
    print(
        "Unresolved questions: "
        + ("; ".join(str(item) for item in gaps) if gaps else "none")
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return _run(args, parser)
    except OpenApprenticeError as exc:
        diagnostic_id = _log_failure(type(exc).__name__)
        print(f"Error: {exc} [diagnostic {diagnostic_id}]", file=sys.stderr)
        if getattr(args, "verbose", False):
            traceback.print_exc()
        return exc.exit_code
    except PermissionError as exc:
        diagnostic_id = _log_failure("PermissionError")
        print(
            "Error: Permission denied while accessing local environment: "
            f"{exc.filename} "
            f"[diagnostic {diagnostic_id}]",
            file=sys.stderr,
        )
        if getattr(args, "verbose", False):
            traceback.print_exc()
        return 1
    except OSError as exc:
        diagnostic_id = _log_failure("FilesystemError")
        print(
            f"Error: Local filesystem operation failed: {exc.strerror or exc} "
            f"[diagnostic {diagnostic_id}]",
            file=sys.stderr,
        )
        if getattr(args, "verbose", False):
            traceback.print_exc()
        return 1
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130


def entrypoint() -> None:
    raise SystemExit(main())
