"""Typed, version-aware language knowledge contracts and validation."""

from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TypeAlias, cast

from open_apprentice.environment import packaged_validator
from open_apprentice.errors import ConfigurationError, InvalidInputError
from open_apprentice.language_intelligence.models import EvidenceType


class AssertionStatus(StrEnum):
    DOCUMENTED = "documented"
    OBSERVED = "observed"
    BEHAVIORALLY_VERIFIED = "behaviorally_verified"
    INFERRED = "inferred"
    AI_INTERPRETATION = "ai_interpretation"
    UNVERIFIED = "unverified"
    CONFLICTING = "conflicting"


class EntityKind(StrEnum):
    FEATURE = "feature"
    SYNTAX = "syntax"
    SEMANTIC = "semantic"
    TYPE = "type"
    LIBRARY_PACKAGE = "library_package"
    API = "api"
    TOOLCHAIN = "toolchain"
    CONCEPT = "concept"


class VersionState(StrEnum):
    INTRODUCED = "introduced"
    AVAILABLE = "available"
    CHANGED = "changed"
    DEPRECATED = "deprecated"
    REMOVED = "removed"
    EXPERIMENTAL = "experimental"
    IMPLEMENTATION_SPECIFIC = "implementation_specific"
    # The evidence shows the entity did not exist yet in this version.
    ABSENT = "absent"
    UNKNOWN = "unknown"


# States in which an entity exists in a version.
_EXISTS = frozenset(
    {
        VersionState.INTRODUCED,
        VersionState.AVAILABLE,
        VersionState.CHANGED,
        VersionState.DEPRECATED,
        VersionState.EXPERIMENTAL,
        VersionState.IMPLEMENTATION_SPECIFIC,
    }
)


class RelationType(StrEnum):
    REQUIRES = "requires"
    DEPENDS_ON = "depends_on"
    EXTENDS = "extends"
    IMPLEMENTS = "implements"
    USES = "uses"
    RELATED_TO = "related_to"
    ALTERNATIVE_TO = "alternative_to"
    INTRODUCED_BY = "introduced_by"
    REPLACED_BY = "replaced_by"
    DEPRECATED_BY = "deprecated_by"
    REMOVED_BY = "removed_by"
    COMPATIBLE_WITH = "compatible_with"
    INCOMPATIBLE_WITH = "incompatible_with"
    SUPERSEDES = "supersedes"
    COMMONLY_CONFUSED_WITH = "commonly_confused_with"


class RelationBasis(StrEnum):
    TECHNICAL_DEPENDENCY = "technical_dependency"
    CONCEPTUAL_PREREQUISITE = "conceptual_prerequisite"
    LEARNING_SEQUENCE = "learning_sequence"
    HISTORICAL = "historical"


class VerificationResult(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    INDETERMINATE = "indeterminate"
    NOT_RUN = "not_run"


class CompletenessStatus(StrEnum):
    NOT_STARTED = "not_started"
    DISCOVERED = "discovered"
    PARTIALLY_REPRESENTED = "partially_represented"
    EVIDENCE_INCOMPLETE = "evidence_incomplete"
    VERIFIED_FOR_SELECTED_SCOPE = "verified_for_selected_scope"
    COMPLETE_FOR_DECLARED_SCOPE = "complete_for_declared_scope"
    NOT_APPLICABLE = "not_applicable"


class ChangeType(StrEnum):
    ADDED = "added"
    MODIFIED = "modified"
    DEPRECATED = "deprecated"
    REMOVED = "removed"
    REPLACED = "replaced"
    BEHAVIOR_CHANGED = "behavior_changed"
    API_CHANGED = "api_changed"
    IMPLEMENTATION_CHANGED = "implementation_changed"
    DOCUMENTATION_CLARIFIED = "documentation_clarified"


class SupportStatus(StrEnum):
    CURRENT = "current"
    MAINTENANCE = "maintenance"
    END_OF_LIFE = "end_of_life"
    EXPERIMENTAL = "experimental"
    UNKNOWN = "unknown"


JsonValue: TypeAlias = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)


@dataclass(frozen=True)
class LanguageMetadata:
    language_id: str
    name: str
    description: str
    language_family: str | None
    paradigms: tuple[str, ...]
    typing_classification: str
    execution_model: str
    specification_status: str
    official_website: str
    primary_documentation: tuple[str, ...]
    known_implementations: tuple[str, ...]
    current_versions: tuple[str, ...]
    metadata_version: str
    version_scheme: str


