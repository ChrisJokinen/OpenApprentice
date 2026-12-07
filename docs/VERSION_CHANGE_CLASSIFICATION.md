# Version change classification

The Section 10 change model retains the Section 8 change and evidence records.
Every classification links to a canonical `change_id`, affected entity,
release, evidence IDs, verification status, and knowledge-model fingerprint.
The planning code adds classifications; it does not rewrite the canonical
change type.

| Classification | Meaning and deterministic source |
| --- | --- |
| `added` | Canonical change type is `added`; adoption is not assumed |
| `changed` | A canonical change is modified, replaced, behavior/API changed, clarified, or otherwise not added/deprecated/removed |
| `deprecated` | Canonical change type is `deprecated` |
| `removed` | Canonical change type is `removed` |
| `experimental` | The affected entity is explicitly experimental at the change's target version |
| `compatibility` | The canonical change includes a compatibility-impact statement; this alone is not a breaking-change finding |
| `toolchain` | Affected entity is a toolchain or the canonical type is implementation-changed |
| `ecosystem` | Affected entity is a standard-library package or API |
| `recommendation` | The canonical migration-relevance text explicitly indicates a recommendation or discouragement |

An entity can carry multiple classifications. No classification is inferred
from an AI explanation.

## Impact and required action

| Impact | Meaning |
| --- | --- |
| `informational` | Evidence-backed addition or other change with no known required project action |
| `low` | Evidence-backed change with no recorded project-specific consequence |
| `moderate` | Evidence-backed deprecation or API/behavior change needing review |
| `high` | Evidence-backed removal; project use must be checked |
| `critical` | Reserved for a verified severe consequence; not assigned by current rules |
| `unknown` | Evidence is absent or not in a recognized documented/observed/verified state |

Action requirements are `mandatory`, `recommended`, `optional`,
`informational`, `investigate`, or `unknown`. A removal may require a project
inspection task, but never proves the project uses that feature. Current Go
changes are predominantly optional additions; the Go model has no represented
deprecated or removed features. Compatibility-only plans therefore do not
turn optional additions into required migration work.
