# OpenApprentice AI specification

This directory is the machine-readable index of what OpenApprentice must be
and the working state of changes in progress. Its purpose is to stop drift:
a change is checked against stable, cited rules instead of against memory.

Start with [manifest.yaml](manifest.yaml), then [WORKFLOW.md](WORKFLOW.md).
For a plain-language explanation of what this is and how it was set up, see
the [AI specification guide](../docs/AI_SPEC.md).

## Layout

| Path | Holds | Authority |
| --- | --- | --- |
| `manifest.yaml` | Entry point, agent policy, confidence scale | Framework |
| `WORKFLOW.md` | The operating loop and its human gates | Framework |
| `rules/business/BUSINESS.yaml` | `BUSINESS-###` rules extracted from the charter | Authoritative |
| `rules/security/SECURITY.yaml` | `SECURITY-###` privacy and security rules | Authoritative |
| `rules/architecture/ARCHITECTURE.yaml` | `ARCH-###` rules from the architecture principles | Authoritative |
| `rules/build/` | Verification gate, git workflow, specification governance | Framework |
| `features/` | Delivered sections (`index.yaml`) and new `FEATURE-###` specs | Per feature |
| `questions/` | Open and resolved `Q-###` questions | State |
| `evidence/` | Observed facts (`F-###`) and conflicts (`C-###`) | State |
| `traceability/matrix.yaml` | Feature to rules to code to tests | State |
| `work/backlog.yaml` | Proposed `WORK-###` items | State |
| `execution/` | Current session state and checkpoints | State |

## What is not here

The charter, architecture document, ADRs, and section specifications are not
copied into this directory. Two copies drift apart; one copy plus a citation
does not. Rules cite their source with an `evidence` locator, and the
structural check fails when a cited file or heading disappears.

## Origin

The structure follows the `.ai-spec` practice from the `ai-framework` project
and its use in SchrodingerPolicy. Two adaptations are specific to this
repository:

- it is vendor-neutral: instructions live in `AGENTS.md`, and `CLAUDE.md` only
  points there, because the charter requires provider independence;
- rules carry evidence locators, verification treats a skipped check as a
  missing reading, and an accepted divergence must state when it will be
  revisited. These three come from the `ai-framework` design notes.
