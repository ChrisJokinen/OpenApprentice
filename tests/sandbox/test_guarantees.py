# ruff: noqa: E501 - the Go probe sources below are kept readable as Go.
"""Sandbox guarantee tests against a real container runtime (FEATURE-021 AC-6).

SECURITY-007: no isolation claim is made until it is tested. These tests run
learner-shaped Go tests inside the pinned image and check each guarantee
from inside the container. They need a runtime and the pinned image
(`apprentice sandbox pull go`). Without them the tests are skipped, unless
OPEN_APPRENTICE_REQUIRE_SANDBOX names the runtimes that must be tested
(for example "docker,podman"), in which case a missing one fails.

OPEN_APPRENTICE_SANDBOX_TEMP sets where disposable copies are made, for a
runtime that cannot see the default temporary directory.
"""

from __future__ import annotations

import os
import shutil
import textwrap
from pathlib import Path

import pytest

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.language_intelligence.go import GoLanguageAdapter
from open_apprentice.providers.process import ProcessRequest, SubprocessExecutor
from open_apprentice.sandbox import (
    DEFAULT_LIMITS,
    ContainerSandbox,
    SandboxLimits,
    SandboxRun,
    detect_runtime,
)
from open_apprentice.sandbox.runner import LABEL_KEY

pytestmark = pytest.mark.sandbox

ADAPTER = GoLanguageAdapter()
REQUIRED = {
    item.strip()
    for item in os.environ.get("OPEN_APPRENTICE_REQUIRE_SANDBOX", "").split(",")
    if item.strip()
}
CANARY = "open-apprentice-canary-credential"


def _unavailable(name: str, reason: str) -> None:
    if name in REQUIRED:
        pytest.fail(f"{name} is required for the sandbox guarantee tests: {reason}")
    pytest.skip(f"{name}: {reason}")


@pytest.fixture(params=["docker", "podman"])
def sandbox_factory(request: pytest.FixtureRequest, tmp_path: Path):  # type: ignore[no-untyped-def]
    name = request.param
    found = detect_runtime(
        which=lambda item: shutil.which(item) if item == name else None
    )
    if found.runtime is None:
        _unavailable(name, "; ".join(n for n in found.notes if n.startswith(name)))
    runtime = found.runtime
    temp_root = Path(
        os.environ.get("OPEN_APPRENTICE_SANDBOX_TEMP", tmp_path / "copies")
    )
    temp_root.mkdir(parents=True, exist_ok=True)
    before = set(temp_root.iterdir())

    def make(limits: SandboxLimits = DEFAULT_LIMITS) -> ContainerSandbox:
        return ContainerSandbox(runtime, limits=limits, temp_root=temp_root)

    if not make().image_present(ADAPTER.sandbox_images()[0]):
        _unavailable(name, "the pinned golang image is not present")
    yield make
    # Cleanup is confirmed by every run; check nothing else was left behind.
    assert set(temp_root.iterdir()) == before
    listed = SubprocessExecutor().run(
        ProcessRequest(
            executable=runtime.executable,
            arguments=("ps", "--all", "--quiet", "--filter", f"label={LABEL_KEY}"),
            working_directory=Path.cwd(),
            timeout_seconds=30,
            output_limit_bytes=65_536,
        )
    )
    assert listed.exit_code == 0
    assert listed.standard_output.strip() == ""


def _project(tmp_path: Path, test_source: str) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    (project / "go.mod").write_text("module example.com/probe\n\ngo 1.27\n")
    (project / "probe_test.go").write_text(textwrap.dedent(test_source))
    (project / "original.txt").write_text("unchanged\n")
    return project


def _run(
    sandbox: ContainerSandbox, project: Path, *, timeout_seconds: int = 90
) -> SandboxRun:
    plan = ADAPTER.test_execution_plan("go1.27", project, timeout_seconds)
    return sandbox.run(plan, project, ADAPTER.summarize_test_output)


