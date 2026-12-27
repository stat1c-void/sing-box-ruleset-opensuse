from __future__ import annotations

import email.message
import json
import urllib.error
import urllib.request
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from typing import Self

import pytest

EXPECTED_FIXTURE_HOSTNAMES = [
    "mirror-a.example.org",
    "mirror-b.example.org",
    "mirror.opensuse.org",
]


class FakeResponse:
    def __init__(self, body: bytes, charset: str | None = "utf-8") -> None:
        self._body = body
        self.headers = email.message.Message()
        if charset is not None:
            self.headers["Content-Type"] = f"text/html; charset={charset}"

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> bool:
        return False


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


# --- Parser unit tests -------------------------------------------------------


def test_parses_example_hostname_anchor(mirror_script: ModuleType) -> None:
    html = '<a class="hostname" href="https://mirror.example.org/opensuse/">mirror.example.org</a>'
    assert mirror_script.parse_mirror_hostnames(html) == ["mirror.example.org"]


def test_extracts_anchor_text_not_href(mirror_script: ModuleType) -> None:
    html = (
        '<a class="hostname" href="https://href-only.example.org/opensuse/">'
        "text-host.example.org</a>"
    )
    assert mirror_script.parse_mirror_hostnames(html) == ["text-host.example.org"]


def test_ignores_non_hostname_anchors(mirror_script: ModuleType) -> None:
    html = """
    <a class="url" href="https://url.example.org/">url.example.org</a>
    <a class="repoperfect" href="?mirror=a">perfect</a>
    <a class="sponsor" href="https://sponsor.example.org/">sponsor</a>
    <a class="nav-link" href="/report/">nav.example.org</a>
    <a href="https://no-class.example.org/">no-class.example.org</a>
    """
    assert mirror_script.parse_mirror_hostnames(html) == []


def test_handles_extra_classes_and_attribute_order(mirror_script: ModuleType) -> None:
    html = """
    <a class="foo hostname bar" href="https://a.example.org/">a.example.org</a>
    <a href="https://b.example.org/" class="hostname">b.example.org</a>
    <a class='hostname' href='https://c.example.org/'>c.example.org</a>
    """
    assert mirror_script.parse_mirror_hostnames(html) == [
        "a.example.org",
        "b.example.org",
        "c.example.org",
    ]


def test_normalizes_whitespace_and_case(mirror_script: ModuleType) -> None:
    html = '<a class="hostname" href="https://mirror.example.org/">\n  Mirror.Example.ORG \t</a>'
    assert mirror_script.parse_mirror_hostnames(html) == ["mirror.example.org"]


def test_deduplicates_and_sorts_hostnames(mirror_script: ModuleType) -> None:
    html = """
    <a class="hostname" href="https://zeta.example.org/">zeta.example.org</a>
    <a class="hostname" href="https://alpha.example.org/">alpha.example.org</a>
    <a class="hostname" href="https://alpha.example.org/">ALPHA.example.org</a>
    <a class="hostname" href="https://mid.example.org/">mid.example.org</a>
    """
    assert mirror_script.parse_mirror_hostnames(html) == [
        "alpha.example.org",
        "mid.example.org",
        "zeta.example.org",
    ]


def test_ignores_empty_hostname_anchor(mirror_script: ModuleType) -> None:
    html = (
        '<a class="hostname" href="https://empty.example.org/"></a>'
        '<a class="hostname" href="https://blank.example.org/">   </a>'
        '<a class="hostname" href="https://keep.example.org/">keep.example.org</a>'
    )
    assert mirror_script.parse_mirror_hostnames(html) == ["keep.example.org"]


def test_handles_inline_markup_inside_anchor(mirror_script: ModuleType) -> None:
    html = (
        '<a class="hostname" href="https://mirror.example.org/">'
        "<span>mirror.</span><b>example</b><i>.org</i></a>"
    )
    assert mirror_script.parse_mirror_hostnames(html) == ["mirror.example.org"]


