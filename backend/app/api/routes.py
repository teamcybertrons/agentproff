"""FastAPI routes for AgentProof."""

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.crypto import generate_ed25519_keypair, sha256_hex
from app.config import get_settings
from app.database.session import get_db
from app.discovery.service import discover_agents
from app.events.bus import event_bus
from app.models.entities import (
    Agent,
    AgentCapability,
    AgentMessage,
    AgentPermission,
    AgentPrivateKey,
    AgentPublicKey,
    AuditEvent,
    CollaborationReceipt,
    CollaborationRelationship,
    Owner,
    ReputationEvent,
    SecurityEvent,
    Task,
    TaskParticipant,
    ToolExecution,
    VerificationResult,
)
from app.orchestration.runner import (
    TaskAlreadyTerminalError,
    load_synthetic_dataset,
    request_task_cancellation,
    schedule_task_execution,
)
from app.policies.permissions import ROLE_DEFAULT_TOOLS
from app.reputation.service import compute_reputation_tier, compute_trust_dna
from app.schemas.contracts import (
    AgentAvailabilityRequest,
    AgentCapabilityOut,
    AgentCreateRequest,
    AgentMessageOut,
    AgentOut,
    AgentPermissionOut,
    AgentSuspendRequest,
    AttackResultOut,
    DiscoveryCandidateOut,
    DiscoveryRequest,
    DiscoveryResponse,
    ReceiptVerifyResponse,
    TaskCancelRequest,
    TaskCreateRequest,
    TaskOut,
    TaskParticipantOut,
    ToolExecutionOut,
    VerificationResultOut,
)
from app.security.attacks import (
    reset_attack_fixtures,
    run_bad_work_attack,
    run_fake_reviews_attack,
    run_impersonation_attack,
)
from app.security.service import (
    rate_limit_guard,
    require_admin_access,
    require_attack_demo_access,
)
from app.verification.receipts import verify_collaboration_receipt

router = APIRouter()


def _serialize_agent(agent: Agent) -> AgentOut:
    active_key = next((k.public_key_b64 for k in agent.public_keys if k.is_active), None)
    return AgentOut(
        id=agent.id,
        display_name=agent.display_name,
        role=agent.role,
        avatar=agent.avatar,
        description=agent.description,
        owner_id=agent.owner_id,
        owner_name=agent.owner.name if agent.owner else agent.owner_id,
        identity_status=agent.identity_status,
        availability=agent.availability,
        is_suspended=agent.is_suspended,
        is_malicious_fixture=agent.is_malicious_fixture,
        reputation_score=agent.reputation_score,
        reputation_tier=compute_reputation_tier(agent.reputation_score, agent.verified_work_count),
        verified_work_count=agent.verified_work_count,
        failed_work_count=agent.failed_work_count,
        current_load=agent.current_load,
        max_concurrent_tasks=agent.max_concurrent_tasks,
        public_key_b64=active_key,
        capabilities=[
            AgentCapabilityOut(capability=c.capability, proficiency=c.proficiency)
            for c in agent.capabilities
        ],
        permissions=[
            AgentPermissionOut(scope=p.scope, allowed_tools=p.allowed_tools)
            for p in agent.permissions
        ],
        created_at=agent.created_at,
        last_activity_at=agent.last_activity_at,
    )


