# Contributing to OpenApprentice

Thank you for helping improve OpenApprentice. Contributions to the framework,
agent definitions, language integrations, curriculum, documentation, and
security controls all follow the same review and privacy expectations.

## Before you start

1. Read `README.md`, `docs/PROJECT_CHARTER.md`, and the applicable sections of
   [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md).
2. Check for an existing issue or specification and inspect the affected code,
   tests, and configuration. The architecture document and ADRs referenced by
   the charter are not yet present; do not treat an unapproved design choice as
   settled.
3. For substantial work, propose a feature specification and implementation
   plan before coding. Ask maintainers to resolve architectural or policy
   questions rather than making unapproved changes.

## Make a change

- Keep changes focused and avoid unrelated reformatting or modules.
- Add or update tests for behavior changed, and documentation for changed
  interfaces, workflows, configuration, or limitations.
- Do not commit credentials, personal information, student records, private
  learning histories, student submissions, or real user conversations.
  Examples and fixtures must use synthetic data.
- Do not introduce dependencies without explaining the need, licensing, and
  runtime impact. Provider-specific dependencies must remain optional.
- Do not weaken security or privacy controls to simplify implementation.
- Do not create branches or commits automatically in an AI-assisted session
  unless the contributor explicitly authorizes it.

## Run checks

Use Python 3.11 or newer. From the repository root, install the development
extras and the PHP adapter plugin in `plugins/php/`, whose tests `pytest`
also collects, and run:

```sh
python -m pip install -e ".[dev]" -e plugins/php
ruff check .
ruff format --check .
mypy src/open_apprentice plugins/php/src/open_apprentice_php
pytest
python scripts/validate_repository.py
```

Run the documentation workflow's Markdown and local-link checks when editing
documentation. Record only checks that were actually executed and report
failures and skipped checks honestly.

## Pull requests

Open a pull request using the repository template. Include a concise summary,
related issue/specification, affected components, executed tests, documentation
updates, security/privacy impact, breaking changes, and known limitations.
Keep reviewable changes small. Respond to feedback and update the change
without obscuring the original scope.

Reviewers should verify behavior and tests, compatibility, architectural
boundaries, attribution, and privacy. A green check does not replace review.
Maintainers control merges, release tags, and publication; contributors should
not assume their branch will be merged automatically.

## Issues and feedback

Use the closest issue form for bug reports, feature requests, curriculum
feedback, or framework feedback. Share sanitized diagnostics only. Never
include API credentials, private source code, student work, student records,
personal information, conversations, or private lesson histories.

## License and attribution

Software is provided under the repository's [MIT License](LICENSE). The
project's original educational material (knowledge models, curricula,
competency taxonomies, assignments, and assessments) is provided under the
[CC BY 4.0 license](LICENSE-CONTENT); the [README](README.md#license) lists
what each covers.

Contributions are accepted under the license of what they change (inbound
equals outbound): a code change under MIT, a change to educational material
under CC BY 4.0. Contributors must have the right to submit their work.

Third-party material keeps its own license. Copy it only when its license is
recorded and permits reuse, and give attribution. Cite a source whose license
is unknown by link and never copy it; public availability is not permission to
copy. Curricula and competency taxonomies have a `license` field; set it to
`"CC-BY-4.0"` in new project-original material. Do not edit a shipped
curriculum revision in place; publish a new revision. Ask maintainers before submitting
material whose licensing is unclear.
