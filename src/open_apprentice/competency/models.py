"""Typed competency taxonomy, evidence, evaluation, and profile contracts."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import IntEnum, StrEnum
from graphlib import CycleError, TopologicalSorter
from typing import TYPE_CHECKING, cast

from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import JsonValue

if TYPE_CHECKING:
    from open_apprentice.curriculum.models import Curriculum
    from open_apprentice.knowledge.models import LanguageKnowledge

TAXONOMY_VERSION = "1.0.0"
PROFILE_SCHEMA_VERSION = 1
_IDENTIFIER = re.compile(r"^[a-z][a-z0-9._:-]*$")
_LANGUAGE_ID = re.compile(r"^[a-z][a-z0-9_-]*$")


class CompetencyCategory(StrEnum):
    PROGRAMMING_LANGUAGE = "programming_language"
    SOFTWARE_ENGINEERING = "software_engineering"


class CompetencyScope(StrEnum):
    SHARED = "shared"
    LANGUAGE_SPECIFIC = "language_specific"
    LANGUAGE_IMPLEMENTATION = "language_implementation"
    ENGINEERING = "engineering"


class EngineeringArea(StrEnum):
    """The parts of software engineering every language must teach."""

    DESIGN = "design"
    IMPLEMENTATION = "implementation"
    TESTING = "testing"
    DEBUGGING = "debugging"
    SECURITY = "security"
    MAINTENANCE = "maintenance"
    OPERATIONS = "operations"
    PROBLEM_SOLVING = "problem_solving"


class CompetencyDimension(StrEnum):
    UNDERSTANDING = "understanding"
    RECOGNITION = "recognition"
    RECALL = "recall"
    IMPLEMENTATION = "implementation"
    APPLICATION = "application"
    TROUBLESHOOTING = "troubleshooting"
    REASONING = "reasoning"
    INDEPENDENCE = "independence"
    RETENTION = "retention"


class ProficiencyLevel(IntEnum):
    NOT_ASSESSED = 0
    AWARENESS = 1
    FOUNDATION = 2
    DEVELOPING = 3
    COMPETENT = 4
    PROFICIENT = 5
    ADVANCED = 6
    EXPERT = 7


PROFICIENCY_DESCRIPTORS: dict[ProficiencyLevel, str] = {
    ProficiencyLevel.NOT_ASSESSED: (
        "Insufficient evidence; this is not a judgment of ability."
    ),
    ProficiencyLevel.AWARENESS: "Recognizes terminology and basic concepts.",
    ProficiencyLevel.FOUNDATION: (
        "Explains basic concepts and completes simple guided tasks."
    ),
    ProficiencyLevel.DEVELOPING: (
        "Applies concepts to familiar problems with limited assistance."
    ),
    ProficiencyLevel.COMPETENT: (
        "Independently applies concepts to common practical problems."
    ),
    ProficiencyLevel.PROFICIENT: (
        "Handles complex situations, diagnoses issues, and makes sound "
        "implementation decisions."
    ),
    ProficiencyLevel.ADVANCED: (
        "Demonstrates deep understanding on unfamiliar problems and evaluates "
        "trade-offs."
    ),
    ProficiencyLevel.EXPERT: (
        "Demonstrates sustained expertise, broad application, and sound "
        "judgment in complex situations."
    ),
}


class CompetencyRelationshipType(StrEnum):
    REQUIRES = "requires"
    DEPENDS_ON = "depends_on"
    EXTENDS = "extends"
    SPECIALIZES = "specializes"
    RELATED_TO = "related_to"
    SHARED_CONCEPT = "shared_concept"
    LANGUAGE_IMPLEMENTATION = "language_implementation"


class Criticality(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AssistanceLevel(StrEnum):
    A0 = "A0"
    A1 = "A1"
    A2 = "A2"
    A3 = "A3"
    A4 = "A4"


class AssistanceSource(StrEnum):
    NONE = "none"
    DOCUMENTATION = "documentation"
    AI_PROVIDER = "ai_provider"
    INSTRUCTOR = "instructor"
    PEER = "peer"
    TOOL = "tool"
    OTHER = "other"


class AssistanceKind(StrEnum):
    NONE = "none"
    REFERENCE = "reference"
    HINT = "hint"
    EXPLANATION = "explanation"
    DIAGNOSIS = "diagnosis"
    CODE_SUGGESTION = "code_suggestion"
    GENERATED_IMPLEMENTATION = "generated_implementation"
    OTHER = "other"


class EvidenceSourceType(StrEnum):
    ASSIGNMENT = "assignment"
    DETERMINISTIC_TEST = "deterministic_test"
    COMPILER_ANALYSIS = "compiler_analysis"
    STATIC_ANALYSIS = "static_analysis"
    CODE_REVIEW = "code_review"
    DEBUGGING_EXERCISE = "debugging_exercise"
    PRACTICAL_TASK = "practical_task"
    EXAMINATION = "examination"
    ORAL_EXPLANATION = "oral_explanation"
    VERIFIED_PRIOR_RECORD = "verified_prior_record"
    SELF_REPORT = "self_report"
    LESSON_COMPLETION = "lesson_completion"
    OTHER = "other"


class EvidenceOutcome(StrEnum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILURE = "failure"
    CONFLICTING = "conflicting"
    SELF_REPORTED = "self_reported"
    NOT_OBSERVED = "not_observed"


class VerificationMethod(StrEnum):
    NONE = "none"
    DETERMINISTIC_TEST = "deterministic_test"
    COMPILER = "compiler"
    STATIC_ANALYSIS = "static_analysis"
    HUMAN_REVIEW = "human_review"
    STRUCTURED_ASSESSMENT = "structured_assessment"
    SOURCE_RECORD = "source_record"


class QualityRating(StrEnum):
    UNKNOWN = "unknown"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class HumanReviewStatus(StrEnum):
    NOT_REVIEWED = "not_reviewed"
    ACCEPTED = "accepted"
    CHALLENGED = "challenged"
    NEEDS_REVIEW = "needs_review"


class ProficiencyConfidence(StrEnum):
    INSUFFICIENT = "insufficient"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class EvaluationMethod(StrEnum):
    DETERMINISTIC = "deterministic"
    HUMAN_REVIEW = "human_review"
    AI_ASSISTED = "ai_assisted"
    IMPORTED = "imported"


class EvaluationStatus(StrEnum):
    ADVISORY = "advisory"
    HUMAN_REVIEWED = "human_reviewed"
    VERIFIED = "verified"


class IndependenceStatus(StrEnum):
    INDEPENDENT = "independent"
    ASSISTED = "assisted"
    NOT_DEMONSTRATED = "not_demonstrated"
    UNKNOWN = "unknown"


class TransferMappingType(StrEnum):
    SHARED_CONCEPT = "shared_concept"
    LANGUAGE_IMPLEMENTATION = "language_implementation"
    TRANSFERABLE_PREREQUISITE = "transferable_prerequisite"
    HYPOTHESIS = "hypothesis"


@dataclass(frozen=True)
class Competency:
    competency_id: str
    name: str
    description: str
    category: CompetencyCategory
    scope: CompetencyScope
    dimensions: tuple[CompetencyDimension, ...]
    language_id: str | None = None
    language_versions: tuple[str, ...] = ()
    knowledge_entity_ids: tuple[str, ...] = ()
    curriculum_objective_ids: tuple[str, ...] = ()
    prerequisite_ids: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    criticality: Criticality = Criticality.MEDIUM
    minimum_independence: AssistanceLevel = AssistanceLevel.A1
    engineering_area: EngineeringArea | None = None
    taxonomy_version: str = TAXONOMY_VERSION

    def __post_init__(self) -> None:
        _require_identifier(self.competency_id, "competency_id")
        _require_text(self.name, "name")
        _require_text(self.description, "description")
        if not self.dimensions or len(set(self.dimensions)) != len(self.dimensions):
            raise InvalidInputError(
                "Competency dimensions must be unique and non-empty."
            )
        if self.scope in {
            CompetencyScope.LANGUAGE_SPECIFIC,
            CompetencyScope.LANGUAGE_IMPLEMENTATION,
        }:
            if self.language_id is None or not _LANGUAGE_ID.fullmatch(self.language_id):
                raise InvalidInputError(
                    "Language-specific competencies require a valid language_id."
                )
        if self.criticality == Criticality.HIGH and self.minimum_independence not in {
            AssistanceLevel.A0,
            AssistanceLevel.A1,
        }:
            raise InvalidInputError(
                "High-criticality competencies require A0 or A1 demonstration."
            )
        if self.scope == CompetencyScope.ENGINEERING:
            if self.category != CompetencyCategory.SOFTWARE_ENGINEERING:
                raise InvalidInputError(
                    "Engineering scope requires software_engineering category."
                )
        if self.category == CompetencyCategory.SOFTWARE_ENGINEERING and (
            self.scope != CompetencyScope.ENGINEERING
        ):
            raise InvalidInputError(
                "Software engineering competencies require engineering scope."
            )
        if self.scope == CompetencyScope.ENGINEERING:
            if self.engineering_area is None:
                raise InvalidInputError(
                    f"Engineering competency {self.competency_id!r} requires an "
                    "engineering_area."
                )
            if self.language_id is None or not _LANGUAGE_ID.fullmatch(self.language_id):
                raise InvalidInputError(
                    f"Engineering competency {self.competency_id!r} requires a "
                    "valid language_id."
                )
        elif self.engineering_area is not None:
            raise InvalidInputError(
                f"Competency {self.competency_id!r} is not engineering scope and "
                "cannot have an engineering_area."
            )
        for field_name, values in (
            ("language_versions", self.language_versions),
            ("knowledge_entity_ids", self.knowledge_entity_ids),
            ("curriculum_objective_ids", self.curriculum_objective_ids),
            ("prerequisite_ids", self.prerequisite_ids),
            ("tags", self.tags),
        ):
            if len(set(values)) != len(values):
                raise InvalidInputError(f"{field_name} must not contain duplicates.")
        for field_name, values in (
            ("knowledge_entity_ids", self.knowledge_entity_ids),
            ("curriculum_objective_ids", self.curriculum_objective_ids),
            ("prerequisite_ids", self.prerequisite_ids),
        ):
            for value in values:
                _require_identifier(value, field_name)
        if self.competency_id in self.prerequisite_ids:
            raise InvalidInputError("A competency cannot be a prerequisite of itself.")


@dataclass(frozen=True)
class CompetencyRelationship:
    source_id: str
    target_id: str
    relationship_type: CompetencyRelationshipType
    rationale: str
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_identifier(self.source_id, "relationship source_id")
        _require_identifier(self.target_id, "relationship target_id")
        _require_text(self.rationale, "relationship rationale")
        for evidence_ref in self.evidence_refs:
            _require_identifier(evidence_ref, "relationship evidence_ref")
        if self.source_id == self.target_id:
            raise InvalidInputError(
                "A competency relationship cannot reference itself."
            )


@dataclass(frozen=True)
class Taxonomy:
    taxonomy_version: str
    competencies: tuple[Competency, ...]
    relationships: tuple[CompetencyRelationship, ...] = ()


@dataclass(frozen=True)
class AssistanceRecord:
    level: AssistanceLevel
    sources: tuple[AssistanceSource, ...]
    kinds: tuple[AssistanceKind, ...]
    ai_generated_code: bool
    learner_modified_generated_code: bool
    learner_explained_result: bool | None
    independently_reproduced_later: bool | None
    external_human_help: bool
    detail: str | None = None

    def __post_init__(self) -> None:
        if not self.sources or not self.kinds:
            raise InvalidInputError("Assistance source and kind must be recorded.")
        if self.level == AssistanceLevel.A0 and self.sources != (
            AssistanceSource.NONE,
        ):
            raise InvalidInputError(
                "A0 evidence must record only the none assistance source."
            )
        if self.level == AssistanceLevel.A0 and self.kinds != (AssistanceKind.NONE,):
            raise InvalidInputError(
                "A0 evidence must record only the none assistance kind."
            )
        if self.level == AssistanceLevel.A0 and (
            self.ai_generated_code or self.external_human_help
        ):
            raise InvalidInputError(
                "A0 evidence cannot include AI or external human help."
            )
        if self.level == AssistanceLevel.A1 and (
            AssistanceSource.AI_PROVIDER in self.sources
            or AssistanceSource.INSTRUCTOR in self.sources
            or AssistanceSource.PEER in self.sources
            or self.external_human_help
        ):
            raise InvalidInputError(
                "A1 is limited to documentation/reference material, "
                "not human or AI help."
            )
        if self.level != AssistanceLevel.A0 and AssistanceSource.NONE in self.sources:
            raise InvalidInputError(
                "Assisted evidence cannot use the none assistance source."
            )
        if self.level != AssistanceLevel.A0 and AssistanceKind.NONE in self.kinds:
            raise InvalidInputError(
                "Assisted evidence cannot use the none assistance kind."
            )
        if self.ai_generated_code and AssistanceSource.AI_PROVIDER not in self.sources:
            raise InvalidInputError(
                "AI-generated code requires an AI provider assistance source."
            )
        if self.ai_generated_code and self.level != AssistanceLevel.A4:
            raise InvalidInputError(
                "AI-generated solution code must use assistance level A4."
            )
        if (
            self.level == AssistanceLevel.A4
            and AssistanceSource.AI_PROVIDER not in self.sources
        ):
            raise InvalidInputError("A4 requires an AI provider assistance source.")


@dataclass(frozen=True)
class EvidenceQuality:
    directness: QualityRating = QualityRating.UNKNOWN
    independence: QualityRating = QualityRating.UNKNOWN
    relevance: QualityRating = QualityRating.UNKNOWN
    repeatability: QualityRating = QualityRating.UNKNOWN
    verification: QualityRating = QualityRating.UNKNOWN
    task_difficulty: QualityRating = QualityRating.UNKNOWN
    novelty: QualityRating = QualityRating.UNKNOWN
    source_reliability: QualityRating = QualityRating.UNKNOWN
    recency_note: str | None = None


@dataclass(frozen=True)
class CompetencyEvidence:
    evidence_id: str
    competency_id: str
    dimension: CompetencyDimension
    source_type: EvidenceSourceType
    source_reference: str
    observed_at: str
    outcome: EvidenceOutcome
    verification_method: VerificationMethod
    confidence: ProficiencyConfidence
    provenance: str
    quality: EvidenceQuality
    assistance: AssistanceRecord | None = None
    observed_level: ProficiencyLevel | None = None
    language_id: str | None = None
    language_version: str | None = None
    curriculum_objective_id: str | None = None
    assessment_reference: str | None = None
    human_review: HumanReviewStatus = HumanReviewStatus.NOT_REVIEWED
    limitations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_identifier(self.evidence_id, "evidence_id")
        _require_identifier(self.competency_id, "competency_id")
        for field_name in ("source_reference", "provenance"):
            _require_text(getattr(self, field_name), field_name)
        _require_timestamp(self.observed_at, "observed_at")
        if self.curriculum_objective_id is not None:
            _require_identifier(self.curriculum_objective_id, "curriculum_objective_id")
        if self.language_id is not None and not _LANGUAGE_ID.fullmatch(
            self.language_id
        ):
            raise InvalidInputError("Evidence language_id is invalid.")
        if self.language_version is not None and self.language_id is None:
            raise InvalidInputError("Evidence language_version requires a language_id.")
        if self.outcome == EvidenceOutcome.SELF_REPORTED and (
            self.source_type != EvidenceSourceType.SELF_REPORT
        ):
            raise InvalidInputError(
                "Self-reported outcomes require a self_report source."
            )
        if self.source_type == EvidenceSourceType.SELF_REPORT and (
            self.outcome != EvidenceOutcome.SELF_REPORTED
        ):
            raise InvalidInputError(
                "Self-report evidence cannot claim an observed result."
            )
        if self.observed_level == ProficiencyLevel.NOT_ASSESSED:
            raise InvalidInputError("Level 0 is not an observed proficiency level.")


@dataclass(frozen=True)
class CompetencyEvaluation:
    evaluation_id: str
    competency_id: str
    dimension: CompetencyDimension
    level: ProficiencyLevel
    confidence: ProficiencyConfidence
    evidence_ids: tuple[str, ...]
    method: EvaluationMethod
    status: EvaluationStatus
    evaluated_at: str
    independence: IndependenceStatus
    rationale: str
    uncertainty: tuple[str, ...] = ()
    previous_evaluation_id: str | None = None

    def __post_init__(self) -> None:
        _require_identifier(self.evaluation_id, "evaluation_id")
        _require_identifier(self.competency_id, "competency_id")
        _require_timestamp(self.evaluated_at, "evaluated_at")
        _require_text(self.rationale, "rationale")
        if not self.evidence_ids or len(set(self.evidence_ids)) != len(
            self.evidence_ids
        ):
            raise InvalidInputError("Evaluations require unique evidence references.")
        if self.level == ProficiencyLevel.NOT_ASSESSED:
            raise InvalidInputError("Do not persist level 0 as an evaluation.")
        for evidence_id in self.evidence_ids:
            _require_identifier(evidence_id, "evaluation evidence_id")
        if self.previous_evaluation_id is not None:
            _require_identifier(self.previous_evaluation_id, "previous_evaluation_id")
        if self.method == EvaluationMethod.AI_ASSISTED and (
            self.status == EvaluationStatus.VERIFIED
        ):
            raise InvalidInputError(
                "AI-assisted evaluations cannot be marked verified."
            )


@dataclass(frozen=True)
class CrossLanguageMapping:
    mapping_id: str
    source_competency_id: str
    target_competency_id: str
    mapping_type: TransferMappingType
    rationale: str
    target_verification_required: bool = True

    def __post_init__(self) -> None:
        for name in (
            "mapping_id",
            "source_competency_id",
            "target_competency_id",
        ):
            _require_identifier(getattr(self, name), name)
        _require_text(self.rationale, "mapping rationale")
        if self.source_competency_id == self.target_competency_id:
            raise InvalidInputError(
                "Cross-language mapping requires distinct competencies."
            )
        if not self.target_verification_required:
            raise InvalidInputError(
                "Cross-language proficiency transfer is not automatic."
            )


@dataclass(frozen=True)
class StudentCompetencyProfile:
    student_id: str
    created_at: str
    competencies: tuple[Competency, ...]
    relationships: tuple[CompetencyRelationship, ...] = ()
    evidence: tuple[CompetencyEvidence, ...] = ()
    evaluations: tuple[CompetencyEvaluation, ...] = ()
    cross_language_mappings: tuple[CrossLanguageMapping, ...] = ()
    display_name: str | None = None
    learning_objectives: tuple[str, ...] = ()
    learning_modes: tuple[str, ...] = ()
    language_versions: tuple[tuple[str, tuple[str, ...]], ...] = ()
    target_proficiency: tuple[tuple[str, int], ...] = ()
    learning_preferences: tuple[tuple[str, str], ...] = ()
    refresher_history_refs: tuple[str, ...] = ()
    migration_history_refs: tuple[str, ...] = ()
    assessment_history_refs: tuple[str, ...] = ()
    schema_version: int = PROFILE_SCHEMA_VERSION
    taxonomy_version: str = TAXONOMY_VERSION

    def __post_init__(self) -> None:
        _require_identifier(self.student_id, "student_id")
        _require_timestamp(self.created_at, "created_at")
        if self.schema_version != PROFILE_SCHEMA_VERSION:
            raise InvalidInputError(
                f"Unsupported student competency profile schema {self.schema_version}."
            )
        validate_taxonomy(
            Taxonomy(self.taxonomy_version, self.competencies, self.relationships)
        )
        competency_ids = {item.competency_id for item in self.competencies}
        evidence_ids = [item.evidence_id for item in self.evidence]
        evaluation_ids = [item.evaluation_id for item in self.evaluations]
        if len(set(evidence_ids)) != len(evidence_ids):
            raise InvalidInputError("Duplicate competency evidence identifiers.")
        if len(set(evaluation_ids)) != len(evaluation_ids):
            raise InvalidInputError("Duplicate competency evaluation identifiers.")
        evidence_by_id = {item.evidence_id: item for item in self.evidence}
        for item in (*self.evidence,):
            if item.competency_id not in competency_ids:
                raise InvalidInputError(
                    f"Evidence references unknown competency {item.competency_id!r}."
                )
            competency = next(
                competency
                for competency in self.competencies
                if competency.competency_id == item.competency_id
            )
            if item.dimension not in competency.dimensions:
                raise InvalidInputError(
                    f"Evidence dimension {item.dimension.value!r} is not declared "
                    f"by competency {item.competency_id!r}."
                )
            if competency.language_id and item.language_id not in {
                None,
                competency.language_id,
            }:
                raise InvalidInputError(
                    "Evidence language does not match its competency."
                )
            if (
                competency.language_versions
                and item.language_version is not None
                and item.language_version not in competency.language_versions
            ):
                raise InvalidInputError(
                    "Evidence language version is outside the competency's "
                    "declared versions."
                )
        evaluation_positions: dict[str, CompetencyEvaluation] = {}
        for evaluation in self.evaluations:
            if evaluation.competency_id not in competency_ids:
                raise InvalidInputError(
                    "Evaluation references unknown competency "
                    f"{evaluation.competency_id!r}."
                )
            competency = next(
                competency
                for competency in self.competencies
                if competency.competency_id == evaluation.competency_id
            )
            if evaluation.dimension not in competency.dimensions:
                raise InvalidInputError(
                    "Evaluation dimension is not declared by its competency."
                )
            if any(
                reference not in evidence_by_id for reference in evaluation.evidence_ids
            ):
                raise InvalidInputError("Evaluation references missing evidence.")
            if any(
                evidence_by_id[reference].competency_id != evaluation.competency_id
                or evidence_by_id[reference].dimension != evaluation.dimension
                for reference in evaluation.evidence_ids
            ):
                raise InvalidInputError(
                    "Evaluation evidence must match competency and dimension."
                )
            cited = tuple(
                evidence_by_id[reference] for reference in evaluation.evidence_ids
            )
            if evaluation.status == EvaluationStatus.VERIFIED and (
                evaluation.method == EvaluationMethod.AI_ASSISTED
                or any(
                    evidence.source_type
                    in {
                        EvidenceSourceType.SELF_REPORT,
                        EvidenceSourceType.LESSON_COMPLETION,
                    }
                    or evidence.verification_method == VerificationMethod.NONE
                    for evidence in cited
                )
            ):
                raise InvalidInputError(
                    "Verified evaluations require verified evidence and cannot rely "
                    "on AI analysis, self-report, or lesson completion alone."
                )
            if evaluation.independence == IndependenceStatus.INDEPENDENT and any(
                evidence.assistance is None
                or evidence.assistance.level
                not in _allowed_independence_levels(competency.minimum_independence)
                for evidence in cited
            ):
                raise InvalidInputError(
                    "Independent evaluations require disclosed assistance within the "
                    "competency's independence requirement."
                )
            if evaluation.previous_evaluation_id is not None and (
                evaluation.previous_evaluation_id not in evaluation_positions
            ):
                raise InvalidInputError(
                    "Previous evaluation must reference an earlier record."
                )
            evaluation_positions[evaluation.evaluation_id] = evaluation
        for mapping in self.cross_language_mappings:
            if (
                mapping.source_competency_id not in competency_ids
                or mapping.target_competency_id not in competency_ids
            ):
                raise InvalidInputError(
                    "Cross-language mapping references an unknown competency."
                )
            by_competency = {
                competency.competency_id: competency for competency in self.competencies
            }
            source = by_competency[mapping.source_competency_id]
            target = by_competency[mapping.target_competency_id]
            if (
                source.language_id is None
                or target.language_id is None
                or source.language_id == target.language_id
            ):
                raise InvalidInputError(
                    "Cross-language mapping requires distinct, "
                    "language-specific competencies."
                )
        if len({language for language, _ in self.language_versions}) != len(
            self.language_versions
        ):
            raise InvalidInputError("Duplicate language profile.")
        if any(
            not _LANGUAGE_ID.fullmatch(language)
            for language, _ in self.language_versions
        ):
            raise InvalidInputError("Invalid language ID in profile.")

    def to_dict(self) -> dict[str, JsonValue]:
        import json

        return cast(
            dict[str, JsonValue],
            json.loads(json.dumps(asdict(self), ensure_ascii=False)),
        )


def profile_from_dict(raw: dict[str, object]) -> StudentCompetencyProfile:
    """Build a typed profile after its external schema has been validated."""
    competencies = tuple(
        competency_from_dict(cast(dict[str, object], item))
        for item in cast(list[object], raw["competencies"])
    )
    relationships = tuple(
        relationship_from_dict(cast(dict[str, object], value))
        for value in cast(list[object], raw["relationships"])
    )
    evidence = tuple(
        _evidence_from_dict(cast(dict[str, object], item))
        for item in cast(list[object], raw["evidence"])
    )
    evaluations = tuple(
        _evaluation_from_dict(cast(dict[str, object], item))
        for item in cast(list[object], raw["evaluations"])
    )
    mappings = tuple(
        CrossLanguageMapping(
            mapping_id=str(item["mapping_id"]),
            source_competency_id=str(item["source_competency_id"]),
            target_competency_id=str(item["target_competency_id"]),
            mapping_type=TransferMappingType(str(item["mapping_type"])),
            rationale=str(item["rationale"]),
            target_verification_required=bool(item["target_verification_required"]),
        )
        for item in (
            cast(dict[str, object], value)
            for value in cast(list[object], raw["cross_language_mappings"])
        )
    )
    return StudentCompetencyProfile(
        student_id=str(raw["student_id"]),
        created_at=str(raw["created_at"]),
        display_name=cast(str | None, raw["display_name"]),
        learning_objectives=tuple(cast(list[str], raw["learning_objectives"])),
        learning_modes=tuple(cast(list[str], raw["learning_modes"])),
        language_versions=tuple(
            (str(item[0]), tuple(cast(list[str], item[1])))
            for item in cast(list[list[object]], raw["language_versions"])
        ),
        target_proficiency=tuple(
            (str(item[0]), int(cast(int, item[1])))
            for item in cast(list[list[object]], raw["target_proficiency"])
        ),
        learning_preferences=tuple(
            (str(item[0]), str(item[1]))
            for item in cast(list[list[object]], raw["learning_preferences"])
        ),
        refresher_history_refs=tuple(cast(list[str], raw["refresher_history_refs"])),
        migration_history_refs=tuple(cast(list[str], raw["migration_history_refs"])),
        assessment_history_refs=tuple(cast(list[str], raw["assessment_history_refs"])),
        schema_version=int(cast(int, raw["schema_version"])),
        taxonomy_version=str(raw["taxonomy_version"]),
        competencies=competencies,
        relationships=relationships,
        evidence=evidence,
        evaluations=evaluations,
        cross_language_mappings=mappings,
    )


def relationship_from_dict(raw: dict[str, object]) -> CompetencyRelationship:
    return CompetencyRelationship(
        source_id=str(raw["source_id"]),
        target_id=str(raw["target_id"]),
        relationship_type=CompetencyRelationshipType(str(raw["relationship_type"])),
        rationale=str(raw["rationale"]),
        evidence_refs=tuple(cast(list[str], raw["evidence_refs"])),
    )


def competency_from_dict(raw: dict[str, object]) -> Competency:
    return Competency(
        competency_id=str(raw["competency_id"]),
        name=str(raw["name"]),
        description=str(raw["description"]),
        category=CompetencyCategory(str(raw["category"])),
        scope=CompetencyScope(str(raw["scope"])),
        dimensions=tuple(
            CompetencyDimension(value) for value in cast(list[str], raw["dimensions"])
        ),
        language_id=cast(str | None, raw["language_id"]),
        language_versions=tuple(cast(list[str], raw["language_versions"])),
        knowledge_entity_ids=tuple(cast(list[str], raw["knowledge_entity_ids"])),
        curriculum_objective_ids=tuple(
            cast(list[str], raw["curriculum_objective_ids"])
        ),
        prerequisite_ids=tuple(cast(list[str], raw["prerequisite_ids"])),
        tags=tuple(cast(list[str], raw["tags"])),
        criticality=Criticality(str(raw["criticality"])),
        minimum_independence=AssistanceLevel(str(raw["minimum_independence"])),
        engineering_area=(
            None
            if raw.get("engineering_area") is None
            else EngineeringArea(str(raw["engineering_area"]))
        ),
        taxonomy_version=str(raw["taxonomy_version"]),
    )


def _evidence_from_dict(raw: dict[str, object]) -> CompetencyEvidence:
    quality_raw = cast(dict[str, object], raw["quality"])
    quality = EvidenceQuality(
        **{
            name: QualityRating(str(quality_raw[name]))
            for name in (
                "directness",
                "independence",
                "relevance",
                "repeatability",
                "verification",
                "task_difficulty",
                "novelty",
                "source_reliability",
            )
        },
        recency_note=cast(str | None, quality_raw["recency_note"]),
    )
    assistance_raw = cast(dict[str, object] | None, raw["assistance"])
    assistance = (
        AssistanceRecord(
            level=AssistanceLevel(str(assistance_raw["level"])),
            sources=tuple(
                AssistanceSource(value)
                for value in cast(list[str], assistance_raw["sources"])
            ),
            kinds=tuple(
                AssistanceKind(value)
                for value in cast(list[str], assistance_raw["kinds"])
            ),
            ai_generated_code=bool(assistance_raw["ai_generated_code"]),
            learner_modified_generated_code=bool(
                assistance_raw["learner_modified_generated_code"]
            ),
            learner_explained_result=cast(
                bool | None, assistance_raw["learner_explained_result"]
            ),
            independently_reproduced_later=cast(
                bool | None, assistance_raw["independently_reproduced_later"]
            ),
            external_human_help=bool(assistance_raw["external_human_help"]),
            detail=cast(str | None, assistance_raw["detail"]),
        )
        if assistance_raw is not None
        else None
    )
    observed_level = raw["observed_level"]
    return CompetencyEvidence(
        evidence_id=str(raw["evidence_id"]),
        competency_id=str(raw["competency_id"]),
        dimension=CompetencyDimension(str(raw["dimension"])),
        source_type=EvidenceSourceType(str(raw["source_type"])),
        source_reference=str(raw["source_reference"]),
        observed_at=str(raw["observed_at"]),
        outcome=EvidenceOutcome(str(raw["outcome"])),
        verification_method=VerificationMethod(str(raw["verification_method"])),
        confidence=ProficiencyConfidence(str(raw["confidence"])),
        provenance=str(raw["provenance"]),
        quality=quality,
        assistance=assistance,
        observed_level=(
            ProficiencyLevel(int(cast(int, observed_level)))
            if observed_level is not None
            else None
        ),
        language_id=cast(str | None, raw["language_id"]),
        language_version=cast(str | None, raw["language_version"]),
        curriculum_objective_id=cast(str | None, raw["curriculum_objective_id"]),
        assessment_reference=cast(str | None, raw["assessment_reference"]),
        human_review=HumanReviewStatus(str(raw["human_review"])),
        limitations=tuple(cast(list[str], raw["limitations"])),
    )


def _evaluation_from_dict(raw: dict[str, object]) -> CompetencyEvaluation:
    previous = raw["previous_evaluation_id"]
    return CompetencyEvaluation(
        evaluation_id=str(raw["evaluation_id"]),
        competency_id=str(raw["competency_id"]),
        dimension=CompetencyDimension(str(raw["dimension"])),
        level=ProficiencyLevel(int(cast(int, raw["level"]))),
        confidence=ProficiencyConfidence(str(raw["confidence"])),
        evidence_ids=tuple(cast(list[str], raw["evidence_ids"])),
        method=EvaluationMethod(str(raw["method"])),
        status=EvaluationStatus(str(raw["status"])),
        evaluated_at=str(raw["evaluated_at"]),
        independence=IndependenceStatus(str(raw["independence"])),
        rationale=str(raw["rationale"]),
        uncertainty=tuple(cast(list[str], raw["uncertainty"])),
        previous_evaluation_id=cast(str | None, previous),
    )


def validate_taxonomy(taxonomy: Taxonomy) -> None:
    if not taxonomy.taxonomy_version.strip():
        raise InvalidInputError("Taxonomy version must not be empty.")
    ids = [item.competency_id for item in taxonomy.competencies]
    if len(set(ids)) != len(ids):
        raise InvalidInputError("Duplicate competency identifiers.")
    by_id = set(ids)
    graph: dict[str, set[str]] = {}
    for item in taxonomy.competencies:
        missing = set(item.prerequisite_ids) - by_id
        if missing:
            raise InvalidInputError(
                f"Competency {item.competency_id!r} has unknown prerequisites: "
                f"{', '.join(sorted(missing))}."
            )
        graph[item.competency_id] = set(item.prerequisite_ids)
    seen_relationships: set[tuple[str, str, CompetencyRelationshipType]] = set()
    for relationship in taxonomy.relationships:
        if relationship.source_id not in by_id or relationship.target_id not in by_id:
            raise InvalidInputError(
                "Competency relationship references an unknown competency."
            )
        key = (
            relationship.source_id,
            relationship.target_id,
            relationship.relationship_type,
        )
        if key in seen_relationships:
            raise InvalidInputError("Duplicate competency relationship.")
        seen_relationships.add(key)
        if relationship.relationship_type in {
            CompetencyRelationshipType.REQUIRES,
            CompetencyRelationshipType.DEPENDS_ON,
        }:
            graph[relationship.source_id].add(relationship.target_id)
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as exc:
        raise InvalidInputError(
            "Competency prerequisite relationships contain a cycle."
        ) from exc


def validate_taxonomy_against_knowledge(
    taxonomy: Taxonomy, knowledge: LanguageKnowledge
) -> None:
    """Validate language-specific competency mappings against one LKM snapshot."""
    validate_taxonomy(taxonomy)
    versions = {item.version_id for item in knowledge.versions}
    entity_ids = {item.entity_id for item in knowledge.entities}
    for competency in taxonomy.competencies:
        language_specific = competency.scope in {
            CompetencyScope.LANGUAGE_SPECIFIC,
            CompetencyScope.LANGUAGE_IMPLEMENTATION,
        }
        if (
            language_specific
            and competency.language_id != knowledge.language.language_id
        ):
            continue
        if competency.language_id not in {None, knowledge.language.language_id}:
            if competency.knowledge_entity_ids:
                raise InvalidInputError(
                    f"Competency {competency.competency_id!r} maps knowledge entities "
                    "from a different language model."
                )
            continue
        unknown_versions = (
            set(competency.language_versions) - versions
            if competency.language_id == knowledge.language.language_id
            else set()
        )
        if unknown_versions:
            raise InvalidInputError(
                f"Competency {competency.competency_id!r} references unknown language "
                f"versions: {', '.join(sorted(unknown_versions))}."
            )
        unknown_entities = set(competency.knowledge_entity_ids) - entity_ids
        if unknown_entities:
            raise InvalidInputError(
                f"Competency {competency.competency_id!r} references unknown knowledge "
                f"entities: {', '.join(sorted(unknown_entities))}."
            )


def validate_taxonomy_against_curriculum(
    taxonomy: Taxonomy, curriculum: Curriculum
) -> None:
    """Validate objective references against one explicit curriculum revision."""
    validate_taxonomy(taxonomy)
    objective_ids = {item.objective_id for item in curriculum.objectives}
    for competency in taxonomy.competencies:
        if (
            competency.language_id is not None
            and competency.language_id != curriculum.language_id
            and competency.curriculum_objective_ids
        ):
            raise InvalidInputError(
                f"Competency {competency.competency_id!r} maps objectives from a "
                "different language curriculum."
            )
        unknown_objectives = set(competency.curriculum_objective_ids) - objective_ids
        if unknown_objectives:
            raise InvalidInputError(
                f"Competency {competency.competency_id!r} references unknown "
                f"curriculum objectives: {', '.join(sorted(unknown_objectives))}."
            )


def _require_identifier(value: str, name: str) -> None:
    if not _IDENTIFIER.fullmatch(value):
        raise InvalidInputError(f"{name} must be a non-empty stable identifier.")


def _require_text(value: str, name: str) -> None:
    if not value.strip():
        raise InvalidInputError(f"{name} must not be empty.")


def _require_timestamp(value: str, name: str) -> None:
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidInputError(f"{name} must be an RFC 3339 timestamp.") from exc
    if timestamp.tzinfo is None:
        raise InvalidInputError(f"{name} must include a timezone.")


def _allowed_independence_levels(
    maximum_assistance: AssistanceLevel,
) -> frozenset[AssistanceLevel]:
    ordered = tuple(AssistanceLevel)
    maximum_index = ordered.index(maximum_assistance)
    return frozenset(ordered[: maximum_index + 1])
