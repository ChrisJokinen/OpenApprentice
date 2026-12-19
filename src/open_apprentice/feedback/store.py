"""Private local storage, consent enforcement, and reviewable feedback export."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any
from uuid import uuid4

from open_apprentice import __version__
from open_apprentice.environment import (
    LocalEnvironment,
    atomic_write,
    safe_child,
    utc_now,
    validate_document,
)
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.feedback.models import (
    MINIMUM_COHORT_SIZE,
    NOTICE_VERSION,
    AggregateEvent,
    AggregateType,
    ConsentPurpose,
    ContentProposal,
    FeedbackReport,
    FeedbackStatus,
    PrivacyFinding,
    PrivacySettings,
    aggregate_suppressed,
    validate_aggregate_event,
    validate_content_proposal,
    validate_feedback_fields,
    validate_feedback_privacy,
    validate_settings_document,
)
from open_apprentice.local import mutation_lock

_UUID = re.compile(r"^[a-f0-9-]{36}$")


class LocalFeedbackStore:
    """Stores framework feedback separately from private student records."""

    def __init__(self, environment: LocalEnvironment) -> None:
        self.environment = environment
        self.root = safe_child(environment.control, "feedback")
        self.reports = safe_child(self.root, "reports")
        self.aggregates = safe_child(self.root, "aggregates")
        self.proposals = safe_child(self.root, "proposals")
        self.aggregate_exports = safe_child(self.root, "aggregate-exports")
        self.settings_path = safe_child(environment.control, "privacy", "settings.json")
        self.lock_path = safe_child(environment.control, "tmp", "mutations.lock")

    def create_report(self, report: FeedbackReport) -> None:
        validate_feedback_fields(report)
        validate_document(report.to_dict(), "feedback_report")
        path = self._report_path(report.feedback_id)
        with mutation_lock(self.lock_path):
            atomic_write(
                path,
                json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
                overwrite=False,
            )

    def get_report(self, feedback_id: str) -> FeedbackReport:
        raw = self._read_json(self._report_path(feedback_id), "feedback report")
        return FeedbackReport.from_dict(raw)

    def list_reports(self) -> tuple[FeedbackReport, ...]:
        if not self.reports.exists():
            return ()
        results = []
        for path in sorted(self.reports.glob("*.json")):
            results.append(FeedbackReport.from_dict(self._read_json(path, "feedback")))
        return tuple(results)

    def validate_report(
        self, feedback_id: str
    ) -> tuple[FeedbackReport, tuple[PrivacyFinding, ...]]:
        report = self.get_report(feedback_id)
        validate_feedback_fields(report)
        findings = validate_feedback_privacy(report)
        status = (
            FeedbackStatus.PRIVACY_VALIDATION_PENDING
            if findings
            else FeedbackStatus.READY_FOR_USER_REVIEW
        )
        updated = self._transition(report, status)
        self._save_report(updated)
        return updated, findings

    def approve_report(
        self, feedback_id: str, *, confirmed_no_private_data: bool
    ) -> FeedbackReport:
        if not confirmed_no_private_data:
            raise InvalidInputError(
                "Explicitly confirm that the complete report contains no student "
                "records, submissions, conversations, identifiers, secrets, or "
                "private learning history."
            )
        report = self.get_report(feedback_id)
        if report.status != FeedbackStatus.READY_FOR_USER_REVIEW:
            raise InvalidInputError(
                "Validate the report and review its complete contents before approval."
            )
        findings = validate_feedback_privacy(report)
        if findings:
            raise InvalidInputError(
                "Known privacy findings must be removed before this report "
                "can be approved."
            )
        updated = self._transition(report, FeedbackStatus.APPROVED_FOR_SUBMISSION)
        self._save_report(updated)
        return updated

    def edit_report(
        self,
        feedback_id: str,
        *,
        description: str | None = None,
        component: str | None = None,
        expected_behavior: str | None = None,
        actual_behavior: str | None = None,
        reproduction_steps: tuple[str, ...] | None = None,
    ) -> FeedbackReport:
        report = self.get_report(feedback_id)
        if report.status not in {
            FeedbackStatus.DRAFT,
            FeedbackStatus.LOCALLY_RECORDED,
            FeedbackStatus.PRIVACY_VALIDATION_PENDING,
            FeedbackStatus.READY_FOR_USER_REVIEW,
        }:
            raise InvalidInputError(
                "This feedback report can no longer be edited; create a new draft."
            )
        if not any(
            value is not None
            for value in (
                description,
                component,
                expected_behavior,
                actual_behavior,
                reproduction_steps,
            )
        ):
            raise InvalidInputError("Supply at least one field to edit.")
        changed = replace(
            report,
            description=description if description is not None else report.description,
            component=component if component is not None else report.component,
            expected_behavior=(
                expected_behavior
                if expected_behavior is not None
                else report.expected_behavior
            ),
            actual_behavior=(
                actual_behavior
                if actual_behavior is not None
                else report.actual_behavior
            ),
            reproduction_steps=(
                reproduction_steps
                if reproduction_steps is not None
                else report.reproduction_steps
            ),
            status=FeedbackStatus.DRAFT,
        )
        validate_feedback_fields(changed)
        updated = self._transition(changed, FeedbackStatus.DRAFT)
        self._save_report(updated)
        return updated

    def export_report(
        self, feedback_id: str, destination: Path, *, confirmed: bool
    ) -> FeedbackReport:
        if not confirmed:
            raise InvalidInputError(
                "Feedback export requires explicit confirmation after reviewing the "
                "complete report."
            )
        report = self.get_report(feedback_id)
        if report.status != FeedbackStatus.APPROVED_FOR_SUBMISSION:
            raise InvalidInputError(
                "Only a report explicitly approved after privacy review "
                "can be exported."
            )
        validate_document(report.to_dict(), "feedback_report")
        atomic_write(
            destination.expanduser(),
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )
        updated = self._transition(report, FeedbackStatus.EXPORTED)
        self._save_report(updated)
        return updated

    def update_submission_status(
        self,
        feedback_id: str,
        status: FeedbackStatus,
        *,
        destination: str | None = None,
        external_reference: str | None = None,
    ) -> FeedbackReport:
        report = self.get_report(feedback_id)
        allowed = {
            FeedbackStatus.SUBMITTED: {FeedbackStatus.EXPORTED},
            FeedbackStatus.UNDER_REVIEW: {
                FeedbackStatus.SUBMITTED,
                FeedbackStatus.UNDER_REVIEW,
            },
            FeedbackStatus.ACCEPTED: {
                FeedbackStatus.SUBMITTED,
                FeedbackStatus.UNDER_REVIEW,
            },
            FeedbackStatus.REJECTED: {
                FeedbackStatus.SUBMITTED,
                FeedbackStatus.UNDER_REVIEW,
            },
            FeedbackStatus.NEEDS_ADDITIONAL_INFORMATION: {
                FeedbackStatus.SUBMITTED,
                FeedbackStatus.UNDER_REVIEW,
            },
            FeedbackStatus.RESOLVED: {
                FeedbackStatus.SUBMITTED,
                FeedbackStatus.UNDER_REVIEW,
                FeedbackStatus.ACCEPTED,
            },
            FeedbackStatus.WITHDRAWN: {
                FeedbackStatus.SUBMITTED,
                FeedbackStatus.UNDER_REVIEW,
                FeedbackStatus.ACCEPTED,
                FeedbackStatus.NEEDS_ADDITIONAL_INFORMATION,
            },
        }
        if status not in allowed or report.status not in allowed[status]:
            raise InvalidInputError(
                f"Cannot move feedback from {report.status.value} to {status.value}."
            )
        if status == FeedbackStatus.SUBMITTED and (
            not destination or not external_reference
        ):
            raise InvalidInputError(
                "Recording a manual submission requires its destination "
                "and public reference."
            )
        if status == FeedbackStatus.SUBMITTED:
            if destination != "github_issue":
                raise InvalidInputError(
                    "Only a manually submitted issue in this repository "
                    "can be recorded."
                )
            if external_reference is None or not re.fullmatch(
                r"https://github\.com/ChrisJokinen/OpenApprentice/issues/[1-9]\d*",
                external_reference,
            ):
                raise InvalidInputError(
                    "Reference must be a public issue URL in "
                    "https://github.com/ChrisJokinen/OpenApprentice/issues/NUMBER form."
                )
        updated = self._transition(
            report,
            status,
            destination=destination or report.destination,
            external_reference=external_reference or report.external_reference,
        )
        self._save_report(updated)
        return updated

    def delete_report(self, feedback_id: str, *, confirmed: bool) -> None:
        if not confirmed:
            raise InvalidInputError("Deleting a feedback report requires confirmation.")
        path = self._report_path(feedback_id)
        with mutation_lock(self.lock_path):
            self.get_report(feedback_id)
            path.unlink()

    def create_proposal(self, proposal: ContentProposal) -> None:
        validate_content_proposal(proposal)
        validate_document(proposal.to_dict(), "content_proposal")
        path = self._proposal_path(proposal.proposal_id)
        with mutation_lock(self.lock_path):
            atomic_write(
                path,
                json.dumps(proposal.to_dict(), indent=2, ensure_ascii=False) + "\n",
                overwrite=False,
            )

    def get_proposal(self, proposal_id: str) -> ContentProposal:
        raw = self._read_json(self._proposal_path(proposal_id), "content proposal")
        return ContentProposal.from_dict(raw)

    def list_proposals(self) -> tuple[ContentProposal, ...]:
        if not self.proposals.exists():
            return ()
        return tuple(
            ContentProposal.from_dict(self._read_json(path, "content proposal"))
            for path in sorted(self.proposals.glob("*.json"))
        )

    def validate_proposal(
        self, proposal_id: str
    ) -> tuple[ContentProposal, tuple[PrivacyFinding, ...]]:
        proposal = self.get_proposal(proposal_id)
        findings = validate_content_proposal(proposal)
        status = (
            FeedbackStatus.PRIVACY_VALIDATION_PENDING
            if findings
            else FeedbackStatus.READY_FOR_USER_REVIEW
        )
        updated = self._transition_proposal(proposal, status)
        self._save_proposal(updated)
        return updated, findings

    def edit_proposal(
        self,
        proposal_id: str,
        *,
        problem: str | None = None,
        proposed_change: str | None = None,
        expected_benefit: str | None = None,
        potential_consequences: str | None = None,
        validation_requirements: str | None = None,
    ) -> ContentProposal:
        proposal = self.get_proposal(proposal_id)
        if proposal.status not in {
            FeedbackStatus.DRAFT,
            FeedbackStatus.PRIVACY_VALIDATION_PENDING,
            FeedbackStatus.READY_FOR_USER_REVIEW,
        }:
            raise InvalidInputError(
                "This proposal can no longer be edited; create a new proposal."
            )
        if not any(
            item is not None
            for item in (
                problem,
                proposed_change,
                expected_benefit,
                potential_consequences,
                validation_requirements,
            )
        ):
            raise InvalidInputError("Supply at least one field to edit.")
        changed = replace(
            proposal,
            problem=problem if problem is not None else proposal.problem,
            proposed_change=(
                proposed_change
                if proposed_change is not None
                else proposal.proposed_change
            ),
            expected_benefit=(
                expected_benefit
                if expected_benefit is not None
                else proposal.expected_benefit
            ),
            potential_consequences=(
                potential_consequences
                if potential_consequences is not None
                else proposal.potential_consequences
            ),
            validation_requirements=(
                validation_requirements
                if validation_requirements is not None
                else proposal.validation_requirements
            ),
            status=FeedbackStatus.DRAFT,
        )
        validate_content_proposal(changed)
        updated = self._transition_proposal(changed, FeedbackStatus.DRAFT)
        self._save_proposal(updated)
        return updated

    def approve_proposal(
        self, proposal_id: str, *, confirmed_no_private_data: bool
    ) -> ContentProposal:
        if not confirmed_no_private_data:
            raise InvalidInputError(
                "Explicitly confirm the proposal contains no student-specific "
                "information or private learning records."
            )
        proposal = self.get_proposal(proposal_id)
        if proposal.status != FeedbackStatus.READY_FOR_USER_REVIEW:
            raise InvalidInputError(
                "Validate the proposal and inspect all evidence and text "
                "before approval."
            )
        if validate_content_proposal(proposal):
            raise InvalidInputError(
                "Known privacy findings must be removed before approval."
            )
        updated = self._transition_proposal(
            proposal, FeedbackStatus.APPROVED_FOR_SUBMISSION
        )
        self._save_proposal(updated)
        return updated

    def export_proposal(
        self, proposal_id: str, destination: Path, *, confirmed: bool
    ) -> ContentProposal:
        if not confirmed:
            raise InvalidInputError("Proposal export requires explicit confirmation.")
        proposal = self.get_proposal(proposal_id)
        if proposal.status != FeedbackStatus.APPROVED_FOR_SUBMISSION:
            raise InvalidInputError(
                "Only a proposal approved after privacy review can be exported."
            )
        atomic_write(
            destination.expanduser(),
            json.dumps(proposal.to_dict(), indent=2, ensure_ascii=False) + "\n",
            overwrite=False,
        )
        updated = self._transition_proposal(proposal, FeedbackStatus.EXPORTED)
        self._save_proposal(updated)
        return updated

    def delete_proposal(self, proposal_id: str, *, confirmed: bool) -> None:
        if not confirmed:
            raise InvalidInputError("Deleting a proposal requires confirmation.")
        path = self._proposal_path(proposal_id)
        with mutation_lock(self.lock_path):
            self.get_proposal(proposal_id)
            path.unlink()

    def create_aggregate(
        self,
        *,
        aggregate_id: str,
        event_type: AggregateType,
        framework_version: str,
        language_id: str | None,
        language_version: str | None,
        curriculum_id: str | None,
        content_id: str | None,
        time_window: str,
        cohort_size: int,
        counts: dict[str, int],
    ) -> AggregateEvent:
        with mutation_lock(self.lock_path):
            settings = self.settings()
            purpose = settings["purposes"][ConsentPurpose.LEARNING_STATISTICS.value]
            event = AggregateEvent(
                aggregate_id=aggregate_id,
                event_type=event_type,
                framework_version=framework_version,
                language_id=language_id,
                language_version=language_version,
                curriculum_id=curriculum_id,
                content_id=content_id,
                time_window=time_window,
                cohort_size=cohort_size,
                counts=dict(counts),
                consent_reference=(
                    purpose["consent_reference"] if purpose["enabled"] else None
                ),
                created_at=utc_now(),
            )
            validate_aggregate_event(
                event, minimum_cohort_size=settings["minimum_cohort_size"]
            )
            validate_document(event.to_dict(), "aggregate_feedback")
            path = self._aggregate_path(event.aggregate_id)
            self._ensure_no_duplicate_scope(event)
            atomic_write(
                path,
                json.dumps(event.to_dict(), indent=2, ensure_ascii=False) + "\n",
                overwrite=False,
            )
        return event

    def list_aggregates(self) -> tuple[AggregateEvent, ...]:
        if not self.aggregates.exists():
            return ()
        result = []
        for path in sorted(self.aggregates.glob("*.json")):
            raw = self._read_json(path, "aggregate feedback")
            event = AggregateEvent.from_dict(raw)
            validate_aggregate_event(
                event,
                minimum_cohort_size=MINIMUM_COHORT_SIZE,
            )
            result.append(event)
        return tuple(result)

    def aggregate_payload(self, event: AggregateEvent) -> dict[str, object]:
        settings = self.settings()
        consent = settings["purposes"][event.purpose.value]
        reasons = []
        if not settings["telemetry_enabled"]:
            reasons.append("Telemetry master switch is disabled.")
        if not consent["enabled"] or not consent["consent_reference"]:
            reasons.append(f"Purpose consent for {event.purpose.value} is disabled.")
        minimum = settings["minimum_cohort_size"]
        if aggregate_suppressed(event, minimum_cohort_size=minimum):
            reasons.append("The current minimum cohort or bucket threshold is not met.")
        payload = event.to_payload(
            consent_granted=(
                settings["telemetry_enabled"]
                and consent["enabled"]
                and bool(consent["consent_reference"])
            )
        )
        validate_document(payload, "aggregate_payload")
        return {
            "transmission_available": False,
            "will_transmit": False,
            "consent_and_threshold_eligible": not reasons,
            "eligible_for_transmission": False,
            "blocking_reasons": reasons
            + ["No external telemetry destination or sender is configured."],
            "payload": payload,
        }

    def aggregate_export(self) -> dict[str, object]:
        """The aggregates a person may hand over by hand, as one document."""
        settings = self.settings()
        purpose = settings["purposes"][ConsentPurpose.LEARNING_STATISTICS.value]
        if not purpose["enabled"] or not purpose["consent_reference"]:
            raise InvalidInputError(
                "Exporting aggregates requires the learning_statistics consent "
                "purpose; enable it with privacy settings --purpose "
                "learning_statistics --enable."
            )
        minimum = settings["minimum_cohort_size"]
        payloads: list[dict[str, object]] = []
        for event in self.list_aggregates():
            if aggregate_suppressed(event, minimum_cohort_size=minimum):
                continue
            payload = event.to_payload(consent_granted=True)
            validate_document(payload, "aggregate_payload")
            payloads.append(payload)
        if not payloads:
            raise InvalidInputError(
                "No aggregate statistics meet the current minimum cohort size; "
                "nothing to export."
            )
        document: dict[str, object] = {
            "schema_version": 1,
            "export_type": "aggregate_statistics",
            "framework_version": __version__,
            "submission": "manual_issue_or_pull_request",
            "provenance": "human_entered_aggregate_counts",
            "aggregates": payloads,
        }
        validate_document(document, "aggregate_export")
        return document

    def write_aggregate_export(
        self, document: dict[str, object], destination: Path
    ) -> Path:
        """Write the export file, then a log entry; never overwrite."""
        validate_document(document, "aggregate_export")
        aggregates = document["aggregates"]
        assert isinstance(aggregates, list)
        # Resolve the folder only: a link at the destination itself must be
        # refused, not followed.
        expanded = destination.expanduser()
        target = expanded.parent.resolve() / expanded.name
        export_id = str(uuid4())
        record = {
            "schema_version": 1,
            "export_id": export_id,
            "exported_at": utc_now(),
            "destination": str(target),
            "aggregate_count": len(aggregates),
        }
        validate_document(record, "aggregate_export_record")
        log_path = safe_child(self.aggregate_exports, f"{export_id}.json")
        with mutation_lock(self.lock_path):
            # Consent or the threshold may have changed while the data owner
            # read the document; export only what is still eligible.
            try:
                current = self.aggregate_export()
            except InvalidInputError as exc:
                raise InvalidInputError(
                    f"The export changed since it was shown; run it again. {exc}"
                ) from exc
            if current != document:
                raise InvalidInputError(
                    "The export changed since it was shown; run it again."
                )
            if target.is_symlink() or target.exists():
                raise InvalidInputError(
                    f"Refusing to overwrite existing export: {target}"
                )
            try:
                atomic_write(
                    target,
                    json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                    overwrite=False,
                )
            except OSError as exc:
                raise InvalidInputError(f"Could not write export: {target}") from exc
            try:
                atomic_write(
                    log_path,
                    json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                    overwrite=False,
                )
            except OSError as exc:
                target.unlink(missing_ok=True)
                raise InvalidInputError(
                    "Could not record the export in the local log; the export "
                    f"file was removed: {target}"
                ) from exc
        return log_path

    def settings(self) -> dict[str, Any]:
        if not self.settings_path.exists():
            return PrivacySettings().to_dict()
        raw = self._read_json(self.settings_path, "privacy settings")
        return validate_settings_document(raw)

    def set_telemetry(self, enabled: bool) -> dict[str, Any]:
        with mutation_lock(self.lock_path):
            settings = self.settings()
            if enabled and not any(
                item["enabled"] for item in settings["purposes"].values()
            ):
                raise InvalidInputError(
                    "Enable at least one specific feedback purpose before "
                    "enabling telemetry."
                )
            reference = str(uuid4())
            now = utc_now()
            settings["telemetry_enabled"] = enabled
            settings["consent_history"].append(
                {
                    "consent_reference": reference,
                    "scope": "telemetry",
                    "enabled": enabled,
                    "occurred_at": now,
                    "notice_version": NOTICE_VERSION,
                }
            )
            settings["updated_at"] = now
            self._write_settings(settings)
        return settings

    def set_purpose(self, purpose: ConsentPurpose, enabled: bool) -> dict[str, Any]:
        with mutation_lock(self.lock_path):
            settings = self.settings()
            reference = str(uuid4())
            now = utc_now()
            settings["purposes"][purpose.value] = {
                "enabled": enabled,
                "consent_reference": reference,
                "updated_at": now,
            }
            settings["consent_history"].append(
                {
                    "consent_reference": reference,
                    "scope": purpose.value,
                    "enabled": enabled,
                    "occurred_at": now,
                    "notice_version": NOTICE_VERSION,
                }
            )
            settings["updated_at"] = now
            self._write_settings(settings)
        return settings

    def set_minimum_cohort_size(self, minimum: int) -> dict[str, Any]:
        with mutation_lock(self.lock_path):
            settings = self.settings()
            if minimum < MINIMUM_COHORT_SIZE:
                raise InvalidInputError(
                    f"Minimum cohort size cannot be less than {MINIMUM_COHORT_SIZE}."
                )
            if minimum < settings["minimum_cohort_size"]:
                raise InvalidInputError(
                    "The minimum cohort size cannot be lowered; use the current "
                    "value or a higher threshold."
                )
            settings["minimum_cohort_size"] = minimum
            settings["updated_at"] = utc_now()
            self._write_settings(settings)
        return settings

    def inventory(self) -> dict[str, object]:
        external_submissions = [
            {
                "feedback_id": report.feedback_id,
                "status": report.status.value,
                "destination": report.destination,
                "external_reference": report.external_reference,
            }
            for report in self.list_reports()
            if report.external_reference is not None
        ]
        return {
            "private_student_records": {
                "stored": True,
                "classification": "C",
                "location": ".apprentice/{student.yaml, competency/, assignments/, "
                "assessments/, adaptive_learning/, migrations/}",
                "read_by_feedback": False,
                "transmitted_by_feedback": False,
            },
            "local_framework_feedback": {
                "classification": "D until reviewed; user-approved export only",
                "location": ".apprentice/feedback/reports/",
                "count": len(self.list_reports()),
                "transmitted_automatically": False,
                "external_transmission_available": False,
            },
            "local_aggregate_candidates": {
                "classification": "D; not verified anonymous",
                "location": ".apprentice/feedback/aggregates/",
                "count": len(self.list_aggregates()),
                "transmitted_automatically": False,
                "external_transmission_available": False,
            },
            "local_aggregate_export_log": {
                "classification": "B; destination paths may reveal local account names",
                "location": ".apprentice/feedback/aggregate-exports/",
                "count": (
                    len(list(self.aggregate_exports.glob("*.json")))
                    if self.aggregate_exports.exists()
                    else 0
                ),
                "transmitted_automatically": False,
            },
            "local_content_proposals": {
                "classification": "D until reviewed; user-approved export only",
                "location": ".apprentice/feedback/proposals/",
                "count": len(self.list_proposals()),
                "transmitted_automatically": False,
                "external_transmission_available": False,
            },
            "migration_backups": {
                "stored": safe_child(self.environment.control, "backups").exists(),
                "classification": "C",
                "location": ".apprentice/backups/",
                "contents": "originals of records changed by `records migrate`",
                "deleted_automatically": False,
                "read_by_feedback": False,
                "transmitted_by_feedback": False,
            },
            "privacy_settings": {
                "classification": "B",
                "location": ".apprentice/privacy/settings.json",
                "telemetry_enabled": self.settings()["telemetry_enabled"],
            },
            "external_submissions": {
                "classification": "D; public reference may identify a submitter",
                "records": external_submissions,
                "recallable_by_open_apprentice": False,
            },
            "local_operational_logs": {
                "classification": "B",
                "location": ".apprentice/logs/apprentice.log",
                "retention": "up to four rotated files; 1 MB per file",
            },
            "external_destinations": [],
        }

    def clear_aggregates(self, *, confirmed: bool) -> int:
        if not confirmed:
            raise InvalidInputError(
                "Clearing aggregate feedback requires confirmation."
            )
        with mutation_lock(self.lock_path):
            events = self.list_aggregates()
            for event in events:
                self._aggregate_path(event.aggregate_id).unlink()
        return len(events)

    def _ensure_no_duplicate_scope(self, candidate: AggregateEvent) -> None:
        candidate_scope = self._aggregate_scope(candidate)
        if any(
            self._aggregate_scope(existing) == candidate_scope
            for existing in self.list_aggregates()
        ):
            raise InvalidInputError(
                "An aggregate already exists for this fixed event scope and ISO week; "
                "overlapping or repeated queries are not accepted."
            )

    @staticmethod
    def _aggregate_scope(event: AggregateEvent) -> tuple[object, ...]:
        return (
            event.event_type,
            event.content_id,
            event.time_window,
        )

    def _save_report(self, report: FeedbackReport) -> None:
        validate_document(report.to_dict(), "feedback_report")
        with mutation_lock(self.lock_path):
            atomic_write(
                self._report_path(report.feedback_id),
                json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
            )

    def _save_proposal(self, proposal: ContentProposal) -> None:
        validate_document(proposal.to_dict(), "content_proposal")
        with mutation_lock(self.lock_path):
            atomic_write(
                self._proposal_path(proposal.proposal_id),
                json.dumps(proposal.to_dict(), indent=2, ensure_ascii=False) + "\n",
            )

    def _write_settings(self, settings: dict[str, Any]) -> None:
        validate_settings_document(settings)
        atomic_write(
            self.settings_path,
            json.dumps(settings, indent=2, ensure_ascii=False) + "\n",
        )

    @staticmethod
    def _transition(
        report: FeedbackReport,
        status: FeedbackStatus,
        *,
        destination: str | None = None,
        external_reference: str | None = None,
    ) -> FeedbackReport:
        now = utc_now()
        history = (
            *report.history,
            {"status": status.value, "occurred_at": now},
        )
        return replace(
            report,
            status=status,
            updated_at=now,
            history=history,
            destination=destination,
            external_reference=external_reference,
        )

    @staticmethod
    def _transition_proposal(
        proposal: ContentProposal, status: FeedbackStatus
    ) -> ContentProposal:
        now = utc_now()
        return replace(
            proposal,
            status=status,
            updated_at=now,
            history=(
                *proposal.history,
                {"status": status.value, "occurred_at": now},
            ),
        )

    def _report_path(self, feedback_id: str) -> Path:
        if not _UUID.fullmatch(feedback_id):
            raise InvalidInputError("Feedback ID must be a UUID.")
        return safe_child(self.reports, f"{feedback_id}.json")

    def _aggregate_path(self, aggregate_id: str) -> Path:
        if not _UUID.fullmatch(aggregate_id):
            raise InvalidInputError("Aggregate ID must be a UUID.")
        return safe_child(self.aggregates, f"{aggregate_id}.json")

    def _proposal_path(self, proposal_id: str) -> Path:
        if not _UUID.fullmatch(proposal_id):
            raise InvalidInputError("Proposal ID must be a UUID.")
        return safe_child(self.proposals, f"{proposal_id}.json")

    @staticmethod
    def _read_json(path: Path, label: str) -> dict[str, Any]:
        if path.is_symlink():
            raise ConfigurationError(f"Refusing to read symbolic-link {label}.")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise InvalidInputError(f"No {label} exists at this ID.") from exc
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConfigurationError(f"Could not read {label}: {exc}") from exc
        if not isinstance(raw, dict):
            raise ConfigurationError(f"{label.capitalize()} must be a JSON object.")
        return raw
