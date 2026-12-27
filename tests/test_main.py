from __future__ import annotations

import json
from pathlib import Path
from types import ModuleType

import pytest


def _patch_main_inputs(
    mirror_script: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    html: str,
) -> tuple[Path, Path, list[tuple[Path, Path]]]:
    json_path = tmp_path / "build" / "opensuse-leap-16.json"
    srs_path = tmp_path / "data" / "opensuse-leap-16.srs"
    monkeypatch.setattr(mirror_script, "JSON_OUTPUT_PATH", json_path)
    monkeypatch.setattr(mirror_script, "SRS_OUTPUT_PATH", srs_path)
    monkeypatch.setattr(mirror_script, "download_mirror_list", lambda url: html)

    compile_calls: list[tuple[Path, Path]] = []

    def fake_compile(json_file: Path, srs_file: Path) -> None:
        compile_calls.append((json_file, srs_file))
        srs_file.parent.mkdir(parents=True, exist_ok=True)
        srs_file.write_bytes(b"fake-srs")

    monkeypatch.setattr(mirror_script, "compile_ruleset", fake_compile)
    return json_path, srs_path, compile_calls


def test_main_success_writes_json_and_srs(
    mirror_script: ModuleType,
    mirror_report_html: str,
    expected_fixture_hostnames: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    json_path, srs_path, compile_calls = _patch_main_inputs(
        mirror_script, monkeypatch, tmp_path, mirror_report_html
    )

    mirror_script.main()

    assert compile_calls == [(json_path, srs_path)]
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["version"] == 5
    assert payload["rules"][0]["domain"] == expected_fixture_hostnames
    assert srs_path.read_bytes() == b"fake-srs"


def test_main_aborts_on_empty_mirror_list(
    mirror_script: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_html = (
        '<html><body><a class="url" href="https://example.org/">no hostnames</a></body></html>'
    )
    json_path, srs_path, compile_calls = _patch_main_inputs(
        mirror_script, monkeypatch, tmp_path, empty_html
    )

    with pytest.raises(SystemExit) as exc_info:
        mirror_script.main()

    assert "No mirror hostnames" in str(exc_info.value)
    assert compile_calls == []
    assert not json_path.exists()
    assert not srs_path.exists()


def test_main_is_idempotent(
    mirror_script: ModuleType,
    mirror_report_html: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    json_path, _, _ = _patch_main_inputs(mirror_script, monkeypatch, tmp_path, mirror_report_html)

    mirror_script.main()
    first = json_path.read_bytes()
    mirror_script.main()
    second = json_path.read_bytes()

    assert first == second


def test_main_updates_output_when_mirror_list_changes(
    mirror_script: ModuleType,
    mirror_report_html: str,
    expected_fixture_hostnames: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    json_path, _, _ = _patch_main_inputs(mirror_script, monkeypatch, tmp_path, mirror_report_html)
    mirror_script.main()
    baseline = json.loads(json_path.read_text(encoding="utf-8"))
    assert baseline["rules"][0]["domain"] == expected_fixture_hostnames

    removed_hostname = "mirror.opensuse.org"
    added_hostname = "mirror-new.example.org"
    modified_html = mirror_report_html.replace(removed_hostname, added_hostname)
    assert modified_html != mirror_report_html
    monkeypatch.setattr(mirror_script, "download_mirror_list", lambda url: modified_html)

    mirror_script.main()
    updated = json.loads(json_path.read_text(encoding="utf-8"))

    assert updated["rules"][0]["domain"] == [
        "mirror-a.example.org",
        "mirror-b.example.org",
        added_hostname,
    ]
    assert removed_hostname not in updated["rules"][0]["domain"]
