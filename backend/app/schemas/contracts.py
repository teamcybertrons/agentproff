"""Pydantic v2 API request and response schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class AgentCapabilityOut(BaseModel):
    capability: str
    proficiency: float


class AgentPermissionOut(BaseModel):
    scope: str
    allowed_tools: list[str]


class AgentCreateRequest(BaseModel):
    id: str | None = Field(default=None, max_length=64)
    display_name: str = Field(min_length=2, max_length=128)
    role: Literal["coordinator", "analyst", "verifier", "specialist"]
    description: str = Field(default="", max_length=500)
    owner_id: str = Field(default="owner-demo-org", max_length=64)
    capabilities: list[str] = Field(min_length=1)
    allowed_tools: list[str] = Field(default_factory=list)
    permission_scope: str = Field(default="task:procurement_read")
    availability: Literal["AVAILABLE", "BUSY", "OFFLINE"] = "AVAILABLE"


class AgentSuspendRequest(BaseModel):
    suspended: bool
    reason: str = Field(min_length=3, max_length=300)


class AgentAvailabilityRequest(BaseModel):
    availability: Literal["AVAILABLE", "BUSY", "OFFLINE"]


class AgentOut(BaseModel):
    id: str
    display_name: str
    role: str
    avatar: str
    description: str
    owner_id: str
    owner_name: str
    identity_status: str
    availability: str
    is_suspended: bool
    is_malicious_fixture: bool
    reputation_score: int
    reputation_tier: str
    verified_work_count: int
    failed_work_count: int
    current_load: int
    max_concurrent_tasks: int
    public_key_b64: str | None = None
    capabilities: list[AgentCapabilityOut]
    permissions: list[AgentPermissionOut]
    created_at: datetime
    last_activity_at: datetime


class DiscoveryRequest(BaseModel):
    required_capabilities: list[str] = Field(default_factory=lambda: ["procurement_matching"])
    required_role: str = "analyst"
    exclude_owner_ids: list[str] = Field(default_factory=list)
    task_id: str | None = None


class DiscoveryCandidateOut(BaseModel):
    agent_id: str
    display_name: str
    role: str
    owner_id: str
    selected: bool
    matching_score: float
    breakdown: dict[str, float]
    reason: str


class DiscoveryResponse(BaseModel):
    required_capabilities: list[str]
    required_role: str
    selected_agent: DiscoveryCandidateOut | None
    candidates: list[DiscoveryCandidateOut]
    rejected_candidates: list[DiscoveryCandidateOut]


class TaskCreateRequest(BaseModel):
    title: str = Field(default="Procurement Three-Way Match Audit", min_length=3, max_length=256)
    description: str = Field(
        default="Verify purchase orders, delivery receipts, and invoices for discrepancies.",
        min_length=5,
        max_length=2000,
    )
    dataset_name: str = Field(default="discrepancy_dataset.json")
    custom_input: dict[str, Any] | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)


class TaskCancelRequest(BaseModel):
    reason: str = Field(default="Cancelled by human operator", min_length=2, max_length=300)


class TaskParticipantOut(BaseModel):
    agent_id: str
    display_name: str
    role: str
    matching_score: float
    selection_reason: str


class AgentMessageOut(BaseModel):
    id: str
    sender_id: str
    recipient_id: str
    message_type: str
    payload: dict[str, Any]
    payload_hash: str
    signature_valid: bool
    action_reason: str
    timestamp: datetime


class ToolExecutionOut(BaseModel):
    id: str
    agent_id: str
    tool_name: str
    permitted: bool
    input_summary: dict[str, Any]
    output_summary: dict[str, Any]
    duration_ms: int
    created_at: datetime


class VerificationResultOut(BaseModel):
    id: str
    task_id: str
    verifier_agent_id: str
    passed: bool
    method: str
    expected_summary: dict[str, Any]
    analyst_summary: dict[str, Any]
    discrepancies_found: list[dict[str, Any]]
    fabricated_references: list[str]
    notes: str
    created_at: datetime


class TaskOut(BaseModel):
    id: str
    title: str
    description: str
    task_type: str
    status: str
    dataset_name: str
    input_payload: dict[str, Any]
    input_hash: str
    discovery_summary: dict[str, Any]
    final_output: dict[str, Any] | None
    execution_mode: str
    failure_reason: str | None
    cancellation_reason: str | None
    is_attack_simulation: bool
    participants: list[TaskParticipantOut]
    messages: list[AgentMessageOut] = Field(default_factory=list)
    tool_executions: list[ToolExecutionOut] = Field(default_factory=list)
    verification: VerificationResultOut | None = None
    receipt_id: str | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class ReceiptVerifyResponse(BaseModel):
    receipt_id: str
    valid: bool
    signature_valid: bool
    payload_hash_valid: bool
    tamper_detected: bool
    reason: str
    receipt: dict[str, Any]


class ReputationEventOut(BaseModel):
    id: str
    agent_id: str
    task_id: str | None
    receipt_id: str | None
    event_type: str
    delta: int
    score_before: int
    score_after: int
    reason: str
    evidence_ref: str
    created_at: datetime


class TrustDNAOut(BaseModel):
    agent_id: str
    sufficient_evidence: bool
    metrics: dict[str, Any]
    events_count: int


class SecurityEventOut(BaseModel):
    id: str
    event_type: str
    severity: str
    claimed_agent_id: str | None
    actual_agent_id: str | None
    task_id: str | None
    blocked: bool
    summary: str
    evidence: dict[str, Any]
    created_at: datetime


class AttackResultOut(BaseModel):
    attack_type: Literal["impersonation", "fake_reviews", "bad_work"]
    attempted: str
    network_response: str
    attack_succeeded: bool
    reputation_before: dict[str, int]
    reputation_after: dict[str, int]
    accepted_attempts: int = 0
    rejected_attempts: int = 0
    evidence: dict[str, Any]
    limitations: list[str]