def test_isolation_holds_from_inside_the_container(
    sandbox_factory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    records = tmp_path / "private-records"
    records.mkdir()
    (records / "profile.json").write_text("{}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", CANARY)
    home = str(Path.home())
    project = _project(
        tmp_path,
        f"""
        package probe

        import (
            "net"
            "os"
            "strings"
            "testing"
            "time"
        )

        func TestNoNetwork(t *testing.T) {{
            for _, address := range []string{{"1.1.1.1:53", "8.8.8.8:443"}} {{
                conn, err := net.DialTimeout("tcp", address, 3*time.Second)
                if err == nil {{
                    conn.Close()
                    t.Fatalf("network reached %s", address)
                }}
            }}
            if _, err := net.LookupHost("proxy.golang.org"); err == nil {{
                t.Fatal("DNS resolved")
            }}
        }}

        func TestNoRecordsOrCredentials(t *testing.T) {{
            if os.Getenv("ANTHROPIC_API_KEY") != "" {{
                t.Fatal("credential variable visible")
            }}
            for _, value := range os.Environ() {{
                if strings.Contains(value, "{CANARY}") {{
                    t.Fatal("credential value visible")
                }}
            }}
            for _, path := range []string{{"{records}", "{home}"}} {{
                if _, err := os.Stat(path); err == nil {{
                    t.Fatalf("host path %s visible", path)
                }}
            }}
            mounts, err := os.ReadFile("/proc/self/mountinfo")
            if err != nil {{
                t.Fatal(err)
            }}
            // Check what each mount exposes: field 4 is the root of the mount
            // within its source filesystem, field 5 the mount point. The
            // runtime's own generated files for this container (/etc/passwd
            // and the like) are allowed: rootless Podman keeps them in its
            // per-container storage, which is under the home directory.
            runtimeFiles := map[string]bool{{
                "/etc/passwd": true, "/etc/group": true, "/etc/hosts": true,
                "/etc/hostname": true, "/etc/resolv.conf": true, "/run/.containerenv": true,
            }}
            for _, line := range strings.Split(string(mounts), "\\n") {{
                fields := strings.Fields(line)
                if len(fields) < 5 {{
                    continue
                }}
                if runtimeFiles[fields[4]] && strings.Contains(fields[3], "/overlay-containers/") && strings.Contains(fields[3], "/userdata/") {{
                    continue
                }}
                for _, forbidden := range []string{{"{records}", "{home}", "docker.sock", "podman.sock"}} {{
                    for _, exposed := range fields[3:5] {{
                        if strings.Contains(exposed, forbidden) {{
                            t.Fatalf("%s is mounted: %s", forbidden, line)
                        }}
                    }}
                }}
            }}
        }}

        func TestHardened(t *testing.T) {{
            if os.Getuid() == 0 {{
                t.Fatal("running as root")
            }}
            if err := os.WriteFile("/etc/probe", []byte("x"), 0o644); err == nil {{
                t.Fatal("root filesystem is writable")
            }}
            status, _ := os.ReadFile("/proc/self/status")
            for _, line := range strings.Split(string(status), "\\n") {{
                for _, field := range []string{{"CapEff:", "CapBnd:"}} {{
                    if strings.HasPrefix(line, field) && strings.TrimSpace(line[len(field):]) != "0000000000000000" {{
                        t.Fatalf("capabilities: %s", line)
                    }}
                }}
                if strings.HasPrefix(line, "NoNewPrivs:") && strings.TrimSpace(line[11:]) != "1" {{
                    t.Fatalf("no-new-privileges not set: %s", line)
                }}
            }}
        }}

        func TestCopyIsDisposable(t *testing.T) {{
            if err := os.WriteFile("original.txt", []byte("changed\\n"), 0o644); err != nil {{
                t.Fatal(err)
            }}
            if err := os.WriteFile("created.txt", []byte("new\\n"), 0o644); err != nil {{
                t.Fatal(err)
            }}
        }}
        """,
    )

    run = _run(sandbox_factory(), project)

    assert run.status == VerificationStatus.PASSED, run.diagnostics
    assert (project / "original.txt").read_text() == "unchanged\n"
    assert not (project / "created.txt").exists()
    assert run.isolation == "container"


def test_memory_limit_is_enforced(sandbox_factory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    project = _project(
        tmp_path,
        """
        package probe

        import "testing"

        func TestAllocate(t *testing.T) {
            blocks := make([][]byte, 0)
            for i := 0; i < 64; i++ {
                block := make([]byte, 32<<20)
                for j := range block {
                    block[j] = byte(j)
                }
                blocks = append(blocks, block)
            }
            t.Log(len(blocks))
        }
        """,
    )

    run = _run(sandbox_factory(SandboxLimits(memory_bytes=768 << 20)), project)

    assert run.status == VerificationStatus.RESOURCE_LIMITED, run.diagnostics
    assert run.resource_limited


def test_process_limit_is_enforced(sandbox_factory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    project = _project(
        tmp_path,
        """
        package probe

        import (
            "os/exec"
            "testing"
        )

        func TestSpawn(t *testing.T) {
            var started []*exec.Cmd
            defer func() {
                for _, cmd := range started {
                    cmd.Process.Kill()
                    cmd.Wait()
                }
            }()
            for i := 0; i < 400; i++ {
                cmd := exec.Command("sleep", "30")
                if err := cmd.Start(); err != nil {
                    t.Logf("refused after %d processes: %v", i, err)
                    return
                }
                started = append(started, cmd)
            }
            t.Fatal("started 400 processes; no process limit")
        }
        """,
    )

    run = _run(sandbox_factory(), project)

    assert run.status == VerificationStatus.PASSED, run.diagnostics


def test_wall_time_limit_stops_the_container(sandbox_factory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    project = _project(
        tmp_path,
        """
        package probe

        import (
            "testing"
            "time"
        )

        func TestHang(t *testing.T) {
            time.Sleep(10 * time.Minute)
        }
        """,
    )

    run = _run(sandbox_factory(SandboxLimits(wall_seconds=30)), project)

    assert run.status == VerificationStatus.TIMED_OUT
    assert run.timed_out
