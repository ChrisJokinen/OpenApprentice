"""Deterministic refresher, version comparison, and migration planning."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from open_apprentice.curriculum.generation import knowledge_fingerprint
from open_apprentice.curriculum.models import (
    Curriculum,
    ObjectiveDimension,
    ObjectiveImportance,
    ProficiencyLevel,
)
from open_apprentice.errors import InvalidInputError
from open_apprentice.knowledge.models import (
    AssertionStatus,
    ChangeType,
    EntityKind,
    KnowledgeEntity,
    LanguageKnowledge,
    VersionChange,
)
from open_apprentice.refresher.models import (
    ActionRequirement,
    BaselineEntry,
    ChangeAssessment,
    ChangeClassification,
    FamiliarityEvidence,
    FamiliaritySource,
    FamiliarityState,
    ImpactLevel,
    LearningEvidenceType,
    MigrationGoal,
    MigrationPlan,
    MigrationStatus,
    MigrationTask,
    RefresherMode,
    RefresherPlan,
    RefresherRequest,
    RefresherScope,
    TaskStatus,
    VersionComparison,
)

_VERIFIED_ASSERTIONS = {
    AssertionStatus.DOCUMENTED,
    AssertionStatus.OBSERVED,
    AssertionStatus.BEHAVIORALLY_VERIFIED,
}


def build_refresher_baseline(
    knowledge: LanguageKnowledge,
    request: RefresherRequest,
    evidence: tuple[FamiliarityEvidence, ...] = (),
) -> tuple[BaselineEntry, ...]:
    """Build a revisable baseline without treating missing data as absence."""
    if request.language_id != knowledge.language.language_id:
        raise InvalidInputError(
            "Refresher language does not match the knowledge model."
        )
    if request.target_version:
        knowledge.version(request.target_version)
    for version_id in request.previous_versions:
        knowledge.version(version_id)
    target_version = request.target_version or (
        knowledge.language.current_versions[-1]
        if knowledge.language.current_versions
        else None
    )
    changed_entities: set[str] = set()
    if target_version:
        for version_id in request.previous_versions:
            if version_id != target_version:
                changed_entities.update(
                    item.affected_entity
                    for item in knowledge.changes_between(version_id, target_version)
                )

    entities = {entity.entity_id: entity for entity in knowledge.entities}
    for item in evidence:
        if item.entity_id not in entities:
            raise InvalidInputError(
                f"Familiarity evidence references unknown entity {item.entity_id!r}."
            )

    reports: dict[str, list[FamiliarityEvidence]] = {
        entity_id: [] for entity_id in entities
    }
    for item in evidence:
        reports[item.entity_id].append(item)

    familiar_ids = _resolve_areas(knowledge, request.familiar_areas)
    strong_ids = _resolve_areas(knowledge, request.strong_areas)
    refresh_ids = _resolve_areas(knowledge, request.topics)
    for entity_id in familiar_ids | strong_ids:
        reports[entity_id].append(
            FamiliarityEvidence(
                entity_id,
                FamiliarityState.SELF_REPORTED_FAMILIAR,
                FamiliaritySource.SELF_REPORT,
                LearningEvidenceType.RECOGNITION,
                detail="Developer self-report; not independently verified.",
            )
        )
    for entity_id in refresh_ids:
        reports[entity_id].append(
            FamiliarityEvidence(
                entity_id,
                FamiliarityState.REQUIRES_REFRESH,
                FamiliaritySource.SELF_REPORT,
                detail="Developer requested a refresher for this area.",
            )
        )

    baseline: list[BaselineEntry] = []
    for entity in knowledge.entities:
        observations = reports[entity.entity_id]
        states = {
            item.state
            for item in observations
            if item.state != FamiliarityState.UNKNOWN
        }
        sources = tuple(sorted({item.source for item in observations}, key=str))
        evidence_types = tuple(
            sorted(
                {item.evidence_type for item in observations if item.evidence_type},
                key=str,
            )
        )
        affected = entity.entity_id in changed_entities
        if not states:
            state = FamiliarityState.UNKNOWN
            rationale = (
                "No affirmative familiarity evidence was supplied; knowledge is "
                "unknown."
            )
            confirm, revisit, skip = True, False, False
        elif FamiliarityState.REQUIRES_REFRESH in states:
            state = FamiliarityState.REQUIRES_REFRESH
            rationale = "Evidence or self-report indicates this area needs review."
            confirm, revisit, skip = True, True, False
        elif FamiliarityState.NOT_PREVIOUSLY_COVERED in states and len(states) > 1:
            state = FamiliarityState.REQUIRES_REFRESH
            rationale = (
                "Familiarity evidence conflicts; revisit and confirm rather than "
                "selecting one claim."
            )
            confirm, revisit, skip = True, True, False
        elif FamiliarityState.INDEPENDENTLY_VERIFIED in states:
            state = FamiliarityState.INDEPENDENTLY_VERIFIED
            rationale = "Recorded assessment evidence independently verified this area."
            confirm, revisit, skip = False, False, True
        elif FamiliarityState.SELF_REPORTED_FAMILIAR in states:
            state = FamiliarityState.SELF_REPORTED_FAMILIAR
            rationale = "Developer reports familiarity; verification is still needed."
            confirm, revisit, skip = True, False, False
        elif FamiliarityState.EVIDENCE_SUGGESTS_FAMILIARITY in states:
            state = FamiliarityState.EVIDENCE_SUGGESTS_FAMILIARITY
            rationale = "Available learning evidence suggests familiarity, not mastery."
            confirm, revisit, skip = True, False, False
        elif FamiliarityState.PREVIOUSLY_COVERED in states:
            state = FamiliarityState.PREVIOUSLY_COVERED
            rationale = "Previously covered; current recall or application is unknown."
            confirm, revisit, skip = True, True, False
        elif FamiliarityState.NOT_PREVIOUSLY_COVERED in states:
            state = FamiliarityState.NOT_PREVIOUSLY_COVERED
            rationale = "Available evidence says this area was not previously covered."
            confirm, revisit, skip = True, True, False
        else:
            state = FamiliarityState.UNKNOWN
            rationale = "Evidence does not establish a familiarity state."
            confirm, revisit, skip = True, False, False
        if affected:
            rationale += (
                " The model records a change since a supplied prior version; "
                "current relevance still needs confirmation."
            )
            confirm = True
            revisit = True
            skip = False
        baseline.append(
            BaselineEntry(
                entity.entity_id,
                state,
                sources,
                evidence_types,
                revisit,
                skip,
                confirm,
                affected,
                rationale,
            )
        )
    return tuple(baseline)


def generate_refresher_plan(
    knowledge: LanguageKnowledge,
    curriculum: Curriculum,
    request: RefresherRequest,
    *,
    evidence: tuple[FamiliarityEvidence, ...] = (),
    generated_at: datetime | None = None,
) -> RefresherPlan:
    """Select existing curriculum objectives for a refresher request."""
    if request.language_id != curriculum.language_id:
        raise InvalidInputError("Refresher language does not match the curriculum.")
    if curriculum.language_id != knowledge.language.language_id:
        raise InvalidInputError(
            "Curriculum language does not match the knowledge model."
        )
    target_version = request.target_version or curriculum.language_version
    knowledge.version(target_version)
    if curriculum.language_version != target_version:
        raise InvalidInputError(
            "No exact-version curriculum was supplied for the requested refresher."
        )
    if request.scope == RefresherScope.PROJECT_CONTEXT:
        raise InvalidInputError(
            "Project-contextual refresh is unavailable because no safe project "
            "analyzer is registered."
        )
    if (
        request.target_proficiency is not None
        and curriculum.proficiency_target != request.target_proficiency
    ):
        raise InvalidInputError(
            "The supplied curriculum has a different proficiency target; generate "
            "a Section 9 curriculum for the requested target first."
        )

    baseline = build_refresher_baseline(knowledge, request, evidence)
    entries = {item.entity_id: item for item in baseline}
    objective_entities = {
        objective.objective_id: {
            reference.entity_id for reference in objective.knowledge_refs
        }
        for objective in curriculum.objectives
    }
    entity_by_id_map = {entity.entity_id: entity for entity in knowledge.entities}
    candidates = list(curriculum.objectives)
    if request.scope in {
        RefresherScope.STANDARD_LIBRARY,
        RefresherScope.TOOLCHAIN,
    }:
        requested_kind = (
            {EntityKind.LIBRARY_PACKAGE, EntityKind.API}
            if request.scope == RefresherScope.STANDARD_LIBRARY
            else {EntityKind.TOOLCHAIN}
        )
        candidates = [
            item
            for item in candidates
            if any(
                entity_by_id_map[entity_id].kind in requested_kind
                for entity_id in objective_entities[item.objective_id]
                if entity_id in entity_by_id_map
            )
        ]
    changed_entities: set[str] | None = None
    if request.mode == RefresherMode.VERSION_AWARE:
        if not request.previous_versions:
            raise InvalidInputError(
                "Version-aware refresh requires at least one --previous-version."
            )
        changed_entities = set()
        for previous_version in request.previous_versions:
            if previous_version != target_version:
                changed_entities.update(
                    change.affected_entity
                    for change in knowledge.changes_between(
                        previous_version, target_version
                    )
                )
        candidates = [
            item
            for item in candidates
            if objective_entities[item.objective_id] & changed_entities
        ]
    if request.mode == RefresherMode.ADVANCED:
        candidates = [
            item
            for item in candidates
            if item.proficiency_level
            in {ProficiencyLevel.ADVANCED, ProficiencyLevel.PROFESSIONAL}
        ]
    elif request.mode == RefresherMode.PRACTICAL:
        candidates = [
            item
            for item in candidates
            if item.dimension
            in {
                ObjectiveDimension.IMPLEMENTATION,
                ObjectiveDimension.APPLICATION,
                ObjectiveDimension.DEBUGGING,
            }
        ]
    elif request.mode == RefresherMode.QUICK:
        candidates = [
            item
            for item in candidates
            if item.importance == ObjectiveImportance.REQUIRED
        ]

    if request.topics:
        selected_entities = _resolve_areas(knowledge, request.topics)
        candidates = [
            item
            for item in candidates
            if objective_entities[item.objective_id] & selected_entities
        ]
    if not candidates:
        raise InvalidInputError(
            "The selected curriculum has no objectives matching this refresher mode "
            "and topic scope."
        )

    objective_by_id = {item.objective_id: item for item in curriculum.objectives}
    candidate_ids = {item.objective_id for item in candidates}
    if request.mode == RefresherMode.QUICK:
        pending = list(candidate_ids)
        while pending:
            current_objective = objective_by_id[pending.pop()]
            for prerequisite in current_objective.prerequisites:
                if prerequisite not in candidate_ids:
                    candidate_ids.add(prerequisite)
                    pending.append(prerequisite)
    ordered = [
        item for item in curriculum.objectives if item.objective_id in candidate_ids
    ]
    skipped = tuple(
        item.objective_id
        for item in ordered
        if all(
            entries.get(entity_id, _unknown_entry(entity_id)).skip_initially
            for entity_id in objective_entities[item.objective_id]
        )
    )
    selected = tuple(
        item.objective_id for item in ordered if item.objective_id not in skipped
    )
    verification = tuple(
        item.objective_id
        for item in ordered
        if any(
            entries.get(entity_id, _unknown_entry(entity_id)).confirm
            for entity_id in objective_entities[item.objective_id]
        )
    )
    reasons = [
        f"Selected objectives from {curriculum.curriculum_id}@"
        f"{curriculum.curriculum_version}; no parallel curriculum was created."
    ]
    if request.mode == RefresherMode.QUICK:
        reasons.append(
            "Quick mode prioritizes required objectives and includes their stated "
            "curriculum prerequisites."
        )
    if request.mode == RefresherMode.VERSION_AWARE:
        reasons.append(
            "Version-aware mode selects objectives linked to recorded changes "
            "between the supplied prior version(s) and target version."
        )
    if request.scope in {
        RefresherScope.STANDARD_LIBRARY,
        RefresherScope.TOOLCHAIN,
    }:
        reasons.append(f"Scope limited to {request.scope.value.replace('_', ' ')}.")
    if request.last_used:
        reasons.append(
            "Last-use information is context only; it is not treated as proof of "
            "forgotten knowledge or as a forgetting-rate calculation."
        )
    if any(item.source != FamiliaritySource.SELF_REPORT for item in evidence):
        reasons.append(
            "Recorded competency evidence was applied: assessment-verified areas "
            "are skipped unless changed or requested, and other qualifying "
            "evidence is marked for confirmation."
        )
    if request.familiar_areas or request.strong_areas:
        reasons.append(
            "Self-reported familiarity is marked for confirmation and is not treated "
            "as verified proficiency."
        )
    return RefresherPlan(
        plan_id=str(uuid4()),
        language_id=request.language_id,
        language_version=target_version,
        curriculum_id=curriculum.curriculum_id,
        curriculum_version=curriculum.curriculum_version,
        generated_at=(generated_at or datetime.now(UTC)).astimezone(UTC).isoformat(),
        request=request,
        baseline=baseline,
        objective_ids=selected,
        skipped_objective_ids=skipped,
        verification_objective_ids=verification,
        prioritization_reasons=tuple(reasons),
        knowledge_fingerprint=knowledge_fingerprint(knowledge),
    )


def compare_language_versions(
    knowledge: LanguageKnowledge,
    source_version: str,
    target_version: str,
    curriculum: Curriculum | None = None,
) -> VersionComparison:
    """Compare explicit model versions, retaining intermediate releases and gaps."""
    changes = knowledge.changes_between(source_version, target_version)
    version_order = [item.version_id for item in knowledge.versions]
    start = version_order.index(source_version)
    end = version_order.index(target_version)
    release_sequence = tuple(version_order[start + 1 : end + 1])
    recorded_releases = {item.target_version for item in changes}
    evidence_gaps = [
        f"No version-change records are represented for {release} in this model."
        for release in release_sequence
        if release not in recorded_releases
    ]
    evidence_gaps.extend(knowledge.scope.limitations)
    entity_by_id = {entity.entity_id: entity for entity in knowledge.entities}
    objectives_by_entity: dict[str, list[str]] = {}
    if curriculum is not None:
        if curriculum.language_id != knowledge.language.language_id:
            raise InvalidInputError(
                "Curriculum language does not match the knowledge model."
            )
        for objective in curriculum.objectives:
            for reference in objective.knowledge_refs:
                objectives_by_entity.setdefault(reference.entity_id, []).append(
                    objective.objective_id
                )
    assessments = tuple(
        _assess_change(
            change,
            entity_by_id[change.affected_entity],
            tuple(objectives_by_entity.get(change.affected_entity, ())),
        )
        for change in changes
    )
    return VersionComparison(
        knowledge.language.language_id,
        source_version,
        target_version,
        release_sequence,
        assessments,
        tuple(dict.fromkeys(evidence_gaps)),
    )


def generate_migration_plan(
    knowledge: LanguageKnowledge,
    source_version: str,
    target_version: str,
    goal: MigrationGoal,
    *,
    curriculum: Curriculum | None = None,
    targeted_topics: tuple[str, ...] = (),
    created_at: datetime | None = None,
) -> MigrationPlan:
    """Create a reviewable migration proposal; never edits a project."""
    comparison = compare_language_versions(
        knowledge, source_version, target_version, curriculum
    )
    if curriculum and curriculum.language_version != target_version:
        raise InvalidInputError(
            "Migration curriculum must target the requested language version."
        )
    if goal == MigrationGoal.TARGETED and not targeted_topics:
        raise InvalidInputError("Targeted migration requires at least one topic.")

    selected_changes = list(comparison.changes)
    if goal == MigrationGoal.COMPATIBILITY_ONLY:
        selected_changes = [
            item
            for item in selected_changes
            if item.action_requirement
            in {ActionRequirement.MANDATORY, ActionRequirement.INVESTIGATE}
            or ChangeClassification.REMOVED in item.classifications
        ]
    if goal == MigrationGoal.TARGETED:
        matching_entities = _resolve_areas(
            knowledge, targeted_topics, allow_no_match=True
        )
        matching_changes = [
            change
            for change in selected_changes
            if change.entity_id in matching_entities
        ]
        if not matching_changes:
            raise InvalidInputError(
                "No recorded migration changes match the requested topics."
            )
        selected_changes = matching_changes

    objectives = curriculum.objectives if curriculum else ()
    objective_by_id = {item.objective_id: item for item in objectives}
    change_by_entity: dict[str, list[str]] = {}
    for change in selected_changes:
        change_by_entity.setdefault(change.entity_id, []).append(change.change_id)

    tasks: list[MigrationTask] = []
    task_for_objective: dict[str, str] = {}
    for change in selected_changes:
        objectives_for_change = change.curriculum_objective_ids
        required = change.action_requirement == ActionRequirement.MANDATORY or (
            ChangeClassification.REMOVED in change.classifications
            and change.action_requirement == ActionRequirement.INVESTIGATE
        )
        task_id = f"change-{change.change_id}"
        task_ids = tuple(
            item for item in objectives_for_change if item in objective_by_id
        )
        tasks.append(
            MigrationTask(
                task_id=task_id,
                title=f"Review {change.entity_name} for {change.release}",
                category=_task_category(change.classifications),
                action=_recommended_action(change),
                required=required,
                impact_level=change.impact_level,
                change_ids=(change.change_id,),
                objective_ids=task_ids,
            )
        )
        for objective_id in task_ids:
            task_for_objective.setdefault(objective_id, task_id)

    if curriculum and goal in {
        MigrationGoal.MODERNIZATION,
        MigrationGoal.COMPREHENSIVE,
    }:
        selected_objectives = list(objectives)
        for objective in selected_objectives:
            if objective.objective_id in task_for_objective:
                continue
            task_id = f"objective-{objective.objective_id}"
            task_for_objective[objective.objective_id] = task_id
            tasks.append(
                MigrationTask(
                    task_id=task_id,
                    title=f"Review {objective.title}",
                    category="curriculum_review",
                    action=(
                        f"Review the current objective: {objective.outcome} "
                        "This is a learning recommendation, not a compatibility "
                        "finding."
                    ),
                    required=(
                        goal == MigrationGoal.COMPREHENSIVE
                        and objective.importance == ObjectiveImportance.REQUIRED
                    ),
                    impact_level=ImpactLevel.INFORMATIONAL,
                    change_ids=(),
                    objective_ids=(objective.objective_id,),
                )
            )

    objective_to_tasks: dict[str, set[str]] = {}
    for task in tasks:
        for objective_id in task.objective_ids:
            objective_to_tasks.setdefault(objective_id, set()).add(task.task_id)
    prerequisites_by_task: dict[str, set[str]] = {item.task_id: set() for item in tasks}
    for task in tasks:
        for objective_id in task.objective_ids:
            prerequisite_objective = objective_by_id.get(objective_id)
            if prerequisite_objective is None:
                continue
            for prerequisite in prerequisite_objective.prerequisites:
                for prerequisite_task in objective_to_tasks.get(prerequisite, set()):
                    if prerequisite_task != task.task_id:
                        prerequisites_by_task[task.task_id].add(prerequisite_task)
    tasks = [
        MigrationTask(
            **{
                **item.__dict__,
                "prerequisites": tuple(sorted(prerequisites_by_task[item.task_id])),
            }
        )
        for item in tasks
    ]

    unresolved = list(comparison.evidence_gaps)
    if curriculum is None:
        unresolved.append(
            "No target-version curriculum was available; curriculum objectives "
            "could not be linked."
        )
    unresolved.append(
        "Project source, configuration, and dependencies were not analyzed; "
        "project-specific compatibility remains unverified."
    )
    if not selected_changes:
        unresolved.append(
            "The knowledge model contains no recorded changes requiring action for "
            "this migration goal; this is not evidence that no changes exist."
        )
    timestamp = (created_at or datetime.now(UTC)).astimezone(UTC).isoformat()
    return MigrationPlan(
        schema_version=1,
        plan_id=str(uuid4()),
        revision=1,
        previous_revision=None,
        language_id=knowledge.language.language_id,
        source_version=source_version,
        target_version=target_version,
        goal=goal,
        status=MigrationStatus.DRAFT,
        created_at=timestamp,
        updated_at=timestamp,
        knowledge_schema_version=knowledge.schema_version,
        knowledge_metadata_version=knowledge.language.metadata_version,
        knowledge_fingerprint=knowledge_fingerprint(knowledge),
        curriculum_id=curriculum.curriculum_id if curriculum else None,
        curriculum_version=curriculum.curriculum_version if curriculum else None,
        release_sequence=comparison.release_sequence,
        changes=tuple(selected_changes),
        tasks=tuple(tasks),
        unresolved_questions=tuple(dict.fromkeys(unresolved)),
        known_risks=(
            "Static project analysis is not available in this migration workflow.",
            "Model history and scope are limited to explicitly recorded evidence.",
        ),
    )


def revise_migration_task(
    plan: MigrationPlan,
    task_id: str,
    status: TaskStatus,
    *,
    reference: str | None = None,
) -> MigrationPlan:
    """Return a revised snapshot; task completion records activity, not mastery."""
    from dataclasses import replace

    tasks = list(plan.tasks)
    for index, task in enumerate(tasks):
        if task.task_id == task_id:
            tasks[index] = replace(
                task,
                status=status,
                verification_reference=reference or task.verification_reference,
            )
            return replace(plan, tasks=tuple(tasks))
    raise InvalidInputError(f"Unknown migration task {task_id!r}.")


def _assess_change(
    change: VersionChange,
    entity: KnowledgeEntity,
    objective_ids: tuple[str, ...],
) -> ChangeAssessment:
    entity_kind = entity.kind
    classifications: list[ChangeClassification] = []
    if change.change_type == ChangeType.ADDED:
        classifications.append(ChangeClassification.ADDED)
    elif change.change_type == ChangeType.DEPRECATED:
        classifications.append(ChangeClassification.DEPRECATED)
    elif change.change_type == ChangeType.REMOVED:
        classifications.append(ChangeClassification.REMOVED)
    else:
        classifications.append(ChangeClassification.CHANGED)
    if entity_kind == EntityKind.TOOLCHAIN or (
        change.change_type == ChangeType.IMPLEMENTATION_CHANGED
    ):
        classifications.append(ChangeClassification.TOOLCHAIN)
    if entity_kind in {EntityKind.API, EntityKind.LIBRARY_PACKAGE}:
        classifications.append(ChangeClassification.ECOSYSTEM)
    if any(
        state.version_id == change.target_version
        and state.state.value == "experimental"
        for state in entity.versions
    ):
        classifications.append(ChangeClassification.EXPERIMENTAL)
    if change.compatibility_impact:
        classifications.append(ChangeClassification.COMPATIBILITY)
    if any(
        phrase in change.migration_relevance.casefold()
        for phrase in ("recommended", "recommendation", "discouraged")
    ):
        classifications.append(ChangeClassification.RECOMMENDATION)

    verified = (
        change.verification_status in _VERIFIED_ASSERTIONS and change.evidence_refs
    )
    if not verified:
        impact = ImpactLevel.UNKNOWN
        requirement = ActionRequirement.INVESTIGATE
        rationale = (
            "Change evidence is absent or not independently verified; human review "
            "is required before drawing compatibility conclusions."
        )
    elif change.change_type == ChangeType.REMOVED:
        impact = ImpactLevel.HIGH
        requirement = ActionRequirement.INVESTIGATE
        rationale = (
            "Removal is verified, but project use is unknown; inspect for use before "
            "treating it as a required code change."
        )
    elif change.change_type == ChangeType.DEPRECATED:
        impact = ImpactLevel.MODERATE
        requirement = ActionRequirement.RECOMMENDED
        rationale = "Deprecation is evidence-backed; replacement is a recommendation."
    elif change.change_type == ChangeType.ADDED:
        impact = ImpactLevel.INFORMATIONAL
        requirement = ActionRequirement.OPTIONAL
        rationale = "An added capability does not by itself require a migration action."
    elif change.change_type in {ChangeType.API_CHANGED, ChangeType.BEHAVIOR_CHANGED}:
        impact = ImpactLevel.MODERATE
        requirement = ActionRequirement.INVESTIGATE
        rationale = (
            "The model records an API or behavior change; applicability to a "
            "particular project has not been determined."
        )
    else:
        impact = ImpactLevel.LOW
        requirement = ActionRequirement.INFORMATIONAL
        rationale = "The change is recorded, but no project-specific impact is known."
    return ChangeAssessment(
        change_id=change.change_id,
        entity_id=change.affected_entity,
        entity_name=entity.name,
        entity_kind=entity_kind.value,
        source_change_type=change.change_type.value,
        previous_version=change.previous_version,
        release=change.target_version,
        classifications=tuple(classifications),
        description=change.description,
        impact_level=impact,
        action_requirement=requirement,
        potential_code_impact=change.migration_relevance or None,
        potential_behavior_impact=change.technical_impact,
        curriculum_objective_ids=objective_ids,
        evidence_ids=change.evidence_refs,
        verification_status=change.verification_status.value,
        rationale=rationale,
    )


def _resolve_areas(
    knowledge: LanguageKnowledge,
    areas: tuple[str, ...],
    *,
    allow_no_match: bool = False,
) -> set[str]:
    matches: set[str] = set()
    for area in areas:
        term = area.strip().casefold()
        if not term:
            raise InvalidInputError("Requested areas and topics must not be empty.")
        found = {
            entity.entity_id
            for entity in knowledge.entities
            if term
            in " ".join(
                (
                    entity.entity_id,
                    entity.name,
                    entity.description,
                    entity.category or "",
                )
            ).casefold()
        }
        if not found and not allow_no_match:
            raise InvalidInputError(
                f"Requested topic {area!r} did not match a knowledge entity."
            )
        matches.update(found)
    return matches


def _unknown_entry(entity_id: str) -> BaselineEntry:
    return BaselineEntry(
        entity_id,
        FamiliarityState.UNKNOWN,
        (),
        (),
        False,
        False,
        True,
        False,
        "No familiarity evidence is available.",
    )


def _task_category(classifications: tuple[ChangeClassification, ...]) -> str:
    for classification in (
        ChangeClassification.REMOVED,
        ChangeClassification.DEPRECATED,
        ChangeClassification.COMPATIBILITY,
        ChangeClassification.TOOLCHAIN,
        ChangeClassification.ECOSYSTEM,
        ChangeClassification.ADDED,
    ):
        if classification in classifications:
            return classification.value
    return ChangeClassification.CHANGED.value


def _recommended_action(change: ChangeAssessment) -> str:
    if ChangeClassification.REMOVED in change.classifications:
        return (
            f"Check whether the project uses {change.entity_name}; identify a safe "
            "replacement only if use is confirmed. No files are modified."
        )
    if ChangeClassification.DEPRECATED in change.classifications:
        return (
            f"Review current uses of {change.entity_name} and the documented "
            "replacement before deciding whether to update them."
        )
    if ChangeClassification.ADDED in change.classifications:
        return (
            f"Learn what {change.entity_name} adds; adoption is optional unless "
            "project requirements say otherwise."
        )
    return (
        f"Review {change.entity_name} and the cited release evidence for relevance "
        "to the project; applicability is not assumed."
    )
