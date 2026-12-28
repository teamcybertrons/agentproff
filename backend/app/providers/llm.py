"""Provider-independent LLM adapter with timeouts, retries, latency/token metrics, and labeled fallback."""

import asyncio
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings


@dataclass
class LLMResponse:
    content: str
    provider: str
    model: str
    is_fallback: bool
    latency_ms: int = 0
    eval_count: int | None = None
    fallback_reason: str | None = None

    def to_evidence(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "is_fallback": self.is_fallback,
            "latency_ms": self.latency_ms,
            "eval_count": self.eval_count,
            "fallback_reason": self.fallback_reason,
        }


async def generate_agent_reasoning(
    *,
    role: str,
    system_prompt: str,
    user_prompt: str,
) -> LLMResponse:
    """Invoke configured LLM provider or fall back to visibly labeled deterministic reasoning."""
    settings = get_settings()
    provider = settings.llm_provider

    if provider == "deterministic":
        return _deterministic_response(role, user_prompt, "Configured LLM_PROVIDER=deterministic")

    for attempt in range(settings.llm_max_retries + 1):
        try:
            if provider == "ollama":
                return await _call_ollama(
                    settings.llm_base_url,
                    settings.llm_model,
                    system_prompt,
                    user_prompt,
                    settings.llm_timeout_seconds,
                )
            if provider == "openai" and settings.llm_api_key:
                return await _call_openai(
                    settings.llm_api_key,
                    settings.llm_model,
                    system_prompt,
                    user_prompt,
                    settings.llm_timeout_seconds,
                )
            if provider == "gemini" and settings.llm_api_key:
                return await _call_gemini(
                    settings.llm_api_key,
                    settings.llm_model,
                    system_prompt,
                    user_prompt,
                    settings.llm_timeout_seconds,
                )
            return _deterministic_response(
                role,
                user_prompt,
                f"Provider '{provider}' missing credentials; using deterministic fallback",
            )
        except (TimeoutError, httpx.HTTPError, Exception) as exc:  # noqa: BLE001
            if attempt >= settings.llm_max_retries:
                return _deterministic_response(
                    role,
                    user_prompt,
                    f"Provider '{provider}' unavailable ({type(exc).__name__}); using deterministic fallback",
                )
            await asyncio.sleep(0.3 * (attempt + 1))

    return _deterministic_response(role, user_prompt, "Exhausted retries")


async def _call_ollama(
    base_url: str, model: str, system_prompt: str, user_prompt: str, timeout: float
) -> LLMResponse:
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{base_url.rstrip('/')}/api/chat",
            json={
                "model": model,
                "stream": False,
                "options": {"num_predict": 100, "temperature": 0.2},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
        )
        resp.raise_for_status()
        data: dict[str, Any] = resp.json()
        text = str(data.get("message", {}).get("content", "")).strip()
        if not text:
            raise ValueError("Empty Ollama response")
        latency_ms = int((time.perf_counter() - t0) * 1000)
        eval_count = data.get("eval_count")
        return LLMResponse(
            content=text,
            provider="ollama",
            model=model,
            is_fallback=False,
            latency_ms=latency_ms,
            eval_count=int(eval_count) if eval_count is not None else None,
        )


async def _call_openai(
    api_key: str, model: str, system_prompt: str, user_prompt: str, timeout: float
) -> LLMResponse:
    from openai import AsyncOpenAI

    t0 = time.perf_counter()
    client = AsyncOpenAI(api_key=api_key, timeout=timeout)
    completion = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=200,
    )
    text = (completion.choices[0].message.content or "").strip()
    return LLMResponse(
        content=text,
        provider="openai",
        model=model,
        is_fallback=False,
        latency_ms=int((time.perf_counter() - t0) * 1000),
    )


async def _call_gemini(
    api_key: str, model: str, system_prompt: str, user_prompt: str, timeout: float
) -> LLMResponse:
    from google import genai

    t0 = time.perf_counter()

    def _sync_call() -> str:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=model,
            contents=f"{system_prompt}\n\n{user_prompt}",
        )
        return (resp.text or "").strip()

    text = await asyncio.wait_for(asyncio.to_thread(_sync_call), timeout=timeout)
    return LLMResponse(
        content=text,
        provider="gemini",
        model=model,
        is_fallback=False,
        latency_ms=int((time.perf_counter() - t0) * 1000),
    )


def _deterministic_response(role: str, user_prompt: str, reason: str) -> LLMResponse:
    summary_map = {
        "coordinator": "Decomposed procurement three-way match into partner discovery, deterministic document extraction, and independent verification.",
        "analyst": "Executed deterministic Decimal three-way match across POs, delivery receipts, and invoices while isolating untrusted text fields.",
        "verifier": "Independently recomputed line-item quantities, unit prices, totals, and validated all cited source document IDs.",
    }
    return LLMResponse(
        content=summary_map.get(role, f"Completed {role} step deterministically."),
        provider="deterministic",
        model="deterministic-offline-v1",
        is_fallback=True,
        latency_ms=0,
        fallback_reason=reason,
    )
