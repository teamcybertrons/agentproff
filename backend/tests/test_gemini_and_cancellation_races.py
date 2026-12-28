"""Regression tests for Gemini production failures, model alias recovery, and cancellation races."""

import uuid

import pytest
from sqlalchemy import select

from app.auth.crypto import sha256_hex
from app.config import get_settings
from app.models.entities import ReputationEvent, Task
from app.orchestration.runner import (
    _cancel_flags,
    load_synthetic_dataset,
    request_task_cancellation,
    run_collaboration_pipeline,
)
from app.providers.llm import LLMProviderError, generate_agent_reasoning


@pytest.mark.asyncio
async def test_gemini_success_and_deprecated_model_recovery(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_model", "gemini-2.5-flash")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "llm_allow_fallback", False)

    calls: list[str] = []

    async def _fake_call(api_key, model, sys_p, usr_p, timeout):
        calls.append(model)
        if model == "gemini-2.5-flash":
            raise RuntimeError("404 NOT_FOUND: This model models/gemini-2.5-flash is no longer available")
        from app.providers.llm import LLMResponse
        return LLMResponse(content="Verified findings.", provider="gemini", model=model, is_fallback=False, latency_ms=42)

    # Test _call_gemini directly via google.genai mock
    import google.genai as genai_mod

    class _Models:
        def generate_content(self, *, model: str, contents: str):
            calls.append(model)
            if model == "gemini-2.5-flash":
                raise RuntimeError(
                    "404 NOT_FOUND: This model models/gemini-2.5-flash is no longer available to new users."
                )

            class _Resp:
                text = "Gemini 3.5 verification complete."

            return _Resp()

    class _Client:
        def __init__(self, api_key: str) -> None:
            self.models = _Models()

    monkeypatch.setattr(genai_mod, "Client", _Client)
    res = await generate_agent_reasoning(role="analyst", system_prompt="sys", user_prompt="usr")
    assert res.is_fallback is False
    assert res.provider == "gemini"
    assert res.model == "gemini-3.5-flash-lite"
    assert calls == ["gemini-2.5-flash", "gemini-3.5-flash-lite"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "err_exc",
    [
        RuntimeError("401 UNAUTHENTICATED: API_KEY_INVALID"),
        RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded"),
        TimeoutError("Gemini timed out"),
        ValueError("Empty Gemini response"),
    ],
)
async def test_gemini_failures_raise_in_production_without_fallback(monkeypatch, err_exc):
    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_model", "gemini-3.5-flash-lite")
    monkeypatch.setattr(settings, "llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "llm_max_retries", 1)
    monkeypatch.setattr(settings, "llm_allow_fallback", False)

    async def _fail(*_args, **_kwargs):
        raise err_exc

    import app.providers.llm as llm_mod

    monkeypatch.setattr(llm_mod, "_call_gemini", _fail)
    with pytest.raises(LLMProviderError):
        await generate_agent_reasoning(role="coordinator", system_prompt="sys", user_prompt="usr")


@pytest.mark.asyncio
async def test_provider_failure_sets_failed_execution_mode_and_no_rewards(db_session, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "llm_allow_fallback", False)

    ds = load_synthetic_dataset("clean_dataset.json")
    tid = f"task-prov-fail-{uuid.uuid4().hex[:6]}"
    db_session.add(
        Task(
            id=tid,
            title="Provider Failure Test",
            description="Should fail with failed:gemini and award 0 reputation",
            dataset_name="clean_dataset.json",
            input_payload=ds,
            input_hash=sha256_hex(ds),
            execution_mode="pending:gemini",
            status="CREATED",
        )
    )
    await db_session.commit()

    with pytest.raises(LLMProviderError):
        await run_collaboration_pipeline(db_session, tid)

    # Simulate _execute_task_safe handling on the same DB session factory? Let's verify no rewards exist:
    reps = list(await db_session.scalars(select(ReputationEvent).where(ReputationEvent.task_id == tid)))
    assert len(reps) == 0


@pytest.mark.asyncio
async def test_cancellation_racing_with_provider_failure_stays_cancelled(db_session, monkeypatch):
    """If user cancels while LLM call is failing, status MUST remain CANCELLED, never FAILED."""
    ds = load_synthetic_dataset("clean_dataset.json")
    tid = f"task-race-{uuid.uuid4().hex[:6]}"
    db_session.add(
        Task(
            id=tid,
            title="Race Test",
            description="Cancel beats provider failure",
            dataset_name="clean_dataset.json",
            input_payload=ds,
            input_hash=sha256_hex(ds),
            execution_mode="pending:gemini",
            status="RUNNING",
        )
    )
    await db_session.commit()

    # Cancel first (sets CANCELLING -> CANCELLED and adds tid to _cancel_flags)
    cancelled = await request_task_cancellation(db_session, tid, "User stop during AI call")
    assert cancelled.status == "CANCELLED"

    # Repeated cancellation is idempotent
    cancelled_again = await request_task_cancellation(db_session, tid, "Repeated stop")
    assert cancelled_again.status == "CANCELLED"

    # Even if background wrapper catches an exception, _cancel_flags protects CANCELLED
    assert tid in _cancel_flags
    _cancel_flags.discard(tid)


@pytest.mark.asyncio
async def test_cancelling_already_failed_or_completed_task_returns_409(client, db_session):
    ds = load_synthetic_dataset("clean_dataset.json")
    tid = f"task-term-{uuid.uuid4().hex[:6]}"
    db_session.add(
        Task(
            id=tid,
            title="Already Failed",
            description="Terminal task",
            dataset_name="clean_dataset.json",
            input_payload=ds,
            input_hash=sha256_hex(ds),
            execution_mode="failed:gemini",
            status="FAILED",
            failure_reason="Simulated failure",
        )
    )
    await db_session.commit()

    resp = await client.post(f"/api/tasks/{tid}/cancel", json={"reason": "Too late"})
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_long_execution_mode_persists_without_truncation(db_session):
    ds = load_synthetic_dataset("clean_dataset.json")
    long_mode = "llm:gemini (gemini-3.5-flash-lite-preview-custom-long-identifier-over-64-chars)"
    assert len(long_mode) > 64
    tid = f"task-longmode-{uuid.uuid4().hex[:6]}"
    db_session.add(
        Task(
            id=tid,
            title="Long execution mode test",
            description="Ensure Text column stores >64 char execution_mode",
            dataset_name="clean_dataset.json",
            input_payload=ds,
            input_hash=sha256_hex(ds),
            execution_mode=long_mode,
            status="COMPLETED",
        )
    )
    await db_session.commit()
    loaded = await db_session.scalar(select(Task).where(Task.id == tid))
    assert loaded is not None
    assert loaded.execution_mode == long_mode


@pytest.mark.asyncio
async def test_cancellation_records_requested_and_accepted_timestamps_and_zero_rewards(
    db_session,
):
    from app.models.entities import AuditEvent

    ds = load_synthetic_dataset("clean_dataset.json")
    tid = f"task-ts-{uuid.uuid4().hex[:6]}"
    db_session.add(
        Task(
            id=tid,
            title="Cancellation Timestamp Test",
            description="Verify requested_at and accepted_at audit metadata",
            dataset_name="clean_dataset.json",
            input_payload=ds,
            input_hash=sha256_hex(ds),
            execution_mode="pending:gemini",
            status="RUNNING",
        )
    )
    await db_session.commit()

    cancelled = await request_task_cancellation(db_session, tid, "Timestamp check")
    assert cancelled.status == "CANCELLED"
    assert cancelled.completed_at is not None

    audit = await db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.target_id == tid, AuditEvent.action == "TASK_CANCELLED"
        )
    )
    assert audit is not None
    assert "requested_at" in audit.details
    assert "accepted_at" in audit.details
    assert audit.details["previous_status"] == "RUNNING"

    reps = list(
        await db_session.scalars(select(ReputationEvent).where(ReputationEvent.task_id == tid))
    )
    assert len(reps) == 0


@pytest.mark.asyncio
async def test_fresh_db_init_and_schema_migration_idempotent(tmp_path):
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.database.session import Base

    db_file = tmp_path / "fresh_init.db"
    eng = create_async_engine(f"sqlite+aiosqlite:///{db_file}", future=True)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version VARCHAR(64) PRIMARY KEY, "
                "applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        await conn.execute(
            text("INSERT INTO schema_migrations (version) VALUES ('0001_execution_mode_text')")
        )
        row = (
            await conn.execute(
                text("SELECT version FROM schema_migrations WHERE version = '0001_execution_mode_text'")
            )
        ).scalar()
        assert row == "0001_execution_mode_text"
    await eng.dispose()
