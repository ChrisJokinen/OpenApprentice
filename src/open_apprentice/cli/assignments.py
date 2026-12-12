"""`assignment` commands, including Instructor tutoring (FEATURE-023)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import cast

from open_apprentice.agents import console as agent_console
from open_apprentice.agents.models import (
    AgentExecutionRequest,
    ExecutionStatus,
)
from open_apprentice.agents.registry import AgentRegistry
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
from open_apprentice.cli._common import (
    CommandFactory,
    add_common_options,
    add_consent_options,
    confirm,
)
from open_apprentice.cli.agents import AgentSession, refuse_instructor_code
from open_apprentice.competency import (
    LocalCompetencyStore,
)
from open_apprentice.competency.models import (
    AssistanceLevel,
)
from open_apprentice.curriculum.store import LocalCurriculumStore
from open_apprentice.environment import (
    LocalEnvironment,
)
from open_apprentice.errors import (
    ExternalCommandError,
    InvalidInputError,
)
from open_apprentice.local import (
    LocalServices,
)
from open_apprentice.teaching.instructor import (
    INSTRUCTOR_ID,
    LEVEL_NAMES,
    guidance_text,
    instructor_inputs,
    tutoring_level,
)


def run_assignment(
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
        if not confirm(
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


def assignment_tutor(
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
    session = AgentSession(args, environment, services)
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
    refuse_instructor_code(session, result)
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


def add_assignment_parser(command: CommandFactory) -> None:
    assignment_parser = command("assignment", "generate and manage local assignments")
    assignment_commands = assignment_parser.add_subparsers(
        dest="assignment_command", required=True
    )
    assignment_list = assignment_commands.add_parser(
        "list", help="list local assignment definitions"
    )
    add_common_options(assignment_list)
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
    add_common_options(assignment_generate)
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
        add_common_options(leaf)
    assignment_status = assignment_commands.add_parser(
        "status", help="show one instance or all local assignment instances"
    )
    assignment_status.add_argument("instance_id", nargs="?")
    add_common_options(assignment_status)
    assignment_history = assignment_commands.add_parser(
        "history", help="show attempts, events, and evidence references"
    )
    assignment_history.add_argument("assignment_id")
    add_common_options(assignment_history)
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
        add_common_options(leaf)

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
    add_consent_options(assignment_tutor)
