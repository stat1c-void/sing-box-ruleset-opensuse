from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from types import ModuleType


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
