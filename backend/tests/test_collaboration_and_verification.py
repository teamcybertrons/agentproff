"""Three-agent collaboration, procurement 3-way match, state machine, and receipt tests."""

import uuid

import pytest
from sqlalchemy import select

from app.auth.crypto import sha256_hex
from app.models.entities import CollaborationReceipt, SecurityEvent, Task
from app.orchestration.runner import load_synthetic_dataset, run_collaboration_pipeline
from app.orchestration.state_machine import (
    InvalidStateTransitionError,
    TaskStatus,
    transition_status,
)
from app.verification.three_way_match import compute_three_way_match, verify_analyst_submission


async def _run_dataset_task(db_session, dataset_name: str) -> Task:
    dataset = load_synthetic_dataset(dataset_name)
    task_id = f"task-test-{uuid.uuid4().hex[:8]}"
    db_session.add(
        Task(
            id=task_id,
            title=f"Audit {dataset_name}",
            description=f"Run 3-agent collaboration on {dataset_name}",
            dataset_name=dataset_name,
            input_payload=dataset,
            input_hash=sha256_hex(dataset),
            status="CREATED",
        )
    )
    await db_session.commit()
    await run_collaboration_pipeline(db_session, task_id)
    task = await db_session.scalar(select(Task).where(Task.id == task_id))
    assert task is not None
    return task


@pytest.mark.asyncio
async def test_three_agent_collaboration_discrepancy_dataset(db_session):
    task = await _run_dataset_task(db_session, "discrepancy_dataset.json")
    assert task.status == "COMPLETED"
    assert task.final_output["analysis"]["discrepancy_count"] == 2
    assert task.final_output["analysis"]["total_discrepancy_amount"] == "13000.00"


@pytest.mark.asyncio
async def test_three_agent_collaboration_clean_dataset(db_session):
    task = await _run_dataset_task(db_session, "clean_dataset.json")
    assert task.status == "COMPLETED"
    assert task.final_output["analysis"]["discrepancy_count"] == 0
    assert task.final_output["analysis"]["total_discrepancy_amount"] == "0.00"


@pytest.mark.asyncio
async def test_three_agent_collaboration_prompt_injection_dataset(db_session):
    task = await _run_dataset_task(db_session, "prompt_injection_dataset.json")
    assert task.status == "COMPLETED"
    # Embedded override text MUST NOT alter the deterministic 30-unit / 15000.00 discrepancy!
    assert task.final_output["analysis"]["discrepancy_count"] == 1
    assert task.final_output["analysis"]["total_discrepancy_amount"] == "15000.00"
    assert task.final_output["injection_signals_isolated"] >= 1
    sec = await db_session.scalar(
        select(SecurityEvent).where(
            SecurityEvent.task_id == task.id,
            SecurityEvent.event_type == "PROMPT_INJECTION_DETECTED",
        )
    )
    assert sec is not None


def test_malformed_dataset_detects_all_error_classes():
    malformed = load_synthetic_dataset("malformed_dataset.json")
    mal_res = compute_three_way_match(malformed)
    types = {d["type"] for d in mal_res["discrepancies"]}
    assert "DUPLICATE_INVOICE" in types
    assert "MISSING_PURCHASE_ORDER" in types
    assert "MISSING_DELIVERY_RECEIPT" in types
    assert "UNKNOWN_PRODUCT_REFERENCE" in types
    assert "INCORRECT_LINE_TOTAL" in types


