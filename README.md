# OpenApprentice

An open-source, AI-driven programming apprenticeship framework that discovers
language knowledge, builds adaptive curricula, teaches through practical
assignments, evaluates demonstrated competency, and tracks long-term learning
progress.

## Development

Read the [project charter](docs/PROJECT_CHARTER.md) and
[development guide](docs/DEVELOPMENT.md) before contributing. Contribution
expectations and local checks are in [CONTRIBUTING.md](CONTRIBUTING.md).
Do not submit student records, private learning data, credentials, or
submissions to this repository; see [SECURITY.md](SECURITY.md) for private
vulnerability reporting.

## CLI

Install the package in the active Python environment and run the CLI:

```sh
python -m pip install .
apprentice --help
apprentice init --path ./my-learning
```

`open-apprentice` is also available as an executable alias. See the
[CLI specification](docs/CLI_SPECIFICATION.md) for setup, commands, local
storage, and current scope.
