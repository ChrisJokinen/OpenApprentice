# AI Provider Adapters

OpenApprentice provider adapters isolate provider-specific CLI behavior behind
a typed contract. They discover providers, report evidence-backed capabilities,
validate requests, invoke the installed CLI, and normalize results. They do
not implement agents, learning policy, curriculum, assessment, orchestration,
or telemetry.

## Built-in providers and source references

| Provider ID | CLI | Official interface references |
| --- | --- | --- |
| `copilot` | GitHub Copilot CLI | [Programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference), [piped prompts](https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically), [tool permissions](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/allowing-tools) |
| `claude` | Claude Code | [CLI reference](https://code.claude.com/docs/en/cli-reference), [permissions](https://code.claude.com/docs/en/permissions), [authentication](https://code.claude.com/docs/en/authentication) |

The adapters use documented non-interactive input: Copilot accepts piped
prompts, and Claude Code `--print` reads stdin. Prompts are sent over stdin,
not placed in process arguments. Claude Code JSON mode returns a structured
result envelope and supports JSON Schema validation. Copilot emits JSONL, but
its stable assistant-response schema is not verified, so structured output is
reported as unsupported. Claude session continuation uses `--resume`; Copilot
session continuation is not available through its documented non-interactive
prompt mode.

## Discovery and health semantics

Discovery runs only read-only CLI checks. It reports separately:

- **Installed:** the configured executable resolves on the host.
- **Executable available:** version and help commands completed successfully.
- **Version compatible:** the CLI advertises the flags required by this adapter.
- **Authentication:** available, unavailable, or unknown. Unknown is never
  treated as authenticated.
- **Operational:** remains unknown until an actual invocation succeeds; a help
  check is not an operational test.
- **Capabilities:** supported, unsupported, unknown, or requiring
  configuration, with evidence, source URL, and limitations.

Copilot has no documented non-interactive authentication-status command, so
authentication remains unknown until a real invocation. Claude Code
authentication can be checked with `claude auth status` on versions that
document that command (v2.1.268 and later). The adapter reads only the command's
status result, never credential files or token values.

**Local verification at implementation time:** Copilot CLI 1.0.117 was
installed and its `--version`, `--help`, permission help, and login help were
inspected. Claude Code was not installed, so no local Claude version or help
output was available. Claude invocation and capability support are based on
the current official CLI documentation and are reported unknown until an
installed CLI confirms its required flags.

## Capability comparison

The table separates documented provider support from the current adapter
policy. A provider feature is not automatically enabled.

| Capability | Copilot CLI | Claude Code | Adapter behavior |
| --- | --- | --- | --- |
| Text interaction | Supported | Supported | Documented non-interactive invocation |
| Structured output | Unsupported (schema unverified) | Supported (JSON) | Claude JSON response is parsed and validated |
| File context | Requires configuration | Requires configuration | Read-only on Claude; read-only or workspace-write on Copilot |
| File modification | Requires configuration | Unsupported | Copilot workspace-write only; Claude workspace-write is rejected |
| Tool/command execution | Provider CLI supports tools | Provider CLI supports tools | Unsupported by OpenApprentice |
| Session continuation | Unsupported for prompt mode | Supported by `--resume` | Claude only, subject to CLI version |
| Non-interactive execution | Supported | Supported | Used by both adapters |
| Permission controls | Supported | Supported | Deny-by-default profiles; not a sandbox |
| Cancellation | Process-level | Process-level | Terminates the local CLI process where supported |
| Usage information | Optional CLI output | Not normalized | Not requested or logged |

Capabilities shown by `provider list` and `provider show` include whether the
local executable and its advertised interface were verified. A documented
feature can still be unknown when the CLI is not installed or does not expose
the expected help flags.

## Permission profiles and limitations

Each invocation must specify a permission profile, and the request cannot
exceed the configured provider profile:

- `prompt_only` (default): no filesystem, network, or command tools.
- `read_only`: provider file-reading tools only.
- `workspace_write`: file-reading and file-editing tools only where supported
  (Copilot CLI; Claude Code requests are rejected).
- `tool_execution`: recognized as a permission profile but rejected by
  validation and invocation.

The adapters do not enable shell, network, or MCP tools. Copilot workspace
write is enabled only with the explicit `workspace_write` profile. Claude Code
workspace-write requests are rejected because workspace-scoped edit
restrictions have not been verified. Provider CLI controls are not OS
isolation. Do not use them as a substitute for the separately designed and
verified sandbox.

## Configuration

Provider settings extend the existing
`.apprentice/providers/providers.yaml` registry; no second configuration
system is introduced. Existing schema-version-1 files without these optional
settings remain valid. New environments include defaults:

```yaml
schema_version: 1
selected_provider: null
default_timeout_seconds: 120
output_limit_bytes: 1048576
default_permission_profile: prompt_only
providers:
  - id: copilot
    name: GitHub Copilot CLI
    executable: copilot
    # Optional: executable_override: /absolute/path/to/copilot
  - id: claude
    name: Claude Code
    executable: claude
```

Provider entries may also set `timeout_seconds`, `output_limit_bytes`, and
`permission_profile`. Timeouts are limited to 1–3600 seconds; output capture is
limited to 1 KiB–10 MiB. Executable overrides must resolve to an executable.
The configuration validator rejects unknown provider IDs, unsupported
permission profiles, invalid limits, and invalid executable overrides.

OpenApprentice never stores provider passwords, API keys, or authentication
tokens. The installed CLIs use their own supported authentication mechanisms.

## Process, response, and error behavior

The shared process runner uses an argument list with `shell=False`, a
configurable working directory, inherited environment with explicit overrides,
captured stdout/stderr, a timeout, output bounds, and process termination on
timeout, cancellation, or excessive output. It does not retry failed
invocations. Nonzero exit status is failure even if output was produced.

Requests and responses use explicit models. Responses contain provider and
version IDs, invocation/session identifiers where available, completion state,
normalized text, optional JSON, stdout/stderr, exit code, duration, capability
reports, and typed errors. Error kinds distinguish missing executables,
unsupported interfaces, unavailable authentication, permission failure,
invalid requests, process failure, timeout, cancellation, output limits, and
unexpected or malformed responses.

`provider list/show` do not invoke a model. The CLI specification does not
permit a live provider test command. Calling the Python adapter's `invoke`
method is an explicit provider request and may consume provider resources.

## Privacy and tests

Prompts, source files, student information, environment secrets, and provider
responses are not written to OpenApprentice logs. Known secret environment
values are redacted from captured output. Provider credentials remain in the
provider's supported credential store or environment and are never read by
OpenApprentice.

Unit and contract tests use synthetic CLI results and controlled local
processes; they do not require Copilot or Claude subscriptions. No real CLI
integration test runs in ordinary CI. The tests validate adapter contracts,
permission argument construction, response parsing, configuration, process
timeouts/cancellation, and output bounds; they do not claim a live provider
invocation succeeded.

## Adding another provider

Implement `CliProviderAdapter` for the provider's documented CLI contract,
provide a stable lowercase ID, explicit capability evidence and source URLs,
and register its factory in `ProviderRegistry`. Reuse the shared process
runner. Add synthetic contract cases for success and failures, update the
provider registry schema only if the configuration shape requires it, and
document provider-specific limitations. Do not add shell command construction,
credential-file parsing, speculative capabilities, or a dynamic plugin loader.
