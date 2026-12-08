# Workflow

This is the operating loop for any change to OpenApprentice, whether a person
or an AI coding assistant makes it. It refines the nine steps in the
[development guide](../docs/DEVELOPMENT.md#ai-coding-assistants); it does not
replace them.

```text
Requirement
  -> Discovery         what exists, with evidence; what is unknown
  -> Questions         blocking questions stop the work until answered
  -> Specification     a feature spec that cites rules by ID
  -> Plan
  -> Implement         test first, smallest change that satisfies the spec
  -> Verify            the verification gate, from a real run
  -> Synchronize       traceability, execution state, new conflicts
  -> Done
```

## Steps and their records

| Step | What happens | Records |
| --- | --- | --- |
| Discovery | Read the manifest, the applicable rules, the feature, and the code and tests involved. Tag every finding with a confidence level. Do not write code. | `evidence/observed.yaml`, `evidence/conflicts.yaml` |
| Questions | Anything the sources do not settle becomes a question. A blocking question stops the work. A non-blocking question carries the default that applies if nobody answers. | `questions/open.yaml`, `questions/resolved.yaml` |
| Specification | Copy `features/TEMPLATE.yaml` to the next free `FEATURE-###`. Cite rules by ID. A feature is `approved` only when its blocking questions are zero. | `features/` |
| Plan | Order the work, name the tests, and say where a checkpoint belongs if the work spans sessions. | `execution/current.yaml` |
| Implement | Write a failing test, make it pass, refactor. Change only what the spec requires. | source, tests |
| Verify | Run the [verification gate](rules/build/verification-gate.md). Counts come from a run in this session. | `execution/current.yaml` |
| Synchronize | Add or update the feature's traceability row. Record any behavior the spec does not account for as a conflict or a proposal, never as a silent rule change. | `traceability/matrix.yaml` |

## Roles

The roles are provider-independent. One person or assistant may play several,
but verification should be done by someone other than the implementer where
possible, and the report must say when it was not.

| Role | May write | Must not |
| --- | --- | --- |
| Discoverer | evidence, questions, execution state | change code or tests; resolve business ambiguity |
| Planner | features, planned traceability rows, feature-scoped rules that cite a developer answer | invent business, architecture, or security rules |
| Implementer | code, tests, the feature's records | change authoritative rules or ADRs; widen scope |
| Synchronizer | traceability, conflicts, proposals | apply changes to authoritative rules without approval |
| Verifier | verification results in execution state | edit code, tests, features, or rules |

## Human gates

1. **After questions.** Work does not pass discovery while a blocking question
   is open. Answers move to `questions/resolved.yaml` with who decided and when.
2. **After verification.** The developer accepts the gate report before work is
   called done.
3. **Any change to authority.** A new or changed business, security, or
   architecture rule, a changed ADR status, or a charter edit is proposed and
   confirmed explicitly. See
   [specification governance](rules/build/spec-governance.md).

## Keeping the specification healthy

Run the structural check before committing any change under `.ai-spec/`:

```sh
python scripts/check_ai_spec.py
```

It fails on duplicate or dangling IDs, missing evidence files, malformed
questions, and accepted divergences without a revisit condition. It also
prints a short health summary. Continuous integration runs the same check.
