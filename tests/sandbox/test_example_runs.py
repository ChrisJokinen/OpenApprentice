"""The Go knowledge model's examples run in the pinned image (FEATURE-030 AC-3).

Every example becomes one package of a single Go module. Most are Example
functions whose `// Output:` comment go test checks. The examples for the go
command, gofmt, and go vet are files that a generated test runs that tool on,
and the go.mod example is a go.mod file that go list -m reads, each checking
the text their expected_behavior states. go test then runs the whole
module once in the sandbox.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from open_apprentice.assessment.models import VerificationStatus
from open_apprentice.knowledge.models import KnowledgeExample
from open_apprentice.knowledge.store import JsonKnowledgeStore
from open_apprentice.language_intelligence.go import GoLanguageAdapter
from open_apprentice.sandbox import SandboxLimits

pytestmark = pytest.mark.sandbox

MODULE = "openapprentice.example/knowledge"
# Tool examples: entity -> (Go test name, marker in expected_behavior).
TOOL_CHECKS = {
    "tool-go": ("TestGoRun", "Output:\n"),
    "tool-gofmt": ("TestGofmt", "Output:\n"),
    "tool-go-vet": ("TestGoVet", "reports: "),
    "tool-go-modules": ("TestGoMod", "Output:\n"),
}
# Compiling about 55 packages needs more than one learner run's limits.
LIMITS = SandboxLimits(
    cpus=2, wall_seconds=600, runner_timeout_seconds=540, tmpfs_bytes=1 << 30
)

_TOOL_TEST = """\
package toolcheck

import (
	"bytes"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func module(t *testing.T, file string) string {
	t.Helper()
	source, err := os.ReadFile(filepath.Join("testdata", file))
	if err != nil {
		t.Fatal(err)
	}
	dir := t.TempDir()
	files := map[string][]byte{
		"go.mod":  []byte("module example.com/tool\\n\\ngo 1.27\\n"),
		"main.go": source,
	}
	for name, data := range files {
		if err := os.WriteFile(filepath.Join(dir, name), data, 0o644); err != nil {
			t.Fatal(err)
		}
	}
	return dir
}

func run(dir, name string, args ...string) (string, string, error) {
	cmd := exec.Command(name, args...)
	cmd.Dir = dir
	var stdout, stderr bytes.Buffer
	cmd.Stdout, cmd.Stderr = &stdout, &stderr
	err := cmd.Run()
	return stdout.String(), stderr.String(), err
}

func TestGoRun(t *testing.T) {
	out, stderr, err := run(module(t, "tool-go.txt"), "go", "run", ".")
	if err != nil {
		t.Fatalf("go run: %v\\n%s", err, stderr)
	}
	if want := @tool-go@; strings.TrimSpace(out) != want {
		t.Fatalf("go run printed %q, want %q", out, want)
	}
}

func TestGofmt(t *testing.T) {
	goroot, _, err := run(".", "go", "env", "GOROOT")
	if err != nil {
		t.Fatal(err)
	}
	gofmt := filepath.Join(strings.TrimSpace(goroot), "bin", "gofmt")
	out, stderr, err := run(module(t, "tool-gofmt.txt"), gofmt, "main.go")
	if err != nil {
		t.Fatalf("gofmt: %v\\n%s", err, stderr)
	}
	if want := @tool-gofmt@; strings.TrimSpace(out) != want {
		t.Fatalf("gofmt printed %q, want %q", out, want)
	}
}

func TestGoVet(t *testing.T) {
	_, stderr, err := run(module(t, "tool-go-vet.txt"), "go", "vet", ".")
	if err == nil {
		t.Fatal("go vet reported nothing")
	}
	if want := @tool-go-vet@; !strings.Contains(stderr, want) {
		t.Fatalf("go vet printed %q, want it to contain %q", stderr, want)
	}
}

func TestGoMod(t *testing.T) {
	gomod, err := os.ReadFile(filepath.Join("testdata", "tool-go-modules.txt"))
	if err != nil {
		t.Fatal(err)
	}
	dir := t.TempDir()
	files := map[string][]byte{
		"go.mod":  gomod,
		"main.go": []byte("package main\\n\\nfunc main() {}\\n"),
	}
	for name, data := range files {
		if err := os.WriteFile(filepath.Join(dir, name), data, 0o644); err != nil {
			t.Fatal(err)
		}
	}
	out, stderr, err := run(dir, "go", "list", "-m", "-f", "{{.Path}} {{.GoVersion}}")
	if err != nil {
		t.Fatalf("go list: %v\\n%s", err, stderr)
	}
	if want := @tool-go-modules@; strings.TrimSpace(out) != want {
		t.Fatalf("go list printed %q, want %q", out, want)
	}
}
"""


def tool_expectation(example: KnowledgeExample) -> str:
    """The exact text a tool example's expected_behavior promises."""
    _, marker = TOOL_CHECKS[example.related_entity]
    before, found, after = example.expected_behavior.partition(marker)
    if not found or not after.strip():
        raise AssertionError(f"{example.example_id} states no {marker.strip()!r}")
    return after.strip()


def write_example_module(root: Path, examples: tuple[KnowledgeExample, ...]) -> None:
    """Write every example into one Go module under root."""
    (root / "go.mod").write_text(f"module {MODULE}\n\ngo 1.27\n", encoding="utf-8")
    expected: dict[str, str] = {}
    for example in examples:
        if example.related_entity in TOOL_CHECKS:
            data = root / "toolcheck" / "testdata"
            data.mkdir(parents=True, exist_ok=True)
            (data / f"{example.related_entity}.txt").write_text(
                example.code, encoding="utf-8"
            )
            # json.dumps gives a valid Go interpreted string literal here.
            expected[example.related_entity] = json.dumps(tool_expectation(example))
            continue
        package = root / example.related_entity
        package.mkdir()
        (package / "example_test.go").write_text(example.code, encoding="utf-8")
    source = _TOOL_TEST
    for entity, literal in expected.items():
        source = source.replace(f"@{entity}@", literal)
    (root / "toolcheck" / "tool_test.go").write_text(source, encoding="utf-8")


def test_every_example_passes_in_the_pinned_image(
    sandbox_factory,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    knowledge = JsonKnowledgeStore().get("go")
    project = tmp_path / "examples"
    project.mkdir()
    write_example_module(project, knowledge.examples)
    adapter = GoLanguageAdapter()
    plan = adapter.test_execution_plan("go1.27", project, LIMITS.runner_timeout_seconds)

    run = sandbox_factory(LIMITS).run(plan, project, adapter.summarize_test_output)

    assert run.status == VerificationStatus.PASSED, run.diagnostics
    assert run.toolchain_version == "go1.27.5"
    assert run.summary is not None
    packages = {
        f"{MODULE}/{item.related_entity}"
        for item in knowledge.examples
        if item.related_entity not in TOOL_CHECKS
    } | {f"{MODULE}/toolcheck"}
    assert packages <= set(run.summary.packages)
