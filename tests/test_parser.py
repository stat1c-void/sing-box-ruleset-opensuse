from __future__ import annotations

from types import ModuleType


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
    mirror_script: ModuleType,
    mirror_report_html: str,
    expected_fixture_hostnames: list[str],
) -> None:
    assert mirror_script.parse_mirror_hostnames(mirror_report_html) == expected_fixture_hostnames
