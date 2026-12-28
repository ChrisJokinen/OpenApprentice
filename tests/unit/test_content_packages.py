"""Local content packages: validate, install, and list (FEATURE-036, ADR 0026)."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from importlib.resources import files
from pathlib import Path

import pytest

from open_apprentice.cli import main
from open_apprentice.cli.content import _coverage_lines
from open_apprentice.competency.models import EngineeringArea
from open_apprentice.content import (
    ContentPackageError,
    install_package,
    installed_packages,
    packages,
    validate_package,
)
from open_apprentice.environment import LocalEnvironment, initialize_environment
from tests.unit.content_fixtures import (
    MANIFEST,
    TOY_CURRICULUM,
    TOY_TAXONOMY,
    toy_documents,
    toy_package,
    write_package,
)


@pytest.fixture
def environment(tmp_path: Path) -> LocalEnvironment:
    initialize_environment(tmp_path / "env")
    return LocalEnvironment(tmp_path / "env")


def _problems(path: Path) -> str:
    with pytest.raises(ContentPackageError) as raised:
        validate_package(path)
    return "\n".join(raised.value.problems)


# AC-1: validation


def test_ac1_a_valid_package_passes(tmp_path: Path) -> None:
    package = validate_package(toy_package(tmp_path / "toy"))

    assert package.label == "toy-content@1.0.0"
    assert package.license == "CC-BY-4.0"
    assert {item.kind for item in package.files} == {
        "knowledge",
        "curriculum",
        "snapshot",
        "approval",
        "taxonomy",
        "assessment",
    }


def test_ac1_a_bad_manifest_is_refused(tmp_path: Path) -> None:
    path = toy_package(tmp_path / "toy", manifest=lambda m: m.pop("license"))

    assert "content-package.json" in _problems(path)
    assert "license" in _problems(path)


def test_ac1_a_missing_manifest_is_refused(tmp_path: Path) -> None:
    path = toy_package(tmp_path / "toy")
    (path / MANIFEST).unlink()

    assert "no content-package.json" in _problems(path)


def test_ac1_every_file_problem_is_named(tmp_path: Path) -> None:
    path = toy_package(tmp_path / "toy")
    (path / "assessments" / "toy-strings-practical-1.0.0.json").unlink()
    (path / "knowledge" / "toy.json").write_text("{}\n")
    (path / "extra.json").write_text("{}\n")

    problems = _problems(path)

    assert "assessments/toy-strings-practical-1.0.0.json: missing" in problems
    assert "knowledge/toy.json: digest does not match" in problems
    assert "extra.json: not listed in content-package.json" in problems


@pytest.mark.skipif(os.name != "posix", reason="symbolic links")
def test_ac1_a_linked_file_is_refused(tmp_path: Path) -> None:
    path = toy_package(tmp_path / "toy")
    target = path / "knowledge" / "toy.json"
    moved = tmp_path / "outside.json"
    target.rename(moved)
    target.symlink_to(moved)

    assert "knowledge/toy.json: symbolic link" in _problems(path)


def test_ac1_an_escaping_path_is_refused(tmp_path: Path) -> None:
    def escape(manifest: dict[str, object]) -> None:
        files = manifest["files"]
        assert isinstance(files, list)
        files.append({"path": "../outside.json", "sha256": "0" * 64})

    path = toy_package(tmp_path / "toy", manifest=escape)

    assert "../outside.json: outside the package" in _problems(path)


def test_ac1_an_oversized_file_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from open_apprentice.content import packages

    monkeypatch.setattr(packages, "MAX_FILE_BYTES", 1000)
    path = toy_package(tmp_path / "toy", parts=("knowledge",))

    assert "knowledge/toy.json: larger than 1000 bytes" in _problems(path)


def test_ac1_a_schema_error_is_refused(tmp_path: Path) -> None:
    documents = toy_documents()
    name = "assessments/toy-strings-practical-1.0.0.json"
    assessment = documents[name]
    assert isinstance(assessment, dict)
    del assessment["plan"]
    path = write_package(tmp_path / "toy", documents)

    assert f"{name}:" in _problems(path)


def test_ac1_a_misnamed_file_is_refused(tmp_path: Path) -> None:
    documents = toy_documents(parts=("knowledge",))
    documents["knowledge/other.json"] = documents.pop("knowledge/toy.json")
    path = write_package(tmp_path / "toy", documents)

    assert "knowledge/other.json: declares toy; name it toy.json" in _problems(path)


def test_ac1_a_curriculum_needs_its_snapshot(tmp_path: Path) -> None:
    documents = toy_documents(parts=("curriculum",))
    for name in [name for name in documents if "/snapshots/" in name]:
        del documents[name]
    path = write_package(tmp_path / "toy", documents)

    assert "knowledge snapshot" in _problems(path)


def test_ac1_an_approval_must_match_a_curriculum_in_the_package(
    tmp_path: Path,
) -> None:
    documents = toy_documents()
    record = documents[f"curricula/approvals/{TOY_CURRICULUM}-1.0.0.json"]
    assert isinstance(record, dict)
    record["content_digest"] = "sha256:" + "0" * 64
    path = write_package(tmp_path / "toy", documents)

    assert "does not match the content of" in _problems(path)


def test_ac1_content_colliding_with_bundled_content_is_refused(
    tmp_path: Path,
) -> None:
    bundled = files("open_apprentice").joinpath("knowledge", "go.json")
    path = write_package(
        tmp_path / "toy",
        {"knowledge/go.json": json.loads(bundled.read_text(encoding="utf-8"))},
    )

    assert "knowledge model for go is already bundled" in _problems(path)


def test_ac1_cli_validate_reports_every_problem(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good = toy_package(tmp_path / "good")
    assert main(["content", "validate", str(good)]) == 0
    assert "toy-content@1.0.0 is valid: 6 files" in capsys.readouterr().out

    bad = toy_package(tmp_path / "bad")
    (bad / "extra.json").write_text("{}\n")
    (bad / "knowledge" / "toy.json").write_text("{}\n")
    assert main(["content", "validate", str(bad)]) == 2
    err = capsys.readouterr().err
    assert "extra.json" in err and "knowledge/toy.json" in err


# AC-2: install and list


def test_ac2_install_copies_the_package_and_list_shows_it(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    source = toy_package(tmp_path / "toy")

    package = install_package(environment, source)

    target = environment.control / "content" / "toy-content" / "1.0.0"
    assert package.root == target
    assert (target / MANIFEST).is_file()
    assert (target / "knowledge" / "toy.json").read_bytes() == (
        source / "knowledge" / "toy.json"
    ).read_bytes()
    installed = installed_packages(environment)
    assert [item.label for item in installed.packages] == ["toy-content@1.0.0"]
    assert installed.skipped == ()


def test_ac2_a_second_install_is_refused(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    source = toy_package(tmp_path / "toy")
    install_package(environment, source)

    with pytest.raises(ContentPackageError, match="already installed"):
        install_package(environment, source)


def test_ac2_a_package_colliding_with_an_installed_one_writes_nothing(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    install_package(environment, toy_package(tmp_path / "first"))
    second = toy_package(tmp_path / "second", package_id="toy-again")

    with pytest.raises(ContentPackageError) as raised:
        install_package(environment, second)

    problems = "\n".join(raised.value.problems)
    assert "toy-content@1.0.0" in problems
    assert not (environment.control / "content" / "toy-again").exists()


def test_ac2_an_invalid_package_writes_nothing(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    source = toy_package(tmp_path / "toy")
    (source / "extra.json").write_text("{}\n")

    with pytest.raises(ContentPackageError):
        install_package(environment, source)

    assert not (environment.control / "content" / "toy-content").exists()


def test_ac2_cli_install_and_list(
    tmp_path: Path,
    environment: LocalEnvironment,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = str(environment.root)
    assert main(["content", "list", "--path", root]) == 0
    assert "No content packages are installed." in capsys.readouterr().out

    source = toy_package(tmp_path / "toy")
    assert main(["content", "install", str(source), "--path", root]) == 0
    assert "Installed toy-content@1.0.0" in capsys.readouterr().out

    assert main(["content", "list", "--path", root]) == 0
    out = capsys.readouterr().out
    assert "toy-content@1.0.0: Toy content (CC-BY-4.0; 6 files)" in out

    assert main(["content", "install", str(source), "--path", root]) == 2
    assert "already installed" in capsys.readouterr().err


def test_ac2_a_copy_that_fails_its_final_check_is_removed(
    tmp_path: Path, environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    from open_apprentice.content import packages

    real = packages.validate_package
    calls: list[Path] = []

    def changed_during_copy(path: Path, **kwargs: object) -> object:
        calls.append(path)
        if len(calls) == 2:
            raise ContentPackageError(str(path), ["changed while it was copied"])
        return real(path, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(packages, "validate_package", changed_during_copy)

    with pytest.raises(ContentPackageError, match="changed while it was copied"):
        install_package(environment, toy_package(tmp_path / "toy"))

    assert not (environment.control / "content" / "toy-content" / "1.0.0").exists()


def test_installed_packages_are_not_learner_records(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    from open_apprentice.records.migration import check_records

    install_package(environment, toy_package(tmp_path / "toy"))

    paths = [item.path for item in check_records(environment).records]
    assert paths and not [path for path in paths if path.startswith("content/")]


# Review of pull request #45


def test_install_holds_the_environment_lock(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    from open_apprentice.environment import safe_child
    from open_apprentice.errors import InvalidInputError
    from open_apprentice.local import mutation_lock

    source = toy_package(tmp_path / "toy")
    lock = safe_child(environment.control, "tmp", "mutations.lock")
    with mutation_lock(lock):
        with pytest.raises(InvalidInputError, match="Another OpenApprentice command"):
            install_package(environment, source)

    assert not (environment.control / "content" / "toy-content").exists()


def test_a_copy_whose_final_check_cannot_read_it_is_removed(
    tmp_path: Path, environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    from open_apprentice.content import packages

    real = packages.validate_package
    calls: list[Path] = []

    def unreadable_after_copy(path: Path, **kwargs: object) -> object:
        calls.append(path)
        if len(calls) == 2:
            raise OSError("disk went away")
        return real(path, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(packages, "validate_package", unreadable_after_copy)

    with pytest.raises(OSError, match="disk went away"):
        install_package(environment, toy_package(tmp_path / "toy"))

    assert not (environment.control / "content" / "toy-content" / "1.0.0").exists()


def test_cross_package_references_load_in_any_order(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    # The taxonomy's package sorts before the package holding its curriculum.
    install_package(
        environment,
        toy_package(
            tmp_path / "base", package_id="z-base", parts=("knowledge", "curriculum")
        ),
    )
    install_package(
        environment,
        toy_package(tmp_path / "tax", package_id="a-taxonomy", parts=("taxonomy",)),
    )

    content = installed_packages(environment)

    assert content.skipped == ()
    assert [item.label for item in content.packages] == [
        "z-base@1.0.0",
        "a-taxonomy@1.0.0",
    ]


def test_a_manifest_that_is_not_utf8_is_a_problem(tmp_path: Path) -> None:
    path = toy_package(tmp_path / "toy")
    (path / MANIFEST).write_bytes(b"\xff\xfe{}")

    assert "content-package.json: not valid UTF-8" in _problems(path)


def test_an_unreadable_installed_package_is_skipped(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    package = install_package(environment, toy_package(tmp_path / "toy"))
    (package.root / MANIFEST).write_bytes(b"\xff\xfe{}")

    content = installed_packages(environment)

    assert content.packages == ()
    ((label, reason),) = content.skipped
    assert label == "toy-content@1.0.0" and "not valid UTF-8" in reason


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="file permissions")
def test_an_unreadable_content_file_is_a_problem(tmp_path: Path) -> None:
    path = toy_package(tmp_path / "toy")
    target = path / "knowledge" / "toy.json"
    target.chmod(0)
    try:
        assert "knowledge/toy.json: unreadable" in _problems(path)
    finally:
        target.chmod(0o600)


def test_a_curriculum_must_match_its_snapshot_fingerprint(tmp_path: Path) -> None:
    documents = toy_documents(parts=("curriculum",))
    curriculum = documents[f"curricula/{TOY_CURRICULUM}-1.0.0.json"]
    assert isinstance(curriculum, dict)
    curriculum["knowledge_model"]["fingerprint"] = "sha256:" + "1" * 64
    path = write_package(tmp_path / "toy", documents)

    assert "does not match its knowledge snapshot" in _problems(path)


def test_an_oversized_manifest_is_refused_before_it_is_parsed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = toy_package(tmp_path / "toy")
    monkeypatch.setattr(packages, "MAX_FILE_BYTES", 64)

    assert f"{MANIFEST}: larger than 64 bytes" in _problems(package)


def test_a_manifest_changed_during_install_is_refused_and_removed(
    tmp_path: Path, environment: LocalEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = toy_package(tmp_path / "toy")
    real_validate = packages.validate_package

    def validate_then_change(path: Path, **kwargs: object) -> object:
        result = real_validate(path, **kwargs)  # type: ignore[arg-type]
        if Path(path) == source:
            manifest = json.loads((source / MANIFEST).read_text(encoding="utf-8"))
            manifest["version"] = "1.0.1"
            (source / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        return result

    monkeypatch.setattr(packages, "validate_package", validate_then_change)

    with pytest.raises(ContentPackageError, match="changed while it was being"):
        install_package(environment, source)
    content = environment.control / "content"
    assert not (content / "toy-content" / "1.0.0").exists()
    assert not (content / "toy-content" / "1.0.1").exists()


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="file permissions")
def test_an_unreadable_package_directory_is_skipped(
    tmp_path: Path, environment: LocalEnvironment
) -> None:
    package = install_package(environment, toy_package(tmp_path / "toy"))
    package_directory = package.root.parent
    package_directory.chmod(0)
    try:
        content = installed_packages(environment)
    finally:
        package_directory.chmod(0o700)

    assert content.packages == ()
    ((label, reason),) = content.skipped
    assert label == "toy-content" and reason.startswith("unreadable")


ALL_AREAS_UNCOVERED = (
    f"{TOY_TAXONOMY}@1.0.0: engineering areas not covered: design, "
    "implementation, testing, debugging, security, maintenance, operations, "
    "problem_solving."
)


def test_cli_validate_reports_engineering_coverage_per_taxonomy(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["content", "validate", str(toy_package(tmp_path / "toy"))]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("toy-content@1.0.0 is valid")
    assert lines[1:] == [ALL_AREAS_UNCOVERED]

    plain = toy_package(
        tmp_path / "plain", parts=("knowledge", "curriculum", "approval")
    )
    assert main(["content", "validate", str(plain)]) == 0
    assert "engineering" not in capsys.readouterr().out

    bad = toy_package(tmp_path / "bad")
    (bad / "extra.json").write_text("{}\n")
    assert main(["content", "validate", str(bad)]) != 0
    assert "engineering" not in capsys.readouterr().out


def test_cli_manifest_reports_engineering_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["content", "manifest", str(toy_package(tmp_path / "toy"))]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == ALL_AREAS_UNCOVERED


def test_coverage_line_when_every_area_is_covered(tmp_path: Path) -> None:
    package = validate_package(toy_package(tmp_path / "toy"))
    item = package.documents("taxonomy")[0]
    document = json.loads(json.dumps(item.document))
    template = document["competencies"][0]
    for area in EngineeringArea:
        document["competencies"].append(
            {
                **template,
                "competency_id": f"toy-engineering-{area.value.replace('_', '-')}",
                "category": "software_engineering",
                "scope": "engineering",
                "engineering_area": area.value,
                "prerequisite_ids": [],
            }
        )
    covered = replace(package, files=(replace(item, document=document),))

    assert _coverage_lines(covered) == [
        f"{TOY_TAXONOMY}@1.0.0: every engineering area is covered."
    ]
