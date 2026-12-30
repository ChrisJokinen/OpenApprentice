"""The PHP api entities' signatures match Reflection on PHP 8.5.14.

FEATURE-047 AC-3. One sandbox run renders every api entity's function or
class with Reflection in the pinned image; each must equal the entity's
recorded signature, and a member the image lacks fails.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from php_signatures import signature_plan, summarize_signatures, write_names

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.knowledge.models import EntityKind, LanguageKnowledge
from open_apprentice.sandbox import ContainerSandbox

pytestmark = pytest.mark.sandbox

MODEL = (
    Path(__file__).resolve().parents[3]
    / "content-packages"
    / "php"
    / "knowledge"
    / "php.json"
)

# Xdebug functions (FEATURE-057) exist only in the Xdebug test image;
# test_php_xdebug_runs.py checks their signatures there.
XDEBUG_APIS = "api-xdebug-"
# FastCGI and pcntl functions (FEATURE-059) exist only in the FPM test image;
# test_php_fpm_runs.py checks their signatures there.
FPM_ONLY_APIS = ("api-fastcgi-finish-request", "api-pcntl-")


def test_every_api_signature_matches_reflection_in_the_pinned_image(
    sandbox: ContainerSandbox, tmp_path: Path
) -> None:
    knowledge = LanguageKnowledge.from_dict(json.loads(MODEL.read_text("utf-8")))
    expected = {
        entity.name: entity.signature or ""
        for entity in knowledge.entities
        if entity.kind == EntityKind.API
        and not entity.entity_id.startswith(XDEBUG_APIS)
        and not entity.entity_id.startswith(FPM_ONLY_APIS)
    }
    assert expected, "the model has no api entities"
    project = tmp_path / "project"
    write_names(
        project,
        [
            ("function" if "(" in signature else "class", name)
            for name, signature in sorted(expected.items())
        ],
    )

    run = sandbox.run(signature_plan(), project, summarize_signatures(expected))

    assert run.status == VerificationStatus.PASSED, run.diagnostics
    assert run.toolchain_version == "PHP 8.5.14"
    assert run.summary is not None
    assert set(run.summary.packages) == set(expected)
