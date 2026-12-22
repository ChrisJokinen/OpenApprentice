"""The PHP knowledge examples print their stated output on PHP 8.5.14.

FEATURE-046 AC-4. Each example in content-packages/php is written to its own
file, one sandbox run executes all of them with the php CLI in the pinned
image, and each printed output must equal the example's // Output: comment,
including any diagnostic it states and no other.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from php_examples import examples_plan, summarize_examples, write_examples

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.knowledge.models import LanguageKnowledge
from open_apprentice.sandbox import ContainerSandbox, SandboxLimits

pytestmark = pytest.mark.sandbox

MODEL = (
    Path(__file__).resolve().parents[3]
    / "content-packages"
    / "php"
    / "knowledge"
    / "php.json"
)
EXAMPLE_COUNT = 65
# About 65 short scripts run one after another in one container.
LIMITS = SandboxLimits(wall_seconds=300, runner_timeout_seconds=240)


def test_every_example_prints_its_output_in_the_pinned_image(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    knowledge = LanguageKnowledge.from_dict(json.loads(MODEL.read_text("utf-8")))
    assert len(knowledge.examples) == EXAMPLE_COUNT
    project = tmp_path / "project"
    expected = write_examples(project, knowledge.examples)
    runner = ContainerSandbox(
        sandbox.runtime, limits=LIMITS, temp_root=sandbox.temp_root
    )

    run = runner.run(examples_plan(), project, summarize_examples(expected))

    assert run.status == VerificationStatus.PASSED, run.diagnostics
    assert run.toolchain_version == "PHP 8.5.14"
    assert run.summary is not None
    assert set(run.summary.packages) == {
        example.related_entity for example in knowledge.examples
    }
