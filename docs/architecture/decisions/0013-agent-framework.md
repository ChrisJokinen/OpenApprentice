# ADR 0013: Provider-independent agent framework

## Status

Accepted for the Section 6 implementation. This decision does not approve
educational agents, provider tool execution, a sandbox guarantee, or new
provider-invoking CLI commands.

Amended by the maintainer on 2026-12-11 (Q-034 to Q-036): the CLI may run
agents and workflows with the selected provider. See
[CLI execution](#cli-execution).

## Context

The repository has a typed Section 5 `ProviderAdapter` contract and an
existing provider CLI boundary that does not invoke providers. The framework
needs canonical agent contracts, local execution metadata, bounded sequential
orchestration, controlled handoffs, output validation, and human approvals
without duplicating provider abstractions or claiming sandbox security.

## Options considered

1. Add a provider-independent YAML registry/runtime and call existing provider
   adapters with the least-privilege prompt-only profile.
2. Defer the framework until a separate execution sandbox and CLI redesign
   exist.
3. Implement agent definitions in each provider's native format and let
   providers manage their own handoffs and permissions.

## Decision

- Keep the four infrastructure demonstration agents as versioned YAML package
  resources in one canonical directory; keep the sequential workflow in its
  own packaged directory. Validate both through packaged JSON Schemas.
- Reject duplicate agent IDs, including attempts by optional definition
  directories to replace built-ins. Validate handoff targets and reject
  static delegation cycles.
- Use typed request/result contracts and invoke only the existing
  `ProviderAdapter` interface. Require text interaction and provider
  permission controls, always request `prompt_only`, and do not silently
  switch providers.
- Implement only `read_context` and `delegate_agents` as agent permissions.
  Keep file access, file modification, command execution, external network
  retrieval, and student-record access unavailable.
- Use sequential workflows with explicit input mappings and stop-on-failure
  behavior. Require a separate, expiring, single-use approval for every
  delegated handoff. Bound execution depth, invocations, duration, context,
  and provider output; disable automatic retries.
- Persist versioned local status/approval metadata, but not prompts, inputs,
  source code, or full provider responses.
- Add CLI inspection, validation, and history commands only. Do not add a
  provider-invoking `agent run` command while the current CLI specification
  excludes live provider invocation. (Superseded by the 2026-12-11
  amendment; see [CLI execution](#cli-execution).)

## Consequences

- The framework remains provider-independent and can use existing provider
  capability reports without inventing support for structured-output
  features.
- Providers receive caller-supplied task/context when explicitly invoked;
  provider data handling remains subject to each provider's terms.
- Prompt-only adapter permissions and orchestration authorization are not an
  operating-system sandbox and do not guarantee prompt-injection resistance.
- CLI execution and human approval UX remain unavailable until the CLI
  specification is explicitly revised.
- Educational roles and learning behavior remain outside this section.

## Human approval

The Section 6 requester explicitly authorized the framework implementation.
Provider tool execution, sandbox claims, educational assessment, and CLI
provider invocation remain outside this approval.

## CLI execution

Amendment of 2026-12-11, decided by the maintainer in Q-034 to Q-036 for
WORK-005 (FEATURE-022).

- `agent run` and `workflow run` invoke the selected provider, or the one
  named with `--provider`, through the same runtime and orchestration engine
  as Python callers; nothing about permissions, prompt-only invocation, or
  limits changes.
- Before any request the CLI shows the provider, the agent or agents, and the
  bytes of task, input, and context to be sent, and asks. `--yes` skips this
  for scripts. Without a terminal and without `--yes` the command refuses.
- A handoff or workflow step that needs approval is shown in full (destination
  agent, purpose, task, inputs, context) and decided in the same process.
  `--yes` never approves one. Without a terminal it stays pending and the run
  stops. Records still hold no task, input, or context, so a pending approval
  cannot be resumed later; `agent approval reject` closes it.
- The validated output is printed as JSON and written to a file only when the
  learner names one with `--output`. Records stay metadata only.
- Context reaches a provider only from files the learner names with
  `--context-file`; no workspace is scanned.

