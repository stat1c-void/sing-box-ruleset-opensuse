from __future__ import annotations

import subprocess
from pathlib import Path
from types import ModuleType

import pytest


def test_compile_invokes_expected_sing_box_command(
    mirror_script: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    json_path = tmp_path / "build" / "opensuse-leap-16.json"
    srs_path = tmp_path / "data" / "opensuse-leap-16.srs"
    calls: list[dict[str, object]] = []

    def fake_run(command: list[str], *, check: bool = False, timeout: float | None = None) -> None:
        calls.append({"command": command, "check": check, "timeout": timeout})

    monkeypatch.setattr(subprocess, "run", fake_run)

    mirror_script.compile_ruleset(json_path, srs_path)

    assert calls == [
        {
            "command": [
                "sing-box",
                "rule-set",
                "compile",
                "--output",
                str(srs_path),
                str(json_path),
            ],
            "check": True,
            "timeout": mirror_script.COMPILE_TIMEOUT_SECONDS,
        }
    ]
    assert mirror_script.COMPILE_TIMEOUT_SECONDS == 60


def test_compile_creates_srs_parent_directory(
    mirror_script: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    json_path = tmp_path / "build" / "opensuse-leap-16.json"
    srs_path = tmp_path / "data" / "opensuse-leap-16.srs"
    assert not srs_path.parent.exists()
    parent_existed_at_call: list[bool] = []

    def fake_run(command: list[str], *, check: bool = False, timeout: float | None = None) -> None:
        parent_existed_at_call.append(srs_path.parent.is_dir())

    monkeypatch.setattr(subprocess, "run", fake_run)

    mirror_script.compile_ruleset(json_path, srs_path)

    assert parent_existed_at_call == [True]
    assert srs_path.parent.is_dir()


def test_compile_missing_binary_raises_clear_system_exit(
    mirror_script: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    json_path = tmp_path / "build" / "opensuse-leap-16.json"
    srs_path = tmp_path / "data" / "opensuse-leap-16.srs"

    def missing_run(
        command: list[str], *, check: bool = False, timeout: float | None = None
    ) -> None:
        raise FileNotFoundError(command[0])

    monkeypatch.setattr(subprocess, "run", missing_run)

    with pytest.raises(SystemExit) as exc_info:
        mirror_script.compile_ruleset(json_path, srs_path)

    message = str(exc_info.value)
    assert "sing-box" in message
    assert "not found" in message
    assert "install sing-box" in message
    assert isinstance(exc_info.value.__cause__, FileNotFoundError)


def test_compile_propagates_subprocess_failure(
    mirror_script: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    json_path = tmp_path / "build" / "opensuse-leap-16.json"
    srs_path = tmp_path / "data" / "opensuse-leap-16.srs"

    def failing_run(
        command: list[str], *, check: bool = False, timeout: float | None = None
    ) -> None:
        raise subprocess.CalledProcessError(returncode=1, cmd=command)

    monkeypatch.setattr(subprocess, "run", failing_run)

    with pytest.raises(subprocess.CalledProcessError) as exc_info:
        mirror_script.compile_ruleset(json_path, srs_path)

    assert exc_info.value.returncode == 1
