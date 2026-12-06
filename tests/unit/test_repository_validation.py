"""Tests for repository hygiene checks."""

from pathlib import Path

from scripts import validate_repository


def test_private_data_root_is_rejected(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "submissions").mkdir()
    monkeypatch.setattr(validate_repository, "ROOT", tmp_path)

    errors = validate_repository.validate_private_data_paths()

    assert len(errors) == 1
    assert "submissions" in errors[0]


def test_package_named_student_records_is_not_a_private_data_root(
    monkeypatch, tmp_path: Path
) -> None:
    package_directory = tmp_path / "src" / "open_apprentice" / "student_records"
    package_directory.mkdir(parents=True)
    monkeypatch.setattr(validate_repository, "ROOT", tmp_path)

    assert validate_repository.validate_private_data_paths() == []


def test_invalid_yaml_is_reported(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "invalid.yml").write_text("value: [", encoding="utf-8")
    monkeypatch.setattr(validate_repository, "ROOT", tmp_path)

    errors = validate_repository.validate_json_and_yaml()

    assert len(errors) == 1
    assert "invalid.yml" in errors[0]
