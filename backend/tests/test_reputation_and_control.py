"""Reputation ledger idempotency, farming limits, bounds, Trust DNA, and human cancellation tests."""

import uuid

import pytest
from sqlalchemy import select

from app.auth.crypto import sha256_hex
from app.models.entities import Agent, AuditEvent, ReputationEvent, Task
from app.orchestration.runner import (
    load_synthetic_dataset,
    request_task_cancellation,
    run_collaboration_pipeline,
)
from app.reputation.service import apply_reputation_event, compute_trust_dna


@pytest.mark.asyncio
async def test_reputation_idempotency_and_bounds(db_session):
    nova = await db_session.scalar(select(Agent).where(Agent.id == "agent-nova"))
    start_score = nova.reputation_score

    ev1 = await apply_reputation_event(
        db_session,
        agent_id="agent-nova",
        event_type="VERIFIED_WORK",
        task_id="task-idem-1",
        receipt_id="rcpt-idem-1",
        reason="First reward",
        increment_verified=True,
    )
    assert ev1 is not None
    assert ev1.score_after == start_score + 5

    ev2 = await apply_reputation_event(
        db_session,
        agent_id="agent-nova",
        event_type="VERIFIED_WORK",
        task_id="task-idem-1",
        receipt_id="rcpt-idem-1",
        reason="Duplicate reward attempt",
        increment_verified=True,
    )
    assert ev2 is None

    # Upper bound clamp 100
    nova.reputation_score = 98
    await db_session.flush()
    ev_high = await apply_reputation_event(
        db_session,
        agent_id="agent-nova",
        event_type="VERIFIED_WORK",
        reason="Clamp upper bound",
    )
    assert ev_high.score_after == 100

    # Lower bound clamp 0
    nova.reputation_score = 5
    await db_session.flush()
    ev_low = await apply_reputation_event(
        db_session,
        agent_id="agent-nova",
        event_type="IMPERSONATION_ATTEMPT",
        reason="Clamp lower bound",
    )
    assert ev_low.score_after == 0


@pytest.mark.asyncio
async def test_repeated_identical_input_farming_limited(db_session):
    dataset = load_synthetic_dataset("clean_dataset.json")
    h = sha256_hex(dataset)
    for i in range(3):
        tid = f"task-farm-{i}"
        db_session.add(
            Task(
                id=tid,
                title=f"Farm {i}",
                description="Repeated identical input",
                dataset_name="clean_dataset.json",
                input_payload=dataset,
                input_hash=h,
                status="CREATED",
            )
        )
        await db_session.commit()
        await run_collaboration_pipeline(db_session, tid)

    # 3rd identical task must record DUPLICATE_RECEIPT (delta=0) instead of VERIFIED_WORK (+5)
    farm_2_events = list(
        await db_session.scalars(
            select(ReputationEvent).where(ReputationEvent.task_id == "task-farm-2")
        )
    )
    assert len(farm_2_events) == 3
    assert all(e.event_type == "DUPLICATE_RECEIPT" and e.delta == 0 for e in farm_2_events)


@pytest.mark.asyncio
@pytest.mark.parametrize("initial_status", ["CREATED", "DISCOVERING", "RUNNING", "VERIFYING"])
async def test_cancellation_across_active_stages_prevents_rewards_and_persists(
    db_session, initial_status
):
    dataset = load_synthetic_dataset("clean_dataset.json")
    task_id = f"task-cancel-{initial_status.lower()}-{uuid.uuid4().hex[:6]}"
    db_session.add(
        Task(
            id=task_id,
            title=f"Cancel during {initial_status}",
            description="Will be cancelled",
            dataset_name="clean_dataset.json",
            input_payload=dataset,
            input_hash=sha256_hex(dataset),
            status=initial_status,
        )
    )
    await db_session.commit()

    cancelled = await request_task_cancellation(db_session, task_id, "Human stop test")
    assert cancelled.status == "CANCELLED"

    # Late execution after cancellation must be a no-op with 0 rewards
    await run_collaboration_pipeline(db_session, task_id)
    task = await db_session.scalar(select(Task).where(Task.id == task_id))
    assert task.status == "CANCELLED"
    rep_for_task = list(
        await db_session.scalars(select(ReputationEvent).where(ReputationEvent.task_id == task_id))
    )
    assert len(rep_for_task) == 0

    audit = await db_session.scalar(
        select(AuditEvent).where(AuditEvent.target_id == task_id, AuditEvent.action == "TASK_CANCELLED")
    )
    assert audit is not None


@pytest.mark.asyncio
async def test_trust_dna_unproven_vs_verified(db_session):
    orion = await db_session.scalar(select(Agent).where(Agent.id == "agent-orion"))
    dna_unproven = await compute_trust_dna(db_session, orion)
    assert dna_unproven["sufficient_evidence"] is False
    assert dna_unproven["metrics"]["work_accuracy"] is None

    # After verified work
    await apply_reputation_event(
        db_session,
        agent_id="agent-orion",
        event_type="VERIFIED_WORK",
        reason="Verified work",
        increment_verified=True,
    )
    await db_session.refresh(orion)
    dna_verified = await compute_trust_dna(db_session, orion)
    assert dna_verified["sufficient_evidence"] is True
    assert dna_verified["metrics"]["work_accuracy"] == 100.0
