# Migration plan record format

Migration records use schema version `1` and are validated against
`open_apprentice/schemas/migration-plan.schema.json`. Each local immutable
revision contains:

- plan ID, revision, prior revision, status, and UTC created/updated times;
- language and explicit source/target versions plus ordered intermediate
  releases;
- goal, canonical knowledge schema/metadata versions, and content fingerprint;
- optional target curriculum ID/version;
- classified changes with source evidence IDs, model verification status,
  original LKM change type and prior/target release, potential impacts, linked
  objectives, and rationale;
- tasks with category, required/optional flag, prerequisites, progress status,
  and optional verification reference;
- evidence gaps, known risks, and human decision notes.

Records are stored below `.apprentice/migrations/`, never in the workspace or
shared curriculum package. The store rejects unsupported schema versions,
symlinks, invalid task references, duplicate task IDs, and prerequisite
cycles. Writes are atomic and revisioned; an old record is not overwritten.
Export is local JSON and refuses overwrite. Records contain migration
metadata, not a student profile or source-code snapshot; do not place secrets,
private source, or personal data in free-text decision/reference fields.
