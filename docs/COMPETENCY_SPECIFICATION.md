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
`language_implementation`, or `engineering`), a language (required for
every scope but `shared`) and optional versions, an engineering area
(required for engineering scope only), supported dimensions, knowledge-model entity references, curriculum objective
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

## Engineering areas

The charter tracks software engineering proficiency ("designing,
implementing, testing, debugging, securing, maintaining, and operating
software") and demonstrated mastery separately from language proficiency.
OpenApprentice names eight engineering areas, `EngineeringArea` in
`competency/models.py`: the charter's seven parts of software engineering and
problem solving. Every language must teach all eight.

Each area is described at the five curriculum levels. For every area, the
professional level is the charter's mastery bar applied to that area: an
unfamiliar problem in the language, done with little or no help (A0 or A1),
with the decisions explained.

### Design

`design`: Choosing a program's structure before and while writing it: how responsibilities divide into functions, types, and modules, and how they depend on one another.

- **Foundation:** Recognizes functions, types, and modules as the units a program is built from.
- **Beginner:** Splits a small program into functions with clear names, inputs, and outputs.
- **Intermediate:** Groups related code into modules or types with one responsibility each, and keeps their dependencies one-directional.
- **Advanced:** Compares alternative structures for a feature, such as composition against inheritance (in a language that has inheritance) or a separate component against an extension point, and chooses one by its trade-offs.
- **Professional:** Designs the structure of an unfamiliar system in the language and explains which decisions were made, which were deferred, and why.

### Implementation

`implementation`: Turning a design into working, readable code that follows the language's conventions.

- **Foundation:** Recognizes the language's basic syntax and follows what a short program does.
- **Beginner:** Writes short programs that run and produce the expected output.
- **Intermediate:** Implements a described feature across several files using the language's idioms, its standard library, and its coding standards.
- **Advanced:** Implements features with non-trivial constraints, such as performance, concurrency, or compatibility, and keeps the code readable.
- **Professional:** Implements an unfamiliar problem in the language from requirements to working code and explains the implementation choices.

### Testing

`testing`: Showing that code does what it should, with automated tests and with the checks the language's tooling provides.

- **Foundation:** Recognizes what an automated test is and why code is tested.
- **Beginner:** Runs existing tests and reads their results.
- **Intermediate:** Writes unit tests for normal, boundary, and error cases with the language's test tools.
- **Advanced:** Designs a test strategy that combines unit, integration, and static checks, isolates dependencies, and keeps tests fast and reliable.
- **Professional:** Decides what an unfamiliar codebase in the language needs tested, writes those tests, and explains what they prove and what they leave unproven.

### Debugging

`debugging`: Finding and fixing the cause of a failure rather than its symptom.

- **Foundation:** Recognizes error messages and unexpected output as clues to what went wrong.
- **Beginner:** Reads an error message and stack trace and locates the line that failed.
- **Intermediate:** Reproduces a reported bug, narrows its cause with output, a debugger, or a failing test, and fixes it.
- **Advanced:** Diagnoses failures that are intermittent or that cross components, such as state, concurrency, or configuration problems, using the language's diagnostic tools.
- **Professional:** Diagnoses an unfamiliar failure in the language without help, fixes its cause, adds a test that would have caught it, and explains the reasoning.

### Security

`security`: Writing code that withstands misuse: validating input, handling secrets, and avoiding the vulnerabilities common in the language's typical uses.

- **Foundation:** Recognizes that software can be misused and that some input is malicious.
- **Beginner:** Checks that input from users and files has the expected type, length, and range before using it.
- **Intermediate:** Validates and encodes input and output, uses the language's safe APIs for queries, files, and processes, and keeps secrets out of code.
- **Advanced:** Reviews code for common vulnerability classes, such as those in the OWASP Top 10 where they apply, and fixes them, including in dependencies.
- **Professional:** Assesses an unfamiliar codebase in the language for security risks, prioritizes them, fixes them, and explains the threat each fix addresses.

### Maintenance

`maintenance`: Keeping software working and changeable over time: refactoring, managing dependencies, and upgrading versions.

- **Foundation:** Recognizes that code is read and changed after it is written, so it must stay understandable.
- **Beginner:** Makes a small change to existing code without breaking its tests.
- **Intermediate:** Refactors code without changing its behavior, and manages the project's dependencies with the language's package tools.
- **Advanced:** Plans and carries out upgrades of the language version or of dependencies, including their deprecations and breaking changes.
- **Professional:** Takes over an unfamiliar codebase in the language, decides what to improve first, makes those changes safely, and explains the plan.

### Operations

`operations`: Running software outside the developer's machine: configuration, packaging, deployment, logging, and observing it while it runs.

- **Foundation:** Recognizes the difference between running a program on a developer's machine and in production.
- **Beginner:** Runs a program from the command line with its configuration.
- **Intermediate:** Configures a program per environment, packages it with the language's tools, and writes useful logs.
- **Advanced:** Deploys and monitors a service, and diagnoses production problems from logs and metrics.
- **Professional:** Prepares an unfamiliar application in the language for production and explains the operational risks and how each is handled.

### Problem solving

`problem_solving`: The charter's demonstrated mastery: independently solving unfamiliar problems, explaining decisions, troubleshooting failures, and producing maintainable solutions.

- **Foundation:** Recognizes the parts of a problem statement: its inputs, outputs, and constraints.
- **Beginner:** Restates a small problem, breaks it into steps, and solves it with guidance.
- **Intermediate:** Breaks a familiar kind of problem into parts and solves it with limited help.
- **Advanced:** Solves problems with several valid approaches, compares them, and justifies the chosen one.
- **Professional:** Solves an unfamiliar problem in the language without help, explains each decision, troubleshoots the failures met on the way, and leaves a maintainable solution.

### Rules

- Every competency with engineering scope names its `engineering_area` and
  its `language_id`. Engineering proficiency is per language: testing in PHP
  is a different competency from testing in Go. Other competencies cannot
  name an area.
- Engineering evidence counts only for a curriculum of its own language and
  version, as for language competencies. Evidence that names no language
  never counts for an engineering competency.
- A cross-language mapping between engineering competencies may recommend a
  diagnostic assessment in the target language, but it never counts as
  evidence there.
- `apprentice content validate` and `content manifest` report, for each
  taxonomy, the areas no competency covers yet. The report never fails
  validation.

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
only, so it covers none of the [engineering areas](#engineering-areas). The
PHP content package's draft taxonomy defines two engineering competencies,
for testing and maintenance.

## Known limitations and future interfaces

There are no assignment or assessment producers, no bundled software
engineering competencies (the separately installed PHP content package's
draft taxonomy defines two), no automatic links from refresher/migration records, no AI-assisted summary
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
