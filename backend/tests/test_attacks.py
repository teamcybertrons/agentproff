"""Security Arena automated tests for all three mandatory attacks."""

import pytest


@pytest.mark.asyncio
async def test_attack_impersonation_blocked_and_victim_unharmed(client):
    r1 = await client.post("/api/security/attacks/impersonation")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["attack_succeeded"] is False
    assert d1["reputation_after"]["agent-nova"] == d1["reputation_before"]["agent-nova"]
    assert d1["reputation_after"]["agent-mallory-impersonator"] == d1["reputation_before"]["agent-mallory-impersonator"] - 25


@pytest.mark.asyncio
async def test_attack_fake_reviews_rejected(client):
    r2 = await client.post("/api/security/attacks/fake-reviews")
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["attack_succeeded"] is False
    assert d2["accepted_attempts"] == 0
    assert d2["rejected_attempts"] == 4
    assert d2["reputation_after"]["agent-sybil-target"] == d2["reputation_before"]["agent-sybil-target"]
    assert all("validation_reason" in att for att in d2["evidence"]["attempts"])


@pytest.mark.asyncio
async def test_attack_bad_work_rejected_by_verifier(client):
    r3 = await client.post("/api/security/attacks/bad-work")
    assert r3.status_code == 200
    d3 = r3.json()
    assert d3["attack_succeeded"] is False
    assert d3["reputation_after"]["agent-bad-analyst"] == d3["reputation_before"]["agent-bad-analyst"] - 10
    assert "INV-FABRICATED-9999" in d3["evidence"]["fabricated_references"]


@pytest.mark.asyncio
async def test_security_events_and_reset_preserves_normal_tasks(client):
    # Create a normal task first
    t_resp = await client.post(
        "/api/tasks",
        json={"title": "Normal Audit", "description": "Keep after reset", "dataset_name": "clean_dataset.json"},
    )
    assert t_resp.status_code == 201
    normal_id = t_resp.json()["id"]

    await client.post("/api/security/attacks/impersonation")
    sec_resp = await client.get("/api/security/events")
    assert sec_resp.status_code == 200
    assert len(sec_resp.json()) >= 1

    r_reset = await client.post("/api/security/attacks/reset")
    assert r_reset.status_code == 200
    assert r_reset.json()["reset_agents"] >= 1

    # Normal task still exists
    check_norm = await client.get(f"/api/tasks/{normal_id}")
    assert check_norm.status_code == 200
