# Verification gate

Status: authoritative for this repository's workflow. A feature moves from
`implemented` to `review` only when every line below is true and evidenced.
The purpose is to make "done" impossible to fabricate: each line is a checked
fact with a command and a result, not an assertion.

## Checklist for a feature

1. **Rules.** Every rule in the feature's `applicable_rules` is satisfied.
   Report `N/N` and cite where each is satisfied.
2. **Behavior.** Every acceptance criterion in the feature has a test that
   passed in this session.
3. **Tests.** The feature's tests pass, from a run in this session. Paste the
   command and the counts.
4. **Repository checks.** These pass, from a run in this session:
   - `ruff check .` and `ruff format --check .`
   - `mypy src/open_apprentice`
   - `pytest`
   - `python scripts/validate_repository.py`
   - `python scripts/check_ai_spec.py`
5. **Architecture.** No conflict with `ARCH-###` rules, or the conflict is
   recorded and the developer approved it.
6. **Questions.** The feature's blocking questions are zero. A non-blocking
   question may remain only if its `default_if_unanswered` was applied and
   recorded.

`review` to `done` needs the checklist still true after review changes, and
the pull request merged.

## Skipped checks are missing readings

A skipped, errored, uncollected, or unloadable check is a missing reading. It
is never a pass and is never offset by other passes.

- Report results by state: passed, failed, skipped (with reasons), errored.
  Never report "all checks passed" when anything was skipped.
- If a rule or acceptance criterion is covered only by skipped tests, it is
  **unverified**, and the gate is not passed for it.
- Re-running a check under different conditions until it passes is a new
  measurement. The first result stays on record.

This follows the `ai-framework` drift model (ADR-006, "fail closed").

## Anti-fabrication

- Counts come from a real run in this session, never from memory, an earlier
  session, or an estimate.
- If nothing was built, there is nothing to verify. Do not produce a report.
- When the implementer also runs the gate, the report says so. An
  independent review is still recommended before merge.

## Report template

```text
FEATURE-###  <name>
  Rules:               N/N satisfied
  Acceptance criteria: N/N   (backing tests passed this session)
  Tests:               <passed> passed, <failed> failed, <skipped> skipped (<reasons>)   run <date>
  Repository checks:   ruff, format, mypy, pytest, validate_repository, check_ai_spec
  Architecture:        compliant | conflict C-### approved
  Blocking questions:  0
  Verified by:         <implementer | independent reviewer>
  STATUS: READY FOR REVIEW
```

If any line cannot be evidenced, the status is not ready. Say which line failed
and why.
