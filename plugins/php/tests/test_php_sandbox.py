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
from collections.abc import Iterator
from pathlib import Path

import pytest

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.providers.process import ProcessRequest, SubprocessExecutor
from open_apprentice.sandbox import ContainerSandbox, SandboxRun, detect_runtime
from open_apprentice.sandbox.runner import LABEL_KEY
from open_apprentice_php.adapter import PHP_SANDBOX_IMAGES, PhpLanguageAdapter

pytestmark = pytest.mark.sandbox

ADAPTER = PhpLanguageAdapter()
IMAGE = PHP_SANDBOX_IMAGES[0]
REQUIRED = {
    item.strip()
    for item in os.environ.get("OPEN_APPRENTICE_REQUIRE_SANDBOX", "").split(",")
    if item.strip()
}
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


def _unavailable(name: str, reason: str) -> None:
    if name in REQUIRED:
        pytest.fail(f"{name} is required for the PHP sandbox tests: {reason}")
    pytest.skip(f"{name}: {reason}")


def _control(executable: str, *arguments: str, timeout: int = 600) -> str:
    result = SubprocessExecutor().run(
        ProcessRequest(
            executable=executable,
            arguments=arguments,
            working_directory=Path.cwd(),
            timeout_seconds=timeout,
            output_limit_bytes=1 << 20,
        )
    )
    assert result.exit_code == 0, result.standard_error
    return result.standard_output


@pytest.fixture(params=["docker", "podman"])
def sandbox(
    request: pytest.FixtureRequest, tmp_path: Path
) -> Iterator[ContainerSandbox]:
    name = request.param
    found = detect_runtime(
        which=lambda item: shutil.which(item) if item == name else None
    )
    if found.runtime is None:
        _unavailable(name, "; ".join(n for n in found.notes if n.startswith(name)))
    assert found.runtime is not None
    temp_root = Path(
        os.environ.get("OPEN_APPRENTICE_SANDBOX_TEMP", tmp_path / "copies")
    )
    temp_root.mkdir(parents=True, exist_ok=True)
    made = ContainerSandbox(found.runtime, temp_root=temp_root)
    if not made.image_present(IMAGE):
        _unavailable(name, f"the pinned image {IMAGE.label} is not present")
    before = set(temp_root.iterdir())
    yield made
    assert set(temp_root.iterdir()) == before
    listed = _control(
        found.runtime.executable,
        "ps",
        "--all",
        "--quiet",
        "--filter",
        f"label={LABEL_KEY}",
        timeout=30,
    )
    assert listed.strip() == ""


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
    _control(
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
