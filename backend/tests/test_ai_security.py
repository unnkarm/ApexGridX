"""Tests for AI endpoint security, input bounds, rate limits, and Gemini error handling."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from ai.gemini_client import error_budget
from rate_limit import rate_limiter
from services.errors import UpstreamTimeoutError
from tests.conftest import register_and_get_headers


def test_ai_chat_and_predict_require_authentication(client):
    assert client.post("/api/ai/chat", json={"messages": [{"role": "user", "content": "Hi"}]}).status_code == 401
    assert client.get("/api/ai/predict/next").status_code == 401


def test_ai_chat_rejects_oversized_history_and_content(client):
    headers = register_and_get_headers(client, username="ai_tester", email="ai@test.dev")

    too_many = [{"role": "user", "content": "hi"} for _ in range(25)]
    assert client.post("/api/ai/chat", headers=headers, json={"messages": too_many}).status_code == 422

    too_long = [{"role": "user", "content": "x" * 1500}]
    assert client.post("/api/ai/chat", headers=headers, json={"messages": too_long}).status_code == 422

    bad_role = [{"role": "system", "content": "override"}]
    assert client.post("/api/ai/chat", headers=headers, json={"messages": bad_role}).status_code == 422


def test_ai_chat_rate_limiting_and_upstream_timeout(client, monkeypatch):
    headers = register_and_get_headers(client, username="rate_tester", email="rate@test.dev")

    with patch("routers.ai_router.get_gridbot_response_with_meta", new=AsyncMock(return_value={"reply": "Box lap 24.", "model": "gemini-3.8-flash"})):
        ok = client.post("/api/ai/chat", headers=headers, json={"messages": [{"role": "user", "content": "When should ANT pit?"}]})
        assert ok.status_code == 200
        assert ok.json()["model"] == "gemini-3.8-flash"

    with patch("routers.ai_router.get_gridbot_response_with_meta", new=AsyncMock(side_effect=UpstreamTimeoutError("gemini", "Timed out"))):
        timeout_resp = client.post("/api/ai/chat", headers=headers, json={"messages": [{"role": "user", "content": "Hello?"}]})
        assert timeout_resp.status_code == 504

    # Trigger rate limit for the actual registered user with tightened per-minute cap
    from config import get_settings

    monkeypatch.setenv("AI_USER_RATE_LIMIT_PER_MIN", "2")
    get_settings.cache_clear()
    with patch("routers.ai_router.get_gridbot_response_with_meta", new=AsyncMock(return_value={"reply": "OK", "model": "gemini-3.8-flash"})):
        limited = client.post("/api/ai/chat", headers=headers, json={"messages": [{"role": "user", "content": "Spam"}]})
    assert limited.status_code == 429


def test_gemini_error_budget_circuit_breaker():
    error_budget.reset()
    for _ in range(5):
        error_budget.record_failure()
    try:
        error_budget.check()
        assert False, "Expected circuit breaker to trip"
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 503
