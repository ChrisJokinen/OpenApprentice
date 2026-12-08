# OpenApprentice Project Charter and Requirements

## Status and purpose

This charter defines the project's confirmed purpose, requirements, and boundaries.
It is a specification, not an implementation or architecture design. Statements
identified as proposals or open questions require human decisions; they are not
approved implementation choices.

## Project identity and vision

- **Project name:** OpenApprentice
- **Repository:** `open-apprentice`
- **Description:** An open-source, AI-driven programming apprenticeship framework
  that discovers programming language knowledge, builds adaptive curricula, teaches
  through practical assignments, evaluates demonstrated competency, and tracks
  long-term learning progress.
- **Software license:** MIT License, as provided in the repository's `LICENSE`.

OpenApprentice aims to help people develop genuine programming and software
engineering competency. It should discover languages and their capabilities,
retrieve authoritative sources, inspect installed language tools, and build
structured knowledge models and curricula. It should teach through practical
assignments, evaluate evidence, identify strengths and weaknesses, adapt
instruction, measure retention, support language-version transitions, and improve
curricula using privacy-preserving aggregate learning statistics.

The goal is not merely to generate code for students. Students should develop the
ability to understand, implement, troubleshoot, explain, and independently
maintain software.

## Users and learning objectives

The framework must support complete beginners; programmers learning another
language; developers who already know the target language; developers returning
after time away; developers upgrading from an older language version; experienced
developers seeking advanced mastery; and teams or organizations developing
professional skills. Individual and organizational use must not require a
centralized hosted service.

The following objectives must be tracked separately:

1. **Programming language proficiency:** understanding and using a particular
   language's syntax, semantics, types, runtime, standard library, ecosystem,
   and tooling.
2. **Software engineering proficiency:** designing, implementing, testing,
   debugging, securing, maintaining, and operating software.
3. **Professional readiness:** applying programming and engineering knowledge
   in realistic development environments.
4. **Demonstrated mastery:** independently solving unfamiliar problems, explaining
   decisions, troubleshooting failures, and producing maintainable solutions.

Proficiency in one language must not automatically imply equivalent proficiency
in another.

## Learning modes

The framework must support learning from scratch, language refreshers, version
upgrades and migrations, initial proficiency assessment, targeted competency
improvement, advanced and expert study, and general software engineering
development. Students must not be forced through material they have already
demonstrated they understand.

## Operating principles

- **Evidence-based learning:** progression depends on demonstrated competency,
  not lesson completion or time spent alone.
- **Student independence:** distinguish independent work from work completed with
  substantial AI assistance.
- **AI as instructor, not replacement developer:** AI should explain, guide,
  question, review, and provide progressive hints; it should not automatically
  complete assignments for students.
- **Adaptive learning:** adapt curricula and assignments to observed strengths,
  weaknesses, assessment results, and retention.
- **Deterministic verification:** use actual compilers, runtimes, tests, static
  analysis, and other deterministic tools wherever possible. AI opinion alone
  must not establish mastery.
- **Language accuracy:** trace language facts to authoritative sources and
  applicable versions; distinguish AI-generated explanations and recommendations
  from verified language behavior.
- **Provider independence:** do not tie the framework to one AI vendor or model.
- **Local-first student privacy:** keep student records and learning history
  under student control; sharing must be explicitly opt-in.
- **Human oversight:** AI augments rather than eliminates meaningful human
  assessment and curriculum review.

## Environment and extensibility requirements

The initial framework should be CLI-based, independent of any particular IDE;
students may use their preferred editor. Initial AI provider targets are GitHub
Copilot CLI and Claude Code, and the initial language proof of concept is Go.
The architecture must accommodate additional languages and providers without
redesigning the core framework.

The project must not require operating its own AI model or AI subscription
service. It must use each provider's supported authentication and execution
mechanisms.

## Language intelligence and curriculum discovery

The framework should construct and maintain curricula using official language
specifications, documentation, standard library documentation, release notes and
migration guides; compiler and runtime inspection; execution and behavioral
testing; and AI model knowledge for interpretation, explanations, and curriculum
proposals.

Generated curricula must distinguish verified language facts,
implementation-specific behavior, version-specific behavior, AI-generated
teaching recommendations, and unverified or uncertain information. Source
provenance and validation information must be preserved. Not every language has
a formal specification: authoritative official documentation or reference
implementations must also be supported where applicable.

## Competency and assessment

The framework should eventually evaluate understanding, implementation,
application, troubleshooting, independence, and retention. It should recognize
knowledge, implementation, reasoning, testing, engineering, retention, and
independence gaps.

Completion with AI assistance must not automatically be treated as evidence
that a student can independently perform the same work. Assessments should
combine competency evidence with deterministic verification where possible and
meaningful human oversight.

## Privacy, community feedback, and telemetry

Community contributions and optional aggregate learning statistics should help
improve the project. The repository may receive framework bug reports, feature
requests, usability feedback, curriculum improvement proposals, aggregate
language difficulty and assignment effectiveness statistics, commonly
encountered programming difficulties, and aggregate retention and assessment
trends.