@router.get("/health")
async def health(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    await db.execute(select(1))
    settings = get_settings()
    return {
        "status": "ok",
        "service": "agentproof-backend",
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
    }


@router.get("/api/agents", response_model=list[AgentOut])
async def list_agents(
    search: str | None = Query(default=None),
    capability: str | None = Query(default=None),
    availability: str | None = Query(default=None),
    min_reputation: int | None = Query(default=None, ge=0, le=100),
    include_malicious: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
) -> list[AgentOut]:
    agents = list(
        await db.scalars(
            select(Agent)
            .options(
                selectinload(Agent.owner),
                selectinload(Agent.capabilities),
                selectinload(Agent.permissions),
                selectinload(Agent.public_keys),
            )
            .order_by(Agent.reputation_score.desc(), Agent.id)
        )
    )
    results: list[AgentOut] = []
    for ag in agents:
        if not include_malicious and ag.is_malicious_fixture:
            continue
        if availability and ag.availability != availability:
            continue
        if min_reputation is not None and ag.reputation_score < min_reputation:
            continue
        if capability and not any(c.capability == capability for c in ag.capabilities):
            continue
        if search:
            q = search.lower()
            if q not in ag.display_name.lower() and q not in ag.id.lower() and q not in ag.description.lower():
                continue
        results.append(_serialize_agent(ag))
    return results


@router.post("/api/agents", response_model=AgentOut, status_code=status.HTTP_201_CREATED)
async def register_agent(
    payload: AgentCreateRequest, db: AsyncSession = Depends(get_db)
) -> AgentOut:
    agent_id = payload.id or f"agent-{uuid.uuid4().hex[:8]}"
    existing = await db.scalar(select(Agent.id).where(Agent.id == agent_id))
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Agent '{agent_id}' already exists.")

    owner = await db.scalar(select(Owner).where(Owner.id == payload.owner_id))
    if owner is None:
        owner = Owner(
            id=payload.owner_id,
            name=f"Synthetic Owner ({payload.owner_id})",
            organization="Registered Test Org",
            contact_email=f"{payload.owner_id}@synthetic.local",
        )
        db.add(owner)
        await db.flush()

    initials = "".join(w[0].upper() for w in payload.display_name.split()[:2]) or "AG"
    agent = Agent(
        id=agent_id,
        display_name=payload.display_name,
        role=payload.role,
        avatar=initials[:4],
        description=payload.description,
        owner_id=owner.id,
        availability=payload.availability,
        reputation_score=50,
    )
    db.add(agent)
    for cap in payload.capabilities:
        db.add(AgentCapability(agent_id=agent_id, capability=cap, proficiency=0.9))

    tools = payload.allowed_tools or ROLE_DEFAULT_TOOLS.get(payload.role, ["send_signed_message"])
    db.add(AgentPermission(agent_id=agent_id, scope=payload.permission_scope, allowed_tools=tools))

    pub_b64, priv_b64 = generate_ed25519_keypair()
    key_id = f"key-{uuid.uuid4().hex[:10]}"
    db.add(AgentPublicKey(id=key_id, agent_id=agent_id, public_key_b64=pub_b64))
    await db.flush()
    db.add(AgentPrivateKey(key_id=key_id, agent_id=agent_id, private_key_b64=priv_b64))
    db.add(
        AuditEvent(
            id=f"aud-{uuid.uuid4().hex[:12]}",
            actor_type="HUMAN",
            actor_id="human-operator",
            action="AGENT_REGISTERED",
            target_type="agent",
            target_id=agent_id,
            details={"role": payload.role, "capabilities": payload.capabilities},
        )
    )
    await db.commit()

    created = await db.scalar(
        select(Agent)
        .where(Agent.id == agent_id)
        .options(
            selectinload(Agent.owner),
            selectinload(Agent.capabilities),
            selectinload(Agent.permissions),
            selectinload(Agent.public_keys),
        )
    )
    assert created is not None
    return _serialize_agent(created)


@router.get("/api/agents/{agent_id}", response_model=AgentOut)
async def get_agent(agent_id: str, db: AsyncSession = Depends(get_db)) -> AgentOut:
    agent = await db.scalar(
        select(Agent)
        .where(Agent.id == agent_id)
        .options(
            selectinload(Agent.owner),
            selectinload(Agent.capabilities),
            selectinload(Agent.permissions),
            selectinload(Agent.public_keys),
        )
    )
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")
    return _serialize_agent(agent)


@router.get("/api/agents/{agent_id}/reputation")
async def get_agent_reputation(agent_id: str, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")
    events = list(
        await db.scalars(
            select(ReputationEvent)
            .where(ReputationEvent.agent_id == agent_id)
            .order_by(ReputationEvent.created_at.desc())
        )
    )
    trust_dna = await compute_trust_dna(db, agent)
    return {
        "agent_id": agent.id,
        "reputation_score": agent.reputation_score,
        "tier": compute_reputation_tier(agent.reputation_score, agent.verified_work_count),
        "trust_dna": trust_dna,
        "events": [
            {
                "id": e.id,
                "task_id": e.task_id,
                "receipt_id": e.receipt_id,
                "event_type": e.event_type,
                "delta": e.delta,
                "score_before": e.score_before,
                "score_after": e.score_after,
                "reason": e.reason,
                "evidence_ref": e.evidence_ref,
                "created_at": e.created_at,
            }
            for e in events
        ],
    }


@router.post("/api/agents/{agent_id}/suspend")
async def suspend_agent(
    agent_id: str,
    payload: AgentSuspendRequest,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_admin_access),
) -> dict[str, Any]:
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")
    agent.is_suspended = payload.suspended
    agent.identity_status = "SUSPENDED" if payload.suspended else "VERIFIED"
    db.add(
        AuditEvent(
            id=f"aud-{uuid.uuid4().hex[:12]}",
            actor_type="HUMAN",
            actor_id="human-operator",
            action="AGENT_SUSPENDED" if payload.suspended else "AGENT_REINSTATED",
            target_type="agent",
            target_id=agent_id,
            details={"reason": payload.reason},
        )
    )
    await db.commit()
    return {"agent_id": agent_id, "is_suspended": agent.is_suspended, "identity_status": agent.identity_status}


@router.post("/api/agents/{agent_id}/availability")
async def update_agent_availability(
    agent_id: str,
    payload: AgentAvailabilityRequest,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_admin_access),
) -> dict[str, Any]:
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")
    agent.availability = payload.availability
    await db.commit()
    return {"agent_id": agent_id, "availability": agent.availability}


