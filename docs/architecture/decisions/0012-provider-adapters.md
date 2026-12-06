# ADR 0012: Implement provider adapters without tool execution

## Status

Accepted for the Section 5 implementation requested on 2026-12-06. This
decision does not approve agent orchestration, a sandbox guarantee, or a CLI
provider test command.

## Context

The project has an explicit local provider registry and metadata-only
selection. Section 5 requires a provider-independent adapter contract,
Copilot CLI and Claude Code adapters, capability discovery, invocation,
provider configuration, and safe process management. The CLI specification
does not authorize live provider invocation or subscription-consuming tests.
The sandbox architecture and its guarantees remain unresolved.

## Options considered

1. Implement typed provider contracts and explicit in-tree adapters, preserving
   the existing CLI boundary.
2. Add provider execution to the CLI, including an invocation test command.
3. Enable provider shell/tool execution and rely on provider permission flags
   until the framework sandbox is implemented.

## Decision

- Add a typed provider contract, a small explicit registry, and separate
  Copilot CLI and Claude Code adapters under `open_apprentice.providers`.
- Keep provider settings in the existing versioned
  `.apprentice/providers/providers.yaml` registry. Add compatible optional
  fields and defaults without replacing existing user settings.
- Use documented non-interactive CLI invocation, argument-list process
  execution, bounded output, timeout, cancellation, and typed errors.
- Report installed executable, executable readiness, authentication status,
  operational status, and capabilities as separate fields. A version/help
  check is not evidence that a provider is authenticated or operational.
- Permit prompt-only and read-only profiles for both providers. Workspace-write
  is available only for Copilot CLI; Claude Code requests are rejected until
  workspace-scoped edit restrictions are verified. No profile enables command
  execution, and provider flags are not represented as a sandbox.
- Keep `provider list/show/select` as discovery and selection only. Do not add
  a live provider test command or silently consume subscription resources.
- Keep prompts, source code, student information, environment secrets, and
  responses out of logs. Do not persist provider credentials.
- Mark capabilities unknown when the installed CLI cannot verify the
  documented interface; do not infer provider authentication from executable
  presence.

## Consequences

- The Agent Framework can select an adapter, send a typed request, and receive
  a normalized result without importing vendor-specific code.
- The default permission profile is prompt-only. File access requires an
  explicit read-only or workspace-write profile; modification is available
  only for Copilot CLI with workspace-write. Tool execution is rejected.
- Copilot session continuation is not exposed through non-interactive prompt
  mode because its documented options are incompatible. Claude session
  continuation is exposed where its CLI version supports it.
- Authentication status for Copilot remains unknown because its CLI has no
  documented non-interactive status command. Claude status is checked only
  where its documented `auth status` command is available.
- Live integration tests remain optional and are not run by normal CI.

## Human approval

The requester explicitly authorized the Section 5 implementation. A future
change that enables command execution or claims sandbox isolation requires a
separate reviewed decision.
