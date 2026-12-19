# OpenApprentice data-flow and privacy assessment

## Assessment scope

This assessment was completed before implementing repository feedback,
learning statistics, or privacy controls. It inspected the project charter,
architecture, development guide, CLI specification, Sections 5–14
specifications and implementations, local persistence and logging, issue
templates, configuration, and network/process call sites.

## Existing data flows

| Information | Current source and storage | Existing destination or access | Privacy assessment |
| --- | --- | --- | --- |
| Framework code, schemas, packaged Go knowledge, and curriculum proposals | Tracked source and package data | Public repository/package distribution | Public framework material, subject to existing source and licensing review. |
| Configuration, provider selection, toolchain discovery, and session lifecycle metadata | Local `.apprentice/` YAML/JSON files | Local CLI and framework services | Local operational information. Configuration may identify paths and selected tools; provider credentials remain in provider-managed mechanisms. |
| Student profile, competency evidence/evaluations, assignment attempts and interactions, assessment history, adaptive recommendations, and migration plans | Local `.apprentice/` records; assignment questions/explanations and assessment observations can contain free text | Owning local subsystem and CLI; explicit record-specific export/delete operations exist in several stores | Private student information or potentially sensitive derived information. The learning subsystems do not feed a telemetry API. |
| Local curriculum review history | `.apprentice/curricula/` records may include reviewer identifiers and free-form comments | Local curriculum workflow and explicit curriculum export | Local operational data; reviewer identifiers and comments may be personal or sensitive. Section 15 does not read or export these records. |
| Agent execution and approval metadata | Local `.apprentice/records/` files | Local agent framework and CLI | Minimized operational metadata; full prompts, contexts, source, and provider responses are not stored in these records. |
| CLI diagnostics | Rotating local log, maximum 1 MB per file and three backups | Local CLI only | The CLI logs event categories and diagnostic IDs, not user error text, paths, or record payloads. |
| Public language documentation | Retrieved by the language-intelligence subsystem after an explicit `discover --network` request; cached locally | Official documentation source over HTTPS; the source sees the requester's network address and ordinary HTTP metadata | Intentional content retrieval, not usage telemetry. No usage report or learner record is sent by this path. |
| AI provider request | Explicit Python API invocation through a provider adapter; provider CLI receives the caller-supplied task and context | The selected provider and its service under its own terms; the provider receives whatever request content the caller supplies | External transmission can occur when an embedding caller explicitly invokes a provider. The CLI does not currently invoke providers or automatically read student records into a request; callers must assess the supplied context. |
| Repository feedback | Manually authored GitHub issue using repository templates | Public GitHub issue after the user submits it; the submitting GitHub account is associated with the issue | Templates warn against private data but cannot prevent accidental disclosure in free-form text. There is no automatic issue creation or repository API client in the application. |
| Learning telemetry and aggregate framework statistics | Human-entered cohort aggregates recorded with `statistics record`; `statistics export` writes the unsuppressed ones to a local file after the data owner confirms | A public GitHub issue or pull request only if the data owner submits the exported file by hand; no telemetry destination or automatic upload | No telemetry is transmitted. An export requires the learning_statistics consent purpose and confirmation; counts are human-attested and the minimum cohort size is not an anonymity guarantee. Automatic opt-in telemetry is not implemented. |

The existing local persistence helpers use atomic writes, reject managed
symlinks, and apply restrictive POSIX permissions where supported. Student
records are spread across purpose-specific stores rather than a central
database. Several stores provide individual export or deletion, but there is
no unified retention policy or privacy inspection command. Local files and
exports remain under the user's control; exporting is not equivalent to
deleting the original.

## Privacy risks and gaps

1. The repository has no telemetry now, but the architecture diagram proposes
   feeding student records, sessions, and assessment evidence into an
   aggregation stage. That direct access would violate the required data-loop
   separation if implemented as written. Aggregation must consume only
   purpose-built, already minimized feedback inputs; it must not query student
   stores.
2. Assignment question/explanation text, assessment observations, reviewer
   notes, feedback descriptions, and imported curriculum text are arbitrary
   user-authored content. Schema validation alone cannot establish that such
   text is safe to publish. Public feedback therefore requires exact-payload
   inspection and an explicit human decision.
3. An individual installation cannot establish that ten observations represent
   ten independent learners without collecting a persistent identity or
   identifier. A threshold check on a caller-supplied count is only a local
   policy gate, not evidence of independence or an anonymity guarantee.
4. Existing issue templates are manually submitted and public. Their privacy
   warnings do not replace user review, and submitted issues may be copied or
   retained outside the user's control.
5. Provider invocation and documentation retrieval are distinct external
   data flows. Provider calls can transmit caller-supplied content, while
   documentation retrieval downloads public sources. Neither is telemetry;
   future privacy controls must not misrepresent or silently intercept them.
6. There is no project-approved telemetry destination, data recipient,
   independent-contributor accounting scheme, external deletion policy, or
   differential-privacy mechanism.

## Section 15 implementation boundary

- Keep all learner profiles, attempts, submissions, conversations, evidence,
  and learning histories in their existing local stores. No new code may
  enumerate or export those stores to build repository feedback.
- Store feedback drafts and purpose-built aggregate feedback separately under
  `.apprentice/feedback/` and privacy consent/settings separately under
  `.apprentice/privacy/`.
- Allowlist event types and fields. Reject unknown or private-record-shaped
  payloads. Free-form feedback is local until explicitly inspected and
  approved for a user-controlled export.
- Keep telemetry disabled by default. Because no approved destination or
  independent-cohort mechanism exists, do not implement a network sender,
  automatic issue submission, retries, or background uploads. Export creates
  a reviewable local file only; it does not claim that feedback was submitted.
- Treat minimum-cohort validation as a conservative local suppression rule,
  not anonymity. Do not claim that a supplied participant count is verified.
  Do not compute or export learning statistics directly from individual
  student records.
- Keep future content, knowledge, and curriculum corrections as local
  proposals requiring human review. Statistics and feedback do not mutate
  authoritative content.

This boundary follows the charter's local-first and opt-in requirements and
the existing architecture's intended separation, while deliberately declining
to activate an unapproved external data destination.
