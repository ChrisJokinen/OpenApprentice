"""The Xdebug test helper removes every container it starts (FEATURE-058 AC-3).

The runtime client's timeout does not stop the container: its first process
runs as PID 1, which ignores a forwarded SIGTERM it does not handle. So
run_in_image names
each container and removes it by that name whether the run passes or fails.
No container runtime is needed: the runtime calls are recorded, not made.
"""

from __future__ import annotations

from pathlib import Path

import php_xdebug
import pytest


def _recorder(
    monkeypatch: pytest.MonkeyPatch, run_result: tuple[int, str]
) -> list[tuple[str, ...]]:
    calls: list[tuple[str, ...]] = []

    def fake_run(
        executable: str, arguments: tuple[str, ...], seconds: int
    ) -> tuple[int, str]:
        calls.append(arguments)
        return run_result if arguments[0] == "run" else (0, "")

    monkeypatch.setattr(php_xdebug, "_run", fake_run)
    return calls


def _name(arguments: tuple[str, ...]) -> str:
    return arguments[arguments.index("--name") + 1]


def test_run_in_image_removes_its_container_when_the_run_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = _recorder(monkeypatch, (124, "timed out"))

    with pytest.raises(RuntimeError, match="exit 124"):
        php_xdebug.run_in_image("docker", "sha256:abc", tmp_path, "php -v")

    assert [call[0] for call in calls] == ["run", "rm"]
    assert calls[1] == ("rm", "--force", _name(calls[0]))


def test_run_in_image_removes_its_container_after_a_passing_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = _recorder(monkeypatch, (0, "out"))

    assert php_xdebug.run_in_image("docker", "sha256:abc", tmp_path, "php -v") == "out"

    assert [call[0] for call in calls] == ["run", "rm"]
    assert calls[1] == ("rm", "--force", _name(calls[0]))


def test_each_run_gets_its_own_container_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = _recorder(monkeypatch, (0, "out"))

    php_xdebug.run_in_image("docker", "sha256:abc", tmp_path, "php -v")
    php_xdebug.run_in_image("docker", "sha256:abc", tmp_path, "php -v")

    names = [_name(call) for call in calls if call[0] == "run"]
    assert len(set(names)) == 2


def test_a_failed_removal_does_not_hide_the_run_result(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fake_run(
        executable: str, arguments: tuple[str, ...], seconds: int
    ) -> tuple[int, str]:
        if arguments[0] == "rm":
            raise OSError("the runtime went away")
        return (124, "timed out")

    monkeypatch.setattr(php_xdebug, "_run", fake_run)

    with pytest.raises(RuntimeError, match="exit 124"):
        php_xdebug.run_in_image("docker", "sha256:abc", tmp_path, "php -v")
