"""Run an assessment's verification requirement and record it (FEATURE-021).

Language-neutral: the assessment's language adapter supplies the test plan
and output summary (Q-030); the sandbox runs it (ADR 0005). The learner's
opt-in unisolated run is allowed only when no container runtime is usable,
and only for the learner's own project.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from open_apprentice.assessment.models import (
    EvidenceKind,
    EvidenceReliability,
    VerificationResult,
)
from open_apprentice.assessment.recording import (
    evidence_records,
    sandbox_verification,
    test_result_requirement,
    verification_requirement,
    version_covered,
)
from open_apprentice.assessment.store import LocalAssessmentStore
from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.contract import (
    AdapterCapability,
    LanguageAdapter,
    TestExecutionAdapter,
)
from open_apprentice.language_intelligence.registry import LanguageAdapterRegistry
from open_apprentice.providers.process import (
    ProcessExecutor,
    ProcessRequest,
    SubprocessExecutor,
)
from open_apprentice.sandbox.runner import (
    DEFAULT_LIMITS,
    ContainerSandbox,
    HostRunner,
    SandboxLimits,
    SandboxRun,
)
from open_apprentice.sandbox.runtime import RuntimeDetection


@dataclass(frozen=True)
class VerificationRun:
    result: VerificationResult
    run: SandboxRun


def run_verification(
    store: LocalAssessmentStore,
    instance_id: str,
    requirement_id: str,
    project: Path,
    *,
    registry: LanguageAdapterRegistry,
    detection: RuntimeDetection,
    evidence_requirement_id: str | None = None,
    unisolated: bool = False,
    executor: ProcessExecutor | None = None,
    limits: SandboxLimits = DEFAULT_LIMITS,
    temp_root: Path | None = None,
) -> VerificationRun:
    instance = store.get_instance(instance_id)
    assessment = store.get_assessment_for_instance(instance_id)
    requirement = verification_requirement(assessment, requirement_id)
    if assessment.language_id is None:
        raise InvalidInputError(
            f"Assessment {assessment.assessment_id!r} names no language, so there "
            "is no test runner for it."
        )
    adapter = registry.require(
        assessment.language_id, AdapterCapability.TEST_EXECUTION, "test execution"
    )
    tester = cast(TestExecutionAdapter, adapter)
    language_version = instance.language_version or next(
        iter(assessment.language_versions), None
    )
    if language_version is None:
        raise InvalidInputError(
            "The attempt and the assessment name no language version to test with."
        )
    project = project.resolve()
    control = store.environment.control.resolve()
    if project == control or project.is_relative_to(control):
        raise InvalidInputError(
            "The project cannot be inside the .apprentice directory, which holds "
            "private records."
        )
    plan = tester.test_execution_plan(
        language_version, project, limits.runner_timeout_seconds
    )
    if plan.method != requirement.method:
        raise InvalidInputError(
            f"Requirement {requirement.requirement_id!r} uses {requirement.method!r}; "
            f"the {adapter.display_name} adapter runs {plan.method!r}."
        )
    test_requirement = test_result_requirement(assessment, evidence_requirement_id)
    executor = executor or SubprocessExecutor()
    if unisolated:
        if detection.runtime is not None:
            raise InvalidInputError(
                f"{detection.runtime.describe()} is usable, so the tests run in the "
                "sandbox; --unisolated is only for machines without a container "
                "runtime."
            )
        toolchain_version = _host_toolchain_version(
            adapter, executor, plan.host_environment
        )
        if not version_covered(toolchain_version, assessment.language_versions):
            raise InvalidInputError(
                f"This machine has {toolchain_version}; the assessment covers "
                f"{', '.join(assessment.language_versions)}."
            )
        run = HostRunner(executor, limits, temp_root=temp_root).run(
            plan,
            project,
            tester.summarize_test_output,
            toolchain_version=toolchain_version,
        )
        verifier_id = "apprentice, unisolated host run at the learner's request"
    else:
        runtime = detection.runtime
        if runtime is None:
            reasons = " ".join(detection.notes)
            raise InvalidInputError(
                f"No usable container runtime. {reasons} Install Podman or Docker, "
                "or run your own code without isolation with --unisolated; that "
                "run is recorded as isolation none."
            )
        sandbox = ContainerSandbox(runtime, executor, limits, temp_root=temp_root)
        run = sandbox.run(plan, project, tester.summarize_test_output)
        verifier_id = f"apprentice sandbox ({runtime.name})"
    first_line = run.diagnostics.splitlines()[0] if run.diagnostics else ""
    records = evidence_records(
        assessment,
        instance,
        test_requirement,
        kind=EvidenceKind.TEST_RESULT,
        reference=str(project),
        observation=f"{plan.method} run by apprentice ({run.isolation} isolation): "
        f"{run.status.value}. {first_line}".strip(),
        assistance=None,
        reliability=EvidenceReliability.DETERMINISTIC_MACHINE,
        verifier=verifier_id,
        verification_method=plan.method,
        limitations=run.limitations,
    )
    packages = run.summary.packages if run.summary else ()
    result = sandbox_verification(
        instance,
        requirement,
        run,
        verifier_id=verifier_id,
        toolchain=plan.method,
        input_references=(str(project), *packages),
        evidence_ids=tuple(item.evidence_id for item in records),
    )
    store.add_evidence_records(instance_id, records)
    store.record_verification(instance_id, result)
    return VerificationRun(result, run)


def _host_toolchain_version(
    adapter: LanguageAdapter,
    executor: ProcessExecutor,
    environment: Mapping[str, str],
) -> str:
    """The version the host run will use: probed with the run's environment."""
    probe = adapter.probe
    result = executor.run(
        ProcessRequest(
            executable=probe.executable,
            arguments=probe.version_arguments,
            working_directory=Path.cwd(),
            timeout_seconds=20,
            output_limit_bytes=65_536,
            environment=dict(environment),
        )
    )
    match = re.search(probe.version_pattern, result.standard_output)
    if result.exit_code != 0 or match is None:
        raise InvalidInputError(
            f"Could not read the {adapter.display_name} version on this machine with "
            f"`{probe.executable} {' '.join(probe.version_arguments)}`."
        )
    return match.group(0)
