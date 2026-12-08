# Specification governance

Status: authoritative for this repository's workflow. These rules keep the
specification honest over time. They adapt the foundational rules of the
`ai-framework` project (RULE-001 to RULE-004) and its drift model (ADR-006).

## 1. The specification stays vendor-neutral

Nothing in `.ai-spec/` may depend on one AI provider, editor, or hosted
service. Provider-specific files, such as an assistant's instruction file,
point to the neutral source and add nothing that changes the rules.

## 2. Uncertainty is explicit

Every recorded claim carries one confidence level from
[the manifest](../../manifest.yaml). Code is evidence of current behavior
(`observed`), never automatically a requirement. A claim of "no problem
found" names what was checked; a surface that could not be checked is
reported as unchecked, not as clean.

## 3. Rules cite their evidence

Every `BUSINESS-###`, `SECURITY-###`, and `ARCH-###` rule lists `evidence`
locators: a repository path, optionally followed by `#heading-anchor` for a
Markdown heading. The structural check fails when a locator's file or heading
no longer exists. A rule whose evidence has gone is drift, not a rule.

## 4. Consequential changes need human acknowledgement

A change needs explicit developer confirmation when it:

- adds, removes, or rewords a business, security, or architecture rule;
- touches code or documents cited by a `critical` or `high` rule in a way
  that could change whether the rule holds;
- changes an ADR's status, or the charter;
- resolves a blocking question.

The assistant proposes; it never applies these silently.

## 5. Drift outcomes

When the specification and the code or documents disagree, record a conflict
in `evidence/conflicts.yaml`. Each conflict ends in exactly one outcome:

| Outcome | Meaning |
| --- | --- |
| `update-spec` | The code is right; the specification or document is out of date. |
| `fix-code` | The specification is right; the code drifted. Stays open until the fix lands. |
| `accept-divergence` | Intentional for now. Requires a reason and `revisit_when`. |
| `dismiss` | False positive. Requires the evidence that refutes it. |

## 6. Accepted divergence must expire

An `accept-divergence` outcome, and any deferred decision, carries a
`revisit_when` list. Each condition is one of:

| Kind | Example | Checked |
| --- | --- | --- |
| `date` | `2027-03-01` | Due on or after the date. |
| `record` | `Q-002` | Due when that record changes status. |
| `change` | `src/open_apprentice/assessment/` | Due when a change touches it. |
| `external` | "a second provider is approved" | Never automatically; listed on every health report. |

The structural check fails when an accepted divergence has no `revisit_when`,
and the health summary lists `date` conditions that are due.
