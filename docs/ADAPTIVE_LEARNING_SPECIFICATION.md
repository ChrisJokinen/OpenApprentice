# Adaptive Learning and Retention

## Status and dependency assessment

Section 14 is implemented as an initial, deterministic local service in
`open_apprentice.adaptive_learning`. It derives a learner-specific path and
recommendations; it does not replace the curriculum, competency, assignment,
assessment, knowledge, agent, or provider subsystems.

| Existing dependency | Available contract | Boundary |
| --- | --- | --- |
| Language knowledge | Versioned `KnowledgeStore`, exact-version entities, evidence, and changes | Go-only selected scope; adaptation does not infer a fact from an unknown version. |
| Curriculum | Approved/published curriculum paths, objectives, importance, and mandatory prerequisites | The bundled Go curriculum revisions 0.1.0, 0.2.0, and 0.3.0 ship project approvals (ADR 0024); any other curriculum must be approved or published locally. |
| Competency | Local profile, evidence, assistance, historical evaluations, confidence, independence, transfer mappings, and analysis | No bundled Go taxonomy; no evaluation is created or edited by this engine. |
| Assignments | Definitions, attempts, assistance/hint events, and completion evidence references | Completion is not proficiency. Existing approved mapped assignments can be recommended; no new assignment is generated here. |
| Assessments | Versioned plans, attempts, criterion findings, and categorical results | Existing results inform gap recommendations but never independently establish competency. |
| Preferences | Competency profile goals, target levels, learning modes and preference key/value pairs; separate student YAML preferences | Exact target levels constrain evidence-based skipping. No free-text preference is interpreted as a capability or sensitive attribute. |
| Persistence | Private local paths, schema validation, atomic writes, and shared mutation lock | Adaptive records have their own schema-version-1 file; profile and submissions are not copied. |
| Agents/providers | Provider-independent runtime and adapters | No adaptive-learning agent or structured proposal contract exists; this feature makes no provider calls. |

Important missing dependencies remain: a reviewed competency taxonomy,
automated assignment/assessment evidence producers, a retention assessment
runner, a structured learner-preference contract, and an adaptive-specific
AI output contract. These gaps limit recommendations; they are not silently
filled with inferred proficiency or substitute APIs.

## Ownership and evidence rules

The engine consumes the authoritative `StudentCompetencyProfile`, curriculum
path and objectives, assignment attempts, and assessment results. It derives
`LearningState` in memory. Derived state is recalculable and is not stored as
an alternate competency source of truth.

An objective is considered demonstrated for path sequencing only when each
mapped competency has an evaluation for the objective's dimension that:

- is `verified` or `human_reviewed` under the configurable policy;
- meets the configured confidence threshold;
- cites existing evidence with successful observed outcomes and explicit
  assistance disclosure;
- meets the competency's independence requirement and configured assistance
  limit; and
- for non-engineering competencies, cites evidence for the curriculum's
  exact language and version.

An explicitly configured learner target level is also enforced. No default
numerical proficiency mapping is invented from curriculum level names.
Previous course completion, exposure, self-report, inactivity, assignment
completion, AI estimates, and proficiency in another language/version do not
qualify an objective for skipping. Conflicting or insufficient evidence
produces an advisory diagnostic recommendation.

The engine reports existing analysis insights from Section 11 without
reclassifying them as confirmed facts. Assessment failures and assisted
assignment history can prompt focused practice or independent reassessment;
passing an assessment or completing an assignment does not mark a path
objective demonstrated.

## Paths, recommendations, and learner decisions

`build_learning_state(profile, curriculum, ...)` requires an approved or
published curriculum. The caller may choose one of its declared paths;
otherwise the first declared curriculum path is used. The result retains
ordered required and optional activities, mandatory prerequisite links,
demonstrated evidence references, readiness state, and a reason for each
activity. Missing prerequisites block the dependent activity and point the
recommendation at the prerequisite where its objective is available.

Recommendation priority is categorical and deterministic: required
curriculum prerequisites/objectives are high, other required work is normal,
and optional topics are low. This is a routing rule, not a weighted or
validated measurement of learner ability. Each recommendation includes an
activity/objective reference, related competency/objective IDs, supporting
evidence references (or none when evidence is insufficient), explanation,
confidence category, prerequisites, optional/required flag, review condition,
and expiry date.

