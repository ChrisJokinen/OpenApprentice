"""The PHP knowledge examples print their stated output on PHP 8.5.14.

FEATURE-046 AC-4 and FEATURE-047 AC-4. Each example in content-packages/php is
written to its own file, one sandbox run executes all of them with the php CLI
in the pinned image, and each printed output must equal the example's
// Output: comment, including any diagnostic it states and no other.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from php_examples import examples_plan, summarize_examples, write_examples

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.knowledge.models import EntityKind, LanguageKnowledge
from open_apprentice.sandbox import ContainerSandbox, SandboxLimits

pytestmark = pytest.mark.sandbox

MODEL = (
    Path(__file__).resolve().parents[3]
    / "content-packages"
    / "php"
    / "knowledge"
    / "php.json"
)
# Library packages and tools are shown by their members' examples.
WITHOUT_EXAMPLES = {EntityKind.LIBRARY_PACKAGE, EntityKind.TOOLCHAIN}
# Ecosystem concepts (FEATURE-048) are cited from their documentation, not run.
ECOSYSTEM_CONCEPTS = ("concept-composer-", "concept-psr-")
# Security concepts (FEATURE-056) whose behavior needs an HTTP request, a
# server, or time, which a command-line run cannot show; the review record
# docs/reviews/php-security-knowledge-0.12.0.md gives each reason.
SECURITY_WITHOUT_EXAMPLES = {
    "concept-session-security",
    "concept-file-uploads",
    "concept-keeping-current",
    "concept-production-error-reporting",
    "concept-authentication-throttling",
}
# Xdebug step debugging (FEATURE-057) needs a debugging client, which a
# command-line run cannot be; the review record
# docs/reviews/php-debugging-knowledge-0.13.0.md says so.
DEBUGGING_WITHOUT_EXAMPLES = {"concept-xdebug-step-debugging"}
# Operations entities (FEATURE-059) checked by observation in the FPM test
# image, or, for preloading, needing OPcache enabled when PHP starts, which
# the example runner does not do; the review record
# docs/reviews/php-operations-knowledge-0.14.0.md gives each reason.
OPERATIONS_WITHOUT_EXAMPLES = {
    "concept-fpm-process-manager",
    "concept-fpm-status-page",
    "concept-fpm-slow-log",
    "concept-php-ini-production-files",
    "feature-opcache-preloading",
}
# Composer concepts (FEATURE-059) whose behavior an offline Composer run shows.
RUN_COMPOSER_CONCEPTS = {
    "concept-composer-production-install",
    "concept-composer-autoloader-optimization",
    "concept-composer-platform-check",
}
HERE = "plugins/php/tests/test_php_example_runs.py"
XDEBUG_RUNS = "plugins/php/tests/test_php_xdebug_runs.py"
FPM_RUNS = "plugins/php/tests/test_php_fpm_runs.py"
# About 120 short scripts run one after another in one container.
LIMITS = SandboxLimits(wall_seconds=300, runner_timeout_seconds=240)


def test_every_example_prints_its_output_in_the_pinned_image(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    knowledge = LanguageKnowledge.from_dict(json.loads(MODEL.read_text("utf-8")))
    # Xdebug examples run only in the Xdebug test image (FEATURE-057), and
    # FPM and pcntl examples only in the FPM test image (FEATURE-059).
    examples = [item for item in knowledge.examples if item.test_reference == HERE]
    assert all(item.test_reference not in (XDEBUG_RUNS, FPM_RUNS) for item in examples)
    xdebug_examples = {
        item.related_entity
        for item in knowledge.examples
        if item.test_reference == XDEBUG_RUNS
    }
    fpm_examples = {
        item.related_entity
        for item in knowledge.examples
        if item.test_reference == FPM_RUNS
    }
    with_examples = {
        entity.entity_id
        for entity in knowledge.entities
        if entity.kind not in WITHOUT_EXAMPLES
        and (
            not entity.entity_id.startswith(ECOSYSTEM_CONCEPTS)
            or entity.entity_id in RUN_COMPOSER_CONCEPTS
        )
        and entity.entity_id not in SECURITY_WITHOUT_EXAMPLES
        and entity.entity_id not in DEBUGGING_WITHOUT_EXAMPLES
        and entity.entity_id not in OPERATIONS_WITHOUT_EXAMPLES
        and entity.entity_id not in xdebug_examples
        and entity.entity_id not in fpm_examples
    }
    assert {example.related_entity for example in examples} == with_examples
    assert len(examples) == len(with_examples)
    assert len(examples) + len(xdebug_examples) + len(fpm_examples) == len(
        knowledge.examples
    )
    project = tmp_path / "project"
    expected = write_examples(project, examples)
    runner = ContainerSandbox(
        sandbox.runtime, limits=LIMITS, temp_root=sandbox.temp_root
    )

    run = runner.run(examples_plan(), project, summarize_examples(expected))

    assert run.status == VerificationStatus.PASSED, run.diagnostics
    assert run.toolchain_version == "PHP 8.5.14"
    assert run.summary is not None
    assert set(run.summary.packages) == with_examples
