"""Go standard-library members in the knowledge model (FEATURE-041).

The fixture holds the exact api/go1.N.txt lines the entities were drawn
from, with each source file's SHA-256 (Q-089).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from open_apprentice.curriculum import LocalCurriculumStore
from open_apprentice.environment import LocalEnvironment, initialize_environment
from open_apprentice.knowledge.models import (
    AssertionStatus,
    EntityKind,
    EvidenceType,
    KnowledgeEntity,
    LanguageKnowledge,
    VersionState,
)
from open_apprentice.knowledge.store import JsonKnowledgeStore

FIXTURE = Path(__file__).parent / "fixtures" / "go-api-1.5.0.txt"
GO_CURRICULUM = "go-go1-27-curriculum"
# Modeled version -> (minor number, tag, evidence id).
MODELED = {
    "go1.18": (18, "go1.18", "go-api-118"),
    "go1.23": (23, "go1.23.0", "go-api-123"),
    "go1.26": (26, "go1.26.0", "go-api-126"),
    "go1.27": (27, "go1.27.0", "go-api-127"),
}

# The members curriculum 0.3.0 names (Q-088): entity id -> (name, package).
_PACKAGES = {
    "cmp": ("stdlib-cmp", ["Compare", "Less", "Or", "Ordered"]),
    "errors": ("stdlib-errors", ["As", "Is", "New"]),
    "fmt": ("stdlib-fmt", ["Errorf", "Printf", "Println", "Sprintf"]),
    "net/http": ("stdlib-net-http", ["Handler"]),
    "io": ("stdlib-io", ["Copy", "Reader", "Writer"]),
    "iter": ("stdlib-iter", ["Seq", "Seq2"]),
    "maps": ("stdlib-maps", ["Keys", "Values"]),
    "os": ("stdlib-os", ["ErrNotExist", "Open", "ReadFile", "WriteFile"]),
    "slices": ("stdlib-slices", ["All", "Index", "SortFunc", "Sorted"]),
    "strconv": ("stdlib-strconv", ["Atoi", "Itoa", "ParseFloat"]),
    "strings": ("stdlib-strings", ["Builder"]),
    "sync": ("stdlib-sync", ["Mutex", "Once", "WaitGroup"]),
}
MEMBERS: dict[str, tuple[str, str]] = {
    f"api-{path.replace('/', '-')}-{member.lower()}": (f"{path}.{member}", package)
    for path, (package, members) in _PACKAGES.items()
    for member in members
}


@pytest.fixture(scope="module")
def knowledge() -> LanguageKnowledge:
    return JsonKnowledgeStore().get("go")


def _fixture() -> list[tuple[str, str, str]]:
    rows = []
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        tag, file, original = line.split(" ", 2)
        rows.append((tag, file, original))
    return rows


def _minor(file: str) -> int:
    match = re.fullmatch(r"api/go1(?:\.(\d+))?\.txt", file)
    assert match, file
    return int(match.group(1) or 0)


def _lines_for(name: str) -> list[tuple[int, str]]:
    """(file minor number, declaration text) for a member, oldest first."""
    path, member = name.rsplit(".", 1)
    found = []
    for _, file, original in _fixture():
        prefix = f"pkg {path}, "
        if not original.startswith(prefix):
            continue
        text = re.sub(r" #\d+$", "", original.removeprefix(prefix))
        if re.match(rf"(func|type|var|const) {member}\b", text):
            found.append((_minor(file), text))
    return sorted(found)


def _api_entities(knowledge: LanguageKnowledge) -> dict[str, KnowledgeEntity]:
    return {
        entity.entity_id: entity
        for entity in knowledge.entities_of_kind(EntityKind.API)
    }


def _entity(knowledge: LanguageKnowledge, entity_id: str) -> KnowledgeEntity:
    return next(item for item in knowledge.entities if item.entity_id == entity_id)


# AC-1


def test_the_34_members_are_api_entities(knowledge: LanguageKnowledge) -> None:
    entities = _api_entities(knowledge)
    assert len(MEMBERS) == 34
    assert entities.keys() == MEMBERS.keys()
    for entity_id, (name, package) in MEMBERS.items():
        entity = _entity(knowledge, entity_id)
        assert (entity.name, entity.package_id) == (name, package)
        assert entity.category == "standard_library"
        assert entity.standard_library is True
        assert entity.assertion_status == AssertionStatus.DOCUMENTED
        assert entity.description.strip()


def test_signatures_match_the_api_files(knowledge: LanguageKnowledge) -> None:
    for entity_id, (name, _) in MEMBERS.items():
        lines = _lines_for(name)
        assert lines, f"{name} is not in the fixture"
        assert _entity(knowledge, entity_id).signature == lines[-1][1]
    compare = _entity(knowledge, "api-cmp-compare").signature
    assert compare is not None and compare.startswith("func Compare[$0 Ordered]")
    assert _entity(knowledge, "api-io-reader").signature == (
        "type Reader interface { Read }"
    )


# AC-2


def _expected(name: str, version_id: str) -> tuple[VersionState, str | None]:
    minor, tag, _ = MODELED[version_id]
    first = _lines_for(name)[0][0]
    if first > minor:
        return (
            VersionState.UNKNOWN,
            f"Not listed in the api files at tag {tag}; added in go1.{first}.",
        )
    if first == minor:
        return VersionState.INTRODUCED, None
    previous = max(
        [number for number, _, _ in MODELED.values() if number < minor], default=-1
    )
    modeled = {number for number, _, _ in MODELED.values()}
    if first > previous and first not in modeled:
        # Go 1.0's file is api/go1.txt; there is no api/go1.0.txt.
        release, file = (
            ("go1", "api/go1.txt")
            if first == 0
            else (f"go1.{first}", f"api/go1.{first}.txt")
        )
        return (
            VersionState.AVAILABLE,
            f"Added in {release} ({file}), which is not modeled.",
        )
    return VersionState.AVAILABLE, None


def test_version_states_follow_the_api_files(knowledge: LanguageKnowledge) -> None:
    for entity_id, (name, _) in MEMBERS.items():
        entity = _entity(knowledge, entity_id)
        states = {item.version_id: item for item in entity.versions}
        assert states.keys() == MODELED.keys()
        for version_id, (_, _, evidence_id) in MODELED.items():
            state = states[version_id]
            assert (state.state, state.notes) == _expected(name, version_id), (
                entity_id,
                version_id,
            )
            # An unknown state cites nothing; its note says why.
            expected_refs = (
                () if state.state == VersionState.UNKNOWN else (evidence_id,)
            )
            assert state.evidence_refs == expected_refs

    def state(entity_id: str, version_id: str) -> VersionState:
        return next(
            item.state
            for item in _entity(knowledge, entity_id).versions
            if item.version_id == version_id
        )

    assert state("api-maps-keys", "go1.18") == VersionState.UNKNOWN
    assert state("api-maps-keys", "go1.23") == VersionState.INTRODUCED
    assert state("api-cmp-compare", "go1.18") == VersionState.UNKNOWN
    assert state("api-cmp-compare", "go1.23") == VersionState.AVAILABLE
    notes = {
        item.version_id: item.notes
        for item in _entity(knowledge, "api-cmp-compare").versions
    }
    assert "go1.21" in (notes["go1.23"] or "")
    assert {state("api-fmt-println", v) for v in MODELED} == {VersionState.AVAILABLE}
    assert state("api-iter-seq", "go1.23") == VersionState.INTRODUCED


# AC-3


def test_the_api_evidence_records(knowledge: LanguageKnowledge) -> None:
    evidence = {item.evidence_id: item for item in knowledge.evidence}
    headers: dict[str, set[str]] = {}
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        if line.startswith("# sha256 "):
            _, _, tag, file, digest = line.split(" ")
            assert re.fullmatch(r"[0-9a-f]{64}", digest)
            headers.setdefault(tag, set()).add(file)
    for version_id, (_, tag, evidence_id) in MODELED.items():
        record = evidence[evidence_id]
        assert record.source_identifier == "go_api_files"
        assert record.source_url == f"https://github.com/golang/go/tree/{tag}/api"
        assert record.applicable_version == version_id
        assert record.retrieved_at is not None
        assert record.license == "BSD-3-Clause"
        for file in headers.get(tag, set()):
            assert file in (record.excerpt_reference or "")
    assert headers, "the fixture records its source files"


def test_descriptions_cite_the_member_documentation(
    knowledge: LanguageKnowledge,
) -> None:
    # Signatures and states rest on the api files; what a description says a
    # member does rests on its doc comment at go1.27.0.
    record = next(
        item for item in knowledge.evidence if item.evidence_id == "go-doc-127"
    )
    assert record.source_type == EvidenceType.OFFICIAL_DOCUMENTATION
    assert record.applicable_version == "go1.27"
    assert record.retrieved_at is not None
    assert record.source_url == "https://github.com/golang/go/tree/go1.27.0/src"
    for entity_id in MEMBERS:
        refs = _entity(knowledge, entity_id).evidence_refs
        assert "go-doc-127" in refs, entity_id
        assert "go-api-127" in refs, entity_id


# AC-4


def test_scope_reports_apis_partially_represented(
    knowledge: LanguageKnowledge,
) -> None:
    assert knowledge.language.metadata_version == "1.5.0"
    report = knowledge.completeness_report()
    areas = {
        area["area_id"]: area  # type: ignore[index]
        for area in report["areas"]  # type: ignore[union-attr]
    }
    assert areas["apis"]["status"] == "partially_represented"  # type: ignore[index]
    # No area may still claim that member signatures or member examples exist
    # where they do not.
    library = areas["standard_library"]["notes"]  # type: ignore[index]
    assert "member API signatures" not in library
    verification = areas["behavioral_verification"]["notes"]  # type: ignore[index]
    assert "API member" in verification


def test_cmp_descriptions_state_how_nan_compares(
    knowledge: LanguageKnowledge,
) -> None:
    # A NaN is less than any non-NaN value and equal to another NaN.
    for entity_id in ("api-cmp-compare", "api-cmp-less"):
        assert "non-NaN" in _entity(knowledge, entity_id).description


# AC-5


def test_approved_curricula_are_unaffected(tmp_path: Path) -> None:
    initialize_environment(tmp_path)
    store = LocalCurriculumStore(LocalEnvironment(tmp_path))
    for version in ("0.1.0", "0.2.0", "0.3.0"):
        curriculum = store.get(GO_CURRICULUM, version)
        assert store.validate(curriculum).errors == ()
    current = store.validate(store.get(GO_CURRICULUM), current_model=True)
    assert set(current.missing_entity_ids) <= MEMBERS.keys()