Paths and recommendations are proposals. The engine does not make a path
active, skip a selected route without evidence, publish curriculum changes,
or replace the learner-selected route. `learning accept|reject|defer` records
learner action separately from performance. Alternative routes can be
selected with `--curriculum-path`; consequential route changes remain explicit.

## Learning modes

The learning mode shapes the proposed path (FEATURE-026, Q-047). It comes
from `--mode`, or else from the mode saved by `apprentice mode select`. The
full path is built first, with the same evidence rules, and then:

| Mode | Effect on the path |
| --- | --- |
| none, `learn_from_scratch` | Unchanged. |
| `language_refresher` | Objectives already demonstrated by qualifying evidence are left out. |
| `version_upgrade` | Objectives tied to open tasks (not started, in progress, or blocked) of the active migration plan come first; the rest keep their order. |
| `proficiency_assessment` | The path is unchanged; a diagnostic assessment is recommended for every objective with no competency evaluation before any instruction. |
| `targeted_competency_improvement` | Only objectives whose competencies have an evidence-backed gap insight. |
| `advanced_study` | Only advanced and professional objectives. |

The active migration plan is the most recently updated plan for the
curriculum's language whose target version is the curriculum's version and
whose status is not completed or abandoned. Migration task status only
orders the path: marking a task complete is not competency evidence
(Q-048). Each path records `learning_mode` and a reason naming the mode
(and the plan). The field is optional, so a path stored before FEATURE-026
reads as having no mode and the record keeps schema version 1.

A replan that changes nothing keeps the path id; `learn_from_scratch` and no
mode count as the same path. A changed path is a new version whose id also
names the path it replaces, so returning to an earlier mode is stored again
as the latest proposal rather than skipped as a duplicate.

## Retention scheduling

An eligible successful competency evaluation creates a separate retention
record with references to its original evidence. Initial review is scheduled
for one day later. After successful recall or application reviews, default
intervals proceed to 3, 7, 14, 30 and 60 days, capped at 60 days. Policy
intervals are configurable and must be positive, unique, and ascending.
These are experimentation defaults, not scientifically optimal intervals.

Reference-assisted and hint-assisted recall remain distinct and schedule an
earlier follow-up. Guided assistance, inability to demonstrate, insufficient
evidence, and successful recall/application remain distinct outcomes. A
failed check sets `reassessment_required`; it never deletes or downgrades a
competency evaluation. Inactivity only makes an already scheduled exercise
due or overdue. It is not evidence that the learner forgot.

`apply_retention_review` appends an evidence-referenced observation and
returns an updated retention record. It does not update the competency
profile. The CLI currently lists retention status and due items but does not
execute retention assessments or collect review outcomes.

## Version and cross-language decisions

If a reviewed curriculum is explicitly in version-upgrade mode and names
different source and target versions, the engine recommends a version
comparison/migration activity. Older-version evidence does not establish
target-version proficiency. The current implementation does not validate
feature-by-feature changes against the Language Knowledge Model; the selected
curriculum remains the authority for scope.

A Section 11 cross-language mapping with qualifying source evidence can
support a diagnostic recommendation for the target competency. It remains a
transfer hypothesis: it never skips target-language work or creates a target
evaluation. The bundled knowledge and curriculum assets currently cover Go
only, so Go-to-Rust or similar workflows require a separately reviewed target
curriculum and taxonomy before the recommendation can run.

## Difficulty, interventions, and AI

The engine can recommend an existing approved assignment mapped to an
objective and can suggest independent practice when assignment history records
hints or substantial assistance. It does not mutate assignment difficulty,
invent an assignment, run code, or execute an assessment.

**Difficulty recommendations** ([ADR 0025](architecture/decisions/0025-difficulty-recommendations-and-interventions.md),
Q-050 to Q-053). Each objective recommendation, except diagnostic
assessments and retention exercises, suggests a difficulty for the next
assignment on that objective (`introductory` to `expert`) with its reason
and the results it used. Only executed, evaluated work counts: the
learner's assessment results on assessments mapped to the objective with an
outcome of passed, partially passed, or failed, from every attempt. A result
with a finding interpreted by AI, or citing AI-interpreted evidence, is not
used (the Q-041 default). Self-reported assignment completion never counts.
A pass is independent only when the attempt recorded assistance and every
level is A0 or A1.

