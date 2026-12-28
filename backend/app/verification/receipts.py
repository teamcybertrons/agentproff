"""Proof of Collaboration signed evidence receipt generation and verification."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.crypto import sha256_hex, sign_envelope, verify_envelope_signature
from app.models.entities import AgentPrivateKey, AgentPublicKey, CollaborationReceipt


async def create_collaboration_receipt(
    db: AsyncSession,
    *,
    task_id: str,
    signing_agent_id: str,
    participating_agent_ids: list[str],
    input_hash: str,
    output_hash: str,
    verification_result: str,
    verification_method: str,
    reputation_event_ids: list[str],
    receipt_id: str | None = None,
) -> CollaborationReceipt:
    """Create and sign an immutable Proof of Collaboration evidence receipt including reward IDs."""
    rid = receipt_id or f"rcpt-{uuid.uuid4().hex[:12]}"
    ts = datetime.now(UTC).isoformat()
    payload: dict[str, Any] = {
        "receipt_id": rid,
        "task_id": task_id,
        "participating_agent_ids": participating_agent_ids,
        "input_hash": input_hash,
        "output_hash": output_hash,
        "verification_result": verification_result,
        "verification_method": verification_method,
        "timestamp": ts,
        "policy_version": "1.0.0",
        "reputation_event_ids": list(reputation_event_ids),
        "signing_agent_id": signing_agent_id,
    }
    priv = await db.scalar(
        select(AgentPrivateKey).where(AgentPrivateKey.agent_id == signing_agent_id)
    )
    if priv is None:
        raise ValueError(f"Signing agent '{signing_agent_id}' has no private key")
    signature_b64 = sign_envelope(priv.private_key_b64, payload)

    receipt = CollaborationReceipt(
        id=rid,
        task_id=task_id,
        participating_agent_ids=participating_agent_ids,
        input_hash=input_hash,
        output_hash=output_hash,
        verification_result=verification_result,
        verification_method=verification_method,
        policy_version="1.0.0",
        reputation_event_ids=list(reputation_event_ids),
        receipt_payload=payload,
        signature_b64=signature_b64,
        signing_agent_id=signing_agent_id,
    )
    db.add(receipt)
    await db.flush()
    return receipt


async def verify_collaboration_receipt(
    db: AsyncSession,
    receipt: CollaborationReceipt,
    override_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify a Proof of Collaboration receipt signature, payload hash, and reward ID binding."""
    payload_to_check = (
        override_payload if override_payload is not None else receipt.receipt_payload
    )
    pub = await db.scalar(
        select(AgentPublicKey).where(
            AgentPublicKey.agent_id == receipt.signing_agent_id,
            AgentPublicKey.is_active.is_(True),
        )
    )
    if pub is None:
        return {
            "receipt_id": receipt.id,
            "valid": False,
            "signature_valid": False,
            "payload_hash_valid": False,
            "tamper_detected": True,
            "reason": f"No active public key for signing agent '{receipt.signing_agent_id}'.",
            "receipt": receipt.receipt_payload,
        }

    sig_valid = verify_envelope_signature(
        pub.public_key_b64, payload_to_check, receipt.signature_b64
    )
    stored_hash = sha256_hex(receipt.receipt_payload)
    checked_hash = sha256_hex(payload_to_check)
    hash_valid = stored_hash == checked_hash

    raw_signed_ids = payload_to_check.get("reputation_event_ids")
    signed_reward_ids = list(raw_signed_ids) if isinstance(raw_signed_ids, list) else []
    outer_reward_ids = list(receipt.reputation_event_ids or [])
    reward_ids_match = signed_reward_ids == outer_reward_ids
    legacy_empty_signed = (
        override_payload is None and len(signed_reward_ids) == 0 and len(outer_reward_ids) > 0
    )

    tamper_detected = not (
        sig_valid and hash_valid and (reward_ids_match or legacy_empty_signed)
    )

    if tamper_detected:
        reason = (
            "Tampering detected: reward event IDs mismatch between signed payload and receipt."
            if (sig_valid and hash_valid and not reward_ids_match)
            else "Tampering detected: signature or payload hash mismatch."
        )
    elif legacy_empty_signed:
        reason = "Receipt signature verified (legacy receipt: reward IDs were not inside signed payload)."
    else:
        reason = "Receipt signature, payload hash, and signed reward IDs verified."

    return {
        "receipt_id": receipt.id,
        "valid": not tamper_detected,
        "signature_valid": sig_valid,
        "payload_hash_valid": hash_valid,
        "tamper_detected": tamper_detected,
        "reason": reason,
        "receipt": receipt.receipt_payload,
    }
