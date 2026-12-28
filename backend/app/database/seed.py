"""Deterministic synthetic seed data for AgentProof (no fake completed tasks)."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.crypto import generate_ed25519_keypair
from app.models.entities import (
    Agent,
    AgentCapability,
    AgentPermission,
    AgentPrivateKey,
    AgentPublicKey,
    Owner,
)
from app.policies.permissions import ROLE_DEFAULT_TOOLS


async def seed_initial_network(db: AsyncSession) -> None:
    """Seed synthetic owners and initial verified agents if database is empty."""
    existing = await db.scalar(select(Agent.id).limit(1))
    if existing is not None:
        return

    owners = [
        Owner(
            id="owner-atlas-labs",
            name="Atlas Orchestration Labs (Synthetic)",
            organization="AgentProof Core",
            contact_email="atlas-ops@synthetic.local",
        ),
        Owner(
            id="owner-nova-analytics",
            name="Nova FinOps Group (Synthetic)",
            organization="FinOps Guild",
            contact_email="nova-ops@synthetic.local",
        ),
        Owner(
            id="owner-orion-audit",
            name="Orion Audit Collective (Synthetic)",
            organization="Audit Collective",
            contact_email="orion-ops@synthetic.local",
        ),
        Owner(
            id="owner-sentinel-trust",
            name="Sentinel Independent Trust (Synthetic)",
            organization="Independent Trust Lab",
            contact_email="sentinel-ops@synthetic.local",
        ),
    ]
    db.add_all(owners)
    await db.flush()

    seeded_agents: list[dict[str, Any]] = [
        {
            "id": "agent-atlas",
            "display_name": "Atlas",
            "role": "coordinator",
            "avatar": "AT",
            "description": "Autonomous task coordinator that decomposes procurement audits, discovers verified partners, and assembles evidence-backed reports.",
            "owner_id": "owner-atlas-labs",
            "reputation_score": 55,
            "capabilities": [("task_coordination", 1.0), ("partner_discovery", 0.95)],
            "scope": "task:coordinate",
        },
        {
            "id": "agent-nova",
            "display_name": "Nova",
            "role": "analyst",
            "avatar": "NV",
            "description": "Specialist procurement analyst performing three-way matching across purchase orders, delivery receipts, and invoices.",
            "owner_id": "owner-nova-analytics",
            "reputation_score": 54,
            "capabilities": [("procurement_matching", 0.98), ("document_extraction", 0.95)],
            "scope": "task:procurement_read",
        },
        {
            "id": "agent-orion",
            "display_name": "Orion",
            "role": "analyst",
            "avatar": "OR",
            "description": "Secondary procurement analyst available for capability-based discovery comparison and load balancing.",
            "owner_id": "owner-orion-audit",
            "reputation_score": 50,
            "capabilities": [("procurement_matching", 0.88), ("document_extraction", 0.85)],
            "scope": "task:procurement_read",
        },
        {
            "id": "agent-sentinel",
            "display_name": "Sentinel",
            "role": "verifier",
            "avatar": "SN",
            "description": "Independent cryptographic and deterministic verifier that recomputes calculations, checks citations, and signs Proof of Collaboration receipts.",
            "owner_id": "owner-sentinel-trust",
            "reputation_score": 56,
            "capabilities": [("independent_verification", 1.0), ("receipt_signing", 0.98)],
            "scope": "task:verify_and_sign",
        },
    ]

    for spec in seeded_agents:
        agent = Agent(
            id=spec["id"],
            display_name=spec["display_name"],
            role=spec["role"],
            avatar=spec["avatar"],
            description=spec["description"],
            owner_id=spec["owner_id"],
            reputation_score=spec["reputation_score"],
            identity_status="VERIFIED",
            availability="AVAILABLE",
        )
        db.add(agent)
        for cap, prof in spec["capabilities"]:
            db.add(AgentCapability(agent_id=spec["id"], capability=cap, proficiency=prof))
        db.add(
            AgentPermission(
                agent_id=spec["id"],
                scope=spec["scope"],
                allowed_tools=ROLE_DEFAULT_TOOLS[spec["role"]],
            )
        )
        pub_b64, priv_b64 = generate_ed25519_keypair()
        key_id = f"key-{uuid.uuid4().hex[:10]}"
        db.add(AgentPublicKey(id=key_id, agent_id=spec["id"], public_key_b64=pub_b64))
        await db.flush()
        db.add(AgentPrivateKey(key_id=key_id, agent_id=spec["id"], private_key_b64=priv_b64))

    await db.commit()
