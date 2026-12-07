# Refresher workflow

1. Select the language and exact target version from the canonical Language
   Knowledge Model. The CLI uses the only bundled language when omitted.
2. Select an existing curriculum revision for that exact language version.
   If none is bundled or installed, use the Section 9 deterministic generator
   in memory; do not silently publish a new curriculum.
3. Gather only the optional familiarity evidence provided by the caller.
   Self-report, curriculum progress, assessment, project inspection, and
   future assessment remain distinct source values.
4. Build a per-knowledge-entity baseline. Missing history stays `unknown`;
   contradictory evidence requires confirmation. Previous-version changes
   mark relevant entities for review without invalidating older evidence.
5. Select curriculum objectives by requested scope and mode. Preserve explicit
   objective prerequisites and reuse objective IDs rather than copying the
   curriculum model.
6. Emit the selected, skipped-initially, and confirmation objective IDs,
   rationale, model fingerprint, curriculum identity, and baseline. No
   proficiency or mastery is inferred.

Version-aware mode requires at least one exact `--previous-version` and uses
only changes recorded in the LKM between that version and the target. An empty
change set is not proof that no changes occurred. Time since last use does not
produce a decay score and study time does not manufacture effort estimates.
The current CLI emits the plan rather than persisting learner-specific
baseline data.

The `standard_library` and `toolchain` scopes select the corresponding
Section 8 entity kinds. `project_context` is a typed but unsupported scope and
fails explicitly because no project compatibility analyzer is registered.
