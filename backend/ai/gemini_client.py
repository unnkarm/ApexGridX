"""
gemini_client.py
Production-hardened Gemini (Google Generative Language API) client using httpx.
Includes timeout control, model fallback, and error-budget circuit breaker.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Iterable

import httpx

from services.errors import (
    UpstreamRateLimitError,
    UpstreamServiceError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)

logger = logging.getLogger("apexgrid.gemini")


class GeminiError(UpstreamServiceError):
    def __init__(self, detail: str, status_code: int = 502):
        super().__init__("gemini", detail, status_code=status_code)


@dataclass(frozen=True)
class GeminiConfig:
    api_key: str
    model: str = "gemini-3.8-flash"
    fallback_model: str = "gemini-3.5-flash-lite"
    temperature: float = 0.4
    max_output_tokens: int = 512
    timeout_s: float = 15.0


class _ErrorBudget:
    """Simple circuit breaker for Gemini upstream error budget."""

    def __init__(self, max_consecutive_failures: int = 5, cooldown_s: float = 45.0) -> None:
        self._lock = threading.Lock()
        self._failures = 0
        self._open_until = 0.0
        self._max_failures = max_consecutive_failures
        self._cooldown_s = cooldown_s

    def check(self) -> None:
        with self._lock:
            now = time.monotonic()
            if self._open_until > now:
                remaining = int(self._open_until - now) + 1
                raise UpstreamUnavailableError(
                    "gemini",
                    f"AI service temporarily paused after repeated upstream errors. Retry in {remaining}s.",
                )

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._open_until = 0.0

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self._max_failures:
                self._open_until = time.monotonic() + self._cooldown_s
                logger.error("Gemini error budget exhausted (%d failures); opening circuit for %.0fs", self._failures, self._cooldown_s)

    def reset(self) -> None:
        with self._lock:
            self._failures = 0
            self._open_until = 0.0


error_budget = _ErrorBudget()


def _to_gemini_role(role: str) -> str:
    r = (role or "").lower()
    if r in {"assistant", "model"}:
        return "model"
    return "user"


def _msg_text(msg: dict) -> str:
    content = msg.get("content", "")
    if isinstance(content, str):
        return content
    return str(content)


def _build_contents(messages: Iterable[dict]) -> list[dict]:
    contents: list[dict] = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        role = _to_gemini_role(m.get("role", "user"))
        text = _msg_text(m).strip()
        if not text:
            continue
        # Merge consecutive same-role turns cleanly
        if contents and contents[-1]["role"] == role:
            contents[-1]["parts"].append({"text": text})
        else:
            contents.append({"role": role, "parts": [{"text": text}]})

    if not contents or contents[-1]["role"] != "user":
        contents.append({"role": "user", "parts": [{"text": "Please respond to the latest F1 question."}]})
    return contents


async def _call_model(
    *,
    api_key: str,
    model: str,
    payload: dict[str, Any],
    timeout_s: float,
) -> tuple[int, dict[str, Any] | str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        try:
            resp = await client.post(url, params={"key": api_key}, json=payload)
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError("gemini", "Gemini request timed out") from exc
        except httpx.RequestError as exc:
            raise UpstreamUnavailableError("gemini", f"Unable to reach Gemini API: {exc}") from exc

    if resp.status_code == 200:
        try:
            return 200, resp.json()
        except ValueError as exc:
            raise GeminiError("Invalid JSON response from Gemini") from exc
    return resp.status_code, resp.text[:400]


async def generate_text(
    *,
    config: GeminiConfig,
    messages: list[dict],
    system: str = "",
) -> tuple[str, str]:
    """
    Calls Gemini generateContent with fallback model support and returns (text, model_used).
    """
    if not config.api_key:
        raise UpstreamUnavailableError("gemini", "GEMINI_API_KEY is not configured")

    error_budget.check()

    payload: dict[str, Any] = {
        "contents": _build_contents(messages),
        "generationConfig": {
            "temperature": config.temperature,
            "maxOutputTokens": config.max_output_tokens,
        },
    }
    if system.strip():
        payload["systemInstruction"] = {"parts": [{"text": system.strip()}]}

    models_to_try = [config.model]
    if config.fallback_model and config.fallback_model != config.model:
        models_to_try.append(config.fallback_model)

    last_error: UpstreamServiceError | None = None
    for model_name in models_to_try:
        try:
            status_code, result = await _call_model(
                api_key=config.api_key,
                model=model_name,
                payload=payload,
                timeout_s=config.timeout_s,
            )
        except UpstreamServiceError as exc:
            last_error = exc
            error_budget.record_failure()
            continue

        if status_code == 200 and isinstance(result, dict):
            try:
                candidates = result.get("candidates") or []
                parts = candidates[0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts).strip()
                if not text:
                    raise KeyError("Empty text")
                error_budget.record_success()
                return text, model_name
            except Exception as exc:
                error_budget.record_failure()
                raise GeminiError("Unexpected Gemini response format") from exc

        if status_code == 404 and model_name != models_to_try[-1]:
            logger.warning("Gemini model %s returned 404; falling back to %s", model_name, models_to_try[-1])
            continue
        if status_code == 429:
            error_budget.record_failure()
            raise UpstreamRateLimitError("gemini", "Gemini API quota/rate limit exceeded")
        if status_code >= 500:
            error_budget.record_failure()
            last_error = UpstreamUnavailableError("gemini", f"Gemini upstream error HTTP {status_code}")
            continue

        error_budget.record_failure()
        raise GeminiError(f"Gemini API rejected request (HTTP {status_code})", status_code=502)

    assert last_error is not None
    raise last_error
