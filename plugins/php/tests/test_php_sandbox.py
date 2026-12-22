"""PHPUnit runs in the real sandbox with the pinned composer image (FEATURE-044 AC-6).

Skipped without a runtime or the image, unless OPEN_APPRENTICE_REQUIRE_SANDBOX
names the runtime, in which case a missing one fails. Generating the lock
file and the prepare step download PHPUnit, so these tests need network.
"""

from __future__ import annotations

import json
import os
import shutil
import textwrap
from pathlib import Path

import pytest
from sandbox_support import IMAGE, control

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.sandbox import ContainerSandbox, SandboxRun
from open_apprentice_php.adapter import PhpLanguageAdapter

pytestmark = pytest.mark.sandbox

ADAPTER = PhpLanguageAdapter()
COMPOSER_JSON = {
    "name": "example/sandbox-probe",
    "require-dev": {"phpunit/phpunit": "^13"},
}
PHPUNIT_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<phpunit bootstrap="vendor/autoload.php">
  <testsuites>
    <testsuite name="probe"><directory>tests</directory></testsuite>
  </testsuites>
</phpunit>
"""


@pytest.fixture
def locked(sandbox: ContainerSandbox, tmp_path: Path) -> Path:
    """composer.json and a composer.lock resolved in the pinned image."""
    template = tmp_path / "template"
    template.mkdir()
    (template / "composer.json").write_text(json.dumps(COMPOSER_JSON))
    runtime = sandbox.runtime
    # As the runner does: rootless Podman maps the user only with keep-id.
    keep_id = (
        ("--userns", "keep-id") if runtime.name == "podman" and runtime.rootless else ()
    )
    control(
        runtime.executable,
        "run",
        "--rm",
        *keep_id,
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "--env",
        "HOME=/tmp",
        "--mount",
        f"type=bind,source={template},target=/app",
        "--workdir",
        "/app",
        IMAGE.pinned_reference,
        "composer",
        "update",
        "--no-install",
        "--no-scripts",
        "--no-plugins",
        "--no-interaction",
        "--quiet",
    )
    assert (template / "composer.lock").is_file()
    return template


def _project(template: Path, tmp_path: Path, test_body: str) -> Path:
    project = tmp_path / "project"
    shutil.copytree(template, project)
    (project / "phpunit.xml").write_text(PHPUNIT_XML)
    (project / "tests").mkdir()
    (project / "tests" / "ProbeTest.php").write_text(
        textwrap.dedent(
            """\
            <?php
            use PHPUnit\\Framework\\TestCase;
            final class ProbeTest extends TestCase {
            %s
            }
            """
        )
        % textwrap.indent(textwrap.dedent(test_body), "    ")
    )
    return project


def _run(sandbox: ContainerSandbox, project: Path) -> SandboxRun:
    plan = ADAPTER.test_execution_plan(IMAGE.toolchain_version, project, 90)
    return sandbox.run(plan, project, ADAPTER.summarize_test_output)


def test_passing_tests_pass_offline(
    sandbox: ContainerSandbox, locked: Path, tmp_path: Path
) -> None:
    project = _project(
        locked,
        tmp_path,
        """\
        public function testAdds(): void { $this->assertSame(2, 1 + 1); }
        public function testHasNoNetwork(): void {
            $this->assertFalse(@file_get_contents('https://repo.packagist.org/packages.json'));
        }
        """,
    )

    run = _run(sandbox, project)

    assert run.status == VerificationStatus.PASSED, run.diagnostics
    assert run.summary is not None and run.summary.packages == ("ProbeTest",)
    assert run.toolchain_version == IMAGE.toolchain_version
    assert not (project / "vendor").exists()


def test_failing_tests_are_failed_and_named(
    sandbox: ContainerSandbox, locked: Path, tmp_path: Path
) -> None:
    project = _project(
        locked,
        tmp_path,
        """\
        public function testPasses(): void { $this->assertTrue(true); }
        public function testFails(): void { $this->assertSame('a', 'b'); }
        """,
    )

    run = _run(sandbox, project)

    assert run.status == VerificationStatus.FAILED, run.diagnostics
    assert run.summary is not None
    assert run.summary.failed_tests == ("ProbeTest::testFails",)


def test_a_vendor_shipped_with_the_project_is_not_used(
    sandbox: ContainerSandbox, locked: Path, tmp_path: Path
) -> None:
    project = _project(
        locked,
        tmp_path,
        "public function testAdds(): void { $this->assertSame(2, 1 + 1); }\n",
    )
    (project / "vendor" / "bin").mkdir(parents=True)
    (project / "vendor" / "autoload.php").write_text(
        "<?php throw new RuntimeException('the project vendor was used');\n"
    )

    run = _run(sandbox, project)

    assert run.status == VerificationStatus.PASSED, run.diagnostics
    assert (project / "vendor" / "autoload.php").is_file()
