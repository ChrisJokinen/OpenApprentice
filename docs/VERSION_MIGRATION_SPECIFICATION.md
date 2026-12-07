# Version migration planning

## Status and source of truth

Migration planning is deterministic and consumes the canonical Section 8
Language Knowledge Model through its typed model/store. Source and target
language versions are explicit and use the language's declared order, never a
generic semantic-version comparison. The comparison includes each represented
intermediate release and keeps each change's target release, original
classification, verification status, evidence IDs, and model fingerprint.

An unrecorded release or model scope limitation is shown as an evidence gap.
An empty change list is not interpreted as evidence that no changes exist.
Plan evidence references link back to canonical evidence records; a plan does
not copy or promote knowledge claims.

## Impact and migration goals

Each change receives a deterministic impact level and action requirement. The
rule uses the canonical change type, entity kind, compatibility field,
verification status, and evidence references. Missing/unverified evidence is
`unknown` and requires investigation. A removed feature is high-impact, but
without project findings the recommendation is to inspect for use, not to
assert that every project must change. Added features are optional. A
compatibility description by itself does not imply a breaking change.

Goals:

| Goal | Plan scope |
| --- | --- |
| `compatibility_only` | Recorded compatibility investigations and removals; no optional feature adoption |
| `compatibility_and_recommended` | Recorded changes and recommended updates |
| `modernization` | Recorded changes plus current curriculum objectives |
| `comprehensive` | Recorded changes and all current curriculum objectives |
| `targeted` | Recorded changes matching one or more requested topics |

Plans link relevant objectives from an exact target-version Section 9
curriculum when available. They preserve objective prerequisites without
inventing a linear task order. Without a matching curriculum, plans remain
usable but explicitly have no curriculum objective links.

## Local records and review

The versioned JSON Schema is `open_apprentice/schemas/migration-plan.schema.json`.
Plans are local to `.apprentice/migrations/<plan-id>/<revision>.json`; each
revision is immutable and records creation/update time, explicit versions,
knowledge and curriculum identity, changes, tasks, unresolved questions,
risks, and human decisions. Plan revisions are append-only and checked against
the current revision under the local mutation lock.

Statuses include draft, ready for review, approved, in progress, awaiting
verification, completed, blocked, and abandoned. CLI `migrate update` creates
a new revision for task status, plan status, or a decision. A recorded task
completion records activity only; it is not assessment or mastery. A status
change does not run compiler/tests or establish successful migration.
Recording `approved` requires a local reviewer ID, a decision note, and
interactive confirmation or `--yes`. The local ID is not authenticated.

```text
apprentice migrate plan go --from go1.18 --to go1.27 --goal comprehensive
apprentice migrate list
apprentice migrate show PLAN_ID [--revision N]
apprentice migrate status PLAN_ID [--revision N]
apprentice migrate validate PLAN_ID [--revision N]
apprentice migrate diff PLAN_ID --from-revision N --to-revision N
apprentice migrate update PLAN_ID [--status STATUS]
  [--task TASK_ID --task-status STATUS] [--reference TEXT]
  [--reviewer LOCAL_ID --decision TEXT] [--yes]
apprentice migrate export PLAN_ID DESTINATION [--revision N]
```

Plan creation requires exact source and target versions and an explicit goal.
Export refuses overwrite. Validation checks the saved contract and reports
whether its knowledge fingerprint matches the currently bundled model; it
does not validate a project or declare a migration complete.

The CLI and Python planning API are deterministic. They do not invoke the
AgentRuntime or a provider. AI explanation remains a future optional
interpretation layer and must not replace evidence, verification, or human
review.
