"""Server-side message authentication, replay protection, and security event logging."""

import time
import uuid
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.crypto import (
    build_message_envelope,
    sha256_hex,
    sign_envelope,
    verify_envelope_signature,
)
from app.config import get_settings
from app.models.entities import (
    Agent,
    AgentMessage,
    AgentPrivateKey,
    AgentPublicKey,
    ReplayNonce,
    SecurityEvent,
    TaskParticipant,
)


class MessageVerificationError(Exception):
    """Raised when an agent message fails identity, replay, or integrity checks."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


async def rate_limit_guard(request: Request) -> None:
    """Sliding-window rate limiter protecting free-tier LLM quota."""
    settings = get_settings()
    if settings.app_env == "test":
        return
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _rate_buckets[client_ip]
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= settings.rate_limit_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded; please retry in a minute.",
        )
    bucket.append(now)


async def require_admin_access(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> None:
    """Protect administrative endpoints (always require valid token in production)."""
    settings = get_settings()
    if settings.app_env == "production":
        if not x_admin_token or x_admin_token != settings.agentproof_admin_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Valid X-Admin-Token required in production.",
            )
    elif x_admin_token is not None and x_admin_token != settings.agentproof_admin_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Admin-Token.",
        )


async def require_attack_demo_access(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> None:
    """Allow isolated synthetic attack demos when enabled, with rate limiting and token check."""
    settings = get_settings()
    if not settings.allow_public_attack_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public attack demonstrations are disabled.",
        )
    if x_admin_token is not None and x_admin_token != settings.agentproof_admin_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Admin-Token.",
        )
    await rate_limit_guard(request)


async def record_security_event(
    db: AsyncSession,
    *,
    event_type: str,
    severity: str,
    claimed_agent_id: str | None,
    actual_agent_id: str | None,
    task_id: str | None,
    blocked: bool,
    summary: str,
    evidence: dict[str, Any],
    is_attack_fixture: bool = False,
) -> SecurityEvent:
    event = SecurityEvent(
        id=f"sec-{uuid.uuid4().hex[:12]}",
        event_type=event_type,
        severity=severity,
        claimed_agent_id=claimed_agent_id,
        actual_agent_id=actual_agent_id,
        task_id=task_id,
        blocked=blocked,
        summary=summary,
        evidence=evidence,
        is_attack_fixture=is_attack_fixture,
    )
    db.add(event)
    await db.flush()
    return event


async def verify_and_record_message(
    db: AsyncSession,
    *,
    message_id: str,
    sender_id: str,
    recipient_id: str,
    task_id: str,
    message_type: str,
    payload: dict[str, Any],
    payload_hash: str,
    signature_b64: str,
    nonce: str,
    timestamp: datetime,
    expiration: datetime,
    action_reason: str = "",
    actual_actor_id: str | None = None,
    is_attack_fixture: bool = False,
    enforce_task_membership: bool = True,
) -> AgentMessage:
    """Verify signed agent message envelope server-side and persist it."""
    now = datetime.now(UTC)

    async def _reject(code: str, reason: str) -> None:
        await record_security_event(
            db,
            event_type=code,
            severity="HIGH",
            claimed_agent_id=sender_id,
            actual_agent_id=actual_actor_id,
            task_id=task_id,
            blocked=True,
            summary=reason,
            evidence={
                "message_id": message_id,
                "claimed_sender": sender_id,
                "actual_actor": actual_actor_id,
                "recipient_id": recipient_id,
                "nonce": nonce,
                "payload_hash": payload_hash,
            },
            is_attack_fixture=is_attack_fixture,
        )
        raise MessageVerificationError(code, reason)

    # 1. Expiration check
    exp_utc = expiration if expiration.tzinfo else expiration.replace(tzinfo=UTC)
    if exp_utc < now:
        await _reject("EXPIRED_MESSAGE", f"Message {message_id} is expired.")

    # 2. Replay nonce check
    existing_nonce = await db.scalar(select(ReplayNonce).where(ReplayNonce.nonce == nonce))
    if existing_nonce is not None:
        await _reject("REPLAY_DETECTED", f"Replay nonce '{nonce}' already consumed.")

    # 3. Sender existence & status
    sender = await db.scalar(select(Agent).where(Agent.id == sender_id))
    if sender is None:
        await _reject("UNKNOWN_SENDER", f"Unknown sender agent '{sender_id}'.")
    assert sender is not None
    if sender.is_suspended or sender.identity_status != "VERIFIED":
        await _reject(
            "REVOKED_OR_SUSPENDED",
            f"Sender '{sender_id}' is {sender.identity_status} (suspended={sender.is_suspended}).",
        )

    # 4. Recipient check
    recipient = await db.scalar(select(Agent).where(Agent.id == recipient_id))
    if recipient is None:
        await _reject("UNKNOWN_RECIPIENT", f"Unknown recipient agent '{recipient_id}'.")

    # 5. Task association check
    if enforce_task_membership:
        participant = await db.scalar(
            select(TaskParticipant).where(
                TaskParticipant.task_id == task_id,
                TaskParticipant.agent_id == sender_id,
            )
        )
        if participant is None:
            await _reject(
                "UNAUTHORIZED_TASK_SENDER",
                f"Agent '{sender_id}' is not a participant in task '{task_id}'.",
            )

    # 6. Payload integrity check
    computed_hash = sha256_hex(payload)
    if computed_hash != payload_hash:
        await _reject(
            "PAYLOAD_TAMPERED",
            f"Payload hash mismatch for message {message_id}.",
        )

    # 7. Active public key & Ed25519 signature verification
    pub_key = await db.scalar(
        select(AgentPublicKey).where(
            AgentPublicKey.agent_id == sender_id,
            AgentPublicKey.is_active.is_(True),
        )
    )
    if pub_key is None:
        await _reject("NO_ACTIVE_KEY", f"No active public key for '{sender_id}'.")
    assert pub_key is not None

    ts_utc = timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=UTC)
    envelope = build_message_envelope(
        message_id=message_id,
        sender_id=sender_id,
        recipient_id=recipient_id,
        task_id=task_id,
        message_type=message_type,
        payload_hash=payload_hash,
        timestamp_iso=ts_utc.isoformat(),
        nonce=nonce,
        expiration_iso=exp_utc.isoformat(),
    )
    if not verify_envelope_signature(pub_key.public_key_b64, envelope, signature_b64):
        await _reject(
            "INVALID_SIGNATURE",
            f"Ed25519 signature verification failed for claimed sender '{sender_id}'.",
        )

    # Record nonce and verified message
    db.add(ReplayNonce(nonce=nonce, sender_id=sender_id, expires_at=exp_utc))
    msg = AgentMessage(
        id=message_id,
        task_id=task_id,
        sender_id=sender_id,
        recipient_id=recipient_id,
        message_type=message_type,
        payload=payload,
        payload_hash=payload_hash,
        signature_b64=signature_b64,
        nonce=nonce,
        timestamp=ts_utc,
        expiration=exp_utc,
        signature_valid=True,
        action_reason=action_reason,
    )
    db.add(msg)
    await db.flush()
    return msg


async def send_signed_agent_message(
    db: AsyncSession,
    *,
    sender_id: str,
    recipient_id: str,
    task_id: str,
    message_type: str,
    payload: dict[str, Any],
    action_reason: str,
    enforce_task_membership: bool = True,
) -> AgentMessage:
    """Sign a message using the sender's isolated private key and verify it server-side."""
    priv_row = await db.scalar(
        select(AgentPrivateKey).where(AgentPrivateKey.agent_id == sender_id)
    )
    if priv_row is None:
        raise MessageVerificationError("NO_PRIVATE_KEY", f"No private key for '{sender_id}'.")

    now = datetime.now(UTC)
    exp = now + timedelta(minutes=5)
    msg_id = f"msg-{uuid.uuid4().hex[:12]}"
    nonce = uuid.uuid4().hex
    payload_hash = sha256_hex(payload)
    envelope = build_message_envelope(
        message_id=msg_id,
        sender_id=sender_id,
        recipient_id=recipient_id,
        task_id=task_id,
        message_type=message_type,
        payload_hash=payload_hash,
        timestamp_iso=now.isoformat(),
        nonce=nonce,
        expiration_iso=exp.isoformat(),
    )
    signature_b64 = sign_envelope(priv_row.private_key_b64, envelope)
    return await verify_and_record_message(
        db,
        message_id=msg_id,
        sender_id=sender_id,
        recipient_id=recipient_id,
        task_id=task_id,
        message_type=message_type,
        payload=payload,
        payload_hash=payload_hash,
        signature_b64=signature_b64,
        nonce=nonce,
        timestamp=now,
        expiration=exp,
        action_reason=action_reason,
        enforce_task_membership=enforce_task_membership,
    )
