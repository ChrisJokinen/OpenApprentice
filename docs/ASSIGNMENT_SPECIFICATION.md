# Assignment and Instruction Engine

## Status and dependency boundary

Section 12 implements a local assignment-definition, attempt, interaction,
assistance, and evidence-reference API in `open_apprentice.assignments`. It
integrates with the canonical Section 8 `KnowledgeStore`, Section 9
`CurriculumStore`, and Section 11 competency profile/taxonomy types. Generated
assignments are local drafts; a person must review and explicitly approve them.
No provider request, code execution, grading, or competency award is made.

| Dependency | Status | Assignment Engine use |
| --- | --- | --- |
| Language Knowledge Model | Implemented, selected Go scope | Uses the exact archived snapshot referenced by a curriculum; validates language version and entity references. |
| Curriculum | Implemented, local proposals and reviews | Generates one-objective assignment drafts from a selected curriculum revision. |
| Competency taxonomy/profile | Partially implemented | Uses competency definitions in a local profile. No packaged Go taxonomy is available; generation fails if no reviewed objective mapping exists. |
| Student profile | Partially implemented | Uses local competency profile ID; legacy preference profile remains separate. |
| Agent framework | Implemented infrastructure only | No canonical educational instructor or specialist agents exist. |
| Provider adapters | Implemented typed invocation API | Not called by the assignment CLI; live instruction remains unavailable there. |
| CLI | Implemented local assignment commands | Manages proposals, attempts, hints, assistance, and references; does not execute providers or learner code. |
| Sandbox | Missing | No learner-code execution, test, compile, or lint operation is offered. |
| Persistence | Implemented local JSON files | Private `.apprentice/assignments/` definitions and instances use atomic writes and the existing mutation lock. |
| Assessment | Missing | Evidence is labeled unverified and is not converted into competency evidence or evaluations. |

These are intentional boundaries, not claims that downstream sections or
security controls already exist. In particular, provider permission profiles
are not a sandbox.

## Domain and generation

`Assignment` is a reusable versioned definition, separate from an
`AssignmentInstance`, which identifies the local learner, assignment version,
workspace reference, status, and immutable sequence of attempts. Definitions
record the exact curriculum and language versions, learning objectives,
competencies, canonical knowledge entity IDs, prerequisites, assistance
expectation, deliverables, measurable criteria, verification requirements,
source, snapshot fingerprint, taxonomy version, license, and attribution.

The generator is deterministic and does not invent a competency taxonomy.
It requires a profile competency that maps to the requested objective, checks
the competency references against the exact curriculum and Language Knowledge
Model, and produces a draft with staged guidance. Difficulty and expected
proficiency are distinct. Supported types are guided, independent, debugging,
code review, modification, design, project, and capstone; type-specific
instructions and deliverables are provided, but no language-specific solution
or answer key is generated.

The initial difficulty enum is introductory, basic, intermediate, advanced,
and expert. The generator accepts a caller-selected difficulty without
inferring it from proficiency; educational suitability remains a reviewer
decision. Generated content is a proposal, not a curriculum package, and is
not automatically published.

## Instruction, assistance, and lifecycle

The local instructor workflow records learner questions and explanations and
provides up to three deterministic, progressively stronger reference,
conceptual, and troubleshooting hints (`assignment hint`). Every hint records
its level and source. External assistance can
be recorded at A0–A4, including source, AI-generated or AI-modified code, and
whether the learner later implemented independently. AI code assistance must
be A4 and attributed to an AI provider; A0 and A1 restrictions follow the
Section 11 assistance contract.

## AI guidance from the Instructor

`assignment tutor INSTANCE --question TEXT` asks the Instructor agent through
the selected provider (Q-037). It sends the learner's question, the
assignment's title, description, instructions, constraints, and acceptance
criteria, the hints already given in the attempt, and only files the learner
names with `--context-file`. The CLI shows what will be sent and asks first,
as for `agent run` (Q-034); `--yes` skips the question.

