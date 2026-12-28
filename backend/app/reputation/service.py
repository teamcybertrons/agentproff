"""Append-only, idempotent reputation ledger and Trust DNA computation."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Agent, CollaborationReceipt, ReputationEvent, SecurityEvent
from app.verification.receipts import verify_collaboration_receipt

REPUTATION_RULES: dict[str, int] = {
    "VERIFIED_WORK": 5,
    "BAD_WORK": -10,
    "FAKE_REVIEW_ATTEMPT": -15,
    "IMPERSONATION_ATTEMPT": -25,
    "USER_CANCELLATION": 0,
    "INFRASTRUCTURE_FAILURE": 0,
    "DUPLICATE_RECEIPT": 0,
}


def compute_reputation_tier(score: int, verified_work_count: int) -> str:
    """Distinguish unproven agents from established/trusted or flagged agents."""
    if score < 30:
        return "FLAGGED"
    if verified_work_count == 0:
        return "UNPROVEN"
    if verified_work_count >= 3 and score >= 60:
        return "TRUSTED"
    return "ESTABLISHED"


async def apply_reputation_event(
    db: AsyncSession,
    *,
    agent_id: str,
    event_type: str,
    reason: str,
    task_id: str | None = None,
    receipt_id: str | None = None,
    evidence_ref: str = "",
    increment_verified: bool = False,
    increment_failed: bool = False,
) -> ReputationEvent | None:
    """Apply a transactional, idempotent reputation change clamped to [0, 100]."""
    if event_type not in REPUTATION_RULES:
        raise ValueError(f"Unsupported reputation event_type: {event_type}")

    # Idempotency guard for task/receipt-scoped events
    if task_id is not None and receipt_id is not None:
        existing = await db.scalar(
            select(ReputationEvent).where(
                ReputationEvent.agent_id == agent_id,
                ReputationEvent.task_id == task_id,
                ReputationEvent.receipt_id == receipt_id,
                ReputationEvent.event_type == event_type,
            )
        )
        if existing is not None:
            return None

    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if agent is None:
        raise ValueError(f"Agent '{agent_id}' not found")

    delta = REPUTATION_RULES[event_type]
    score_before = agent.reputation_score
    score_after = max(0, min(100, score_before + delta))

    event = ReputationEvent(
        id=f"rep-{uuid.uuid4().hex[:12]}",
        agent_id=agent_id,
        task_id=task_id,
        receipt_id=receipt_id,
        event_type=event_type,
        delta=delta,
        score_before=score_before,
        score_after=score_after,
        reason=reason,
        evidence_ref=evidence_ref,
    )
    try:
        async with db.begin_nested():
            db.add(event)
            agent.reputation_score = score_after
            if increment_verified:
                agent.verified_work_count += 1
            if increment_failed:
                agent.failed_work_count += 1
            await db.flush()
        return event
    except IntegrityError:
        return None


async def compute_trust_dna(db: AsyncSession, agent: Agent) -> dict[str, Any]:
    """Derive explainable Trust DNA metrics strictly from stored events."""
    rep_events = list(
        await db.scalars(
            select(ReputationEvent)
            .where(ReputationEvent.agent_id == agent.id)
            .order_by(ReputationEvent.created_at.desc())
        )
    )
    sec_events = list(
        await db.scalars(
            select(SecurityEvent).where(
                (SecurityEvent.actual_agent_id == agent.id)
                | (SecurityEvent.claimed_agent_id == agent.id)
            )
        )
    )
    total_work = agent.verified_work_count + agent.failed_work_count
    if total_work == 0 and len(rep_events) == 0:
        return {
            "agent_id": agent.id,
            "sufficient_evidence": False,
            "events_count": 0,
            "metrics": {
                "work_accuracy": None,
                "verified_collaborations": 0,
                "security_compliance": None,
                "task_reliability": None,
                "evidence_quality": None,
                "note": "Insufficient evidence: no completed or verified tasks yet.",
            },
        }

    work_accuracy = (
        round((agent.verified_work_count / total_work) * 100, 1) if total_work > 0 else None
    )
    attacker_violations = sum(
        1 for s in sec_events if s.actual_agent_id == agent.id and s.blocked
    )
    security_compliance = max(0.0, 100.0 - (attacker_violations * 25.0))
    task_reliability = (
        round((agent.verified_work_count / max(1, total_work)) * 100, 1)
        if total_work > 0
        else None
    )
    evidence_quality = (
        round((agent.verified_work_count / max(1, total_work)) * 100, 1)
        if total_work > 0
        else None
    )

    return {
        "agent_id": agent.id,
        "sufficient_evidence": total_work > 0,
        "events_count": len(rep_events),
        "metrics": {
            "work_accuracy": work_accuracy,
            "verified_collaborations": agent.verified_work_count,
            "security_compliance": security_compliance,
            "task_reliability": task_reliability,
            "evidence_quality": evidence_quality,
            "reputation_tier": compute_reputation_tier(
                agent.reputation_score, agent.verified_work_count
            ),
        },
    }


async def validate_and_award_from_receipt(
    db: AsyncSession,
    *,
    target_agent_id: str,
    receipt_id: str | None,
    voter_agent_id: str | None = None,
    reason: str = "Verified collaboration reward",
) -> tuple[bool, str, ReputationEvent | None]:
    """Shared validation guard: only verified, authentic, non-duplicate receipts can award reputation."""
    if not receipt_id:
        return False, "MISSING_RECEIPT: Unverified review without a Proof of Collaboration receipt.", None

    receipt = await db.scalar(
        select(CollaborationReceipt).where(CollaborationReceipt.id == receipt_id)
    )
    if receipt is None:
        return False, f"NONEXISTENT_RECEIPT: Receipt '{receipt_id}' does not exist.", None

    if receipt.verification_result != "PASSED":
        return (
            False,
            f"VERIFICATION_NOT_PASSED: Receipt '{receipt_id}' has result '{receipt.verification_result}'.",
            None,
        )

    ver = await verify_collaboration_receipt(db, receipt)
    if not ver["valid"]:
        return False, f"INVALID_RECEIPT_SIGNATURE: {ver['reason']}", None

    if target_agent_id not in (receipt.participating_agent_ids or []):
        return (
            False,
            f"AGENT_NOT_IN_RECEIPT: '{target_agent_id}' was not a verified participant in '{receipt_id}'.",
            None,
        )

    if voter_agent_id and voter_agent_id == target_agent_id:
        return (
            False,
            f"SELF_REVIEW_REJECTED: '{voter_agent_id}' cannot endorse itself.",
            None,
        )

    ev = await apply_reputation_event(
        db,
        agent_id=target_agent_id,
        event_type="VERIFIED_WORK",
        task_id=receipt.task_id,
        receipt_id=receipt.id,
        reason=reason,
        evidence_ref=receipt.id,
        increment_verified=True,
    )
    if ev is None:
        return (
            False,
            f"DUPLICATE_RECEIPT_REPLAY: Receipt '{receipt_id}' already rewarded '{target_agent_id}'.",
            None,
        )
    return True, "ACCEPTED: Valid verified receipt awarded +5 reputation.", ev
