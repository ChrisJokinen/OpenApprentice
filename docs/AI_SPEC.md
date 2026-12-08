# The AI specification (`.ai-spec/`)

This guide explains what the `.ai-spec/` directory is, how it is used, and how
it was set up. The [directory README](../.ai-spec/README.md) lists every file;
this guide explains the ideas behind them.

## What it is

OpenApprentice is built with help from AI coding assistants. An assistant
starts each session with no memory of earlier decisions. Without a fixed
reference, each change can move the project slightly away from what the
charter asks for. Over many sessions the project drifts.

`.ai-spec/` is that fixed reference. It is a set of small YAML and Markdown
files that:

- state the project's **rules** as short, numbered statements, each citing
  the document it comes from;
- record **questions** the documents do not answer, and the maintainer's
  answers;
- record **conflicts**, where the code or a document disagrees with a rule;
- describe **features** before they are built, and trace built features back
  to rules, code, and tests;
- hold the **backlog** and the **state of work in progress**, so a new
  session can resume without rediscovering everything.

It is written for people and for assistants from any provider. The
instructions every assistant reads are in [AGENTS.md](../AGENTS.md);
`CLAUDE.md` only points to that file.

It does not replace the [charter](PROJECT_CHARTER.md), the
[architecture](ARCHITECTURE.md), or the [ADRs](architecture/decisions/README.md).
Those stay the human-facing source. `.ai-spec/` indexes them and never copies
them, because two copies drift apart.

## How it works

### Rules

Rules live in `.ai-spec/rules/` in three files: `BUSINESS-###` from the
charter, `SECURITY-###` for privacy and security, and `ARCH-###` from the
architecture principles. Each rule has an ID that never changes, a one-line
statement, and an `evidence` link to the paragraph it comes from.

A change is checked against rules by ID. For example, "this violates
ARCH-003" is a precise claim that anyone can look up.

### Confidence

Every claim is tagged with how sure we are of it:

| Tag | Meaning |
| --- | --- |
| authoritative | Stated in the charter or an accepted ADR, or decided by the maintainer |
| confirmed | Documented and consistent with the code, but not yet approved as binding |
| observed | Seen in code, tests, or a real command run; shows current behavior, not intent |
| inferred | Reasoned from evidence, not confirmed |
| unknown | Not established; becomes a question |
| conflicting | Sources disagree; recorded as a conflict |

Assistants may not promote a claim to `authoritative` themselves.

### The workflow

Every change follows the same loop, described in
[WORKFLOW.md](../.ai-spec/WORKFLOW.md):

```text
Discovery -> Questions -> Specification -> Plan -> Implement -> Verify -> Synchronize
```

1. **Discovery.** Read the rules, the feature, and the code involved. Record
   what you find, with its confidence.
2. **Questions.** Anything the sources do not settle becomes a question in
   `questions/open.yaml`. A blocking question stops the work until the
   maintainer answers it. Answers move to `questions/resolved.yaml`.
3. **Specification.** Write a `FEATURE-###.yaml` that cites rules by ID and
   lists acceptance criteria. It can be approved only when it has no open
   blocking questions.
4. **Plan and implement.** Make the smallest change that meets the
   specification, test first.
5. **Verify.** Run the [verification gate](../.ai-spec/rules/build/verification-gate.md):
   tests, linting, type checks, and the structural check. A check that was
   skipped counts as missing, not as passed.
6. **Synchronize.** Update the traceability matrix and record any new
   conflict.

### Human gates

The maintainer must explicitly approve three things:

- answers to blocking questions;
- the verification report before work is called done;
- any change to authority: a rule, an ADR status, or the charter.

An assistant may propose these changes. It may not apply them on its own.

### Conflicts

When the code or a document disagrees with a rule, the disagreement is
recorded in `evidence/conflicts.yaml` as `C-###` before anything is changed.
The maintainer chooses one of four outcomes:

- `update-spec`: the rule or document is wrong;
- `fix-code`: the code is wrong;
- `accept-divergence`: live with it, and state when to look again;
- `dismiss`: not a real conflict.

### The structural check

```sh
python scripts/check_ai_spec.py
```

This script checks that the files are well formed. It fails on:

- duplicate or missing IDs;
- evidence links that point to a missing file or heading;
- an approved feature that still has an open blocking question;
- an accepted divergence with no revisit condition.

It also prints a short health summary. Continuous integration runs it on
every pull request.

## How it was initialized

The setup was simple and took one branch, `chore/adopt-ai-framework`:

1. **Borrow the structure.** The layout and workflow come from the
   `ai-framework` project and its use in the SchrodingerPolicy repository.
   Both were read only; nothing was changed in them.
2. **Extract the rules.** Each requirement in the charter and the
   architecture principles became one numbered rule with a link back to its
   source. No new requirements were invented.
3. **Record what was unclear.** Gaps and contradictions found while reading
   the documents and the code became questions (`Q-###`) and conflicts
   (`C-###`).
4. **Backfill what already existed.** Sections 4 to 15, already built, were
   listed as delivered features with their specifications and ADRs. Missing
   or incomplete features became backlog items (`WORK-###`).
5. **Add the guard rails.** `AGENTS.md`, the structural check script with
   its tests, and a CI step that runs it.
6. **Ask the maintainer.** The maintainer answered each question one at a
   time. The answers promoted rules to `authoritative`, resolved the
   documentation conflicts, and settled which ADRs were accepted.

## Using it day to day

- **Starting work:** read `.ai-spec/execution/current.yaml` to see where the
  last session stopped, then find your item in `work/backlog.yaml`.
- **Adding a feature:** copy `features/TEMPLATE.yaml` to the next free
  `FEATURE-###` (listed in `features/index.yaml`).
- **Hitting an unclear requirement:** add a question with the next free
  `Q-###` (listed at the top of `questions/open.yaml`) and stop that part of
  the work.
- **Before committing a change under `.ai-spec/`:** run the structural check.
