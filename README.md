# sing-box ruleset for openSUSE mirrors

This repository builds a [sing-box](https://sing-box.sagernet.org/) headless
rule-set containing the hostnames of openSUSE Leap 16 mirrors listed at:

https://download.opensuse.org/report/mirrors?project=16.0

The rule-set is rebuilt daily by GitHub Actions and committed to
`data/opensuse-leap-16.srs` when the mirror list changes.

## Other openSUSE versions

Right now it only tracks Leap 16 (built for personal use). Create an issue if
you need other distro versions - I think it would be trivial to add.

## Usage

The rule-set matches mirror hostnames using the headless-rule `domain` field.
It also contains the following `domain_suffix` rules: `.opensuse.org`,
`.opensu.se` and `.susecloud.net`.

Reference the compiled binary rule-set from your sing-box configuration:

```json
{
  "route": {
    "rule_set": [
      {
        "type": "remote",
        "tag": "opensuse-mirrors",
        "url": "https://raw.githubusercontent.com/stat1c-void/sing-box-ruleset-opensuse/main/data/opensuse-leap-16.srs"
      }
    ],
    "rules": [
      {
        "rule_set": "opensuse-mirrors",
        "outbound": "direct"
      }
    ]
  }
}
```

## Local build

Requirements: Python 3 and `sing-box` on `PATH`.

```sh
python3 update-opensuse-mirrors.py
```

The script downloads the mirror report, writes the intermediate JSON rule-set to
`build/opensuse-leap-16.json`, and compiles it to `data/opensuse-leap-16.srs`
with `sing-box rule-set compile`.
