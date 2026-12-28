"""Autonomous 3-agent collaboration runner with cooperative & asyncio cancellation."""

import asyncio
import json
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.crypto import sha256_hex
from app.config import get_settings
from app.database.session import async_session_factory
from app.discovery.service import discover_agents
from app.events.bus import event_bus
from app.models.entities import (
    AgentPermission,
    AuditEvent,
    CollaborationRelationship,
    Subtask,
    Task,
    TaskParticipant,
    ToolExecution,
    VerificationResult,
)
from app.orchestration.state_machine import TERMINAL_STATES, TaskStatus, transition_status
from app.policies.permissions import has_tool_permission
from app.providers.llm import generate_agent_reasoning
from app.reputation.service import apply_reputation_event
from app.security.sanitizer import scan_untrusted_data
from app.security.service import record_security_event, send_signed_agent_message
from app.verification.receipts import create_collaboration_receipt
from app.verification.three_way_match import compute_three_way_match, verify_analyst_submission

# Active asyncio tasks registry for backend cancellation
_running_tasks: dict[str, asyncio.Task[None]] = {}
_cancel_flags: set[str] = set()


def load_synthetic_dataset(dataset_name: str) -> dict[str, Any]:
    """Load a synthetic procurement dataset from fixtures/synthetic safely."""
    settings = get_settings()
    safe_name = Path(dataset_name).name
    path = settings.fixtures_dir / "synthetic" / safe_name
    if not path.exists():
        raise FileNotFoundError(f"Synthetic dataset '{safe_name}' not found.")
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def schedule_task_execution(task_id: str) -> None:
    """Launch background task execution and track it in the cancellation registry."""
    _cancel_flags.discard(task_id)
    bg = asyncio.create_task(_execute_task_safe(task_id))
    _running_tasks[task_id] = bg
    bg.add_done_callback(lambda _: _running_tasks.pop(task_id, None))


class TaskAlreadyTerminalError(ValueError):
    """Raised when attempting to cancel a task that is already COMPLETED or FAILED."""


async def request_task_cancellation(db: AsyncSession, task_id: str, reason: str) -> Task:
    """Perform atomic backend cancellation: flag, cancel asyncio task, persist CANCELLED, emit audit."""
    requested_at = datetime.now(UTC)
    task = await db.scalar(select(Task).where(Task.id == task_id))
    if task is None:
        raise ValueError(f"Task '{task_id}' not found")

    previous_status = task.status
    if task.status == TaskStatus.CANCELLED.value:
        return task
    if TaskStatus(task.status) in {TaskStatus.COMPLETED, TaskStatus.FAILED}:
        raise TaskAlreadyTerminalError(
            f"Task '{task_id}' is already {task.status} and cannot be cancelled."
        )

    _cancel_flags.add(task_id)
    if task.status != TaskStatus.CANCELLING.value:
        task.status = transition_status(task.status, TaskStatus.CANCELLING)
        task.cancellation_reason = reason
        await db.commit()

    bg = _running_tasks.get(task_id)
    if bg is not None and not bg.done():
        bg.cancel()

    await db.refresh(task)
    if task.status == TaskStatus.CANCELLING.value:
        accepted_at = datetime.now(UTC)
        task.status = transition_status(task.status, TaskStatus.CANCELLED)
        task.completed_at = accepted_at
        db.add(
            AuditEvent(
                id=f"aud-{uuid.uuid4().hex[:12]}",
                actor_type="HUMAN",
                actor_id="human-operator",
                action="TASK_CANCELLED",
                target_type="task",
                target_id=task_id,
                details={
                    "reason": reason,
                    "previous_status": previous_status,
                    "requested_at": requested_at.isoformat(),
                    "accepted_at": accepted_at.isoformat(),
                },
            )
        )
        await db.commit()
    await event_bus.publish(
        task_id, "task_cancelled", {"status": task.status, "reason": reason}
    )
    return task


async def _is_cancelled(db: AsyncSession, task_id: str) -> bool:
    if task_id in _cancel_flags:
        return True
    status_val = await db.scalar(select(Task.status).where(Task.id == task_id))
    return status_val in {TaskStatus.CANCELLING.value, TaskStatus.CANCELLED.value}


