"""The NVIDIA fallback: used when Gemini is not set up or fails; tests use a mock transport (no network)."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.ai import nvidia, provider
from app.ai.provider import AIProvider


class Shape(BaseModel):
    name: str = ""
    skills: list[str] = []


def _mock(monkeypatch: pytest.MonkeyPatch, replies: list[Any]) -> list[dict[str, Any]]:
    """Answer NVIDIA requests in order; return the request bodies seen."""
    seen: list[dict[str, Any]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        seen.append({"body": body, "auth": req.headers.get("authorization")})
        reply = replies.pop(0)
        if isinstance(reply, int):
            return httpx.Response(reply, json={"error": "nope"})
        return httpx.Response(200, json={"choices": [{"message": {"content": reply}}]})

    monkeypatch.setattr(nvidia, "_TRANSPORT", httpx.MockTransport(handler))
    monkeypatch.setattr(nvidia, "RETRY_DELAY_SECONDS", 0)
    return seen


def test_no_keys_means_rules_only() -> None:
    p = AIProvider()
    assert not p.is_configured and p.mode == "deterministic_fallback"
    assert p.generate_json("x") is None and p.generate_text("x") is None


def test_nvidia_answers_when_gemini_is_not_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test")
    seen = _mock(monkeypatch, ['```json\n{"name": "Asha", "skills": ["Python"]}\n```'])
    p = AIProvider()
    assert p.is_configured and p.mode == "nvidia"
    out = p.generate_json("Read this", response_schema=Shape, system_instruction="Be exact")
    assert isinstance(out, Shape) and out.skills == ["Python"]
    body = seen[0]["body"]
    assert seen[0]["auth"] == "Bearer nvapi-test" and body["model"] == nvidia.DEFAULT_NVIDIA_MODEL
    assert body["messages"][0] == {"role": "system", "content": "Be exact"}
    assert "JSON schema" in body["messages"][1]["content"] and body["response_format"] == {"type": "json_object"}


def test_json_mode_retry_images_and_bad_replies(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test")
    monkeypatch.setenv("NVIDIA_MODEL", "some/other-model")
    seen = _mock(monkeypatch, [400, 'Sure! {"name": "B"} hope that helps', "not json at all", 500, 503, '{"n": 1}'])
    p = AIProvider()
    assert p.generate_json("x", attachments=[(b"\x89PNG fake", "image/png")]) == {"name": "B"}
    assert "response_format" not in seen[1]["body"] and seen[1]["body"]["model"] == "some/other-model"
    content = seen[1]["body"]["messages"][0]["content"]
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert p.generate_json("x") is None  # a reply that is not JSON
    assert p.generate_text("x") is None  # server error
    assert p.generate_json("x") == {"n": 1}  # "overloaded" is retried once


def test_gemini_failure_falls_back_and_pauses_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test")
    _mock(monkeypatch, ['{"name": "from nvidia"}', '{"name": "again"}'])
    calls = {"gemini": 0}

    class BusyModels:
        def generate_content(self, **_: Any) -> Any:
            calls["gemini"] += 1
            raise RuntimeError("503 UNAVAILABLE")

    class FakeClient:
        models = BusyModels()

    monkeypatch.setattr(provider, "_gemini_paused_until", 0.0)
    p = AIProvider(api_key="g-test")
    if not p.gemini_configured:  # google-genai is not installed here: nothing to test
        pytest.skip("google-genai SDK not installed")
    p._client = FakeClient()
    assert p.mode == "gemini+nvidia"
    assert p.generate_json("x") == {"name": "from nvidia"}
    assert p.generate_json("x") == {"name": "again"}
    assert calls["gemini"] == 2  # the main model and the backup model, then Gemini is skipped for a minute


def test_busy_gemini_model_uses_the_backup_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_BACKUP_MODEL", raising=False)
    asked: list[str] = []

    class Reply:
        parsed = None
        text = '{"name": "from backup"}'

    class Models:
        def generate_content(self, model: str, **_: Any) -> Any:
            asked.append(model)
            if model == "main-model":
                raise RuntimeError("503 UNAVAILABLE")
            return Reply()

    class FakeClient:
        models = Models()

    monkeypatch.setattr(provider, "_gemini_paused_until", 0.0)
    p = AIProvider(api_key="g-test", model="main-model")
    if not p.gemini_configured:
        pytest.skip("google-genai SDK not installed")
    p._client = FakeClient()
    assert p.generate_json("x") == {"name": "from backup"}
    assert asked == ["main-model", provider.DEFAULT_GEMINI_BACKUP_MODEL]
    assert provider._gemini_paused_until == 0.0  # the backup answered: Gemini is not paused
