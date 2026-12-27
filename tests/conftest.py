from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = PROJECT_ROOT / "update-opensuse-mirrors.py"
MODULE_NAME = "update_opensuse_mirrors"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_script() -> ModuleType:
    if MODULE_NAME in sys.modules:
        return sys.modules[MODULE_NAME]
    spec = importlib.util.spec_from_file_location(MODULE_NAME, SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def mirror_script() -> ModuleType:
    return _load_script()


@pytest.fixture(scope="session")
def mirror_report_html() -> str:
    return (FIXTURES_DIR / "mirror-report.html").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def expected_fixture_hostnames() -> list[str]:
    return [
        "mirror-a.example.org",
        "mirror-b.example.org",
        "mirror.opensuse.org",
    ]