The Instructor explains, asks up to three guiding questions, and suggests a
next step. It never writes code (BUSINESS-003, Q-039): its output contract
has no code field, and a deterministic check refuses a reply containing a
fenced or indented block (one indented line is enough), a declaration or
assignment line, or a line ending in an opening brace or semicolon. A refused
reply is not shown, nothing is added to the attempt, and the agent execution
record is marked failed with `code_in_reply`. The check also applies when the
Instructor is run with `agent run instructor`.

An accepted reply is printed and recorded on the attempt as the learner's
question, a hint provided, and assistance from `ai_provider`. The CLI, not
the AI, sets the level (Q-038): the first 2 replies of an attempt are A2,
conceptual guidance, and later ones A3, guided troubleshooting. The level is
named before the learner agrees to send. If the attempt is replaced, or
gets another AI reply, while the Instructor is answering, the reply is not
recorded and the learner is asked to try again, so it never lands on the
wrong attempt or at the wrong level. The reply is advisory and is never
evidence of the learner's ability (BUSINESS-004).

## Lifecycle

Definitions move from draft to explicitly approved. Instances can be paused,
resumed, submitted, completed by an explicit learner action, retried, or
abandoned. Previous attempts and events remain stored. Completion is not
verification or mastery. Questions and responses are compact event details,
stored locally; avoid entering credentials, personal information, or large
source files. Submitted work is represented by a reference, not copied into
the record.

## Workspace, execution, feedback, and evidence

The current engine records an optional workspace reference but does not create
or modify workspaces and does not inspect referenced paths. Existing project
protection is therefore achieved by not accessing or changing project files.
Assignment validation and code execution are unavailable because there is no
approved sandbox. A submission is never described as tested or passing.

Completion creates evidence records that point to the submission reference
and identify assignment instance, objective, competency, language/version,
timestamp, assistance level, and the absence of verification. These records
are not `CompetencyEvidence`, do not update a competency profile, and do not
infer outcomes. Section 13 must validate provenance and assistance before
interpreting any evidence. No AI or human code-review feedback integration is
available yet.

## CLI

After a local competency profile includes reviewed objective-to-competency
mappings, the local workflow is:

```text
apprentice assignment generate CURRICULUM_ID OBJECTIVE_ID
  [--curriculum-version VERSION] [--competency ID]
  [--type ASSIGNMENT_TYPE] [--difficulty LEVEL]
  [--expected-assistance A0|A1|A2|A3|A4]
apprentice assignment list
apprentice assignment show ASSIGNMENT_ID [--version VERSION]
apprentice assignment approve ASSIGNMENT_ID [--version VERSION] [--yes]
apprentice assignment start ASSIGNMENT_ID [--version VERSION]
apprentice assignment hint INSTANCE_ID
apprentice assignment question INSTANCE_ID TEXT
apprentice assignment explain INSTANCE_ID TEXT
apprentice assignment assistance INSTANCE_ID --level LEVEL --source SOURCE --detail TEXT
apprentice assignment submit INSTANCE_ID WORK_REFERENCE
apprentice assignment complete INSTANCE_ID
apprentice assignment pause|resume|retry|abandon INSTANCE_ID
apprentice assignment status [INSTANCE_ID]
apprentice assignment history ASSIGNMENT_ID
```

`generate` saves an unapproved draft and refuses to replace an existing
definition. `approve` requires interactive confirmation or `--yes`. `start`
requires an approved assignment and local competency profile. `submit`
records a reference; it does not read code or run a command. `complete` records
learner workflow completion and explicitly reports that verification did not
occur. The workspace reference is optional metadata, not a workspace manager.

## Verification and limitations

Deterministic unit tests use the bundled Go curriculum and its archived
knowledge snapshot, plus a synthetic competency profile fixture because no
Go taxonomy is shipped. They cover objective/competency/LKM linkage, invalid
references, draft approval, lifecycle transitions, staged hints, assistance
provenance, attempt preservation, and unverified evidence. Instructor
tutoring is tested with a fake provider. These tests do not establish real
Go execution, a sandbox, a real provider's guidance quality, or competency
achievement.
