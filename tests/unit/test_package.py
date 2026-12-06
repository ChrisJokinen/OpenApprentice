"""Smoke test for the installable source package."""

import open_apprentice


def test_package_imports_from_source_layout() -> None:
    assert open_apprentice.__file__ is not None