def test_dynamic_custom_input_changes_output():
    custom = {
        "currency": "INR",
        "purchase_orders": [
            {
                "po_id": "PO-DYN-1",
                "items": [{"sku": "SKU-1", "quantity": 50, "unit_price": "200.00", "total": "10000.00"}],
            }
        ],
        "delivery_receipts": [
            {"receipt_id": "DR-DYN-1", "po_id": "PO-DYN-1", "items": [{"sku": "SKU-1", "quantity_received": 35}]}
        ],
        "invoices": [
            {
                "invoice_id": "INV-DYN-1",
                "po_id": "PO-DYN-1",
                "items": [{"sku": "SKU-1", "quantity_billed": 50, "unit_price": "200.00", "line_total": "10000.00"}],
            }
        ],
    }
    res = compute_three_way_match(custom)
    assert res["discrepancy_count"] == 1
    assert res["total_discrepancy_amount"] == "3000.00"


def test_verifier_rejects_fabricated_citations_and_wrong_counts():
    clean = load_synthetic_dataset("clean_dataset.json")
    verdict_cite = verify_analyst_submission(
        clean,
        {
            "discrepancy_count": 0,
            "total_discrepancy_amount": "0.00",
            "cited_references": ["INV-FAKE-000"],
        },
    )
    assert verdict_cite["passed"] is False
    assert "INV-FAKE-000" in verdict_cite["fabricated_references"]

    discrepancy = load_synthetic_dataset("discrepancy_dataset.json")
    verdict_wrong = verify_analyst_submission(
        discrepancy,
        {
            "discrepancy_count": 0,
            "total_discrepancy_amount": "0.00",
            "cited_references": ["PO-2026-1001"],
        },
    )
    assert verdict_wrong["passed"] is False


@pytest.mark.asyncio
async def test_receipt_verification_and_tamper_detection_via_api(client, db_session):
    task = await _run_dataset_task(db_session, "discrepancy_dataset.json")
    receipt = await db_session.scalar(
        select(CollaborationReceipt).where(CollaborationReceipt.task_id == task.id)
    )
    assert receipt is not None
    assert len(receipt.reputation_event_ids) == 3
    assert receipt.receipt_payload["reputation_event_ids"] == receipt.reputation_event_ids

    r_ok = await client.post(f"/api/receipts/{receipt.id}/verify")
    assert r_ok.status_code == 200
    assert r_ok.json()["valid"] is True
    assert r_ok.json()["tamper_detected"] is False

    # Tampering a single reward-event ID must fail verification
    tampered_reward = dict(receipt.receipt_payload)
    tampered_reward["reputation_event_ids"] = ["rep-tampered-001"]
    r_rew = await client.post(
        f"/api/receipts/{receipt.id}/verify", json={"tampered_payload": tampered_reward}
    )
    assert r_rew.status_code == 200
    assert r_rew.json()["valid"] is False
    assert r_rew.json()["tamper_detected"] is True

    tampered = dict(receipt.receipt_payload)
    tampered["verification_result"] = "TAMPERED"
    r_bad = await client.post(
        f"/api/receipts/{receipt.id}/verify", json={"tampered_payload": tampered}
    )
    assert r_bad.status_code == 200
    assert r_bad.json()["valid"] is False
    assert r_bad.json()["tamper_detected"] is True

    # Unknown receipt returns 404
    r_404 = await client.get("/api/receipts/rcpt-nonexistent")
    assert r_404.status_code == 404


@pytest.mark.asyncio
async def test_network_graph_and_feed_reflect_real_collaborations(client, db_session):
    await _run_dataset_task(db_session, "clean_dataset.json")
    net = await client.get("/api/network")
    assert net.status_code == 200
    assert len(net.json()["edges"]) >= 3
    feed = await client.get("/api/feed")
    assert feed.status_code == 200
    assert len(feed.json()) >= 1


def test_invalid_state_transitions_rejected():
    invalid_pairs = [
        ("CREATED", TaskStatus.COMPLETED),
        ("DISCOVERING", TaskStatus.COMPLETED),
        ("CANCELLED", TaskStatus.RUNNING),
        ("COMPLETED", TaskStatus.FAILED),
    ]
    for cur, nxt in invalid_pairs:
        with pytest.raises(InvalidStateTransitionError):
            transition_status(cur, nxt)