def test_parses_minimal_mirror_report_fixture(
    mirror_script: ModuleType, mirror_report_html: str
) -> None:
    assert mirror_script.parse_mirror_hostnames(mirror_report_html) == EXPECTED_FIXTURE_HOSTNAMES


# --- Rule-set construction and serialization ---------------------------------


def test_build_ruleset_uses_expected_version_and_single_domain_rule(
    mirror_script: ModuleType,
) -> None:
    hostnames = ["mirror-a.example.org", "mirror-b.example.org"]
    ruleset = mirror_script.build_ruleset(hostnames)

    assert ruleset.version == 5
    assert ruleset.version == mirror_script.RULE_SET_VERSION
    assert len(ruleset.rules) == 1
    rule = ruleset.rules[0]
    assert rule.domain == hostnames
    assert rule.domain_suffix == [".opensuse.org", ".opensu.se", ".susecloud.net"]


def test_asdict_ruleset_schema(mirror_script: ModuleType) -> None:
    payload = asdict(mirror_script.build_ruleset(["mirror-a.example.org"]))

    assert payload == {
        "version": 5,
        "rules": [
            {
                "domain": ["mirror-a.example.org"],
                "domain_suffix": [".opensuse.org", ".opensu.se", ".susecloud.net"],
            }
        ],
    }
    assert set(payload) == {"version", "rules"}
    assert set(payload["rules"][0]) == {"domain", "domain_suffix"}


def test_write_json_creates_parent_directories(mirror_script: ModuleType, tmp_path: Path) -> None:
    target = tmp_path / "build" / "opensuse-leap-16.json"
    assert not target.parent.exists()

    mirror_script.write_json_ruleset(mirror_script.build_ruleset(["mirror-a.example.org"]), target)

    assert target.is_file()


def test_write_json_roundtrips_and_ends_with_newline(
    mirror_script: ModuleType, tmp_path: Path
) -> None:
    ruleset = mirror_script.build_ruleset(["mirror-a.example.org"])
    target = tmp_path / "ruleset.json"

    mirror_script.write_json_ruleset(ruleset, target)

    text = target.read_text(encoding="utf-8")
    assert text.endswith("\n")
    assert json.loads(text) == asdict(ruleset)


# --- Download behavior -------------------------------------------------------


def test_download_uses_timeout_and_user_agent(
    mirror_script: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(request: urllib.request.Request, timeout: float | None = None):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse(b"<html></html>")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    body = mirror_script.download_mirror_list("https://example.invalid/mirrors")

    assert body == "<html></html>"
    request = captured["request"]
    assert isinstance(request, urllib.request.Request)
    assert request.full_url == "https://example.invalid/mirrors"
    assert request.get_header("User-agent") == "sing-box-ruleset-opensuse/1.0"
    assert captured["timeout"] == mirror_script.NETWORK_TIMEOUT_SECONDS
    assert captured["timeout"] == 30


def test_download_propagates_http_errors(
    mirror_script: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_urlopen(request: urllib.request.Request, timeout: float | None = None):
        raise urllib.error.HTTPError(
            request.full_url,
            503,
            "Service Unavailable",
            hdrs=email.message.Message(),
            fp=None,
        )

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)

    with pytest.raises(urllib.error.HTTPError):
        mirror_script.download_mirror_list(mirror_script.MIRROR_LIST_URL)
    with pytest.raises(urllib.error.HTTPError):
        mirror_script.main()


# --- Main flow and safety ----------------------------------------------------


def test_main_success_writes_json_and_srs(
    mirror_script: ModuleType,
    mirror_report_html: str,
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
    assert payload["rules"][0]["domain"] == EXPECTED_FIXTURE_HOSTNAMES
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
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    json_path, _, _ = _patch_main_inputs(mirror_script, monkeypatch, tmp_path, mirror_report_html)
    mirror_script.main()
    baseline = json.loads(json_path.read_text(encoding="utf-8"))
    assert baseline["rules"][0]["domain"] == EXPECTED_FIXTURE_HOSTNAMES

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
