"""Build the `apprentice` parser and dispatch to the command modules."""

from __future__ import annotations

import argparse
import sys
import traceback
from collections.abc import Sequence

from open_apprentice import __version__
from open_apprentice.cli._common import (
    CommandContext,
    add_common_options,
    environment_path,
    is_interactive,
    log_failure,
    setup_logging,
)
from open_apprentice.cli.agents import (
    add_agent_parser,
    add_workflow_parser,
    run_agent,
    run_agent_command,
    run_approval,
    run_workflow,
    run_workflow_command,
)
from open_apprentice.cli.assessments import (
    add_assessment_parser,
    assessment_evaluate,
    print_assessment_catalog,
    run_assessment,
)
from open_apprentice.cli.assignments import (
    add_assignment_parser,
    assignment_tutor,
    run_assignment,
)
from open_apprentice.cli.competency import (
    add_competency_parser,
    add_insight_parsers,
    add_student_parser,
    run_competency,
    run_insights,
    run_student,
)
from open_apprentice.cli.content import (
    add_content_parser,
    run_content,
    run_content_manifest,
    run_content_validate,
)
from open_apprentice.cli.curriculum import add_curriculum_parser, run_curriculum
from open_apprentice.cli.environment import (
    add_config_parser,
    add_course_parser,
    add_doctor_parser,
    add_init_parser,
    add_mode_parser,
    add_profile_parser,
    add_progress_parser,
    add_provider_parser,
    add_records_parser,
    add_start_parser,
    add_status_parser,
    add_stop_parser,
    add_workspace_parser,
    run_config,
    run_course,
    run_doctor,
    run_init,
    run_mode,
    run_profile,
    run_progress,
    run_provider,
    run_records,
    run_start,
    run_status,
    run_stop,
    run_workspace,
)
from open_apprentice.cli.feedback import add_feedback_parser, run_feedback
from open_apprentice.cli.knowledge import add_knowledge_parser, run_knowledge
from open_apprentice.cli.languages import add_language_parser, run_language
from open_apprentice.cli.learning import (
    add_learning_parser,
    add_retention_parser,
    run_learning,
    run_retention,
)
from open_apprentice.cli.privacy import add_privacy_parser, run_privacy
from open_apprentice.cli.refresher import (
    add_migrate_parser,
    add_refresh_parser,
    run_migration,
    run_refresher,
)
from open_apprentice.cli.sandbox import add_sandbox_parser, run_sandbox
from open_apprentice.cli.statistics import add_statistics_parser, run_statistics
from open_apprentice.environment import (
    LocalEnvironment,
)
from open_apprentice.errors import (
    OpenApprenticeError,
)
from open_apprentice.local import (
    LocalServices,
)


def build_parser() -> argparse.ArgumentParser:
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
        add_common_options(subparser)
        return subparser

    for add in (
        add_init_parser,
        add_status_parser,
        add_doctor_parser,
        add_sandbox_parser,
        add_progress_parser,
        add_learning_parser,
        add_retention_parser,
        add_feedback_parser,
        add_statistics_parser,
        add_privacy_parser,
        add_agent_parser,
        add_workflow_parser,
        add_provider_parser,
        add_language_parser,
        add_knowledge_parser,
        add_curriculum_parser,
        add_content_parser,
        add_assignment_parser,
        add_assessment_parser,
        add_refresh_parser,
        add_migrate_parser,
        add_course_parser,
        add_mode_parser,
        add_start_parser,
        add_stop_parser,
        add_profile_parser,
        add_student_parser,
        add_competency_parser,
        add_insight_parsers,
        add_config_parser,
        add_records_parser,
        add_workspace_parser,
    ):
        add(command)
    return parser


