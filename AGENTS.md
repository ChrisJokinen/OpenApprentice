# Instructions for AI coding assistants

These instructions apply to every AI coding assistant working in this
repository, whichever provider runs it. They add the specification workflow to
the rules in the [development guide](docs/DEVELOPMENT.md#ai-coding-assistants),
which still apply in full.

## Source of truth

The [AI specification manifest](.ai-spec/manifest.yaml) is the entry point. The
[project charter](docs/PROJECT_CHARTER.md) defines what OpenApprentice must be;
`.ai-spec/` indexes it as stable, cited rules and records the state of work.

Before changing anything substantial:

1. Read `.ai-spec/manifest.yaml` and [the workflow](.ai-spec/WORKFLOW.md).
2. Find the feature in `.ai-spec/features/`, or the item in
   `.ai-spec/work/backlog.yaml`.
3. Read the applicable rules in `.ai-spec/rules/` and the ADRs they cite.
4. Inspect the existing implementation and tests.
5. Record ambiguity and conflicts. Ask the developer about blocking questions.
6. Plan, implement the smallest change that satisfies the specification, and
   test it.
7. Pass the [verification gate](.ai-spec/rules/build/verification-gate.md).
8. Update traceability and execution state.

## Authority

- Never invent requirements. Existing code is evidence of current behavior,
  not automatically the specification.
- Tag claims as authoritative, confirmed, observed, inferred, unknown, or
  conflicting.
- Do not change a business, security, or architecture rule, an ADR status, or
  the charter without explicit developer confirmation. Propose; do not apply.
- When code or documents disagree with the specification, record a conflict
  in `.ai-spec/evidence/conflicts.yaml` before making a consequential change.

## Questions

Record blocking questions in `.ai-spec/questions/open.yaml` and stop the
affected work until they are answered. Charter open questions are blocking for
the work they name; do not answer them on the developer's behalf.

## Verification

Tests are evidence. Report the commands you ran and their actual results. A
skipped check is a missing reading, not a pass. Run the structural check after
editing `.ai-spec/`:

```sh
python scripts/check_ai_spec.py
```

## Context and resumption

Do not rediscover what `.ai-spec/` already records. Keep
`.ai-spec/execution/current.yaml` current during significant work, and write a
checkpoint under `.ai-spec/execution/checkpoints/` before a session that may run
out of context ends.
