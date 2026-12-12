"""`language` commands: registration, selection, and discovery."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, cast

from open_apprentice.cli._common import (
    CommandContext,
    CommandFactory,
    add_common_options,
    confirm,
)
from open_apprentice.environment import (
    detect_language,
    language_ids,
    language_metadata,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.language_intelligence import LanguageDiscoveryEngine
from open_apprentice.local import (
    language_adapter_report,
)


def print_language_adapters(adapters: object, failures: object) -> None:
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


def add_language_parser(command: CommandFactory) -> None:
    language_parser = command("language", "manage language registrations")
    language_commands = language_parser.add_subparsers(
        dest="language_command", required=True
    )
    for action in ("list",):
        leaf = language_commands.add_parser(action, help="list registered languages")
        add_common_options(leaf)
    language_add = language_commands.add_parser("add", help="register a language")
    language_add.add_argument("language_id", choices=language_ids())
    language_add.add_argument("--version", dest="language_version")
    add_common_options(language_add)
    language_show = language_commands.add_parser("show", help="show a language")
    language_show.add_argument("language_id")
    add_common_options(language_show)
    language_remove = language_commands.add_parser(
        "remove", help="remove a registration"
    )
    language_remove.add_argument("language_id")
    language_remove.add_argument("--yes", action="store_true")
    add_common_options(language_remove)
    language_select = language_commands.add_parser(
        "select", help="select the active language"
    )
    language_select.add_argument("language_id")
    add_common_options(language_select)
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
    add_common_options(language_discover)
    for action, help_text in (
        ("inspect", "show a cached language discovery result"),
        ("sources", "list registered documentation sources"),
        ("evidence", "show cached discovery evidence"),
        ("status", "show discovery completeness and gaps"),
    ):
        leaf = language_commands.add_parser(action, help=help_text)
        leaf.add_argument("language_id", choices=language_ids())
        add_common_options(leaf)
    language_refresh = language_commands.add_parser(
        "refresh", help="refresh discovery and public documentation"
    )
    language_refresh.add_argument("language_id", choices=language_ids())
    language_refresh.add_argument(
        "--project",
        type=Path,
        help="project directory to inspect (default: current directory)",
    )
    add_common_options(language_refresh)


def run_language(args: argparse.Namespace, context: CommandContext) -> int:
    environment = context.environment
    services = context.services
    interactive = context.interactive
    quiet = context.quiet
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
                f"{language_id}: {metadata.get('name', language_id)} — {state}{version}"
            )
        adapters, failures = language_adapter_report()
        print_language_adapters(adapters, failures)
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
            raise InvalidInputError(f"Language {args.language_id!r} is not registered.")
        config = services.config()
        print(f"ID: {selected_language_entry['id']}")
        language_id = str(selected_language_entry["id"])
        language_name = str(
            (language_metadata(language_id) or {}).get("name", language_id)
        )
        print(f"Name: {language_name}")
        print(f"Version: {selected_language_entry.get('version') or 'not specified'}")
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
            item["id"] == args.language_id for item in services.languages()["languages"]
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
                    f"Installed version: {cached.get('toolchain_version') or 'unknown'}"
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
            item["id"] == args.language_id for item in services.languages()["languages"]
        ):
            raise InvalidInputError(f"Language {args.language_id!r} is not registered.")
        confirmed = confirm(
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
    return 0
