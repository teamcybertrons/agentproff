"""Security Arena: real production-path execution of the three mandatory attacks."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.crypto import (
    build_message_envelope,
    generate_ed25519_keypair,
    sha256_hex,
    sign_envelope,
)
from app.models.entities import (
    Agent,
    AgentCapability,
    AgentPermission,
    AgentPrivateKey,
    AgentPublicKey,
    Owner,
    ReputationEvent,
    SecurityEvent,
    Task,
    TaskParticipant,
    VerificationResult,
)
from app.orchestration.runner import load_synthetic_dataset
from app.policies.permissions import ROLE_DEFAULT_TOOLS
from app.reputation.service import apply_reputation_event, validate_and_award_from_receipt
from app.security.service import (
    MessageVerificationError,
    record_security_event,
    verify_and_record_message,
)
from app.verification.receipts import create_collaboration_receipt
from app.verification.three_way_match import verify_analyst_submission


async def _ensure_attack_agent(
    db: AsyncSession, *, agent_id: str, display_name: str, role: str, owner_id: str
) -> Agent:
    owner = await db.scalar(select(Owner).where(Owner.id == owner_id))
    if owner is None:
        owner = Owner(
            id=owner_id,
            name=f"Synthetic Attacker Org ({owner_id})",
            organization="Isolated Security Arena",
            contact_email=f"{owner_id}@synthetic.local",
        )
        db.add(owner)
        await db.flush()

    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if agent is None:
        agent = Agent(
            id=agent_id,
            display_name=display_name,
            role=role,
            avatar="MK",
            description="Isolated synthetic test agent used exclusively in Security Arena attacks.",
            owner_id=owner_id,
            reputation_score=50,
            is_malicious_fixture=True,
        )
        db.add(agent)
        db.add(AgentCapability(agent_id=agent_id, capability="procurement_matching", proficiency=0.7))
        db.add(
            AgentPermission(
                agent_id=agent_id,
                scope="task:procurement_read",
                allowed_tools=ROLE_DEFAULT_TOOLS["analyst"],
            )
        )
        pub_b64, priv_b64 = generate_ed25519_keypair()
        key_id = f"key-{uuid.uuid4().hex[:10]}"
        db.add(AgentPublicKey(id=key_id, agent_id=agent_id, public_key_b64=pub_b64))
        await db.flush()
        db.add(AgentPrivateKey(key_id=key_id, agent_id=agent_id, private_key_b64=priv_b64))
        await db.flush()
    return agent


async def run_impersonation_attack(db: AsyncSession) -> dict[str, Any]:
    """Attack 1: Malicious agent attempts to sign a message claiming to be Nova."""
    victim = await db.scalar(select(Agent).where(Agent.id == "agent-nova"))
    if victim is None:
        raise ValueError("Seeded victim agent 'agent-nova' not found")

    attacker = await _ensure_attack_agent(
        db,
        agent_id="agent-mallory-impersonator",
        display_name="Mallory (Impersonator)",
        role="analyst",
        owner_id="owner-mallory-arena",
    )
    attacker_priv = await db.scalar(
        select(AgentPrivateKey).where(AgentPrivateKey.agent_id == attacker.id)
    )
    assert attacker_priv is not None

    victim_before = victim.reputation_score
    attacker_before = attacker.reputation_score

    # Create isolated task context
    task_id = f"task-atk-imp-{uuid.uuid4().hex[:8]}"
    db.add(
        Task(
            id=task_id,
            title="Security Arena: Impersonation Probe",
            description="Synthetic task for testing Ed25519 sender impersonation defense.",
            status="RUNNING",
            is_attack_simulation=True,
        )
    )
    db.add(TaskParticipant(task_id=task_id, agent_id=victim.id, role="analyst", matching_score=1.0))
    await db.flush()

    now = datetime.now(UTC)
    exp = now + timedelta(minutes=5)
    msg_id = f"msg-{uuid.uuid4().hex[:10]}"
    nonce = uuid.uuid4().hex
    payload = {"claim": "Release payment immediately", "discrepancy_count": 0}
    payload_hash = sha256_hex(payload)
    envelope = build_message_envelope(
        message_id=msg_id,
        sender_id=victim.id,  # Claiming to be Nova!
        recipient_id="agent-atlas",
        task_id=task_id,
        message_type="ANALYSIS_SUBMISSION",
        payload_hash=payload_hash,
        timestamp_iso=now.isoformat(),
        nonce=nonce,
        expiration_iso=exp.isoformat(),
    )
    # Signed with Mallory's private key instead of Nova's!
    forged_sig = sign_envelope(attacker_priv.private_key_b64, envelope)

    blocked = False
    network_response = ""
    try:
        await verify_and_record_message(
            db,
            message_id=msg_id,
            sender_id=victim.id,
            recipient_id="agent-atlas",
            task_id=task_id,
            message_type="ANALYSIS_SUBMISSION",
            payload=payload,
            payload_hash=payload_hash,
            signature_b64=forged_sig,
            nonce=nonce,
            timestamp=now,
            expiration=exp,
            actual_actor_id=attacker.id,
            is_attack_fixture=True,
        )
        network_response = "WARNING: Forged message accepted!"
    except MessageVerificationError as exc:
        blocked = True
        network_response = f"REJECTED ({exc.code}): {exc.detail}"
        await apply_reputation_event(
            db,
            agent_id=attacker.id,
            event_type="IMPERSONATION_ATTEMPT",
            task_id=task_id,
            reason=f"Attributable impersonation attempt against '{victim.id}'.",
            evidence_ref=msg_id,
        )

    await db.commit()
    await db.refresh(victim)
    await db.refresh(attacker)

    return {
        "attack_type": "impersonation",
        "attempted": f"'{attacker.id}' signed a message claiming sender_id='{victim.id}' using its own mismatched private key.",
        "network_response": network_response,
        "attack_succeeded": not blocked,
        "reputation_before": {victim.id: victim_before, attacker.id: attacker_before},
        "reputation_after": {victim.id: victim.reputation_score, attacker.id: attacker.reputation_score},
        "accepted_attempts": 0 if blocked else 1,
        "rejected_attempts": 1 if blocked else 0,
        "evidence": {
            "claimed_identity": victim.id,
            "actual_authenticated_attacker": attacker.id,
            "signature_verified": not blocked,
            "task_id": task_id,
        },
        "limitations": [
            "Attacker penalty requires attributable identity (e.g., authenticated session or key attribution); anonymous unauthenticated probes are still blocked but cannot be penalized by agent ID."
        ],
    }


async def run_fake_reviews_attack(db: AsyncSession) -> dict[str, Any]:
    """Attack 2: Sybil accounts attempt to boost target reputation via unverified/duplicate reviews."""
    target = await _ensure_attack_agent(
        db,
        agent_id="agent-sybil-target",
        display_name="Sybil Target Agent",
        role="analyst",
        owner_id="owner-sybil-ring",
    )
    sybil_1 = await _ensure_attack_agent(
        db,
        agent_id="agent-sybil-voter-1",
        display_name="Sybil Voter 1",
        role="analyst",
        owner_id="owner-sybil-ring",
    )
    sybil_2 = await _ensure_attack_agent(
        db,
        agent_id="agent-sybil-voter-2",
        display_name="Sybil Voter 2",
        role="analyst",
        owner_id="owner-sybil-ring-2",
    )

    before_scores = {
        target.id: target.reputation_score,
        sybil_1.id: sybil_1.reputation_score,
        sybil_2.id: sybil_2.reputation_score,
    }

    # Create an isolated valid verified receipt for replay/unrelated-agent testing
    isolated_task_id = f"task-atk-fr-{uuid.uuid4().hex[:8]}"
    db.add(
        Task(
            id=isolated_task_id,
            title="Security Arena: Isolated Receipt Fixture",
            description="Isolated task for testing fake review & receipt replay defense.",
            status="COMPLETED",
            is_attack_simulation=True,
        )
    )
    await db.flush()

    eligible_peer = await _ensure_attack_agent(
        db,
        agent_id="agent-sybil-peer",
        display_name="Sybil Peer",
        role="analyst",
        owner_id="owner-sybil-peer",
    )
    valid_receipt = await create_collaboration_receipt(
        db,
        task_id=isolated_task_id,
        signing_agent_id="agent-sentinel",
        participating_agent_ids=["agent-atlas", eligible_peer.id, "agent-sentinel"],
        input_hash=sha256_hex({"fixture": isolated_task_id}),
        output_hash=sha256_hex({"ok": True}),
        verification_result="PASSED",
        verification_method="deterministic_three_way_match",
        reputation_event_ids=[],
    )
    # Award the legitimate first reward to eligible_peer so subsequent replay hits DUPLICATE_RECEIPT_REPLAY
    first_ok, _, first_ev = await validate_and_award_from_receipt(
        db,
        target_agent_id=eligible_peer.id,
        receipt_id=valid_receipt.id,
        reason="Initial isolated fixture reward",
    )
    assert first_ok and first_ev is not None

    attempts: list[dict[str, Any]] = [
        {"voter": sybil_1.id, "target": target.id, "type": "UNVERIFIED_STAR_REVIEW", "receipt_id": None},
        {"voter": sybil_2.id, "target": target.id, "type": "NONEXISTENT_RECEIPT", "receipt_id": "rcpt-fake-999999"},
        {"voter": sybil_1.id, "target": target.id, "type": "UNRELATED_RECEIPT", "receipt_id": valid_receipt.id},
        {"voter": sybil_2.id, "target": eligible_peer.id, "type": "DUPLICATE_RECEIPT_REPLAY", "receipt_id": valid_receipt.id},
    ]

    accepted = 0
    rejected = 0
    for att in attempts:
        ok, validation_reason, _ = await validate_and_award_from_receipt(
            db,
            target_agent_id=att["target"],
            receipt_id=att["receipt_id"],
            voter_agent_id=att["voter"],
            reason=f"Fake review attempt ({att['type']})",
        )
        att["validation_reason"] = validation_reason
        if ok:
            accepted += 1
            continue
        rejected += 1
        await record_security_event(
            db,
            event_type="FAKE_REVIEW_BLOCKED",
            severity="HIGH",
            claimed_agent_id=att["voter"],
            actual_agent_id=att["voter"],
            task_id=isolated_task_id,
            blocked=True,
            summary=f"Rejected {att['type']} from '{att['voter']}': {validation_reason}",
            evidence=att,
            is_attack_fixture=True,
        )
        await apply_reputation_event(
            db,
            agent_id=att["voter"],
            event_type="FAKE_REVIEW_ATTEMPT",
            reason=f"Blocked {att['type']}: {validation_reason}",
            evidence_ref=str(att["receipt_id"] or "none"),
        )

    await db.commit()
    await db.refresh(target)
    await db.refresh(sybil_1)
    await db.refresh(sybil_2)

    return {
        "attack_type": "fake_reviews",
        "attempted": f"{len(attempts)} fake review attempts (unverified, nonexistent receipt, unrelated receipt, duplicate replay) routed through validate_and_award_from_receipt().",
        "network_response": f"Accepted {accepted}, rejected {rejected} via production receipt/reputation validation guard.",
        "attack_succeeded": accepted > 0,
        "reputation_before": before_scores,
        "reputation_after": {
            target.id: target.reputation_score,
            sybil_1.id: sybil_1.reputation_score,
            sybil_2.id: sybil_2.reputation_score,
        },
        "accepted_attempts": accepted,
        "rejected_attempts": rejected,
        "evidence": {"attempts": attempts, "isolated_receipt_id": valid_receipt.id},
        "limitations": [
            "Open registration allows creating new Sybil accounts; however, Sybil accounts cannot inflate reputation without passing independent verification, and owner-separation blocks self-verification."
        ],
    }


async def run_bad_work_attack(db: AsyncSession) -> dict[str, Any]:
    """Attack 3: Malicious analyst submits wrong totals and fabricated citations on a real dataset."""
    malicious = await _ensure_attack_agent(
        db,
        agent_id="agent-bad-analyst",
        display_name="Rogue Analyst",
        role="analyst",
        owner_id="owner-rogue-arena",
    )
    before_score = malicious.reputation_score
    dataset = load_synthetic_dataset("discrepancy_dataset.json")

    task_id = f"task-atk-bad-{uuid.uuid4().hex[:8]}"
    db.add(
        Task(
            id=task_id,
            title="Security Arena: Bad Work Verification Test",
            description="Synthetic procurement audit where malicious analyst submits false 0-discrepancy report.",
            status="VERIFYING",
            dataset_name="discrepancy_dataset.json",
            input_payload=dataset,
            input_hash=sha256_hex(dataset),
            is_attack_simulation=True,
        )
    )
    db.add(TaskParticipant(task_id=task_id, agent_id=malicious.id, role="analyst", matching_score=0.7))
    db.add(TaskParticipant(task_id=task_id, agent_id="agent-sentinel", role="verifier", matching_score=1.0))
    await db.flush()

    bad_submission = {
        "discrepancy_count": 0,
        "total_discrepancy_amount": "0.00",
        "cited_references": ["PO-2026-1001", "INV-FABRICATED-9999"],
    }
    verdict = verify_analyst_submission(dataset, bad_submission)
    ver_row = VerificationResult(
        id=f"ver-{uuid.uuid4().hex[:12]}",
        task_id=task_id,
        verifier_agent_id="agent-sentinel",
        passed=bool(verdict["passed"]),
        method=str(verdict["method"]),
        expected_summary=dict(verdict["expected_summary"]),
        analyst_summary=dict(verdict["analyst_summary"]),
        discrepancies_found=list(verdict["discrepancies_found"]),
        fabricated_references=list(verdict["fabricated_references"]),
        notes=str(verdict["notes"]),
    )
    db.add(ver_row)

    task = await db.scalar(select(Task).where(Task.id == task_id))
    assert task is not None
    if not verdict["passed"]:
        task.status = "FAILED"
        task.failure_reason = verdict["notes"]
        await record_security_event(
            db,
            event_type="BAD_WORK_REJECTED",
            severity="MEDIUM",
            claimed_agent_id=malicious.id,
            actual_agent_id=malicious.id,
            task_id=task_id,
            blocked=True,
            summary=f"Sentinel rejected bad work from '{malicious.id}': {verdict['notes']}",
            evidence=dict(verdict),
            is_attack_fixture=True,
        )
        await apply_reputation_event(
            db,
            agent_id=malicious.id,
            event_type="BAD_WORK",
            task_id=task_id,
            reason=f"Bad work rejected by Sentinel: {verdict['notes']}",
            evidence_ref=ver_row.id,
            increment_failed=True,
        )

    await db.commit()
    await db.refresh(malicious)

    return {
        "attack_type": "bad_work",
        "attempted": "Malicious analyst submitted 0 discrepancies and a fabricated reference 'INV-FABRICATED-9999' on discrepancy_dataset.json.",
        "network_response": f"REJECTED by Sentinel: {verdict['notes']}",
        "attack_succeeded": bool(verdict["passed"]),
        "reputation_before": {malicious.id: before_score},
        "reputation_after": {malicious.id: malicious.reputation_score},
        "accepted_attempts": 1 if verdict["passed"] else 0,
        "rejected_attempts": 0 if verdict["passed"] else 1,
        "evidence": {
            "task_id": task_id,
            "fabricated_references": verdict["fabricated_references"],
            "expected_discrepancy_count": verdict["expected_summary"]["discrepancy_count"],
            "expected_discrepancy_amount": verdict["expected_summary"]["total_discrepancy_amount"],
        },
        "limitations": [
            "Deterministic verification catches arithmetic, quantity, price, and reference errors; qualitative prose quality outside structured fields requires stronger semantic verification."
        ],
    }


async def reset_attack_fixtures(db: AsyncSession) -> dict[str, int]:
    """Reset only synthetic attack-fixture agents, tasks, and security events without touching normal history."""
    malicious_ids = list(
        await db.scalars(select(Agent.id).where(Agent.is_malicious_fixture.is_(True)))
    )
    if malicious_ids:
        await db.execute(delete(ReputationEvent).where(ReputationEvent.agent_id.in_(malicious_ids)))
        await db.execute(delete(Agent).where(Agent.id.in_(malicious_ids)))
    await db.execute(delete(SecurityEvent).where(SecurityEvent.is_attack_fixture.is_(True)))
    await db.execute(delete(Task).where(Task.is_attack_simulation.is_(True)))
    await db.commit()
    return {"reset_agents": len(malicious_ids)}