@router.post("/api/discovery", response_model=DiscoveryResponse)
async def run_discovery(
    payload: DiscoveryRequest, db: AsyncSession = Depends(get_db)
) -> DiscoveryResponse:
    res = await discover_agents(
        db,
        required_capabilities=payload.required_capabilities,
        required_role=payload.required_role,
        exclude_owner_ids=payload.exclude_owner_ids,
    )
    return DiscoveryResponse(
        required_capabilities=payload.required_capabilities,
        required_role=payload.required_role,
        selected_agent=DiscoveryCandidateOut(**res.selected) if res.selected else None,
        candidates=[DiscoveryCandidateOut(**c) for c in res.candidates],
        rejected_candidates=[DiscoveryCandidateOut(**r) for r in res.rejected],
    )


@router.post("/api/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreateRequest,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_guard),
    x_operator_session: str | None = Header(default=None, alias="X-Operator-Session"),
) -> TaskOut:
    if payload.idempotency_key:
        existing = await db.scalar(
            select(Task).where(Task.idempotency_key == payload.idempotency_key)
        )
        if existing is not None:
            return await _serialize_task(db, existing)

    if payload.custom_input is not None:
        dataset = payload.custom_input
    else:
        try:
            dataset = load_synthetic_dataset(payload.dataset_name)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    settings = get_settings()
    task_id = f"task-{uuid.uuid4().hex[:10]}"
    task = Task(
        id=task_id,
        idempotency_key=payload.idempotency_key,
        title=payload.title,
        description=payload.description,
        dataset_name=payload.dataset_name,
        input_payload=dataset,
        input_hash=sha256_hex(dataset),
        discovery_summary={"operator_session_id": x_operator_session} if x_operator_session else {},
        execution_mode=f"pending:{settings.llm_provider}",
        status="CREATED",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    schedule_task_execution(task.id)
    return await _serialize_task(db, task)


@router.get("/api/tasks", response_model=list[TaskOut])
async def list_tasks(
    include_attack_simulations: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> list[TaskOut]:
    stmt = select(Task).order_by(Task.created_at.desc())
    if not include_attack_simulations:
        stmt = stmt.where(Task.is_attack_simulation.is_(False))
    tasks = list(await db.scalars(stmt))
    return [await _serialize_task(db, t) for t in tasks]


@router.get("/api/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, db: AsyncSession = Depends(get_db)) -> TaskOut:
    task = await db.scalar(select(Task).where(Task.id == task_id))
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")
    return await _serialize_task(db, task)


@router.post("/api/tasks/{task_id}/cancel", response_model=TaskOut)
async def cancel_task(
    task_id: str,
    payload: TaskCancelRequest,
    db: AsyncSession = Depends(get_db),
    x_operator_session: str | None = Header(default=None, alias="X-Operator-Session"),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> TaskOut:
    existing = await db.scalar(select(Task).where(Task.id == task_id))
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")
    owner_sess = (existing.discovery_summary or {}).get("operator_session_id")
    settings = get_settings()
    is_admin = bool(x_admin_token and x_admin_token == settings.agentproof_admin_token)
    if owner_sess and not is_admin and x_operator_session != owner_sess:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owning operator session or an admin can cancel this task.",
        )
    try:
        task = await request_task_cancellation(db, task_id, payload.reason)
    except TaskAlreadyTerminalError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return await _serialize_task(db, task)


@router.get("/api/tasks/{task_id}/events")
async def stream_task_events(task_id: str) -> StreamingResponse:
    async def _gen() -> AsyncGenerator[str, None]:
        queue = event_bus.subscribe(task_id)
        try:
            yield f"data: {json.dumps({'event_type': 'connected', 'task_id': task_id})}\n\n"
            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(ev)}\n\n"
                    if ev.get("event_type") in {"task_completed", "task_cancelled", "task_failed"}:
                        break
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            event_bus.unsubscribe(task_id, queue)

    return StreamingResponse(_gen(), media_type="text/event-stream")


@router.get("/api/tasks/{task_id}/verification")
async def get_task_verification(task_id: str, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    ver = await db.scalar(select(VerificationResult).where(VerificationResult.task_id == task_id))
    if ver is None:
        raise HTTPException(status_code=404, detail=f"Verification for task '{task_id}' not found.")
    return {
        "id": ver.id,
        "task_id": ver.task_id,
        "verifier_agent_id": ver.verifier_agent_id,
        "passed": ver.passed,
        "method": ver.method,
        "expected_summary": ver.expected_summary,
        "analyst_summary": ver.analyst_summary,
        "discrepancies_found": ver.discrepancies_found,
        "fabricated_references": ver.fabricated_references,
        "notes": ver.notes,
        "created_at": ver.created_at,
    }


@router.get("/api/receipts/{receipt_id}")
async def get_receipt(receipt_id: str, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    receipt = await db.scalar(
        select(CollaborationReceipt).where(CollaborationReceipt.id == receipt_id)
    )
    if receipt is None:
        raise HTTPException(status_code=404, detail=f"Receipt '{receipt_id}' not found.")
    return {
        "id": receipt.id,
        "task_id": receipt.task_id,
        "participating_agent_ids": receipt.participating_agent_ids,
        "input_hash": receipt.input_hash,
        "output_hash": receipt.output_hash,
        "verification_result": receipt.verification_result,
        "verification_method": receipt.verification_method,
        "policy_version": receipt.policy_version,
        "reputation_event_ids": receipt.reputation_event_ids,
        "receipt_payload": receipt.receipt_payload,
        "signature_b64": receipt.signature_b64,
        "signing_agent_id": receipt.signing_agent_id,
        "created_at": receipt.created_at,
    }


@router.post("/api/receipts/{receipt_id}/verify", response_model=ReceiptVerifyResponse)
async def verify_receipt_endpoint(
    receipt_id: str,
    body: dict[str, Any] | None = None,
    db: AsyncSession = Depends(get_db),
) -> ReceiptVerifyResponse:
    receipt = await db.scalar(
        select(CollaborationReceipt).where(CollaborationReceipt.id == receipt_id)
    )
    if receipt is None:
        raise HTTPException(status_code=404, detail=f"Receipt '{receipt_id}' not found.")
    override_payload = body.get("tampered_payload") if body else None
    result = await verify_collaboration_receipt(db, receipt, override_payload=override_payload)
    return ReceiptVerifyResponse(**result)


@router.get("/api/network")
async def get_network_graph(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    agents = list(await db.scalars(select(Agent).where(Agent.is_malicious_fixture.is_(False))))
    rels = list(await db.scalars(select(CollaborationRelationship)))
    return {
        "nodes": [
            {
                "id": a.id,
                "display_name": a.display_name,
                "role": a.role,
                "reputation_score": a.reputation_score,
                "availability": a.availability,
                "is_suspended": a.is_suspended,
                "verified_work_count": a.verified_work_count,
            }
            for a in agents
        ],
        "edges": [
            {
                "id": f"{r.agent_a_id}-{r.agent_b_id}",
                "source": r.agent_a_id,
                "target": r.agent_b_id,
                "collaboration_count": r.collaboration_count,
                "successful_count": r.successful_count,
                "last_task_id": r.last_task_id,
            }
            for r in rels
        ],
    }


@router.get("/api/feed")
async def get_network_feed(db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    feed: list[dict[str, Any]] = []
    tasks = list(await db.scalars(select(Task).order_by(Task.created_at.desc()).limit(20)))
    for t in tasks:
        feed.append(
            {
                "id": f"feed-task-{t.id}",
                "kind": "TASK",
                "title": t.title,
                "summary": f"Status: {t.status} ({t.dataset_name})",
                "ref_id": t.id,
                "timestamp": t.updated_at,
            }
        )
    rep_events = list(
        await db.scalars(select(ReputationEvent).order_by(ReputationEvent.created_at.desc()).limit(20))
    )
    for r in rep_events:
        feed.append(
            {
                "id": f"feed-rep-{r.id}",
                "kind": "REPUTATION",
                "title": f"{r.agent_id} ({r.delta:+d})",
                "summary": r.reason,
                "ref_id": r.agent_id,
                "timestamp": r.created_at,
            }
        )
    sec_events = list(
        await db.scalars(select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(20))
    )
    for s in sec_events:
        feed.append(
            {
                "id": f"feed-sec-{s.id}",
                "kind": "SECURITY",
                "title": f"{s.event_type} ({'BLOCKED' if s.blocked else 'ALLOWED'})",
                "summary": s.summary,
                "ref_id": s.id,
                "timestamp": s.created_at,
            }
        )
    feed.sort(key=lambda x: x["timestamp"], reverse=True)
    return feed[:40]


@router.get("/api/security/events")
async def list_security_events(db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    events = list(
        await db.scalars(select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(50))
    )
    return [
        {
            "id": e.id,
            "event_type": e.event_type,
            "severity": e.severity,
            "claimed_agent_id": e.claimed_agent_id,
            "actual_agent_id": e.actual_agent_id,
            "task_id": e.task_id,
            "blocked": e.blocked,
            "summary": e.summary,
            "evidence": e.evidence,
            "is_attack_fixture": e.is_attack_fixture,
            "created_at": e.created_at,
        }
        for e in events
    ]


@router.post("/api/security/attacks/impersonation", response_model=AttackResultOut)
async def attack_impersonation(
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_attack_demo_access),
) -> AttackResultOut:
    return AttackResultOut(**(await run_impersonation_attack(db)))


@router.post("/api/security/attacks/fake-reviews", response_model=AttackResultOut)
async def attack_fake_reviews(
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_attack_demo_access),
) -> AttackResultOut:
    return AttackResultOut(**(await run_fake_reviews_attack(db)))


@router.post("/api/security/attacks/bad-work", response_model=AttackResultOut)
async def attack_bad_work(
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_attack_demo_access),
) -> AttackResultOut:
    return AttackResultOut(**(await run_bad_work_attack(db)))


@router.post("/api/security/attacks/reset")
async def attack_reset(
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_attack_demo_access),
) -> dict[str, int]:
    return await reset_attack_fixtures(db)


async def _serialize_task(db: AsyncSession, task: Task) -> TaskOut:
    participants = list(
        await db.scalars(select(TaskParticipant).where(TaskParticipant.task_id == task.id))
    )
    agent_ids = [p.agent_id for p in participants]
    agents_map: dict[str, str] = {}
    if agent_ids:
        agents = list(await db.scalars(select(Agent).where(Agent.id.in_(agent_ids))))
        agents_map = {a.id: a.display_name for a in agents}

    messages = list(
        await db.scalars(
            select(AgentMessage)
            .where(AgentMessage.task_id == task.id)
            .order_by(AgentMessage.created_at.asc())
        )
    )
    tools = list(
        await db.scalars(
            select(ToolExecution)
            .where(ToolExecution.task_id == task.id)
            .order_by(ToolExecution.created_at.asc())
        )
    )
    ver = await db.scalar(select(VerificationResult).where(VerificationResult.task_id == task.id))
    receipt_id = await db.scalar(
        select(CollaborationReceipt.id).where(CollaborationReceipt.task_id == task.id)
    )

    return TaskOut(
        id=task.id,
        title=task.title,
        description=task.description,
        task_type=task.task_type,
        status=task.status,
        dataset_name=task.dataset_name,
        input_payload=task.input_payload,
        input_hash=task.input_hash,
        discovery_summary=task.discovery_summary,
        final_output=task.final_output,
        execution_mode=task.execution_mode,
        failure_reason=task.failure_reason,
        cancellation_reason=task.cancellation_reason,
        is_attack_simulation=task.is_attack_simulation,
        participants=[
            TaskParticipantOut(
                agent_id=p.agent_id,
                display_name=agents_map.get(p.agent_id, p.agent_id),
                role=p.role,
                matching_score=p.matching_score,
                selection_reason=p.selection_reason,
            )
            for p in participants
        ],
        messages=[
            AgentMessageOut(
                id=m.id,
                sender_id=m.sender_id,
                recipient_id=m.recipient_id,
                message_type=m.message_type,
                payload=m.payload,
                payload_hash=m.payload_hash,
                signature_valid=m.signature_valid,
                action_reason=m.action_reason,
                timestamp=m.timestamp,
            )
            for m in messages
        ],
        tool_executions=[
            ToolExecutionOut(
                id=t.id,
                agent_id=t.agent_id,
                tool_name=t.tool_name,
                permitted=t.permitted,
                input_summary=t.input_summary,
                output_summary=t.output_summary,
                duration_ms=t.duration_ms,
                created_at=t.created_at,
            )
            for t in tools
        ],
        verification=VerificationResultOut(
            id=ver.id,
            task_id=ver.task_id,
            verifier_agent_id=ver.verifier_agent_id,
            passed=ver.passed,
            method=ver.method,
            expected_summary=ver.expected_summary,
            analyst_summary=ver.analyst_summary,
            discrepancies_found=ver.discrepancies_found,
            fabricated_references=ver.fabricated_references,
            notes=ver.notes,
            created_at=ver.created_at,
        )
        if ver
        else None,
        receipt_id=receipt_id,
        created_at=task.created_at,
        updated_at=task.updated_at,
        completed_at=task.completed_at,
    )