@dataclass(frozen=True)
class LanguageVersion:
    version_id: str
    release_date: str | None
    support_status: SupportStatus
    specification_revision: str | None
    applicable_implementations: tuple[str, ...]
    documentation_refs: tuple[str, ...]
    compatibility_notes: str


@dataclass(frozen=True)
class VersionStateRecord:
    version_id: str
    state: VersionState
    evidence_refs: tuple[str, ...]
    notes: str | None = None


@dataclass(frozen=True)
class KnowledgeEntity:
    entity_id: str
    name: str
    kind: EntityKind
    description: str
    assertion_status: AssertionStatus
    versions: tuple[VersionStateRecord, ...]
    evidence_refs: tuple[str, ...]
    category: str | None = None
    syntax: str | None = None
    grammar_reference: str | None = None
    semantics: str | None = None
    signature: str | None = None
    package_id: str | None = None
    standard_library: bool | None = None
    type_refs: tuple[str, ...] = ()
    replacement_ids: tuple[str, ...] = ()
    tool_role: str | None = None


@dataclass(frozen=True)
class KnowledgeEvidence:
    evidence_id: str
    source_type: EvidenceType
    source_identifier: str
    source_url: str | None
    publisher: str | None
    applicable_version: str | None
    toolchain_version: str | None
    retrieved_at: str | None
    publication_date: str | None
    content_hash: str | None
    excerpt_reference: str | None
    verification_method: str
    verification_result: VerificationResult
    license: str | None


@dataclass(frozen=True)
class KnowledgeRelationship:
    source_id: str
    target_id: str
    relationship_type: RelationType
    basis: RelationBasis
    versions: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    verification_status: AssertionStatus
    confidence: float | None
    explanation: str | None = None


@dataclass(frozen=True)
class VersionChange:
    change_id: str
    language_id: str
    previous_version: str | None
    target_version: str
    affected_entity: str
    change_type: ChangeType
    description: str
    technical_impact: str | None
    compatibility_impact: str | None
    migration_relevance: str
    evidence_refs: tuple[str, ...]
    verification_status: AssertionStatus


@dataclass(frozen=True)
class KnowledgeExample:
    example_id: str
    version_id: str
    related_entity: str
    purpose: str
    code: str
    expected_behavior: str
    source_attribution: str
    ownership: str
    verification_status: VerificationResult
    test_reference: str | None
    license: str | None
    evidence_refs: tuple[str, ...]


@dataclass(frozen=True)
class KnowledgeConflict:
    conflict_id: str
    entity_id: str
    evidence_refs: tuple[str, ...]
    claims: tuple[str, ...]
    applicable_versions: tuple[str, ...]
    resolved: bool
    resolution: str | None = None


@dataclass(frozen=True)
class ScopeArea:
    area_id: str
    status: CompletenessStatus
    notes: str