The repository must not receive student names or personal information, individual
competency records, student source code or assignment submissions, private
learning histories, AI conversations, student-specific lesson histories, or
copies of student-specific curriculum material. GitHub must not be treated as a
student database. Curriculum content and student learning data must remain
separate from repository feedback and telemetry.

Telemetry must be explicitly opt-in, minimized, and aggregated before
transmission. Sharing permitted aggregate statistics must not disclose student
information or lesson content.

## Open-source and licensing commitments

The framework must be open source, free to use for any purpose, modify, and
redistribute, available for commercial and noncommercial use, independent of a
proprietary hosted platform, and extensible through community contributions.
The MIT license governs the software, including use in proprietary products,
subject to its requirements. Users must not be required to contribute
modifications, curricula, or learning statistics back to the project.

Curriculum and educational material should be separately licensable.
**Approved default:** CC BY 4.0 for original educational materials owned by the
project, approved by the maintainer on 2026-12-08 (ADR 0010). Third-party
documentation, specifications, and examples retain their original licensing and
attribution requirements.

## Scope and boundaries

### Long-term scope

The long-term project includes CLI and environment management; AI provider
adapters; agent orchestration; language intelligence and knowledge models;
curriculum generation and management; student profiling and competency tracking;
assignment and instruction; assessment and verification; adaptive learning;
retention analysis; privacy-preserving telemetry; repository feedback;
sandboxed code execution; and open-source governance.

### Initial scope

The initial implementation should prove the architecture with one language and
one AI provider before expanding. Go is the language proof of concept; the
initial provider targets are GitHub Copilot CLI and Claude Code. This charter
does not select which provider to use first or require all long-term capabilities
in the initial implementation.

### Explicit initial non-goals

- Building a proprietary foundation model or a replacement IDE.
- Requiring IDE extensions or a centralized student account platform.
- Requiring students to upload their source code.
- Selling programming courses or requiring a paid AI subscription through
  OpenApprentice itself.
- Automatically certifying professional qualifications.
- Treating AI-generated grades as authoritative without independent evidence.
- Requiring every language curriculum to be manually authored.

## Success criteria

The project should ultimately demonstrate that:

1. A developer can clone the repository and initialize the framework.
2. It can detect a supported language and its installed version.
3. It can retrieve and analyze authoritative language documentation.
4. It can create a structured language knowledge model.
5. It can generate a proposed curriculum.
6. It can teach a practical assignment through an AI CLI.
7. It can execute and evaluate student code.
8. It can record competency evidence locally.
9. It can identify demonstrated strengths and weaknesses.
10. It can select subsequent assignments based on learning needs.
11. It can assess independent ability separately from AI-assisted completion.
12. It can retain competency history across learning sessions.
13. It can support additional languages and AI providers through extensible
    interfaces.
14. It can share permitted aggregate statistics without disclosing student
    information or lesson content.

## Open Questions and Decisions Required

The maintainer answered each question below on 2026-12-08. The full answers
are recorded in `.ai-spec/questions/resolved.yaml` under the identifier shown;
new open questions are recorded in `.ai-spec/questions/open.yaml`.

- Which initial AI provider should be used for the first Go proof of concept,
  and what minimum capabilities should that proof demonstrate?
  **Answered (Q-001):** Claude Code first, then Copilot CLI. The proof shows an
  instructor giving progressive hints without writing code and a test evaluator
  explaining real `go test` results; both outputs are advisory, never
  competency evidence.
- Which original educational materials will the project own, and should CC BY
  4.0 be approved as their default license? How will separately licensed and
  third-party materials be identified and attributed?
  **Answered (Q-005, ADR 0010):** CC BY 4.0 for the project's original
  educational material; software stays MIT. Third-party material is copied
  only when its license is recorded and permits it, with attribution;
  otherwise it is cited by link.
- What evidence, assistance disclosures, human review, and thresholds are
  sufficient for each competency dimension and for independent mastery?
  **Answered (Q-003):** competent or higher requires two independent passing
  deterministic demonstrations on different tasks at least seven days apart,
  plus one explanation by the learner. Human review is required for the top
  two levels and any mastery claim. Courses may raise these thresholds, never
  lower them.
- How should optional aggregate statistics be defined and checked to prevent
  disclosure or re-identification, especially for small cohorts? Who approves
  what may be shared and where?
  **Answered (Q-004, ADR 0007):** only an organization or instructor
  aggregates its own cohort, with a minimum cohort of 10, ISO-week buckets,
  fixed categories, and complement suppression. The data owner approves each
  export; maintainers approve accepted categories. Submission is manual, by
  issue or pull request.
- What sandboxing and resource-isolation guarantees are required before executing
  untrusted student code?
  **Answered (Q-002, ADR 0005):** a container by default with no network, no
  access to records or credentials, a disposable workspace copy, resource and
  time limits, and verified cleanup, each tested before it is claimed. A
  learner may opt in to running only their own code unisolated, and the run is
  recorded as such.
- What governance and review process will approve curricula, language sources,
  contributions, and changes to these requirements?
  **Answered (Q-006):** a pull request approved by a maintainer; AI-generated
  content needs a named human reviewer; charter and rule changes need explicit
  approval and a resolved question. A learner's local approval covers only
  their own use.
