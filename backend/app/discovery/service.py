"""Capability-based automatic agent discovery and ranking engine."""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import Agent

# Configurable engineering default weights (sum = 1.0)
DISCOVERY_WEIGHTS = {
    "capability": 0.40,
    "reputation": 0.30,
    "reliability": 0.20,
    "capacity": 0.10,
}


@dataclass
class DiscoveryResult:
    selected: dict[str, Any] | None
    candidates: list[dict[str, Any]]
    rejected: list[dict[str, Any]]


async def discover_agents(
    db: AsyncSession,
    *,
    required_capabilities: list[str],
    required_role: str,
    required_permissions: list[str] | None = None,
    exclude_owner_ids: list[str] | None = None,
    exclude_agent_ids: list[str] | None = None,
    include_malicious_fixtures: bool = False,
) -> DiscoveryResult:
    """Filter eligible agents and rank them using transparent weighted scoring."""
    exclude_owners = set(exclude_owner_ids or [])
    exclude_agents = set(exclude_agent_ids or [])
    req_caps = set(required_capabilities)
    req_perms = set(required_permissions or [])

    agents = list(
        await db.scalars(
            select(Agent)
            .options(
                selectinload(Agent.capabilities),
                selectinload(Agent.permissions),
                selectinload(Agent.public_keys),
            )
            .order_by(Agent.id)
        )
    )

    eligible: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for agent in agents:
        if agent.id in exclude_agents:
            rejected.append(
                _candidate_dict(agent, False, 0.0, {}, "Excluded: already assigned to another role")
            )
            continue
        if agent.is_malicious_fixture and not include_malicious_fixtures:
            rejected.append(
                _candidate_dict(agent, False, 0.0, {}, "Excluded: isolated attack-fixture agent")
            )
            continue
        if agent.role != required_role:
            continue
        if agent.is_suspended or agent.identity_status != "VERIFIED":
            rejected.append(
                _candidate_dict(
                    agent,
                    False,
                    0.0,
                    {},
                    f"Rejected: identity_status={agent.identity_status}, suspended={agent.is_suspended}",
                )
            )
            continue
        if not any(k.is_active for k in agent.public_keys):
            rejected.append(_candidate_dict(agent, False, 0.0, {}, "Rejected: no active signing key"))
            continue
        if agent.availability != "AVAILABLE" or agent.current_load >= agent.max_concurrent_tasks:
            rejected.append(
                _candidate_dict(
                    agent,
                    False,
                    0.0,
                    {},
                    f"Rejected: availability={agent.availability}, load={agent.current_load}/{agent.max_concurrent_tasks}",
                )
            )
            continue
        if agent.owner_id in exclude_owners:
            rejected.append(
                _candidate_dict(
                    agent,
                    False,
                    0.0,
                    {},
                    f"Rejected: conflict of interest (owner '{agent.owner_id}' already represented)",
                )
            )
            continue

        agent_caps = {c.capability: c.proficiency for c in agent.capabilities}
        if not req_caps.issubset(agent_caps.keys()):
            missing = sorted(req_caps - set(agent_caps.keys()))
            rejected.append(
                _candidate_dict(agent, False, 0.0, {}, f"Rejected: missing capabilities {missing}")
            )
            continue

        agent_scopes = {p.scope for p in agent.permissions}
        if req_perms and not req_perms.issubset(agent_scopes):
            missing_p = sorted(req_perms - agent_scopes)
            rejected.append(
                _candidate_dict(agent, False, 0.0, {}, f"Rejected: missing permissions {missing_p}")
            )
            continue

        # Compute transparent weighted score
        cap_score = sum(agent_caps[c] for c in req_caps) / max(1, len(req_caps))
        rep_score = agent.reputation_score / 100.0
        total_work = agent.verified_work_count + agent.failed_work_count
        reliability_score = (
            agent.verified_work_count / total_work if total_work > 0 else 0.5
        )
        capacity_score = max(
            0.0, (agent.max_concurrent_tasks - agent.current_load) / max(1, agent.max_concurrent_tasks)
        )

        total_score = round(
            (DISCOVERY_WEIGHTS["capability"] * cap_score)
            + (DISCOVERY_WEIGHTS["reputation"] * rep_score)
            + (DISCOVERY_WEIGHTS["reliability"] * reliability_score)
            + (DISCOVERY_WEIGHTS["capacity"] * capacity_score),
            4,
        )
        breakdown = {
            "capability": round(cap_score, 3),
            "reputation": round(rep_score, 3),
            "reliability": round(reliability_score, 3),
            "capacity": round(capacity_score, 3),
        }
        eligible.append(
            _candidate_dict(
                agent,
                False,
                total_score,
                breakdown,
                f"Eligible: score={total_score:.4f} (cap={cap_score:.2f}, rep={rep_score:.2f}, rel={reliability_score:.2f})",
            )
        )

    eligible.sort(key=lambda item: (-item["matching_score"], item["agent_id"]))
    selected = None
    if eligible:
        eligible[0]["selected"] = True
        eligible[0]["reason"] = f"Selected top-ranked {required_role}: {eligible[0]['reason']}"
        selected = eligible[0]

    return DiscoveryResult(selected=selected, candidates=eligible, rejected=rejected)


def _candidate_dict(
    agent: Agent,
    selected: bool,
    score: float,
    breakdown: dict[str, float],
    reason: str,
) -> dict[str, Any]:
    return {
        "agent_id": agent.id,
        "display_name": agent.display_name,
        "role": agent.role,
        "owner_id": agent.owner_id,
        "selected": selected,
        "matching_score": score,
        "breakdown": breakdown,
        "reason": reason,
    }
