"""Check the PHP api entities' signatures with Reflection (FEATURE-047).

One sandbox run executes a PHP script that renders the signature of every
named function or class with Reflection, in the form the knowledge model
records, and the summarizer compares each with the entity's signature.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from open_apprentice.errors import InvalidInputError
from open_apprentice.language_intelligence.contract import (
    TestExecutionPlan,
    TestOutcome,
    TestRunSummary,
)
from open_apprentice_php.adapter import PHP_SANDBOX_IMAGES

MARKER = "@@openapprentice-signature"
END = "@@openapprentice-signatures-end"
MISSING = "<missing>"

# Rendered forms: see the Global Constraints of FEATURE-047's plan and the
# review record. Followed by `$names = [...];` and the loop in write_names.
RENDERER = r"""<?php
// A string with control characters is written double-quoted with escapes,
// as the manual writes trim()'s default, so the output stays on one line.
function oa_escape(string $value): string
{
    $named = ["\n" => '\n', "\r" => '\r', "\t" => '\t', "\v" => '\v', "\f" => '\f',
        '"' => '\"', '\\' => '\\\\', '$' => '\$'];
    $out = '';
    foreach (str_split($value) as $char) {
        $code = ord($char);
        $out .= $named[$char] ?? ($code < 0x20 || $code === 0x7f
            ? sprintf('\x%02x', $code)
            : $char);
    }
    return $out;
}

function oa_value(mixed $value): string
{
    return match (true) {
        $value === null => 'null',
        $value === true => 'true',
        $value === false => 'false',
        $value === [] => '[]',
        is_string($value) && preg_match('/[\x00-\x1f\x7f]/', $value) === 1
            => '"' . oa_escape($value) . '"',
        is_string($value) => "'" . addcslashes($value, "'\\") . "'",
        default => var_export($value, true),
    };
}

function oa_parameters(ReflectionFunctionAbstract $function): string
{
    $out = [];
    foreach ($function->getParameters() as $parameter) {
        $type = $parameter->getType();
        $text = $type === null ? '' : $type . ' ';
        $text .= ($parameter->isPassedByReference() ? '&' : '')
            . ($parameter->isVariadic() ? '...' : '')
            . '$' . $parameter->getName();
        if ($parameter->isDefaultValueAvailable()) {
            $text .= ' = ' . ($parameter->isDefaultValueConstant()
                ? $parameter->getDefaultValueConstantName()
                : oa_value($parameter->getDefaultValue()));
        }
        $out[] = $text;
    }
    return implode(', ', $out);
}

function oa_function(string $name): string
{
    if (!function_exists($name)) {
        return '<missing>';
    }
    $function = new ReflectionFunction($name);
    $return = $function->getReturnType();
    return $name . '(' . oa_parameters($function) . ')'
        . ($return === null ? '' : ': ' . $return);
}

function oa_class(string $name): string
{
    if (!class_exists($name) && !interface_exists($name)) {
        return '<missing>';
    }
    $class = new ReflectionClass($name);
    if ($class->isInterface()) {
        $text = 'interface ' . $class->getName();
        $keyword = ' extends ';
    } else {
        $text = ($class->isFinal() ? 'final ' : '')
            . ($class->isAbstract() ? 'abstract ' : '')
            . ($class->isReadOnly() ? 'readonly ' : '')
            . 'class ' . $class->getName();
        $parent = $class->getParentClass();
        if ($parent !== false) {
            $text .= ' extends ' . $parent->getName();
        }
        $keyword = ' implements ';
    }
    $interfaces = $class->getInterfaceNames();
    if ($interfaces !== []) {
        $text .= $keyword . implode(', ', $interfaces);
    }
    return $text;
}
"""

_LOOP = f"""
foreach ($names as [$kind, $name]) {{
    $signature = $kind === 'class' ? oa_class($name) : oa_function($name);
    echo '{MARKER} ', $name, "\\t", $signature, "\\n";
}}
echo '{END}', "\\n";
"""


def _literal(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def write_names(root: Path, names: Iterable[tuple[str, str]]) -> None:
    """Write root/signatures.php rendering each (kind, name) pair."""
    items = ",\n".join(
        f"    [{_literal(kind)}, {_literal(name)}]" for kind, name in names
    )
    root.mkdir(parents=True, exist_ok=True)
    (root / "signatures.php").write_text(
        f"{RENDERER}\n$names = [\n{items},\n];\n{_LOOP}", encoding="utf-8"
    )


def parse_signatures(output: str) -> dict[str, str]:
    """Each name's rendered signature, from the renderer's output."""
    signatures: dict[str, str] = {}
    ended = False
    for line in output.splitlines():
        if not line.strip():
            continue
        if ended:
            raise InvalidInputError(f"output after the end line: {line!r}")
        if line == END:
            ended = True
            continue
        prefix, _, rest = line.partition(" ")
        name, tab, signature = rest.partition("\t")
        if prefix != MARKER or not tab or not name:
            raise InvalidInputError(f"unexpected renderer output: {line!r}")
        signatures[name] = signature
    if not ended:
        raise InvalidInputError("the renderer did not finish")
    return signatures


def summarize_signatures(
    expected: Mapping[str, str],
) -> Callable[[str], TestRunSummary]:
    """A summarizer comparing each rendered signature with the expected one."""

    def summarize(output: str) -> TestRunSummary:
        try:
            rendered = parse_signatures(output)
        except InvalidInputError as error:
            return TestRunSummary(
                status=TestOutcome.FAILED,
                exit_status=None,
                timed_out=False,
                packages=(),
                failed_tests=tuple(sorted(expected)),
                occurred_at=None,
                diagnostics=f"{error}\n{output}",
            )
        failed: list[str] = []
        notes: list[str] = []
        for name in sorted(expected):
            got = rendered.get(name, MISSING)
            if got != expected[name]:
                failed.append(name)
                notes.append(f"{name}: want {expected[name]}, got {got}")
        return TestRunSummary(
            status=TestOutcome.FAILED if failed else TestOutcome.PASSED,
            exit_status=None,
            timed_out=False,
            packages=tuple(sorted(rendered)),
            failed_tests=tuple(failed),
            occurred_at=None,
            diagnostics="\n".join(notes),
        )

    return summarize


def signature_plan() -> TestExecutionPlan:
    """Run the written signatures.php with the php CLI in the pinned image."""
    return TestExecutionPlan(
        method="php signatures",
        image=PHP_SANDBOX_IMAGES[0],
        test_command=(
            "sh",
            "-c",
            "php -d display_errors=1 -d error_reporting=-1 signatures.php",
        ),
        test_environment={"HOME": "/tmp"},
    )