Walking the results in time order from `introductory`, two consecutive
independent passes move one level up; two consecutive failures, or one
failure with A2 or higher assistance, move one level down; anything else
holds and restarts both runs. The thresholds are `AdaptiveLearningPolicy`
defaults with no empirical validation. The learner still chooses the
difficulty with `assignment generate --difficulty`; nothing changes
automatically. A difficulty based on results is part of the
recommendation's identity, so a changed suggestion is a new recommendation.
Saving a new recommendation for the same learner, objective, and kind marks
the earlier ones `superseded` (with `superseded_by`); `learning next` hides
them, and `learning explain` and history still show them. A recommendation
stored before difficulty existed keeps its timestamps and learner actions
and gains the difficulty fields on the next plan.

**Interventions.** Accepting a targeted-practice, independent-practice, or
prerequisite-review recommendation records one open `LearningIntervention`:
the target gap, intended outcome, selected activity, and the evidence that
closes it. Each later plan links counting results and competency
evaluations on its objective or competencies dated after the acceptance,
and closes it when targeted practice has a passing result or qualifying
evaluation (any evaluation since acceptance, not only the latest), independent practice has an independent pass or qualifying
independent evaluation, or the reviewed prerequisite is demonstrated, by
the same rule as the path, whether or not it is on the selected path. A
failure with recorded A2 or higher help counts as substantially assisted
even if another assistance event has no level.
`learning interventions` lists them. Rejecting or deferring records none.

AI-assisted adaptation is not implemented: the generic agent/provider
contracts do not validate the evidence references and assumptions required
for learner recommendations. No direct provider calls or external
transmission occur.

## Local records and CLI

Adaptive history is stored under:

```text
.apprentice/adaptive_learning/records.json
```

The schema-version-1 record contains immutable path versions, recommendations,
append-only learner actions and adaptation decisions, and retention records
with review history. Writes use the shared local mutation lock and atomic
private-file helper. Learning state is recalculated from profile and source
records when a plan is generated. Export refuses overwrite; import validates
the whole record and refuses to replace non-empty history.

Implemented commands:

```text
apprentice learning plan CURRICULUM_ID [--version VERSION] [--curriculum-path ID] [--mode MODE]
apprentice learning recommend CURRICULUM_ID [--version VERSION] [--curriculum-path ID] [--mode MODE]
apprentice learning path
apprentice learning next
apprentice learning interventions
apprentice learning gaps
apprentice learning history
apprentice learning explain RECOMMENDATION_ID
apprentice learning accept|reject|defer RECOMMENDATION_ID [--note TEXT]
apprentice learning export DESTINATION
apprentice learning import SOURCE
apprentice retention status|list|due
```

Records remain local by default. Export is an explicit user action; the
engine has no telemetry or network dependency. Recommendation notes and
opaque evidence references are stored locally. Existing assignment
submissions, assessment conversations, and source files are not copied.

## Examples and current limitations

1. **Progression:** a current-version verified, independent evaluation for
   the first mapped objective marks that objective demonstrated; the next
   required objective is proposed. An unreviewed competency taxonomy means
   this is not available from the bundled Go curriculum alone.
2. **Prerequisite gap:** a required prerequisite without qualifying evidence
   blocks its dependent objective and produces a prerequisite-review
   recommendation.
3. **AI-assisted assignment:** a recorded A4 or hinted assignment attempt can
   suggest independent practice. It does not prove that AI generated correct
   work or reduce established proficiency.
4. **Retention:** a successful demonstration schedules a one-day follow-up.
   A failed follow-up asks for reassessment while preserving the original
   competency evaluation.
5. **Go to another language:** only an explicit Section 11 transfer mapping
   and source evidence can support a target diagnostic. The target needs its
   own curriculum, assessment and independent demonstration; the repository
   currently has no non-Go target language package.
6. **Version upgrade:** a version-upgrade curriculum with explicit prior and
   target versions can recommend comparison work. This does not claim that a
   compiler upgrade is a language-specification change or assert that every
   changed feature is modeled.

Known incomplete work includes automatic prerequisite exemption review,
cross-context performance-pattern classification beyond Section 11 analysis,
preference-driven sequencing beyond the learning mode, automated difficulty adaptation, retention
assessment execution/CLI review, version-change lookup through the LKM,
structured AI proposals, and detailed progress reporting. These are not
claimed as implemented.
