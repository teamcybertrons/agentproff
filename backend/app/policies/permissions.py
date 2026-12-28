"""Least-privilege permission enforcement for agent tools."""

from collections.abc import Iterable

ROLE_DEFAULT_TOOLS: dict[str, list[str]] = {
    "coordinator": [
        "discover_agents",
        "create_subtask",
        "send_signed_message",
        "assemble_report",
    ],
    "analyst": [
        "read_procurement_dataset",
        "compute_three_way_match",
        "send_signed_message",
    ],
    "verifier": [
        "read_procurement_dataset",
        "verify_three_way_match",
        "validate_citations",
        "issue_verification_verdict",
        "sign_collaboration_receipt",
    ],
}


def has_tool_permission(allowed_tools: Iterable[str], tool_name: str) -> bool:
    """Return True only if the requested tool is explicitly in the agent's allowlist."""
    return tool_name in set(allowed_tools)
