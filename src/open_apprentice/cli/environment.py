"""Environment commands: init, status, doctor, provider, course, mode,
sessions, profile, config, records, and workspace."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from open_apprentice.agents.storage import ApprovalStore, LocalExecutionStore
from open_apprentice.cli._common import (
    CommandContext,
    CommandFactory,
    add_common_options,
    confirm,
    print_key_values,
    setup_logging,
)
from open_apprentice.cli.languages import print_language_adapters
from open_apprentice.competency import (
    LocalCompetencyStore,
)
from open_apprentice.environment import (
    MODE_LABELS,
    MODES,
    atomic_write,
    detect_environment,
    initialize_environment,
    language_ids,
    language_metadata,
    provider_metadata,
    tool_detections,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.local import (
    LocalServices,
    export_session_records,
    format_yaml,
)
from open_apprentice.records.migration import (
    CompatibilityReport,
    RecordStatus,
    apply_migration,
    check_records,
    prepare_migration,
)


def _print_detection(report: dict[str, object]) -> None:
    for key in ("operating_system", "architecture", "python"):
        print(f"{key.replace('_', ' ').capitalize()}: {report[key]}")
    for name, result in tool_detections(report):
        state = "available" if result["available"] else "not found"
        version = f" — {result['version']}" if result.get("version") else ""
        print(f"{name.capitalize()}: {state}{version}")
    adapters = report.get("language_adapters")
    if isinstance(adapters, list):
        print_language_adapters(adapters, report.get("language_adapter_failures") or [])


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


def run_init(args: argparse.Namespace, interactive: bool, quiet: bool) -> int:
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
    setup_logging(environment, getattr(args, "verbose", False))
    services = LocalServices(environment)

    language = getattr(args, "language", None)
    if language is None and interactive:
        for language_id in language_ids():
            metadata = language_metadata(language_id) or {}
            if confirm(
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
        confirm=lambda: confirm(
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


def add_init_parser(command: CommandFactory) -> None:
    init_parser = command("init", "create or resume a local environment")
    init_parser.add_argument("--workspace", type=Path)
    init_parser.add_argument("--language", choices=language_ids())
    init_parser.add_argument(
        "--provider", choices=[str(p["id"]) for p in provider_metadata()]
    )
    init_parser.add_argument("--mode", choices=MODES)
    init_parser.add_argument("--yes", action="store_true")


def add_status_parser(command: CommandFactory) -> None:
    command("status", "show local environment status")


def add_doctor_parser(command: CommandFactory) -> None:
    command("doctor", "check the local environment and available tools")


def add_progress_parser(command: CommandFactory) -> None:
    command("progress", "show local registrations and session history")


def add_provider_parser(command: CommandFactory) -> None:
    provider_parser = command("provider", "manage provider selection")
    provider_commands = provider_parser.add_subparsers(
        dest="provider_command", required=True
    )
    for action, help_text in (
        ("list", "list registered providers and availability"),
        ("show", "show the selected provider"),
    ):
        leaf = provider_commands.add_parser(action, help=help_text)
        add_common_options(leaf)
    provider_select = provider_commands.add_parser(
        "select", help="select a registered provider"
    )
    provider_select.add_argument(
        "provider_id", choices=["none", *[str(p["id"]) for p in provider_metadata()]]
    )
    add_common_options(provider_select)


def add_course_parser(command: CommandFactory) -> None:
    course_parser = command("course", "manage local course registrations")
    course_commands = course_parser.add_subparsers(dest="course_command", required=True)
    course_list = course_commands.add_parser("list", help="list registered courses")
    add_common_options(course_list)
    course_add = course_commands.add_parser(
        "add", help="register a local course directory"
    )
    course_add.add_argument(
        "path", type=Path, help="existing directory containing course.yaml"
    )
    add_common_options(course_add)
    course_show = course_commands.add_parser("show", help="show a registered course")
    course_show.add_argument("course_id")
    add_common_options(course_show)
    course_remove = course_commands.add_parser(
        "remove", help="remove a course registration"
    )
    course_remove.add_argument("course_id")
    course_remove.add_argument("--yes", action="store_true")
    add_common_options(course_remove)
    course_switch = course_commands.add_parser(
        "switch", help="select the active course"
    )
    course_switch.add_argument("course_id")
    add_common_options(course_switch)


def add_mode_parser(command: CommandFactory) -> None:
    mode_parser = command("mode", "select a learning mode")
    mode_commands = mode_parser.add_subparsers(dest="mode_command", required=True)
    mode_list = mode_commands.add_parser("list", help="list supported learning modes")
    add_common_options(mode_list)
    mode_select = mode_commands.add_parser("select", help="select a learning mode")
    mode_select.add_argument("mode", choices=MODES)
    add_common_options(mode_select)


def add_start_parser(command: CommandFactory) -> None:
    command("start", "start a local learning session")


def add_stop_parser(command: CommandFactory) -> None:
    stop_parser = command("stop", "end or recover the active session")
    stop_parser.add_argument(
        "--interrupted", action="store_true", help="record the session as interrupted"
    )


def add_profile_parser(command: CommandFactory) -> None:
    profile_parser = command("profile", "inspect the local student profile")
    profile_commands = profile_parser.add_subparsers(
        dest="profile_command", required=True
    )
    profile_show = profile_commands.add_parser("show", help="show the student profile")
    add_common_options(profile_show)


def add_config_parser(command: CommandFactory) -> None:
    config_parser = command("config", "inspect or validate configuration")
    config_commands = config_parser.add_subparsers(dest="config_command", required=True)
    for action, help_text in (
        ("show", "show non-sensitive user configuration"),
        ("validate", "validate all local configuration and records"),
    ):
        leaf = config_commands.add_parser(action, help=help_text)
        add_common_options(leaf)
    config_export = config_commands.add_parser(
        "export", help="export sanitized user configuration as YAML"
    )
    config_export.add_argument("destination", type=Path)
    add_common_options(config_export)


def add_records_parser(command: CommandFactory) -> None:
    records_parser = command("records", "export, check, or migrate local records")
    records_commands = records_parser.add_subparsers(
        dest="records_command", required=True
    )
    records_export = records_commands.add_parser(
        "export", help="export local session records as JSON"
    )
    records_export.add_argument("destination", type=Path)
    add_common_options(records_export)
    records_check = records_commands.add_parser(
        "check", help="report each local record's schema version and validity"
    )
    add_common_options(records_check)
    records_migrate = records_commands.add_parser(
        "migrate", help="show, or with --apply make, schema migrations of old records"
    )
    records_migrate.add_argument(
        "--apply",
        action="store_true",
        help="migrate every old record, keeping the originals in a backup",
    )
    records_migrate.add_argument(
        "--yes", action="store_true", help="migrate without asking"
    )
    add_common_options(records_migrate)


def add_workspace_parser(command: CommandFactory) -> None:
    workspace_parser = command("workspace", "inspect or change the student workspace")
    workspace_commands = workspace_parser.add_subparsers(
        dest="workspace_command", required=True
    )
    workspace_show = workspace_commands.add_parser(
        "show", help="show the configured student workspace"
    )
    add_common_options(workspace_show)
    workspace_set = workspace_commands.add_parser(
        "set", help="change the student workspace"
    )
    workspace_set.add_argument("workspace_path", type=Path)
    workspace_set.add_argument(
        "--yes", action="store_true", help="approve updating an existing .gitignore"
    )
    add_common_options(workspace_set)


def run_status(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    status = services.status()
    print_key_values(status)
    return 0 if status["configuration"] == "valid" else 1


def run_doctor(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    quiet = context.quiet
    report, errors, warnings = services.doctor()
    _print_detection(report)
    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}")
    if not errors and not quiet:
        print("Environment diagnostics completed.")
    return 1 if errors else 0


def run_provider(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    quiet = context.quiet
    providers = services.provider_status()
    selected = services.providers()["selected_provider"]
    if args.provider_command == "list":
        for provider_item in providers:
            marker = " (selected)" if provider_item["id"] == selected else ""
            installed = "installed" if provider_item["installed"] else "not installed"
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
    return 0


def run_course(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    interactive = context.interactive
    quiet = context.quiet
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
        course = next((item for item in courses if item["id"] == args.course_id), None)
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
        confirmed = confirm(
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
    return 0


def run_mode(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    quiet = context.quiet
    if args.mode_command == "list":
        selected = services.config()["learning_mode"]
        for mode in MODES:
            marker = " (selected)" if mode == selected else ""
            print(f"{mode}: {MODE_LABELS[mode]}{marker}")
    else:
        services.select_mode(args.mode)
        if not quiet:
            print(f"Selected learning mode {args.mode}.")
    return 0


def run_start(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    session = services.start_session()
    print(f"Started session {session['session_id']} for {session['language_id']}.")
    if session["course_id"] is None:
        print("No course selected; this is a local session record only.")
    return 0


def run_stop(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    session = services.stop_session(args.interrupted)
    print(f"Session {session['session_id']} recorded as {session['status']}.")
    return 0


def run_progress(args: argparse.Namespace, context: CommandContext) -> int:
    environment = context.environment
    services = context.services
    config = services.config()
    sessions, last_session = services.sessions_summary()
    language_ids = (
        ", ".join(str(item["id"]) for item in services.languages()["languages"])
        or "none"
    )
    course_ids = (
        ", ".join(str(item["id"]) for item in services.courses()["courses"]) or "none"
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
    return 0


def run_profile(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    print(format_yaml(services.profile()), end="")
    return 0


def run_config(args: argparse.Namespace, context: CommandContext) -> int:
    environment = context.environment
    services = context.services
    quiet = context.quiet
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
    return 0


def run_records(args: argparse.Namespace, context: CommandContext) -> int:
    environment = context.environment
    quiet = context.quiet
    if args.records_command == "check":
        report = check_records(environment)
        _print_compatibility(report)
        return report.exit_status
    if args.records_command == "migrate":
        return _migrate_records(args, context)
    export_session_records(environment, args.destination.expanduser())
    if not quiet:
        print(f"Exported local session records to {args.destination}.")
    return 0


def run_workspace(args: argparse.Namespace, context: CommandContext) -> int:
    services = context.services
    interactive = context.interactive
    quiet = context.quiet
    if args.workspace_command == "show":
        print(f"Workspace: {services.config()['workspace']}")
    else:
        workspace_path, workspace_warning = services.set_workspace(
            args.workspace_path,
            approve_ignore_update=args.yes,
            confirm_ignore_update=lambda: confirm(
                "Append workspace protection to the existing .gitignore?",
                yes=False,
                interactive=interactive,
            ),
        )
        if workspace_warning:
            print(f"Warning: {workspace_warning}", file=sys.stderr)
        if not quiet:
            print(f"Workspace set to {workspace_path}.")
    return 0


def _print_compatibility(report: CompatibilityReport) -> None:
    """Summarize the check; list only the records that are not current."""
    counts = {status: len(report.with_status(status)) for status in RecordStatus}
    print(
        f"Checked {len(report.records)} files in .apprentice/: "
        f"{counts[RecordStatus.CURRENT]} current, "
        f"{counts[RecordStatus.MIGRATABLE]} to migrate, "
        f"{len(report.problems)} with problems, "
        f"{counts[RecordStatus.UNRECOGNIZED]} not recognized."
    )
    for item in report.records:
        if item.status == RecordStatus.CURRENT:
            continue
        kind = f" ({item.kind})" if item.kind else ""
        print(f"  {item.status.value}: {item.path}{kind} — {item.detail}")
    if report.migratable and not report.problems:
        print("Run `apprentice records migrate` to see the migration.")


def _migrate_records(args: argparse.Namespace, context: CommandContext) -> int:
    """Q-045: report by default; --apply migrates every record or none."""
    environment = context.environment
    report = check_records(environment)
    if not args.apply:
        _print_compatibility(report)
        if report.problems:
            print(
                "Nothing can be migrated while these problems remain; fix or "
                "remove those records first."
            )
        elif not report.migratable:
            print("All records are current; nothing to migrate.")
        else:
            print(f"Would migrate {len(report.migratable)} record(s):")
            for item in report.migratable:
                steps = "; ".join(step.description for step in item.steps)
                print(
                    f"  {item.path} ({item.kind}): version {item.version} -> "
                    f"{item.current_version}: {steps}"
                )
            print(
                "Run `apprentice records migrate --apply` to migrate them; the "
                "originals are copied to .apprentice/backups/ first."
            )
        return report.exit_status
    prepared = prepare_migration(environment, report)
    if not prepared:
        print("All records are current; nothing to migrate.")
        return 0
    confirmed = confirm(
        f"Migrate {len(prepared)} record(s)? The originals are copied to "
        ".apprentice/backups/ first.",
        yes=args.yes,
        interactive=context.interactive,
    )
    if not confirmed:
        raise InvalidInputError(
            "Migration cancelled; nothing was changed. Use `--yes` to approve "
            "automation."
        )
    backup = apply_migration(environment, report, prepared)
    print(f"Migrated {len(prepared)} record(s). The originals are in {backup}.")
    print(
        "The backup holds copies of your private records and is never deleted "
        "automatically; delete it when you no longer need it."
    )
    return 0
