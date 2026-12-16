# Competency model and student profiles

## Status and boundaries

Section 11 adds a local, versioned competency record and a deterministic
evidence-analysis API. It does not deliver instruction, execute assignments,
grade assessments, invoke an AI provider, schedule reassessment, or declare
mastery automatically. The CLI currently inspects these records; evidence is
created through the typed Python API until Sections 12 and 13 provide verified
producers.

The existing student YAML remains environment preferences and learning
objectives. Competency history is stored separately in
`.apprentice/competency/profile.json`, not in course packages, curricula, or
repository telemetry. No legal identity or contact information is required.

## Dependencies and integration

| Dependency | Current status | Use and limitation |
| --- | --- | --- |
| Section 7 language intelligence | Implemented, limited Go discovery | Not a competency or assessment source. |
| Section 8 Language Knowledge Model | Implemented, Go-only selected scope | Competencies may reference stable knowledge entity IDs and exact language versions. |
| Section 9 curriculum | Implemented deterministic proposals | Competencies may reference stable objective IDs; proposals are not evidence. |
| Section 10 refresher and migration | Implemented planning contracts and local migration records | Prior familiarity and task completion are context only, not proficiency evidence. |
| Assignment subsystem | Partially implemented | Section 12 records unverified assignment completion evidence separately; it does not append `CompetencyEvidence` or award outcomes. |
| Assessment subsystem | Missing | No verified assessment producer or grading. |
| Agent framework | Implemented provider-independent runtime | Not integrated with learning analysis; AI analysis is not enabled here. |
| Local persistence | Implemented atomic, private local-file writes | Competency data uses one versioned JSON record and preserves historical entries. |
| CLI | Implemented local CLI | Adds profile and competency inspection, export/import, and explicit deletion. |

Section 8 and 9 IDs are kept as references rather than copied content. The
profile records refresher and migration references without inferring skill.
Assessment integrations should create evidence with provenance and assistance
disclosures; an assessment result is not trusted solely because of its source
label.

## Taxonomy and dimensions

Competencies have stable IDs, category (`programming_language` or
`software_engineering`), scope (`shared`, `language_specific`,
`language_implementation`, or `engineering`), optional language/version,
supported dimensions, knowledge-model entity references, curriculum objective
references, prerequisite IDs, and independence requirements. Shared concepts
and concrete language mechanisms are separate competencies; relationships
express prerequisite, extension, specialization, association, shared concept,
or implementation mapping. Taxonomy validation rejects duplicate IDs, missing
relationship endpoints, and prerequisite cycles.

The supported dimensions are understanding, recognition, recall,
implementation, application, troubleshooting, reasoning, independence, and
retention. A competency declares only the dimensions relevant to it. The
initial implementation does not manufacture a universal language taxonomy:
language-specific competencies must be defined from the applicable language
knowledge model or by an explicit taxonomy author.

## Proficiency and assistance

Levels 0–7 are per competency and dimension. Level 0 means not assessed.
Levels 1–7 describe observable awareness, foundational, developing,
competent, proficient, advanced, and expert performance. They are descriptive
anchors, not certifications. Confidence is recorded separately as
insufficient, low, moderate, or high; confidence is not a probability.

Evidence records one explicit assistance level: A0 independent, A1
reference-assisted, A2 conceptual guidance, A3 guided troubleshooting, or A4
AI-assisted implementation. Assistance source, kind, AI code generation and
modification, ability to explain, later independent reproduction, and human
help are separately recorded. Missing assistance disclosure remains unknown;
it is never interpreted as A0. The evidence model allows A4 results to inform
exposure or understanding without converting them into independent success.

Independence requirements are competency-specific. The conservative default
for an independent demonstration is A0 or A1. An evaluation must cite evidence
IDs and method; AI-assisted evaluation is marked as a recommendation and is
not a verified assessment.

## Evidence, provenance, and evaluation history

Evidence stores a source type and reference, optional assessment and curriculum
objective references, language/version, dimension, observed outcome,
assistance disclosure, verification method, confidence, quality attributes,
human review, provenance, and limitations. It stores references, not source
submissions or AI conversations. Self-report is explicitly represented and
cannot establish a verified proficiency evaluation.

Evaluations are immutable, dimension-specific interpretations with cited
evidence, method, confidence, independence state, uncertainty, rationale, and
optional previous-evaluation reference. Re-evaluation appends another
evaluation; no record is silently rewritten. Absence of recent evidence does
not lower a level. Regression requires new observed evidence.

Evidence quality uses explicit categorical assessments for directness,
independence, relevance, repeatability, verification, task difficulty,
novelty, and source reliability; recency is recorded but not converted into a
decay score. No numerical confidence or statistical probability is claimed.

## Deterministic strengths and gaps

`analyze_profile` considers only explicitly stored evaluations and their
referenced evidence. It identifies dimension-specific strengths and possible
gaps; it does not infer a numeric proficiency or automatically write an
evaluation. A candidate is `possible` with one distinct referenced task,
`strongly_indicated` with at least two distinct task references, and
`confirmed_by_evidence` only with at least two distinct references and human
reviewed evidence, a non-advisory evaluation, and high directness, relevance,
repeatability, verification, and source reliability for every cited result.
Multiple references to the same task do not meet the threshold. Missing or
contradictory observations remain insufficient or conflicting.

