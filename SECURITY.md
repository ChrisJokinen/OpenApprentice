# Security Policy

## Reporting a vulnerability

Do not report suspected vulnerabilities in public issues. If GitHub private
vulnerability reporting is enabled for this repository, use its **Report a
vulnerability** option to contact maintainers privately. Include a concise
description, affected component and version, reproduction steps that do not
expose real user data, and potential impact. Do not include credentials,
student records, private source code, or other personal information in the
report.

If GitHub private vulnerability reporting is unavailable, contact a repository
maintainer through a verified private channel listed on the repository
organization profile. Do not publish exploit details while a report is being
reviewed.

## Scope and response

Report issues involving framework code, provider and language boundaries,
unsafe execution or sandboxing, student-data isolation, secrets, telemetry
filtering, and repository automation. Maintainers will acknowledge reports,
assess severity and impact, coordinate a fix, and communicate disclosure
timing with the reporter. Response targets and supported-release windows have
not yet been established.

Do not test against systems or data you do not own or have explicit permission
to assess. Do not access, retain, or disclose real student data as part of
security testing. Use synthetic fixtures and isolated environments.

## Security practices

Never commit secrets or personal learning data. `.gitignore` is not a security
boundary; review staged changes and use CI secret scanning. If a secret is
exposed, revoke or rotate it immediately and notify maintainers privately.
Removing it from the latest commit does not remove it from repository history.

Security-sensitive changes require focused tests and review. Sandbox guarantees
and data-protection requirements remain open architecture decisions; do not
claim that untrusted student code is safely isolated until those guarantees are
specified and verified.
