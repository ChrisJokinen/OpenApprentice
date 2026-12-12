"""`feedback` commands and content proposals."""

from __future__ import annotations

import argparse
from pathlib import Path
from uuid import uuid4

from open_apprentice.cli._common import (
    CommandFactory,
    add_common_options,
    confirm,
    json_text,
)
from open_apprentice.environment import (
    LocalEnvironment,
)
from open_apprentice.errors import (
    InvalidInputError,
)
from open_apprentice.feedback.models import (
    FeedbackCategory,
    FeedbackStatus,
    ProposalType,
    new_content_proposal,
    new_feedback_report,
)
from open_apprentice.feedback.store import LocalFeedbackStore


def run_feedback(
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
        print(json_text(store.get_report(args.feedback_id).to_dict()))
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
        print(json_text(report.to_dict()))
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
        print(json_text(report.to_dict()))
        if not confirm(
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
        print(json_text(report.to_dict()))
        if not confirm(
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
        if not confirm(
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
        if not confirm(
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
        print(json_text(store.get_proposal(args.proposal_id).to_dict()))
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
        print(json_text(proposal.to_dict()))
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
        print(json_text(proposal.to_dict()))
        if not confirm(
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
        print(json_text(proposal.to_dict()))
        if not confirm(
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
        if not confirm(
            f"Delete local proposal {args.proposal_id}?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Proposal deletion cancelled.")
        store.delete_proposal(args.proposal_id, confirmed=True)
        print(f"Deleted local proposal {args.proposal_id}.")
        return 0
    raise InvalidInputError(f"Unsupported proposal command {action!r}.")


def add_feedback_parser(command: CommandFactory) -> None:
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
    add_common_options(feedback_create)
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
        add_common_options(leaf)
    feedback_export = feedback_commands.add_parser(
        "export", help="export a reviewed report to a local JSON file"
    )
    feedback_export.add_argument("feedback_id")
    feedback_export.add_argument("destination", type=Path)
    feedback_export.add_argument("--yes", action="store_true")
    add_common_options(feedback_export)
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
    add_common_options(feedback_status)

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
    add_common_options(proposal_create)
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
        add_common_options(leaf)
    proposal_edit = proposal_commands.add_parser(
        "edit", help="edit a draft proposal before approval"
    )
    proposal_edit.add_argument("proposal_id")
    proposal_edit.add_argument("--problem")
    proposal_edit.add_argument("--proposed-change")
    proposal_edit.add_argument("--expected-benefit")
    proposal_edit.add_argument("--potential-consequences")
    proposal_edit.add_argument("--validation-requirements")
    add_common_options(proposal_edit)
    proposal_export = proposal_commands.add_parser(
        "export", help="export an approved proposal to a local JSON file"
    )
    proposal_export.add_argument("proposal_id")
    proposal_export.add_argument("destination", type=Path)
    proposal_export.add_argument("--yes", action="store_true")
    add_common_options(proposal_export)
