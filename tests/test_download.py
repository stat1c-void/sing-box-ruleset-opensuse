from __future__ import annotations

import email.message
import urllib.error
import urllib.request
from types import ModuleType
from typing import Self

import pytest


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
