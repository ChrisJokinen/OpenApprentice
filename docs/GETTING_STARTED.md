# Getting started

This guide takes you from a fresh clone to a local study environment for Go.
It also says plainly what does not work yet, so you know what to expect.

OpenApprentice is an early proof of concept. Today it can set up a private
study environment and show you an evidence-backed Go curriculum. It cannot yet
give you assignments, run your code, or talk to an AI tutor. Those parts are
planned; see [What does not work yet](#what-does-not-work-yet).

## What you need

- Python 3.11 or later.
- Git, to clone the repository.
- Go, if you want to write and run Go code while you study. OpenApprentice
  does not need Go to show the curriculum.
- An AI coding CLI (Claude Code or GitHub Copilot CLI) is optional. It is
  detected but not used yet.

## Install

Clone the repository and install it into a virtual environment:

```sh
git clone https://github.com/ChrisJokinen/OpenApprentice.git
cd OpenApprentice
python -m venv .venv
. .venv/bin/activate
python -m pip install .
apprentice --help
```

On Windows, activate the environment with `.venv\Scripts\activate` instead.
`open-apprentice` works as an alias for `apprentice`.

## Create your study environment

Choose a folder for your learning records. It can be anywhere; it does not
need to be inside the repository.

```sh
apprentice init --path ~/go-study
```

This creates `~/go-study/.apprentice/` for your records and
`~/go-study/workspace/` for your code. Everything stays on your computer.
Nothing is sent anywhere.

Every later command needs to know which environment to use. Either run the
commands from inside `~/go-study`, or pass `--path ~/go-study` after the
command name, for example `apprentice status --path ~/go-study`. The examples
below assume you are inside the folder.

Check that it worked:

```sh
cd ~/go-study
apprentice status
apprentice doctor
```

`doctor` lists the tools it found. A warning for a missing optional tool such
as `claude` or `copilot` is expected.

## Set up Go study

Register Go and choose how you want to learn:

```sh
apprentice language add go
apprentice mode list
apprentice mode select learn_from_scratch
```

The modes are `learn_from_scratch`, `language_refresher`, `version_upgrade`,
`proficiency_assessment`, `targeted_competency_improvement`, and
`advanced_study`. Today the mode is recorded but does not change what the
tool suggests.

## Explore what to study

OpenApprentice ships a Go knowledge model built from the Go specification
and release notes, and a Go curriculum generated from it.

```sh
apprentice knowledge show go
apprentice curriculum list
apprentice curriculum paths go-go1-27-curriculum
apprentice curriculum objectives go-go1-27-curriculum
```

- `curriculum paths` lists learning paths: the whole modeled scope, the
  language core, and short specializations such as concurrency and error
  handling.
- `curriculum objectives` lists each learning objective with its level, its
  prerequisites, and the source it is based on. Use this list as your study
  plan: read the cited source, then write small Go programs in
  `workspace/` that use the feature.

The curriculum is marked `generated`. That means no human has reviewed it
yet, so treat it as a guide, not a syllabus.

If you already know some Go, a refresher plan picks objectives for you:

```sh
apprentice refresh go --level beginner --mode quick
```

It prints the plan as JSON. Its `objective_ids` list is your study order.
For moving between Go versions, see `apprentice migrate --help` and the
[version migration specification](VERSION_MIGRATION_SPECIFICATION.md).

## Record your study sessions

Start a session when you sit down to study and stop it when you finish:

```sh
apprentice start
apprentice stop
apprentice progress
```

`progress` shows your registered languages, mode, and session history.

## Your data

Your records live only in `.apprentice/` in your study folder. To see what is
stored and take a copy:

```sh
apprentice privacy inspect
apprentice records export ~/go-study-sessions.json
```

`records export` writes your session records to the file you name and never
overwrites an existing file.

Never commit your study folder or its records to this repository, or to any
public repository.

## What does not work yet

These parts of the learning loop are not built yet. Each one is tracked as
a work item in [`.ai-spec/work/backlog.yaml`](../.ai-spec/work/backlog.yaml).

- **Assignments.** `apprentice assignment generate` fails with "requires a
  reviewed local competency profile". No Go competency set ships yet
  (WORK-001), so the tool cannot link objectives to skills it can assess.
- **Running and checking your code.** Nothing runs your code or `go test`
  for you yet (WORK-004). Run `go test` yourself.
- **AI tutoring.** Providers are detected but never called from the CLI
  (WORK-005, WORK-006).
- **Assessments and progress tracking.** Competency, strengths, gaps, and
  recommendations stay empty until assignments and assessments work.

## Where to go next

- [CLI specification](CLI_SPECIFICATION.md): every command and its options.
- [Curriculum specification](CURRICULUM_SPECIFICATION.md): how the
  curriculum is built and reviewed.
- [Project charter](PROJECT_CHARTER.md): what OpenApprentice aims to become.
- [Development guide](DEVELOPMENT.md) and
  [the AI specification guide](AI_SPEC.md): if you want to help build it.