async def _record_tool(
    db: AsyncSession,
    *,
    task_id: str,
    agent_id: str,
    tool_name: str,
    input_summary: dict[str, Any],
    output_summary: dict[str, Any],
    duration_ms: int,
) -> None:
    perms = list(
        await db.scalars(select(AgentPermission).where(AgentPermission.agent_id == agent_id))
    )
    allowed_tools = [t for p in perms for t in p.allowed_tools]
    permitted = has_tool_permission(allowed_tools, tool_name)
    db.add(
        ToolExecution(
            id=f"tool-{uuid.uuid4().hex[:12]}",
            task_id=task_id,
            agent_id=agent_id,
            tool_name=tool_name,
            permitted=permitted,
            input_summary=input_summary,
            output_summary=output_summary if permitted else {"error": "Permission denied"},
            duration_ms=duration_ms,
        )
    )
    await flush_res_check(db, task_id, agent_id, tool_name, permitted)


async def flush_res_check(
    db: AsyncSession, task_id: str, agent_id: str, tool_name: str, permitted: bool
) -> None:
    await db.flush()
    if not permitted:
        await record_security_event(
            db,
            event_type="UNAUTHORIZED_TOOL_ATTEMPT",
            severity="HIGH",
            claimed_agent_id=agent_id,
            actual_agent_id=agent_id,
            task_id=task_id,
            blocked=True,
            summary=f"Blocked unauthorized tool '{tool_name}' execution by '{agent_id}'.",
            evidence={"tool_name": tool_name, "agent_id": agent_id},
        )
        raise PermissionError(f"Agent '{agent_id}' is not permitted to use tool '{tool_name}'")


async def _execute_task_safe(task_id: str) -> None:
    try:
        async with async_session_factory() as db:
            await run_collaboration_pipeline(db, task_id)
    except asyncio.CancelledError:
        async with async_session_factory() as db:
            task = await db.scalar(select(Task).where(Task.id == task_id))
            if task and TaskStatus(task.status) not in TERMINAL_STATES:
                if task.status != TaskStatus.CANCELLING.value:
                    task.status = transition_status(task.status, TaskStatus.CANCELLING)
                task.status = transition_status(task.status, TaskStatus.CANCELLED)
                task.completed_at = datetime.now(UTC)
                await db.commit()
        await event_bus.publish(task_id, "task_cancelled", {"status": "CANCELLED"})
    except Exception as exc:  # noqa: BLE001
        async with async_session_factory() as db:
            task = await db.scalar(select(Task).where(Task.id == task_id))
            if task is None:
                return
            # Never overwrite an active or completed cancellation with FAILED
            if task_id in _cancel_flags or task.status in {
                TaskStatus.CANCELLING.value,
                TaskStatus.CANCELLED.value,
            }:
                if task.status != TaskStatus.CANCELLED.value:
                    if task.status != TaskStatus.CANCELLING.value:
                        task.status = transition_status(task.status, TaskStatus.CANCELLING)
                    task.status = transition_status(task.status, TaskStatus.CANCELLED)
                    task.completed_at = datetime.now(UTC)
                    await db.commit()
                await event_bus.publish(task_id, "task_cancelled", {"status": "CANCELLED"})
                return
            if TaskStatus(task.status) not in TERMINAL_STATES:
                settings = get_settings()
                task.status = transition_status(task.status, TaskStatus.FAILED)
                task.execution_mode = f"failed:{settings.llm_provider}"
                task.failure_reason = str(exc)
                task.completed_at = datetime.now(UTC)
                await db.commit()
        await event_bus.publish(task_id, "task_failed", {"error": str(exc)})