def _run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    command_name = args.command
    quiet = getattr(args, "quiet", False)
    verbose = getattr(args, "verbose", False)
    interactive = is_interactive()

    if command_name == "init":
        return run_init(args, interactive, quiet)
    if command_name == "assessment" and args.assessment_command == "catalog":
        catalog_environment = LocalEnvironment(environment_path(args))
        return print_assessment_catalog(
            catalog_environment if catalog_environment.is_initialized() else None
        )
    if command_name == "sandbox":
        return run_sandbox(args)
    if command_name == "content" and args.content_command == "validate":
        return run_content_validate(args)
    if command_name == "content" and args.content_command == "manifest":
        return run_content_manifest(args)

    environment = LocalEnvironment(environment_path(args))
    if command_name == "records" and args.records_command in {"check", "migrate"}:
        environment.require_control_directory()
    elif command_name not in {"doctor", "knowledge"}:
        environment.require_initialized()
    if command_name == "knowledge" and args.knowledge_command == "refresh":
        environment.require_initialized()
    setup_logging(environment, verbose)
    services = LocalServices(environment)
    context = CommandContext(environment, services, interactive, quiet)

    if command_name == "knowledge":
        run_knowledge(args, environment)
    elif command_name == "learning":
        return run_learning(args, environment)
    elif command_name == "retention":
        return run_retention(args, environment)
    elif command_name == "feedback":
        return run_feedback(args, environment, interactive)
    elif command_name == "statistics":
        return run_statistics(args, environment, interactive)
    elif command_name == "privacy":
        return run_privacy(args, environment, interactive)
    elif command_name == "assignment" and args.assignment_command == "tutor":
        return assignment_tutor(args, environment, services)
    elif command_name == "assessment" and args.assessment_command == "evaluate":
        return assessment_evaluate(args, environment, services)
    elif command_name == "assignment":
        return run_assignment(args, environment, interactive)
    elif command_name == "assessment":
        return run_assessment(args, environment, interactive)
    elif command_name == "curriculum":
        run_curriculum(args, environment)
    elif command_name == "content":
        return run_content(args, environment)
    elif command_name == "refresh":
        run_refresher(args)
    elif command_name == "migrate":
        run_migration(args, environment)
    elif command_name == "student":
        return run_student(args, environment, interactive)
    elif command_name == "competency":
        return run_competency(args, environment)
    elif command_name in {"strengths", "weaknesses", "gaps"}:
        return run_insights(args, environment)
    elif command_name == "status":
        return run_status(args, context)
    elif command_name == "doctor":
        return run_doctor(args, context)
    elif command_name == "agent" and args.agent_command == "run":
        return run_agent(args, environment, services)
    elif command_name == "agent" and args.agent_command == "approval":
        return run_approval(args, environment)
    elif command_name == "workflow" and args.workflow_command == "run":
        return run_workflow(args, environment, services)
    elif command_name == "agent":
        return run_agent_command(args, context)
    elif command_name == "workflow":
        return run_workflow_command(args, context)
    elif command_name == "provider":
        return run_provider(args, context)
    elif command_name == "language":
        return run_language(args, context)
    elif command_name == "course":
        return run_course(args, context)
    elif command_name == "mode":
        return run_mode(args, context)
    elif command_name == "start":
        return run_start(args, context)
    elif command_name == "stop":
        return run_stop(args, context)
    elif command_name == "progress":
        return run_progress(args, context)
    elif command_name == "profile":
        return run_profile(args, context)
    elif command_name == "config":
        return run_config(args, context)
    elif command_name == "records":
        return run_records(args, context)
    elif command_name == "workspace":
        return run_workspace(args, context)
    else:
        parser.print_help()
        return 2
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _run(args, parser)
    except OpenApprenticeError as exc:
        diagnostic_id = log_failure(type(exc).__name__)
        print(f"Error: {exc} [diagnostic {diagnostic_id}]", file=sys.stderr)
        if getattr(args, "verbose", False):
            traceback.print_exc()
        return exc.exit_code
    except PermissionError as exc:
        diagnostic_id = log_failure("PermissionError")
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
        diagnostic_id = log_failure("FilesystemError")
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