Successful implementation with substantial guidance is reported as assisted
implementation success and a possible independence gap, not as independent
implementation strength.

Repeated failures map to knowledge, implementation, reasoning, testing,
engineering, retention, independence, troubleshooting, or version-specific
gap categories according to the competency scope, dimension, and exact
language version. Contradictory latest outcomes are surfaced as inconsistent
performance. These thresholds are transparent initial rules, not empirically
validated measures. One failure is a possible signal, never an established
deficiency. Strength and gap reports are advisory.

## Cross-language transfer

Mappings distinguish shared concepts, language-specific implementations,
transferable prerequisites, and hypotheses. They may recommend target
language verification, but never copy proficiency or create target-language
evaluations. A Go concept and a Java mechanism remain distinct even when
related.

## Persistence, portability, and privacy

The schema-versioned competency profile is local by default. Writes use the
existing atomic, restrictive-permission file helper. Import validates the
entire document, accepts only the current schema, and refuses to overwrite an
existing profile; no speculative migration is attempted. Export omits evidence
unless `--include-evidence` is explicitly supplied. Evidence references do not
include submissions or conversations. Deletion requires `--yes` or interactive
confirmation and removes only the one competency profile file; shared
knowledge, curricula, course files, session records, and backups/exports are
not removed.

## CLI

```text
apprentice student profile init [--taxonomy TAXONOMY_ID]
apprentice student profile show|validate|export|import|delete
apprentice competency list|show|status|history|evidence
apprentice competency taxonomy list|show|apply
apprentice strengths
apprentice weaknesses
apprentice gaps
```

`apprentice student profile` defaults to `show`. Commands report insufficient evidence explicitly. Structured JSON is
available for exports; CLI reports never present averages as a global
programming proficiency score.

## Bundled taxonomies

A competency taxonomy ships as content in `src/open_apprentice/taxonomies/`,
validated by `competency-taxonomy.schema.json`. Each document names its
language version and the exact curriculum revision it maps, carries its
license (CC BY 4.0 for project-original material) and provenance, and records
review metadata: `status` (`draft` or `approved`), `reviewer`, `reviewed_on`,
and `method`. An approved taxonomy names its reviewer and date; a draft names
neither. Competency and relationship entries use the same definitions as the
competency profile, and each competency's `taxonomy_version` is the
taxonomy's `id@version` label.

Loading validates the schema, the taxonomy graph, and every knowledge entity
and curriculum objective reference against the curriculum revision the
taxonomy names and its knowledge snapshot. Only an approved taxonomy can be
used. `student profile init --taxonomy ID` creates a profile that starts with
it; `competency taxonomy apply ID` adds it to an existing profile only when
that profile has no competencies, relationships, evidence, evaluations, or
cross-language mappings. A populated profile is refused unchanged, because
changing it needs a schema migration that does not exist yet.

Each version of a taxonomy is its own file, `ID.json` or `ID-VERSION.json`, so
an approved version is never edited in place (Q-071). `competency taxonomy
list` shows every version. `show`, `apply`, and `student profile init
--taxonomy` take `ID` for the latest version or `ID@VERSION` for an earlier
one. A profile keeps the taxonomy version it was created from.

The Go taxonomy `go-go1-27-competencies` groups curriculum objectives into
concept-level competencies, so each concept is tracked once rather than once
per overlapping objective. Every objective maps to exactly one competency.

- 1.0.0 groups the 56 objectives of `go-go1-27-curriculum@0.1.0` into 18
  competencies. Revision 0.2.0 keeps the same 56 objective IDs (Q-058), so
  1.0.0 also applies to 0.2.0.
- 1.1.0 maps the 72 objectives of 0.3.0 into 21 competencies
  ([review](reviews/go-knowledge-entities-1.4.0.md)). It keeps the 18
  competency IDs, extends 7 of them with the new objectives, and adds
  strings and text, files and I/O, and time. It is the latest version.

The groupings, prerequisites,
dimensions, and criticality are authored judgments that a maintainer reviews
before the taxonomy is approved. It covers programming-language competencies
only; software engineering competencies are tracked separately and are not
bundled yet.

## Known limitations and future interfaces

There are no assignment or assessment producers, no bundled software
engineering competencies, no automatic links from refresher/migration records, no AI-assisted summary
integration, no schema migration beyond version 1, and no shipped complete
competency taxonomy. The typed evidence and
evaluation contracts are the future assignment/assessment integration
boundary. Profile analysis is offline and deterministic. Sections 12–14 must
consume these contracts without treating exposure, assisted success,
self-report, inactivity, or cross-language hypotheses as demonstrated
independent competency.

The Python API accepts reviewed taxonomy entries when constructing a profile,
then appends assessment-owned evidence and evaluations through
`LocalCompetencyStore`. Section 12 assignment evidence remains a separate,
unverified record until Section 13 validates and translates it:

```python
store = LocalCompetencyStore(environment)
store.create(
    StudentCompetencyProfile(
        student_id="local-learner",
        created_at=utc_now(),
        competencies=reviewed_taxonomy.competencies,
        relationships=reviewed_taxonomy.relationships,
    )
)
store.append_evidence(evidence_with_provenance_and_assistance)
store.append_evaluation(evaluation_referencing_evidence_ids)
```

These are trusted application integration points, not a CLI grading workflow;
future assessment code must validate its provenance and assistance disclosures
before calling them.