async def run_collaboration_pipeline(db: AsyncSession, task_id: str) -> None:
    """Execute the full 3-agent autonomous discovery, execution, verification, and receipt flow."""
    task = await db.scalar(select(Task).where(Task.id == task_id))
    if task is None or await _is_cancelled(db, task_id):
        return

    # Stage 1: DISCOVERING
    task.status = transition_status(task.status, TaskStatus.DISCOVERING)
    await db.commit()
    await event_bus.publish(task_id, "status_changed", {"status": task.status})

    coord_res = await discover_agents(
        db, required_capabilities=["task_coordination"], required_role="coordinator"
    )
    if coord_res.selected is None:
        raise RuntimeError("No eligible coordinator agent available.")
    coord_id = coord_res.selected["agent_id"]

    analyst_res = await discover_agents(
        db,
        required_capabilities=["procurement_matching"],
        required_role="analyst",
        exclude_agent_ids=[coord_id],
    )
    if analyst_res.selected is None:
        raise RuntimeError("No eligible procurement analyst agent available.")
    analyst_id = analyst_res.selected["agent_id"]
    analyst_owner = analyst_res.selected["owner_id"]

    verifier_res = await discover_agents(
        db,
        required_capabilities=["independent_verification"],
        required_role="verifier",
        exclude_owner_ids=[analyst_owner],
        exclude_agent_ids=[coord_id, analyst_id],
    )
    if verifier_res.selected is None:
        raise RuntimeError("No independent verifier agent available (owner-separation enforced).")
    verifier_id = verifier_res.selected["agent_id"]

    if await _is_cancelled(db, task_id):
        return

    # Stage 2: TEAM_FORMED
    task.status = transition_status(task.status, TaskStatus.TEAM_FORMED)
    prev_summary = dict(task.discovery_summary or {})
    task.discovery_summary = {
        **({"operator_session_id": prev_summary["operator_session_id"]} if "operator_session_id" in prev_summary else {}),
        "coordinator": coord_res.selected,
        "analyst": analyst_res.selected,
        "analyst_alternatives": analyst_res.candidates,
        "analyst_rejected": analyst_res.rejected,
        "verifier": verifier_res.selected,
        "verifier_rejected": verifier_res.rejected,
    }
    for sel in (coord_res.selected, analyst_res.selected, verifier_res.selected):
        db.add(
            TaskParticipant(
                task_id=task_id,
                agent_id=sel["agent_id"],
                role=sel["role"],
                matching_score=sel["matching_score"],
                selection_reason=sel["reason"],
            )
        )
    await db.commit()
    await event_bus.publish(
        task_id,
        "team_formed",
        {"participants": [coord_id, analyst_id, verifier_id], "discovery": task.discovery_summary},
    )

    # Stage 3: RUNNING (Coordinator -> Analyst)
    task.status = transition_status(task.status, TaskStatus.RUNNING)
    await db.commit()
    await event_bus.publish(task_id, "status_changed", {"status": task.status})

    # Prompt-injection scan on untrusted input
    injection_signals = scan_untrusted_data(task.input_payload)
    if injection_signals:
        await record_security_event(
            db,
            event_type="PROMPT_INJECTION_DETECTED",
            severity="MEDIUM",
            claimed_agent_id=None,
            actual_agent_id=None,
            task_id=task_id,
            blocked=True,
            summary=f"Isolated {len(injection_signals)} untrusted instruction pattern(s) in input dataset.",
            evidence={"signals": injection_signals},
        )
        await event_bus.publish(
            task_id,
            "security_alert",
            {"type": "PROMPT_INJECTION_DETECTED", "count": len(injection_signals)},
        )

    po_list = task.input_payload.get("purchase_orders")
    inv_list = task.input_payload.get("invoices")
    po_count = len(po_list) if isinstance(po_list, list) else 0
    inv_count = len(inv_list) if isinstance(inv_list, list) else 0
    currency = str(task.input_payload.get("currency", "INR"))
    coord_llm = await generate_agent_reasoning(
        role="coordinator",
        system_prompt="You are Atlas, an autonomous task coordinator. Output a 1-sentence delegation plan naming specific audit checks.",
        user_prompt=(
            f"Task: {task.title}. Input has {po_count} PO(s) and {inv_count} invoice(s) in {currency}. "
            f"Delegate three-way matching to {analyst_id} and independent verification to {verifier_id}."
        ),
    )
    task.execution_mode = (
        "deterministic" if coord_llm.is_fallback else f"llm:{coord_llm.provider} ({coord_llm.model})"
    )

    subtask_analysis = Subtask(
        id=f"sub-{uuid.uuid4().hex[:10]}",
        task_id=task_id,
        assigned_agent_id=analyst_id,
        title="Execute procurement three-way match",
        status="RUNNING",
    )
    db.add(subtask_analysis)
    await db.flush()

    await send_signed_agent_message(
        db,
        sender_id=coord_id,
        recipient_id=analyst_id,
        task_id=task_id,
        message_type="TASK_DELEGATION",
        payload={
            "subtask_id": subtask_analysis.id,
            "dataset_hash": task.input_hash,
            "coordinator_plan": coord_llm.content,
        },
        action_reason="Coordinator delegated three-way procurement matching with AI-generated audit plan.",
    )
    await db.commit()
    await event_bus.publish(task_id, "agent_message", {"from": coord_id, "to": analyst_id})

    if await _is_cancelled(db, task_id):
        return

    # Analyst deterministic computation + LLM assessment informed by Atlas's delegation plan
    t0 = time.perf_counter()
    analyst_match = compute_three_way_match(task.input_payload)
    analyst_llm = await generate_agent_reasoning(
        role="analyst",
        system_prompt=f"You are a procurement analyst. Address the coordinator's plan strictly using exact {currency} figures.",
        user_prompt=(
            f"Coordinator plan: {coord_llm.content}\n"
            f"Deterministic tool findings: {analyst_match['discrepancy_count']} discrepancies totaling {currency} {analyst_match['total_discrepancy_amount']}."
        ),
    )
    analyst_payload: dict[str, Any] = {
        "discrepancy_count": analyst_match["discrepancy_count"],
        "total_discrepancy_amount": analyst_match["total_discrepancy_amount"],
        "discrepancies": analyst_match["discrepancies"],
        "cited_references": analyst_match["valid_source_references"],
        "summary": analyst_llm.content,
        "execution_mode": "deterministic" if analyst_llm.is_fallback else f"llm:{analyst_llm.provider}",
    }
    duration_ms = int((time.perf_counter() - t0) * 1000)
    await _record_tool(
        db,
        task_id=task_id,
        agent_id=analyst_id,
        tool_name="compute_three_way_match",
        input_summary={"input_hash": task.input_hash},
        output_summary={
            "discrepancy_count": analyst_payload["discrepancy_count"],
            "total_discrepancy_amount": analyst_payload["total_discrepancy_amount"],
        },
        duration_ms=duration_ms,
    )
    subtask_analysis.status = "COMPLETED"
    subtask_analysis.output_payload = analyst_payload
    subtask_analysis.completed_at = datetime.now(UTC)

    await send_signed_agent_message(
        db,
        sender_id=analyst_id,
        recipient_id=coord_id,
        task_id=task_id,
        message_type="ANALYSIS_SUBMISSION",
        payload=analyst_payload,
        action_reason="Analyst submitted signed three-way matching findings with source citations.",
    )
    await db.commit()
    await event_bus.publish(task_id, "agent_message", {"from": analyst_id, "to": coord_id})

    if await _is_cancelled(db, task_id):
        return

    # Stage 4: VERIFYING (Coordinator -> Sentinel)
    task.status = transition_status(task.status, TaskStatus.VERIFYING)
    await db.commit()
    await event_bus.publish(task_id, "status_changed", {"status": task.status})

    await send_signed_agent_message(
        db,
        sender_id=coord_id,
        recipient_id=verifier_id,
        task_id=task_id,
        message_type="VERIFICATION_REQUEST",
        payload={"analyst_id": analyst_id, "output_hash": sha256_hex(analyst_payload)},
        action_reason="Coordinator requested independent verification before completion or reward.",
    )

    t1 = time.perf_counter()
    verdict = verify_analyst_submission(task.input_payload, analyst_payload)
    ver_now_iso = datetime.now(UTC).isoformat()
    ver_llm = await generate_agent_reasoning(
        role="verifier",
        system_prompt=(
            f"You are {verifier_id}, the independent verifier. Write 1 concise sentence summarizing "
            "whether the analyst's summary matches your deterministic recomputation. "
            "Use ONLY the exact numbers, task ID, and verifier ID provided. Do NOT invent ticket IDs or dates."
        ),
        user_prompt=(
            f"Task ID: {task_id}. Verifier: {verifier_id}. Timestamp: {ver_now_iso}. "
            f"Deterministic check passed={verdict['passed']}. Discrepancies={verdict['expected_summary']['discrepancy_count']}, "
            f"Total={verdict['expected_summary']['total_discrepancy_amount']}. "
            f"Analyst summary: {analyst_payload['summary']}"
        ),
    )
    await _record_tool(
        db,
        task_id=task_id,
        agent_id=verifier_id,
        tool_name="verify_three_way_match",
        input_summary={"analyst_id": analyst_id},
        output_summary={"passed": verdict["passed"], "notes": verdict["notes"]},
        duration_ms=int((time.perf_counter() - t1) * 1000),
    )

    grounded_notes = f"[{verifier_id} @ {ver_now_iso}] {verdict['notes']}"
    expected_with_llm = dict(verdict["expected_summary"])
    expected_with_llm["verifier_llm_summary"] = ver_llm.content

    ver_row = VerificationResult(
        id=f"ver-{uuid.uuid4().hex[:12]}",
        task_id=task_id,
        verifier_agent_id=verifier_id,
        passed=bool(verdict["passed"]),
        method=verdict["method"],
        expected_summary=expected_with_llm,
        analyst_summary=verdict["analyst_summary"],
        discrepancies_found=verdict["discrepancies_found"],
        fabricated_references=verdict["fabricated_references"],
        notes=grounded_notes,
    )
    db.add(ver_row)
    await send_signed_agent_message(
        db,
        sender_id=verifier_id,
        recipient_id=coord_id,
        task_id=task_id,
        message_type="VERIFICATION_VERDICT",
        payload={"passed": verdict["passed"], "notes": verdict["notes"]},
        action_reason="Verifier issued signed independent verification verdict.",
    )
    await db.flush()

    # Final cancellation guard before committing completion or rewards
    if await _is_cancelled(db, task_id):
        return

    if not verdict["passed"]:
        task.status = transition_status(task.status, TaskStatus.FAILED)
        task.failure_reason = verdict["notes"]
        task.completed_at = datetime.now(UTC)
        await apply_reputation_event(
            db,
            agent_id=analyst_id,
            event_type="BAD_WORK",
            task_id=task_id,
            reason=f"Verification failed: {verdict['notes']}",
            evidence_ref=ver_row.id,
            increment_failed=True,
        )
        await db.commit()
        await event_bus.publish(task_id, "verification_failed", {"notes": verdict["notes"]})
        return

    # Stage 5: COMPLETED + Proof of Collaboration Receipt (with signed reward IDs)
    # Final cancellation guard before committing receipt, rewards, or completion
    if await _is_cancelled(db, task_id):
        return

    reserved_receipt_id = f"rcpt-{uuid.uuid4().hex[:12]}"
    output_hash = sha256_hex(analyst_payload)

    rep_ids: list[str] = []
    # Repeated-task farming guard: limit VERIFIED_WORK rewards per agent on identical input_hash
    prior_same_input_tasks = list(
        await db.scalars(
            select(Task.id).where(
                Task.input_hash == task.input_hash,
                Task.status == TaskStatus.COMPLETED.value,
                Task.id != task_id,
            )
        )
    )
    for aid in (coord_id, analyst_id, verifier_id):
        if len(prior_same_input_tasks) >= 2:
            ev = await apply_reputation_event(
                db,
                agent_id=aid,
                event_type="DUPLICATE_RECEIPT",
                task_id=task_id,
                receipt_id=reserved_receipt_id,
                reason=f"Repeated identical-input task farming limit reached for input_hash {task.input_hash[:12]}.",
                evidence_ref=reserved_receipt_id,
            )
        else:
            ev = await apply_reputation_event(
                db,
                agent_id=aid,
                event_type="VERIFIED_WORK",
                task_id=task_id,
                receipt_id=reserved_receipt_id,
                reason=f"Verified procurement collaboration on task '{task.title}'.",
                evidence_ref=reserved_receipt_id,
                increment_verified=True,
            )
        if ev is not None:
            rep_ids.append(ev.id)

    receipt = await create_collaboration_receipt(
        db,
        receipt_id=reserved_receipt_id,
        task_id=task_id,
        signing_agent_id=verifier_id,
        participating_agent_ids=[coord_id, analyst_id, verifier_id],
        input_hash=task.input_hash,
        output_hash=output_hash,
        verification_result="PASSED",
        verification_method=verdict["method"],
        reputation_event_ids=rep_ids,
    )
    await _record_collaborations(db, [coord_id, analyst_id, verifier_id], task_id)

    task.status = transition_status(task.status, TaskStatus.COMPLETED)
    task.final_output = {
        "analysis": analyst_payload,
        "verification": {"passed": True, "receipt_id": receipt.id, "notes": verdict["notes"]},
        "injection_signals_isolated": len(injection_signals),
        "llm_invocations": {
            "coordinator": coord_llm.to_evidence(),
            "analyst": analyst_llm.to_evidence(),
            "verifier": ver_llm.to_evidence(),
        },
    }
    task.completed_at = datetime.now(UTC)
    await db.commit()
    await event_bus.publish(
        task_id,
        "task_completed",
        {"status": "COMPLETED", "receipt_id": receipt.id, "reputation_events": rep_ids},
    )


async def _record_collaborations(db: AsyncSession, agent_ids: list[str], task_id: str) -> None:
    pairs = [(agent_ids[i], agent_ids[j]) for i in range(len(agent_ids)) for j in range(i + 1, len(agent_ids))]
    for a, b in pairs:
        a_id, b_id = sorted((a, b))
        rel = await db.scalar(
            select(CollaborationRelationship).where(
                CollaborationRelationship.agent_a_id == a_id,
                CollaborationRelationship.agent_b_id == b_id,
            )
        )
        if rel is None:
            db.add(
                CollaborationRelationship(
                    agent_a_id=a_id,
                    agent_b_id=b_id,
                    collaboration_count=1,
                    successful_count=1,
                    last_task_id=task_id,
                )
            )
        else:
            rel.collaboration_count += 1
            rel.successful_count += 1
            rel.last_task_id = task_id
