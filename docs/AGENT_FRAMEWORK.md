# Agent Framework and Orchestration

## Status and boundaries

The agent framework provides canonical definitions, validated discovery,
provider-independent execution, sequential workflows, controlled delegation,
local execution metadata, and single-action approval records. It uses the
Section 5 `ProviderAdapter` contract and the existing provider configuration;
it does not add provider-specific commands, tools, or a second provider
registry.

The framework ships four infrastructure demonstration agents and two
educational agents, the Instructor and the Test Evaluator (FEATURE-023). The
educational agents are applied to learning records by
`open_apprentice.teaching`; see the
[Assignment](ASSIGNMENT_SPECIFICATION.md#ai-guidance-from-the-instructor) and
[Assessment](ASSESSMENT_SPECIFICATION.md#drafted-findings-from-the-test-evaluator)
specifications. The framework does not implement curriculum generation,
research retrieval, code grading, competency assessment, student profiling,
or learning analytics.
Provider permission flags are not a sandbox, and this framework does not
provide filesystem isolation, command execution, network-source retrieval,
student-record access, or file modification.

## Canonical definitions and schema

Packaged built-in agent definitions live only in
`src/open_apprentice/agent_definitions/`; the demonstration sequential
workflow lives in `src/open_apprentice/workflows/`. YAML definitions are
versioned with `schema_version: 1` and semantic `version`. The packaged JSON
Schemas in `src/open_apprentice/schemas/` are authoritative for agent
definitions, workflows, execution metadata, and approvals. Agent inputs and
outputs are themselves JSON Schema object contracts.

The four built-in IDs are `general_assistant`, `research_assistant`,
`review_assistant`, and `coordinator`. The Registry loads package definitions
and optionally accepts additional definition directories for tests or
controlled integrations. Duplicate IDs fail; an additional definition can
never replace a built-in. Invalid YAML, unsupported schema versions,
unsupported capability or permission declarations, unknown handoff targets,
static handoff cycles, and invalid workflow references fail before execution.
Version values are retained in the loaded definitions and execution results.

Definitions cannot grant permissions beyond the initial framework set:
`read_context` and `delegate_agents`. These are orchestration-level
authorizations, not operating-system isolation. Workspace read/write,
command execution, network access, student records, and provider-specific
tools are not implemented permissions. The runtime always invokes providers
with the `prompt_only` profile and fails if that profile or its permission
controls are not reported as supported.

## Execution contract and provider selection

`AgentExecutionRequest` specifies the agent ID, task, typed input values,
untrusted context entries, requested and caller-authorized permissions,
provider selection, timeout, workflow metadata, cancellation, and a unique
execution ID. The runtime validates agent inputs and the permission
intersection before invocation.

An explicit provider ID takes precedence over the configured default. There
is no automatic fallback. The selected adapter must be installed, expose a
compatible interface, report the required text and permission-control
capabilities, and support prompt-only invocation. Unknown authentication is
not treated as proof of authentication; the adapter may return an explicit
invocation failure. The runtime sends a provider-neutral prompt through
`ProviderAdapter.invoke`, in a temporary empty working directory. It does not
call provider CLIs directly.

All agent output is treated as untrusted. JSON is parsed and validated against
the definition's output schema; malformed or nonconforming output fails with
structured validation errors. Validation establishes format and contract
conformance only, not factual, educational, or domain correctness. The
runtime does not repair invalid output or retry provider failures.

Example setup for an explicit Python caller (the call to `execute` makes a
real provider request and may consume provider resources):

```python
from pathlib import Path

from open_apprentice.agents.models import (
    AgentExecutionRequest,
    AgentPermission,
)
from open_apprentice.agents.registry import AgentRegistry
from open_apprentice.agents.runtime import AgentRuntime
from open_apprentice.agents.storage import LocalExecutionStore
from open_apprentice.environment import LocalEnvironment
from open_apprentice.local import LocalServices
from open_apprentice.providers.registry import (
    ProviderRegistry,
    provider_configuration,
)

environment = LocalEnvironment(Path("./my-learning"))
services = LocalServices(environment)
providers_document = services.providers()
provider_id = providers_document["selected_provider"]
provider_configs = {
    item["id"]: provider_configuration(providers_document, item["id"])
    for item in providers_document["providers"]
}
runtime = AgentRuntime(
    AgentRegistry(),
    ProviderRegistry(),
    provider_configs,
    LocalExecutionStore(environment),
    default_provider_id=provider_id,
)
result = runtime.execute(
    AgentExecutionRequest(
        agent_id="general_assistant",
        task="Explain this supplied design note.",
        caller_permissions=frozenset({AgentPermission.READ_CONTEXT}),
    )
)
```

Agent instructions are separate from task/input/context data. Caller data,
supplied source content, previous agent outputs, workspace files, and future
retrieved documents are classified as untrusted and explicitly delimited in
the provider request. This is a prompt-level boundary, not a guarantee that a
model cannot be influenced by hostile content. The provider receives only the
task and context explicitly passed to the runtime; no workspace is scanned
automatically.

## Execution lifecycle and records

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Running: definitions, input, permissions, provider verified
    Requested --> Failed: validation or capability failure
    Requested --> PendingApproval: action needs approval
    PendingApproval --> Approved: exact action approved
    PendingApproval --> Rejected: denied or expired
    Approved --> Running: approval consumed once
    Running --> Completed: provider response and output contract valid
    Running --> Failed: provider or output failure
    Running --> TimedOut: timeout or orchestration limit
    Running --> Cancelled: cancellation requested
```

Statuses are assigned by the framework, not inferred from response text.
Execution records are written as versioned JSON under
`.apprentice/records/agent-executions/`; approval records are stored under
`.apprentice/records/agent-approvals/`. Each workflow step gets its own
execution record with workflow and step IDs, making partial completion
visible. Handoff and approval events refer to IDs and status only.

Records contain agent/provider IDs and versions, timestamps, status, duration,
validation failures, effective permissions, workflow references, and
handoff/approval metadata. They do not store full prompts, input/context,
source code, student information, or provider responses. Results remain
application data returned to the caller; callers are responsible for any
separate retention and must not confuse it with diagnostic history. No
telemetry or database service is introduced.

## Sequential workflows

Workflow definitions declare a JSON Schema for their initial inputs and use
ordered steps with explicit input mappings. The registry checks required agent
inputs, declared source fields, prior-step ordering, and compatible JSON types.
Mapping references are limited to `input.<field>` or a previous
`steps.<step_id>.output.<field>`; no expressions or executable code are
supported. A workflow step receives only mapped values. If a required step
fails, later steps do not run and the result includes completed step outputs
and the failed step. There is no parallel execution or automatic retry.

The `research_review` example maps the question and explicitly supplied
sources to Research Assistant, then maps the research JSON output to Review
Assistant. The second agent does not receive unrelated caller context. The
workflow reviews structure, not factual correctness.

```mermaid
flowchart LR
    I[Explicit question and sources] --> R[Research Assistant]
    R -->|validated structured findings| V{Step succeeded?}
    V -->|yes, mapped output only| A[Review Assistant]
    V -->|no| P[Partial workflow result]
    A --> O[Structured review and per-step records]
```

## Handoffs and approvals

The coordinator returns a validated plan; it does not dispatch work during
its own execution. `proposed_handoffs` converts the plan to explicit
`HandoffRequest` contracts. `dispatch_coordinator_plan` checks that the
source definition allows the target, the source execution completed, the
caller and source execution authorize delegation, the destination declares
requested capabilities and permissions, context is explicitly supplied and
untrusted, and depth/invocation/time limits remain available. The destination
receives only the handoff's task, mapped inputs, and context. It does not
inherit the source's full permissions. The destination's own output schema
remains authoritative; the handoff's expected-output description cannot
replace it.

Every delegated handoff requires a distinct approval, even when requested
by the coordinator. Approval records bind the source execution, action, and
SHA-256 digest of the proposed task/context/permissions, expire after 15
minutes by default, and can be consumed only once. Approval of one handoff
does not authorize another. Approval never escalates permissions.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant O as Orchestrator
    participant H as Human approval caller
    participant A as Destination agent
    C->>O: Validated handoff proposal
    O->>O: Check target, permissions, cycle and limits
    O-->>H: Pending approval for exact action
    H->>O: Approve or reject approval ID
    O->>O: Verify context digest and consume once
    O->>A: Minimal approved task and context
    A-->>O: Normalized, schema-validated result
    O-->>C: Recorded handoff status and result
```

`ApprovalStore.resolve` is the approval interface for an embedding local
application. `run_workflow`, `execute_handoff`, and `dispatch_coordinator_plan`
also accept an `approver` callback: it is given a `PendingAction` holding the
exact destination, purpose, task, inputs, and context, and its answer
resolves the approval before the action runs. The CLI uses it to ask in the
terminal (Q-035); it does not resume pending provider work in a later
process. There is no web approval interface. Embedding
applications must present the exact action and provide a human-controlled
decision; calling the API is not itself proof of human identity or consent.
An unapproved handoff remains pending and is never dispatched.

## Provider interaction

```mermaid
sequenceDiagram
    participant R as AgentRuntime
    participant D as Agent definition and schema
    participant P as ProviderAdapter
    participant C as Provider CLI
    R->>D: Resolve and validate definition, input, permissions
    R->>P: ProviderRequest (prompt_only, no arbitrary tools)
    P->>C: Documented non-interactive provider invocation
    C-->>P: Provider-specific response
    P-->>R: Normalized ProviderResponse
    R->>R: Parse JSON and validate declared output schema
    R-->>R: Persist metadata only; return validated result
```

Provider capability matching uses the adapter's actual discovery reports.
This layer requests text interaction and permission controls; it does not
assume Copilot and Claude have identical structured-output behavior. The
runtime validates JSON text locally even when an adapter does not provide a
native JSON mode. It never silently switches providers.

## Limits, failures, and privacy limitations

Safe defaults cap execution depth at 3, total invocations at 8, total
duration at 15 minutes, request context at 64 KiB, and each definition's
provider timeout at 120 seconds. Values are bounded in `ExecutionLimits`;
automatic retries are currently disabled. Cancellation is forwarded to the
provider adapter. Cycles, duplicate handoff IDs after dispatch, unsupported
capabilities, permission escalation, malformed inputs/output, timeout,
cancellation, provider failure, and exceeded context/workflow limits produce
explicit failures. Partial workflows never claim success.

The framework enforces authorization at the orchestration boundary and
selects prompt-only provider permissions. It does not sandbox provider
processes, provide OS-level filesystem isolation, validate the provider's
internal enforcement, guarantee prompt-injection resistance, or verify
factual claims. Provider invocation transmits the explicitly supplied task
and context according to the provider's own service and privacy terms.
Approval/record files use the repository's existing owner-only and atomic
local-write helpers where supported; platform filesystem guarantees remain
platform-dependent.

## CLI boundary

`agent list`, `agent show`, `agent validate`, `agent history`,
`workflow list`, `workflow validate`, and `agent approval list|show|reject`
inspect local definitions or records and never call a provider.

`agent run` and `workflow run` call the selected provider through this
runtime (ADR 0013, amended 2026-12-11). They show what will be sent and ask
first, decide approvals inline, print the validated result as JSON, and keep
only the usual metadata records. See the
[CLI specification](CLI_SPECIFICATION.md#agent-definitions-and-orchestration)
for the options.

## Adding an agent

1. Add one versioned YAML definition under
   `src/open_apprentice/agent_definitions/`, with a stable snake_case ID,
   responsibility-specific instructions, input/output JSON Schemas,
   supported capabilities, minimum permissions, constraints, handoff targets,
   and bounded execution settings.
2. Keep provider commands, credentials, educational decisions, and private
   records out of the definition. Only use framework-supported permissions.
3. If adding a workflow, place its YAML under
   `src/open_apprentice/workflows/`; map each value explicitly and only from
   initial inputs or previous steps.
4. Add deterministic tests using a mocked `ProviderAdapter` for validation,
   permission boundaries, successful and failing output, and any handoff or
   workflow behavior.
5. Run `ruff`, `mypy`, `pytest`, and repository validation. Update this guide
   and the CLI specification if the supported interface changes.
