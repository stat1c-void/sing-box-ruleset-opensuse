"""Build a sing-box headless rule-set from the openSUSE Leap 16 mirror list."""

from __future__ import annotations

import json
import subprocess
import urllib.request
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path

MIRROR_LIST_URL = "https://download.opensuse.org/report/mirrors?project=16.0"
DISTRIB_VERSION = "16"
RULE_SET_VERSION = 5
JSON_OUTPUT_PATH = Path("build") / f"opensuse-leap-{DISTRIB_VERSION}.json"
SRS_OUTPUT_PATH = Path("data") / f"opensuse-leap-{DISTRIB_VERSION}.srs"
SING_BOX_BINARY = "sing-box"
NETWORK_TIMEOUT_SECONDS = 30
COMPILE_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class HeadlessRule:
    domain: list[str] = field(default_factory=list)
    domain_suffix: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RuleSet:
    version: int
    rules: list[HeadlessRule]


class MirrorHostnameParser(HTMLParser):
    """Collect text from <a class="hostname"> elements in the mirror report."""

    def __init__(self) -> None:
        super().__init__()
        self.hostnames: list[str] = []
        self._inside_hostname_anchor = False
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        class_names = (dict(attrs).get("class") or "").split()
        if "hostname" in class_names:
            self._inside_hostname_anchor = True
            self._text_parts = []

    def handle_data(self, data: str) -> None:
        if self._inside_hostname_anchor:
            self._text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "a" or not self._inside_hostname_anchor:
            return
        hostname = "".join(self._text_parts).strip().lower()
        if hostname:
            self.hostnames.append(hostname)
        self._inside_hostname_anchor = False
        self._text_parts = []


def download_mirror_list(url: str) -> str:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "sing-box-ruleset-opensuse/1.0"},
    )
    with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT_SECONDS) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def parse_mirror_hostnames(html: str) -> list[str]:
    parser = MirrorHostnameParser()
    parser.feed(html)
    parser.close()
    return sorted(set(parser.hostnames))


def build_ruleset(hostnames: list[str]) -> RuleSet:
    return RuleSet(
        version=RULE_SET_VERSION,
        rules=[
            HeadlessRule(
                domain=hostnames,
                domain_suffix=[".opensuse.org", ".opensu.se", ".susecloud.net"],
            ),
        ],
    )


def write_json_ruleset(ruleset: RuleSet, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(asdict(ruleset), indent=2)
    path.write_text(f"{payload}\n", encoding="utf-8")


def compile_ruleset(json_path: Path, srs_path: Path) -> None:
    srs_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        SING_BOX_BINARY,
        "rule-set",
        "compile",
        "--output",
        str(srs_path),
        str(json_path),
    ]
    try:
        subprocess.run(command, check=True, timeout=COMPILE_TIMEOUT_SECONDS)
    except FileNotFoundError as exc:
        raise SystemExit(
            f"'{SING_BOX_BINARY}' was not found; install sing-box before running this script."
        ) from exc


def main() -> None:
    html = download_mirror_list(MIRROR_LIST_URL)
    hostnames = parse_mirror_hostnames(html)
    if not hostnames:
        raise SystemExit(
            "No mirror hostnames found in the mirror list; refusing to write an empty rule-set."
        )

    ruleset = build_ruleset(hostnames)
    write_json_ruleset(ruleset, JSON_OUTPUT_PATH)
    compile_ruleset(JSON_OUTPUT_PATH, SRS_OUTPUT_PATH)

    print(f"Parsed {len(hostnames)} mirror hostnames")
    print(f"Wrote JSON rule-set to {JSON_OUTPUT_PATH}")
    print(f"Compiled SRS rule-set to {SRS_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
