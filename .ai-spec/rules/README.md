# Rules

Rules in this directory are binding for changes to the repository. A change
that would violate one is raised as a question before it is built.

| Category | File | Confidence | Source |
| --- | --- | --- | --- |
| Business (`BUSINESS-###`) | `business/BUSINESS.yaml` | authoritative | Project charter |
| Security (`SECURITY-###`) | `security/SECURITY.yaml` | authoritative or confirmed, per rule | Charter; architecture section 14 |
| Architecture (`ARCH-###`) | `architecture/ARCHITECTURE.yaml` | confirmed | Architecture section 2 |
| Verification gate | [build/verification-gate.md](build/verification-gate.md) | authoritative | Workflow |
| Git workflow | [build/git-workflow.md](build/git-workflow.md) | authoritative | Workflow |
| Specification governance | [build/spec-governance.md](build/spec-governance.md) | authoritative | Workflow |

Coding conventions, testing practice, and dependency policy are not repeated
here. They live in the [development guide](../../docs/DEVELOPMENT.md), which
remains authoritative for them.

Architecture decisions are recorded as ADRs in
[docs/architecture/decisions](../../docs/architecture/decisions/README.md).