@dataclass(frozen=True)
class KnowledgeScope:
    declared_scope: tuple[str, ...]
    areas: tuple[ScopeArea, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class LanguageKnowledge:
    schema_version: int
    language: LanguageMetadata
    versions: tuple[LanguageVersion, ...]
    entities: tuple[KnowledgeEntity, ...]
    relationships: tuple[KnowledgeRelationship, ...]
    evidence: tuple[KnowledgeEvidence, ...]
    changes: tuple[VersionChange, ...]
    examples: tuple[KnowledgeExample, ...]
    conflicts: tuple[KnowledgeConflict, ...]
    scope: KnowledgeScope
    extensions: dict[str, JsonValue]

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> LanguageKnowledge:
        validate_knowledge_document(raw)
        known = {
            "schema_version",
            "language",
            "versions",
            "entities",
            "relationships",
            "evidence",
            "changes",
            "examples",
            "conflicts",
            "scope",
        }
        language_raw = cast(dict[str, object], raw["language"])
        scope_raw = cast(dict[str, object], raw["scope"])
        return cls(
            schema_version=cast(int, raw["schema_version"]),
            language=LanguageMetadata(
                language_id=cast(str, language_raw["language_id"]),
                name=cast(str, language_raw["name"]),
                description=cast(str, language_raw["description"]),
                language_family=cast(str | None, language_raw["language_family"]),
                paradigms=tuple(cast(list[str], language_raw["paradigms"])),
                typing_classification=cast(str, language_raw["typing_classification"]),
                execution_model=cast(str, language_raw["execution_model"]),
                specification_status=cast(str, language_raw["specification_status"]),
                official_website=cast(str, language_raw["official_website"]),
                primary_documentation=tuple(
                    cast(list[str], language_raw["primary_documentation"])
                ),
                known_implementations=tuple(
                    cast(list[str], language_raw["known_implementations"])
                ),
                current_versions=tuple(
                    cast(list[str], language_raw["current_versions"])
                ),
                metadata_version=cast(str, language_raw["metadata_version"]),
                version_scheme=cast(str, language_raw["version_scheme"]),
            ),
            versions=tuple(
                LanguageVersion(
                    version_id=cast(str, item["version_id"]),
                    release_date=cast(str | None, item["release_date"]),
                    support_status=SupportStatus(cast(str, item["support_status"])),
                    specification_revision=cast(
                        str | None, item["specification_revision"]
                    ),
                    applicable_implementations=tuple(
                        cast(list[str], item["applicable_implementations"])
                    ),
                    documentation_refs=tuple(
                        cast(list[str], item["documentation_refs"])
                    ),
                    compatibility_notes=cast(str, item["compatibility_notes"]),
                )
                for value in cast(list[object], raw["versions"])
                for item in [cast(dict[str, object], value)]
            ),
            entities=tuple(
                _entity_from_dict(cast(dict[str, object], item))
                for item in cast(list[object], raw["entities"])
            ),
            relationships=tuple(
                _relationship_from_dict(cast(dict[str, object], item))
                for item in cast(list[object], raw["relationships"])
            ),
            evidence=tuple(
                _evidence_from_dict(cast(dict[str, object], item))
                for item in cast(list[object], raw["evidence"])
            ),
            changes=tuple(
                _change_from_dict(cast(dict[str, object], item))
                for item in cast(list[object], raw["changes"])
            ),
            examples=tuple(
                _example_from_dict(cast(dict[str, object], item))
                for item in cast(list[object], raw["examples"])
            ),
            conflicts=tuple(
                _conflict_from_dict(cast(dict[str, object], item))
                for item in cast(list[object], raw["conflicts"])
            ),
            scope=KnowledgeScope(
                declared_scope=tuple(cast(list[str], scope_raw["declared_scope"])),
                areas=tuple(
                    ScopeArea(
                        area_id=cast(str, area["area_id"]),
                        status=CompletenessStatus(cast(str, area["status"])),
                        notes=cast(str, area["notes"]),
                    )
                    for item in cast(list[object], scope_raw["areas"])
                    for area in [cast(dict[str, object], item)]
                ),
                limitations=tuple(cast(list[str], scope_raw["limitations"])),
            ),
            extensions={
                key: cast(JsonValue, value)
                for key, value in raw.items()
                if key not in known
            },
        )

    def to_dict(self) -> dict[str, JsonValue]:
        value = _json_value(self)
        assert isinstance(value, dict)
        value.pop("extensions", None)
        value.update(self.extensions)
        return value

    def version(self, version_id: str) -> LanguageVersion:
        for version in self.versions:
            if version.version_id == version_id:
                return version
        known = ", ".join(item.version_id for item in self.versions)
        raise InvalidInputError(
            f"Unknown {self.language.name} language version {version_id!r}; "
            f"known versions: {known or 'none'}."
        )

    def entities_at(
        self, version_id: str, *, kind: EntityKind | None = None
    ) -> tuple[tuple[KnowledgeEntity, VersionState], ...]:
        self.version(version_id)
        results: list[tuple[KnowledgeEntity, VersionState]] = []
        for entity in self.entities:
            if kind is not None and entity.kind != kind:
                continue
            state = next(
                (
                    item.state
                    for item in entity.versions
                    if item.version_id == version_id
                ),
                VersionState.UNKNOWN,
            )
            results.append((entity, state))
        return tuple(results)

    def feature(self, feature_id: str) -> KnowledgeEntity:
        for entity in self.entities:
            if entity.entity_id == feature_id and entity.kind == EntityKind.FEATURE:
                return entity
        raise InvalidInputError(f"Unknown {self.language.name} feature {feature_id!r}.")

    def entities_of_kind(self, kind: EntityKind) -> tuple[KnowledgeEntity, ...]:
        return tuple(entity for entity in self.entities if entity.kind == kind)

    def relationships_for(self, entity_id: str) -> tuple[KnowledgeRelationship, ...]:
        if entity_id not in {item.entity_id for item in self.entities}:
            raise InvalidInputError(f"Unknown knowledge entity {entity_id!r}.")
        return tuple(
            relationship
            for relationship in self.relationships
            if entity_id in {relationship.source_id, relationship.target_id}
        )

    def evidence_for_entity(self, entity_id: str) -> tuple[KnowledgeEvidence, ...]:
        entity = next(
            (item for item in self.entities if item.entity_id == entity_id), None
        )
        if entity is None:
            raise InvalidInputError(f"Unknown knowledge entity {entity_id!r}.")
        references = set(entity.evidence_refs)
        references.update(
            evidence_id
            for item in entity.versions
            for evidence_id in item.evidence_refs
        )
        return tuple(item for item in self.evidence if item.evidence_id in references)

    def examples_for_entity(self, entity_id: str) -> tuple[KnowledgeExample, ...]:
        if entity_id not in {item.entity_id for item in self.entities}:
            raise InvalidInputError(f"Unknown knowledge entity {entity_id!r}.")
        return tuple(item for item in self.examples if item.related_entity == entity_id)

    def changes_between(
        self, from_version: str, to_version: str
    ) -> tuple[VersionChange, ...]:
        self.version(from_version)
        self.version(to_version)
        order = {
            version.version_id: index for index, version in enumerate(self.versions)
        }
        start, end = order[from_version], order[to_version]
        if start >= end:
            raise InvalidInputError(
                "The source version must precede the target version in this model."
            )
        return tuple(
            change
            for change in self.changes
            if start < order[change.target_version] <= end
        )

    def completeness_report(
        self,
        *,
        checked_at: datetime | None = None,
        stale_after_days: int = 365,
    ) -> dict[str, JsonValue]:
        if stale_after_days < 1:
            raise ValueError("stale_after_days must be positive.")
        now = checked_at or datetime.now(UTC)
        if now.tzinfo is None:
            raise ValueError("checked_at must include a timezone.")
        stale_cutoff = now - timedelta(days=stale_after_days)
        scope_status = {area.area_id: area.status for area in self.scope.areas}
        areas: list[JsonValue] = [
            {
                "area_id": area.area_id,
                "status": area.status.value,
                "notes": area.notes,
            }
            for area in self.scope.areas
        ]
        return cast(
            dict[str, JsonValue],
            {
                "language_id": self.language.language_id,
                "declared_scope": list(self.scope.declared_scope),
                "areas": areas,
                "known_coverage": {
                    "versions": len(self.versions),
                    "entities": len(self.entities),
                    "relationships": len(self.relationships),
                    "evidence_records": len(self.evidence),
                    "version_changes": len(self.changes),
                    "examples": len(self.examples),
                },
                "unverified_claims": [
                    entity.entity_id
                    for entity in self.entities
                    if entity.assertion_status
                    in {AssertionStatus.UNVERIFIED, AssertionStatus.AI_INTERPRETATION}
                ],
                "conflicts": [
                    item.conflict_id for item in self.conflicts if not item.resolved
                ],
                "stale_sources": [
                    item.source_identifier
                    for item in self.evidence
                    if item.source_type
                    in {
                        EvidenceType.OFFICIAL_SPECIFICATION,
                        EvidenceType.OFFICIAL_DOCUMENTATION,
                        EvidenceType.SECONDARY_SOURCE,
                    }
                    and item.retrieved_at is not None
                    and datetime.fromisoformat(item.retrieved_at.replace("Z", "+00:00"))
                    < stale_cutoff
                ],
                "sources_without_retrieval_date": [
                    item.source_identifier
                    for item in self.evidence
                    if item.source_type
                    in {
                        EvidenceType.OFFICIAL_SPECIFICATION,
                        EvidenceType.OFFICIAL_DOCUMENTATION,
                        EvidenceType.SECONDARY_SOURCE,
                    }
                    and item.retrieved_at is None
                ],
                "limitations": list(self.scope.limitations),
                "complete_for_declared_scope": bool(self.scope.declared_scope)
                and all(
                    scope_status[area_id]
                    in {
                        CompletenessStatus.COMPLETE_FOR_DECLARED_SCOPE,
                        CompletenessStatus.VERIFIED_FOR_SELECTED_SCOPE,
                        CompletenessStatus.NOT_APPLICABLE,
                    }
                    for area_id in self.scope.declared_scope
                ),
            },
        )


def validate_knowledge_document(raw: dict[str, object]) -> None:
    validator = packaged_validator("language-knowledge.schema.json")
    schema_errors = sorted(
        validator.iter_errors(raw), key=lambda error: list(error.path)
    )
    if schema_errors:
        issue = schema_errors[0]
        location = ".".join(str(item) for item in issue.path) or "document"
        raise ConfigurationError(
            f"Invalid language knowledge at {location}: {issue.message}"
        )
    _validate_references(raw)


def _validate_references(raw: dict[str, object]) -> None:
    language = cast(dict[str, object], raw["language"])
    language_id = cast(str, language["language_id"])
    versions = cast(list[dict[str, object]], raw["versions"])
    entities = cast(list[dict[str, object]], raw["entities"])
    evidence = cast(list[dict[str, object]], raw["evidence"])
    relationships = cast(list[dict[str, object]], raw["relationships"])
    changes = cast(list[dict[str, object]], raw["changes"])
    examples = cast(list[dict[str, object]], raw["examples"])
    conflicts = cast(list[dict[str, object]], raw["conflicts"])

    version_ids = _unique_ids(versions, "version_id", "language version")
    entity_ids = _unique_ids(entities, "entity_id", "knowledge entity")
    evidence_ids = _unique_ids(evidence, "evidence_id", "evidence")
    _unique_ids(changes, "change_id", "change")
    _unique_ids(examples, "example_id", "example")
    _unique_ids(conflicts, "conflict_id", "conflict")
    entity_by_id = {str(item["entity_id"]): item for item in entities}
    evidence_by_id = {str(item["evidence_id"]): item for item in evidence}
    current_version_refs = cast(list[str], language["current_versions"])
    if any(version_id not in version_ids for version_id in current_version_refs):
        unknown = next(
            version_id
            for version_id in current_version_refs
            if version_id not in version_ids
        )
        raise ConfigurationError(
            f"Language metadata refers to unknown current version {unknown!r}."
        )
    scope = cast(dict[str, object], raw["scope"])
    declared_scope = cast(list[str], scope["declared_scope"])
    scope_areas = cast(list[dict[str, object]], scope["areas"])
    scope_area_ids = [cast(str, area["area_id"]) for area in scope_areas]
    if len(scope_area_ids) != len(set(scope_area_ids)):
        raise ConfigurationError("Completeness scope area identifiers must be unique.")
    if any(area_id not in scope_area_ids for area_id in declared_scope):
        unknown = next(
            area_id for area_id in declared_scope if area_id not in scope_area_ids
        )
        raise ConfigurationError(
            f"Declared completeness scope refers to unknown area {unknown!r}."
        )
    for item in evidence:
        applicable_version = item["applicable_version"]
        if applicable_version is not None and applicable_version not in version_ids:
            raise ConfigurationError(
                f"Evidence {item['evidence_id']} refers to unknown language version "
                f"{applicable_version!r}."
            )

    def require_refs(refs: object, valid: set[str], owner: str, ref_type: str) -> None:
        if not isinstance(refs, list):
            raise ConfigurationError(f"{owner} {ref_type} references must be a list.")
        for reference in refs:
            if reference not in valid:
                raise ConfigurationError(
                    f"{owner} refers to unknown {ref_type} {reference!r}."
                )

    for version in versions:
        require_refs(
            version["documentation_refs"],
            evidence_ids,
            f"Version {version['version_id']}",
            "evidence",
        )
    for entity in entities:
        owner = f"Entity {entity['entity_id']}"
        entity_versions = cast(list[dict[str, object]], entity["versions"])
        entity_evidence_refs = cast(list[str], entity["evidence_refs"])
        entity_type_refs = cast(list[str], entity["type_refs"])
        if (
            entity["assertion_status"]
            in {
                AssertionStatus.DOCUMENTED.value,
                AssertionStatus.OBSERVED.value,
                AssertionStatus.BEHAVIORALLY_VERIFIED.value,
                AssertionStatus.INFERRED.value,
                AssertionStatus.AI_INTERPRETATION.value,
            }
            and not entity["evidence_refs"]
        ):
            raise ConfigurationError(f"{owner} requires supporting evidence.")
        require_refs(entity_evidence_refs, evidence_ids, owner, "evidence")
        for version_state in entity_versions:
            require_refs(
                version_state["evidence_refs"], evidence_ids, owner, "evidence"
            )
            if version_state["version_id"] not in version_ids:
                raise ConfigurationError(
                    f"{owner} refers to unknown language version "
                    f"{version_state['version_id']!r}."
                )
        entity_version_ids = [str(item["version_id"]) for item in entity_versions]
        if len(entity_version_ids) != len(set(entity_version_ids)):
            raise ConfigurationError(
                f"{owner} has contradictory or duplicate version states."
            )
        for field in ("type_refs", "replacement_ids"):
            require_refs(entity[field], entity_ids, owner, "entity")
        if any(
            entity_by_id[str(reference)]["kind"] != EntityKind.TYPE.value
            for reference in entity_type_refs
        ):
            raise ConfigurationError(
                f"{owner} has a type reference that does not target a type entity."
            )
        package_id = entity.get("package_id")
        if package_id is not None and (
            package_id not in entity_by_id
            or entity_by_id[str(package_id)]["kind"] != EntityKind.LIBRARY_PACKAGE.value
        ):
            raise ConfigurationError(
                f"{owner} refers to a package that is not a library package: "
                f"{package_id!r}."
            )
        if entity["assertion_status"] == AssertionStatus.BEHAVIORALLY_VERIFIED:
            if not any(
                evidence_by_id[item]["source_type"]
                == EvidenceType.BEHAVIORAL_VERIFICATION.value
                and evidence_by_id[item]["verification_result"]
                == VerificationResult.PASSED.value
                for item in entity_evidence_refs
            ):
                raise ConfigurationError(
                    f"{owner} claims behavioral verification without passing "
                    "behavioral evidence."
                )
        if entity["assertion_status"] == AssertionStatus.DOCUMENTED:
            if not any(
                evidence_by_id[item]["source_type"]
                in {
                    EvidenceType.OFFICIAL_SPECIFICATION.value,
                    EvidenceType.OFFICIAL_DOCUMENTATION.value,
                }
                for item in entity_evidence_refs
            ):
                raise ConfigurationError(
                    f"{owner} claims to be documented without official "
                    "specification or documentation evidence."
                )
        if entity["assertion_status"] == AssertionStatus.OBSERVED:
            if not any(
                evidence_by_id[item]["source_type"]
                == EvidenceType.TOOLCHAIN_OBSERVATION.value
                for item in entity_evidence_refs
            ):
                raise ConfigurationError(
                    f"{owner} claims observation without toolchain observation "
                    "evidence."
                )
        if entity["assertion_status"] == AssertionStatus.AI_INTERPRETATION:
            if not all(
                evidence_by_id[item]["source_type"] == EvidenceType.AI_INFERENCE.value
                for item in entity_evidence_refs
            ):
                raise ConfigurationError(
                    f"{owner} AI interpretation must cite AI inference evidence only."
                )
        if entity["assertion_status"] == AssertionStatus.INFERRED:
            if not any(
                evidence_by_id[item]["source_type"]
                in {
                    EvidenceType.OFFICIAL_SPECIFICATION.value,
                    EvidenceType.OFFICIAL_DOCUMENTATION.value,
                    EvidenceType.SECONDARY_SOURCE.value,
                }
                for item in entity_evidence_refs
            ):
                raise ConfigurationError(
                    f"{owner} inferred claim requires source evidence."
                )
        states = sorted(
            entity_versions,
            key=lambda item: _order_index(versions, str(item["version_id"])),
        )
        removed = False
        exists = False
        for item in states:
            current_state = VersionState(cast(str, item["state"]))
            if current_state == VersionState.ABSENT:
                if exists or removed:
                    raise ConfigurationError(
                        f"{owner} is absent in {item['version_id']} after it exists; "
                        "a later absence is removed."
                    )
                if not item["evidence_refs"]:
                    raise ConfigurationError(
                        f"{owner} absent state for {item['version_id']} cites no "
                        "evidence."
                    )
            if current_state in _EXISTS:
                exists = True
            if removed and current_state in {
                VersionState.INTRODUCED,
                VersionState.AVAILABLE,
                VersionState.CHANGED,
                VersionState.EXPERIMENTAL,
            }:
                raise ConfigurationError(
                    f"{owner} is available after its removal version."
                )
            if current_state == VersionState.REMOVED:
                removed = True

    for relationship in relationships:
        owner = (
            f"Relationship {relationship['source_id']} -> {relationship['target_id']}"
        )
        require_refs(
            [relationship["source_id"], relationship["target_id"]],
            entity_ids,
            owner,
            "entity",
        )
        require_refs(relationship["evidence_refs"], evidence_ids, owner, "evidence")
        require_refs(relationship["versions"], version_ids, owner, "language version")
    for change in changes:
        owner = f"Change {change['change_id']}"
        if change["language_id"] != language_id:
            raise ConfigurationError(
                f"{owner} has language ID {change['language_id']!r}; "
                f"expected {language_id!r}."
            )
        if change["target_version"] not in version_ids:
            raise ConfigurationError(
                f"{owner} refers to unknown target version "
                f"{change['target_version']!r}."
            )
        if change["previous_version"] is not None and (
            change["previous_version"] not in version_ids
        ):
            raise ConfigurationError(
                f"{owner} refers to unknown previous version "
                f"{change['previous_version']!r}."
            )
        require_refs([change["affected_entity"]], entity_ids, owner, "entity")
        require_refs(change["evidence_refs"], evidence_ids, owner, "evidence")
    for example in examples:
        owner = f"Example {example['example_id']}"
        if example["version_id"] not in version_ids:
            raise ConfigurationError(
                f"{owner} refers to unknown language version {example['version_id']!r}."
            )
        require_refs([example["related_entity"]], entity_ids, owner, "entity")
        require_refs(example["evidence_refs"], evidence_ids, owner, "evidence")
        if (
            not cast(str, example["source_attribution"]).strip()
            and not cast(str, example["ownership"]).strip()
        ):
            raise ConfigurationError(
                f"{owner} requires source attribution or ownership information."
            )
    for conflict in conflicts:
        owner = f"Conflict {conflict['conflict_id']}"
        require_refs([conflict["entity_id"]], entity_ids, owner, "entity")
        require_refs(conflict["evidence_refs"], evidence_ids, owner, "evidence")
        require_refs(
            conflict["applicable_versions"], version_ids, owner, "language version"
        )

    _validate_dependency_cycles(relationships, entity_ids)
    _validate_version_order(versions, changes)


def _validate_dependency_cycles(
    relationships: list[dict[str, object]], entity_ids: set[str]
) -> None:
    edges: dict[str, list[str]] = {item: [] for item in entity_ids}
    for relation in relationships:
        if (
            relation["relationship_type"]
            in {
                RelationType.REQUIRES.value,
                RelationType.DEPENDS_ON.value,
            }
            and relation["basis"] == RelationBasis.TECHNICAL_DEPENDENCY.value
        ):
            edges[str(relation["source_id"])].append(str(relation["target_id"]))
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(entity_id: str) -> None:
        if entity_id in visiting:
            raise ConfigurationError(
                f"Technical dependency relationship cycle includes {entity_id!r}."
            )
        if entity_id in visited:
            return
        visiting.add(entity_id)
        for target in edges[entity_id]:
            visit(target)
        visiting.remove(entity_id)
        visited.add(entity_id)

    for entity_id in edges:
        visit(entity_id)


def _validate_version_order(
    versions: list[dict[str, object]], changes: list[dict[str, object]]
) -> None:
    order = {str(item["version_id"]): index for index, item in enumerate(versions)}
    for change in changes:
        previous = change["previous_version"]
        if (
            previous is not None
            and order[str(previous)] >= order[str(change["target_version"])]
        ):
            raise ConfigurationError(
                f"Change {change['change_id']} must target a later version than "
                f"{previous!r}."
            )


def _unique_ids(values: list[dict[str, object]], key: str, label: str) -> set[str]:
    result: set[str] = set()
    for value in values:
        identifier = cast(str, value[key])
        if identifier in result:
            raise ConfigurationError(f"Duplicate {label} identifier {identifier!r}.")
        result.add(identifier)
    return result


def _order_index(versions: list[dict[str, object]], version_id: str) -> int:
    for index, item in enumerate(versions):
        if item["version_id"] == version_id:
            return index
    raise ConfigurationError(f"Unknown language version {version_id!r}.")


def _entity_from_dict(raw: dict[str, object]) -> KnowledgeEntity:
    return KnowledgeEntity(
        entity_id=cast(str, raw["entity_id"]),
        name=cast(str, raw["name"]),
        kind=EntityKind(cast(str, raw["kind"])),
        description=cast(str, raw["description"]),
        assertion_status=AssertionStatus(cast(str, raw["assertion_status"])),
        versions=tuple(
            VersionStateRecord(
                version_id=cast(str, item["version_id"]),
                state=VersionState(cast(str, item["state"])),
                evidence_refs=tuple(cast(list[str], item["evidence_refs"])),
                notes=cast(str | None, item["notes"]),
            )
            for value in cast(list[object], raw["versions"])
            for item in [cast(dict[str, object], value)]
        ),
        evidence_refs=tuple(cast(list[str], raw["evidence_refs"])),
        category=cast(str | None, raw["category"]),
        syntax=cast(str | None, raw["syntax"]),
        grammar_reference=cast(str | None, raw["grammar_reference"]),
        semantics=cast(str | None, raw["semantics"]),
        signature=cast(str | None, raw["signature"]),
        package_id=cast(str | None, raw["package_id"]),
        standard_library=cast(bool | None, raw["standard_library"]),
        type_refs=tuple(cast(list[str], raw["type_refs"])),
        replacement_ids=tuple(cast(list[str], raw["replacement_ids"])),
        tool_role=cast(str | None, raw["tool_role"]),
    )


def _relationship_from_dict(raw: dict[str, object]) -> KnowledgeRelationship:
    return KnowledgeRelationship(
        source_id=cast(str, raw["source_id"]),
        target_id=cast(str, raw["target_id"]),
        relationship_type=RelationType(cast(str, raw["relationship_type"])),
        basis=RelationBasis(cast(str, raw["basis"])),
        versions=tuple(cast(list[str], raw["versions"])),
        evidence_refs=tuple(cast(list[str], raw["evidence_refs"])),
        verification_status=AssertionStatus(cast(str, raw["verification_status"])),
        confidence=cast(float | None, raw["confidence"]),
        explanation=cast(str | None, raw["explanation"]),
    )


def _evidence_from_dict(raw: dict[str, object]) -> KnowledgeEvidence:
    return KnowledgeEvidence(
        evidence_id=cast(str, raw["evidence_id"]),
        source_type=EvidenceType(cast(str, raw["source_type"])),
        source_identifier=cast(str, raw["source_identifier"]),
        source_url=cast(str | None, raw["source_url"]),
        publisher=cast(str | None, raw["publisher"]),
        applicable_version=cast(str | None, raw["applicable_version"]),
        toolchain_version=cast(str | None, raw["toolchain_version"]),
        retrieved_at=cast(str | None, raw["retrieved_at"]),
        publication_date=cast(str | None, raw["publication_date"]),
        content_hash=cast(str | None, raw["content_hash"]),
        excerpt_reference=cast(str | None, raw["excerpt_reference"]),
        verification_method=cast(str, raw["verification_method"]),
        verification_result=VerificationResult(cast(str, raw["verification_result"])),
        license=cast(str | None, raw["license"]),
    )


def _change_from_dict(raw: dict[str, object]) -> VersionChange:
    return VersionChange(
        change_id=cast(str, raw["change_id"]),
        language_id=cast(str, raw["language_id"]),
        previous_version=cast(str | None, raw["previous_version"]),
        target_version=cast(str, raw["target_version"]),
        affected_entity=cast(str, raw["affected_entity"]),
        change_type=ChangeType(cast(str, raw["change_type"])),
        description=cast(str, raw["description"]),
        technical_impact=cast(str | None, raw["technical_impact"]),
        compatibility_impact=cast(str | None, raw["compatibility_impact"]),
        migration_relevance=cast(str, raw["migration_relevance"]),
        evidence_refs=tuple(cast(list[str], raw["evidence_refs"])),
        verification_status=AssertionStatus(cast(str, raw["verification_status"])),
    )


def _example_from_dict(raw: dict[str, object]) -> KnowledgeExample:
    return KnowledgeExample(
        example_id=cast(str, raw["example_id"]),
        version_id=cast(str, raw["version_id"]),
        related_entity=cast(str, raw["related_entity"]),
        purpose=cast(str, raw["purpose"]),
        code=cast(str, raw["code"]),
        expected_behavior=cast(str, raw["expected_behavior"]),
        source_attribution=cast(str, raw["source_attribution"]),
        ownership=cast(str, raw["ownership"]),
        verification_status=VerificationResult(cast(str, raw["verification_status"])),
        test_reference=cast(str | None, raw["test_reference"]),
        license=cast(str | None, raw["license"]),
        evidence_refs=tuple(cast(list[str], raw["evidence_refs"])),
    )


def _conflict_from_dict(raw: dict[str, object]) -> KnowledgeConflict:
    return KnowledgeConflict(
        conflict_id=cast(str, raw["conflict_id"]),
        entity_id=cast(str, raw["entity_id"]),
        evidence_refs=tuple(cast(list[str], raw["evidence_refs"])),
        claims=tuple(cast(list[str], raw["claims"])),
        applicable_versions=tuple(cast(list[str], raw["applicable_versions"])),
        resolved=cast(bool, raw["resolved"]),
        resolution=cast(str | None, raw["resolution"]),
    )


def _json_value(value: object) -> JsonValue:
    if isinstance(value, StrEnum):
        return value.value
    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _json_value(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Unsupported language knowledge value: {type(value).__name__}")
