# Project compatibility analysis

## Implementation status

Section 10 does not implement project-context compatibility analysis. The
existing Go Language Intelligence adapter can inspect selected project
metadata declaratively and avoids executing project scripts, but it does not
statically map source uses of language entities to version changes or check
dependency compatibility. Section 10 does not describe that discovery as a
compatibility analyzer.

Migration plans therefore mark project-specific compatibility as unverified.
They can identify potentially relevant knowledge changes and linked
curriculum objectives, but cannot claim a project will build or behave
correctly on a target version.

The package exposes `ProjectCompatibilityAnalyzer` and typed request/report/
finding contracts for future language-specific adapters. The registered
`UnsupportedProjectCompatibilityAnalyzer` returns an explicit unsupported
report without reading the supplied path. No operational Go analyzer or CLI
command is registered.

## Safety boundary

No Section 10 command reads arbitrary project source, runs project scripts,
installs/upgrades dependencies, modifies files, invokes AI with source code,
or upgrades a toolchain. There is no project-analysis command until a
language-specific deterministic analyzer and safe inspection capabilities are
implemented and tested. The unsupported adapter is a declared limitation,
not a positive compatibility result.

Future analysis must distinguish observed source/configuration facts from
inferred risk, preserve scan coverage and limitations, require explicit
authorization before any provider receives source, and remain read-only by
default.
