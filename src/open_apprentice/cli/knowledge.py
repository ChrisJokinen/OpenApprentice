"""`knowledge` commands: the canonical language knowledge model."""

from __future__ import annotations

import argparse
import json
from typing import Any, cast

from open_apprentice.cli._common import CommandFactory, add_common_options
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
    safe_child,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.knowledge.models import EntityKind, VersionState
from open_apprentice.knowledge.reconciliation import reconcile_discovery
from open_apprentice.knowledge.store import JsonKnowledgeStore
from open_apprentice.language_intelligence import LanguageDiscoveryEngine


def run_knowledge(args: argparse.Namespace, environment: LocalEnvironment) -> None:
    store = JsonKnowledgeStore(environment)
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


def add_knowledge_parser(command: CommandFactory) -> None:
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
        add_common_options(leaf)
    knowledge_feature = knowledge_commands.add_parser(
        "feature", help="show a feature, its evidence, versions, and relationships"
    )
    knowledge_feature.add_argument("language_id")
    knowledge_feature.add_argument("feature_id")
    knowledge_feature.add_argument("--version", dest="knowledge_version")
    add_common_options(knowledge_feature)
    knowledge_diff = knowledge_commands.add_parser(
        "diff", help="compare model knowledge between two known language versions"
    )
    knowledge_diff.add_argument("language_id")
    knowledge_diff.add_argument("from_version")
    knowledge_diff.add_argument("to_version")
    add_common_options(knowledge_diff)
    knowledge_refresh = knowledge_commands.add_parser(
        "refresh", help="reconcile cached discovery evidence as a review proposal"
    )
    knowledge_refresh.add_argument("language_id")
    add_common_options(knowledge_refresh)
