"""`assessment` commands, including Test Evaluator drafts (FEATURE-023)."""

from __future__ import annotations

import argparse
import json
import platform
import re
from pathlib import Path
from typing import cast
from uuid import uuid4

from open_apprentice.agents import console as agent_console
from open_apprentice.agents.models import (
    AgentExecutionRequest,
    ExecutionStatus,
)
from open_apprentice.agents.registry import AgentRegistry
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
from open_apprentice.cli._common import (
    CommandFactory,
    add_common_options,
    add_consent_options,
    confirm,
)
from open_apprentice.cli.agents import AgentSession
from open_apprentice.competency import (
    LocalCompetencyStore,
)
from open_apprentice.competency.models import (
    AssistanceLevel,
)
from open_apprentice.environment import (
    LocalEnvironment,
    utc_now,
    validate_document,
)
from open_apprentice.errors import (
    ConfigurationError,
    ExternalCommandError,
    InvalidInputError,
)
from open_apprentice.language_intelligence.registry import language_registry
from open_apprentice.local import (
    LocalServices,
)
from open_apprentice.sandbox import detect_runtime
from open_apprentice.teaching.test_evaluator import (
    INTERPRETER_PREFIX,
    TEST_EVALUATOR_ID,
    draft_findings,
    evaluator_inputs,
    require_evaluable,
)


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


def print_assessment_catalog(environment: LocalEnvironment | None = None) -> int:
    """List packaged definitions; needs no local environment (FEATURE-019 AC-1).

    With an initialized environment, definitions from installed content
    packages are listed too (ADR 0026).
    """
    shipped = bundled_assessments(environment)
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


def run_assessment(
    args: argparse.Namespace, environment: LocalEnvironment, interactive: bool
) -> int:
    store = LocalAssessmentStore(environment)
    action = args.assessment_command
    if action == "import" and (args.source is None) == (args.bundled is None):
        raise InvalidInputError(
            "Give either a file or --bundled ASSESSMENT_ID to import."
        )
    if action == "import" and args.bundled is not None:
        assessment = bundled_assessment(
            args.bundled, args.version, environment=environment
        )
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
        if not confirm(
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
        if not confirm(
            f"Delete assessment instance {args.instance_id}?",
            yes=args.yes,
            interactive=interactive,
        ):
            raise InvalidInputError("Assessment deletion was not confirmed.")
        store.delete_instance(args.instance_id, confirmed=True)
        print(f"Deleted assessment instance {args.instance_id}.")
        return 0
    raise InvalidInputError(f"Unsupported assessment command {action!r}.")


def assessment_evaluate(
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
    session = AgentSession(args, environment, services)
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


def add_assessment_parser(command: CommandFactory) -> None:
    assessment_parser = command(
        "assessment", "manage local assessment definitions and learner attempts"
    )
    assessment_commands = assessment_parser.add_subparsers(
        dest="assessment_command", required=True
    )
    assessment_list = assessment_commands.add_parser(
        "list", help="list local assessment definitions"
    )
    add_common_options(assessment_list)
    assessment_catalog = assessment_commands.add_parser(
        "catalog", help="list assessment definitions shipped with OpenApprentice"
    )
    add_common_options(assessment_catalog)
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
    add_common_options(assessment_import)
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
        add_common_options(leaf)
    assessment_start = assessment_commands.add_parser(
        "start", help="start an available assessment for the local learner"
    )
    assessment_start.add_argument("assessment_id")
    assessment_start.add_argument("--version", default="1.0.0")
    assessment_start.add_argument("--language-version")
    add_common_options(assessment_start)
    assessment_submit = assessment_commands.add_parser(
        "submit", help="record deliverable references and submit the current attempt"
    )
    assessment_submit.add_argument("instance_id")
    assessment_submit.add_argument(
        "--deliverable", action="append", required=True, metavar="NAME=REFERENCE"
    )
    add_common_options(assessment_submit)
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
    add_common_options(evidence_add)
    assessment_explain = assessment_commands.add_parser(
        "explain", help="record the learner's written explanation"
    )
    assessment_explain.add_argument("instance_id")
    assessment_explain.add_argument("--requirement", required=True)
    assessment_explain.add_argument("--text")
    assessment_explain.add_argument("--file", type=Path)
    add_common_options(assessment_explain)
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
    add_common_options(assistance_add)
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
    add_common_options(verification_add)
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
    add_common_options(verification_run)
    assessment_status = assessment_commands.add_parser(
        "status", help="show assessment instance states"
    )
    assessment_status.add_argument("instance_id", nargs="?")
    add_common_options(assessment_status)
    assessment_history = assessment_commands.add_parser(
        "history", help="show attempts and results, optionally filtered by assessment"
    )
    assessment_history.add_argument("assessment_id", nargs="?")
    add_common_options(assessment_history)
    assessment_results = assessment_commands.add_parser(
        "results", help="show criterion results, evidence, and limitations"
    )
    assessment_results.add_argument("instance_id")
    add_common_options(assessment_results)
    assessment_evaluate = assessment_commands.add_parser(
        "evaluate",
        help="have the AI Test Evaluator explain results and draft findings "
        "for human review (asks first)",
    )
    assessment_evaluate.add_argument("instance_id")
    add_consent_options(assessment_evaluate)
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
    add_common_options(assessment_review)
    assessment_retake = assessment_commands.add_parser(
        "retake", help="start a new attempt without replacing earlier results"
    )
    assessment_retake.add_argument("instance_id")
    add_common_options(assessment_retake)
    assessment_export = assessment_commands.add_parser(
        "export", help="export a local assessment instance without overwriting"
    )
    assessment_export.add_argument("instance_id")
    assessment_export.add_argument("destination", type=Path)
    add_common_options(assessment_export)
    assessment_delete = assessment_commands.add_parser(
        "delete", help="delete one local assessment instance"
    )
    assessment_delete.add_argument("instance_id")
    assessment_delete.add_argument("--yes", action="store_true")
    add_common_options(assessment_delete)
