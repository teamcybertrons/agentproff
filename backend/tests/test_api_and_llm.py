"""API contract, idempotency, cancellation persistence, and LLM adapter tests."""

import httpx
import pytest

from app.config import get_settings
from app.providers.llm import generate_agent_reasoning


@pytest.mark.asyncio
async def test_health_and_agent_endpoints(client):
    h = await client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    ag = await client.get("/api/agents/agent-nova")
    assert ag.status_code == 200
    assert ag.json()["display_name"] == "Nova"

    rep = await client.get("/api/agents/agent-nova/reputation")
    assert rep.status_code == 200
    assert rep.json()["agent_id"] == "agent-nova"

    avail = await client.post(
        "/api/agents/agent-orion/availability", json={"availability": "BUSY"}
    )
    assert avail.status_code == 200
    assert avail.json()["availability"] == "BUSY"

    missing = await client.get("/api/agents/agent-does-not-exist")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_task_idempotency_and_api_cancel_persists(client):
    r1 = await client.post(
        "/api/tasks",
        json={
            "title": "Idempotent Audit",
            "description": "Test idempotency key",
            "dataset_name": "clean_dataset.json",
            "idempotency_key": "idem-key-123",
        },
    )
    assert r1.status_code == 201
    tid = r1.json()["id"]

    r2 = await client.post(
        "/api/tasks",
        json={
            "title": "Idempotent Audit Duplicate",
            "description": "Should return existing task",
            "dataset_name": "clean_dataset.json",
            "idempotency_key": "idem-key-123",
        },
    )
    assert r2.status_code == 201
    assert r2.json()["id"] == tid

    c_resp = await client.post(
        f"/api/tasks/{tid}/cancel", json={"reason": "API cancel test"}
    )
    assert c_resp.status_code == 200
    assert c_resp.json()["status"] == "CANCELLED"

    # Persisted on subsequent GET
    g_resp = await client.get(f"/api/tasks/{tid}")
    assert g_resp.status_code == 200
    assert g_resp.json()["status"] == "CANCELLED"


@pytest.mark.asyncio
async def test_invalid_dataset_returns_400(client):
    r = await client.post(
        "/api/tasks",
        json={
            "title": "Bad Dataset",
            "description": "Nonexistent dataset",
            "dataset_name": "does_not_exist.json",
        },
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_llm_adapter_ollama_success_and_fallback(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "llm_model", "qwen2.5vl:3b")
    monkeypatch.setattr(settings, "llm_max_retries", 0)

    class _FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"message": {"content": "Verified 20 undelivered units."}, "eval_count": 7}

    class _FakeClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return _FakeResp()

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    res_ok = await generate_agent_reasoning(
        role="analyst", system_prompt="sys", user_prompt="usr"
    )
    assert res_ok.is_fallback is False
    assert res_ok.provider == "ollama"
    assert res_ok.eval_count == 7

    # Simulate HTTP failure -> visibly labeled deterministic fallback in dev/test
    class _FailingClient(_FakeClient):
        async def post(self, *_args, **_kwargs):
            raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(httpx, "AsyncClient", _FailingClient)
    res_fb = await generate_agent_reasoning(
        role="analyst", system_prompt="sys", user_prompt="usr"
    )
    assert res_fb.is_fallback is True
    assert res_fb.provider == "deterministic"
    assert "ConnectError" in (res_fb.fallback_reason or "")

    # In production, fallback MUST be disabled (raises LLMProviderError)
    from app.database.session import _split_asyncpg_ssl, normalize_database_url
    from app.providers.llm import LLMProviderError

    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(LLMProviderError):
        await generate_agent_reasoning(role="analyst", system_prompt="sys", user_prompt="usr")

    assert normalize_database_url("postgres://u:p@host:5432/db") == "postgresql+asyncpg://u:p@host:5432/db"
    assert normalize_database_url("postgresql://u:p@host:5432/db") == "postgresql+asyncpg://u:p@host:5432/db"
    assert normalize_database_url("postgresql+psycopg://u:p@host:5432/db") == "postgresql+asyncpg://u:p@host:5432/db"
    clean_url, ssl_args = _split_asyncpg_ssl("postgresql+asyncpg://u:p@host:5432/db?sslmode=require")
    assert clean_url == "postgresql+asyncpg://u:p@host:5432/db"
    assert ssl_args == {"ssl": "require"}
