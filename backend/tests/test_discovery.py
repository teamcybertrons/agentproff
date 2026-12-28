"""Capability-based automatic agent discovery tests."""

import pytest
from sqlalchemy import select

from app.discovery.service import discover_agents
from app.models.entities import Agent


@pytest.mark.asyncio
async def test_discovery_selects_highest_ranked_analyst(db_session):
    res = await discover_agents(
        db_session,
        required_capabilities=["procurement_matching"],
        required_role="analyst",
    )
    assert res.selected is not None
    assert res.selected["agent_id"] == "agent-nova"
    assert len(res.candidates) >= 2


@pytest.mark.asyncio
async def test_discovery_excludes_missing_capability(db_session):
    res = await discover_agents(
        db_session,
        required_capabilities=["nonexistent_quantum_audit"],
        required_role="analyst",
    )
    assert res.selected is None
    assert any("missing capabilities" in r["reason"] for r in res.rejected)


@pytest.mark.asyncio
async def test_discovery_excludes_suspended_agent(db_session):
    nova = await db_session.scalar(select(Agent).where(Agent.id == "agent-nova"))
    nova.is_suspended = True
    await db_session.flush()

    res = await discover_agents(
        db_session,
        required_capabilities=["procurement_matching"],
        required_role="analyst",
    )
    assert res.selected is not None
    assert res.selected["agent_id"] == "agent-orion"


@pytest.mark.asyncio
async def test_discovery_excludes_unavailable_agent(db_session):
    nova = await db_session.scalar(select(Agent).where(Agent.id == "agent-nova"))
    orion = await db_session.scalar(select(Agent).where(Agent.id == "agent-orion"))
    nova.availability = "OFFLINE"
    orion.availability = "BUSY"
    await db_session.flush()

    res = await discover_agents(
        db_session,
        required_capabilities=["procurement_matching"],
        required_role="analyst",
    )
    assert res.selected is None
    assert len(res.rejected) >= 2


@pytest.mark.asyncio
async def test_discovery_excludes_capacity_full_agent(db_session):
    nova = await db_session.scalar(select(Agent).where(Agent.id == "agent-nova"))
    nova.current_load = nova.max_concurrent_tasks
    await db_session.flush()

    res = await discover_agents(
        db_session,
        required_capabilities=["procurement_matching"],
        required_role="analyst",
    )
    assert res.selected is not None
    assert res.selected["agent_id"] == "agent-orion"


@pytest.mark.asyncio
async def test_discovery_enforces_owner_separation_for_verifier(db_session):
    res_ver = await discover_agents(
        db_session,
        required_capabilities=["independent_verification"],
        required_role="verifier",
        exclude_owner_ids=["owner-sentinel-trust"],
    )
    assert res_ver.selected is None
    assert any("conflict of interest" in r["reason"] for r in res_ver.rejected)


@pytest.mark.asyncio
async def test_registering_new_specialist_and_changing_reputation_changes_selection(
    client, db_session
):
    resp = await client.post(
        "/api/agents",
        json={
            "id": "agent-super-analyst",
            "display_name": "Super Analyst",
            "role": "analyst",
            "description": "High reputation test analyst",
            "owner_id": "owner-super",
            "capabilities": ["procurement_matching", "document_extraction"],
        },
    )
    assert resp.status_code == 201

    # Boost new specialist's reputation above Nova
    super_ag = await db_session.scalar(select(Agent).where(Agent.id == "agent-super-analyst"))
    super_ag.reputation_score = 95
    super_ag.verified_work_count = 5
    await db_session.commit()

    disc = await client.post(
        "/api/discovery",
        json={"required_capabilities": ["procurement_matching"], "required_role": "analyst"},
    )
    assert disc.status_code == 200
    assert disc.json()["selected_agent"]["agent_id"] == "agent-super-analyst"

    # Suspend Super Analyst -> falls back to Nova
    susp = await client.post(
        "/api/agents/agent-super-analyst/suspend",
        json={"suspended": True, "reason": "Audit rotation"},
    )
    assert susp.status_code == 200
    disc2 = await client.post(
        "/api/discovery",
        json={"required_capabilities": ["procurement_matching"], "required_role": "analyst"},
    )
    assert disc2.json()["selected_agent"]["agent_id"] == "agent-nova"
