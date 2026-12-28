export interface AgentCapability {
  capability: string;
  proficiency: number;
}

export interface AgentPermission {
  scope: string;
  allowed_tools: string[];
}

export interface Agent {
  id: string;
  display_name: string;
  role: string;
  avatar: string;
  description: string;
  owner_id: string;
  owner_name: string;
  identity_status: string;
  availability: string;
  is_suspended: boolean;
  is_malicious_fixture: boolean;
  reputation_score: number;
  reputation_tier: string;
  verified_work_count: number;
  failed_work_count: number;
  current_load: number;
  max_concurrent_tasks: number;
  public_key_b64: string | null;
  capabilities: AgentCapability[];
  permissions: AgentPermission[];
  created_at: string;
  last_activity_at: string;
}

export interface ReputationEvent {
  id: string;
  task_id: string | null;
  receipt_id: string | null;
  event_type: string;
  delta: number;
  score_before: number;
  score_after: number;
  reason: string;
  evidence_ref: string;
  created_at: string;
}

export interface TrustDNA {
  agent_id: string;
  sufficient_evidence: boolean;
  events_count: number;
  metrics: {
    work_accuracy: number | null;
    verified_collaborations: number;
    security_compliance: number | null;
    task_reliability: number | null;
    evidence_quality: number | null;
    reputation_tier?: string;
    note?: string;
  };
}

export interface TaskParticipant {
  agent_id: string;
  display_name: string;
  role: string;
  matching_score: number;
  selection_reason: string;
}

export interface AgentMessage {
  id: string;
  sender_id: string;
  recipient_id: string;
  message_type: string;
  payload: Record<string, unknown>;
  payload_hash: string;
  signature_valid: boolean;
  action_reason: string;
  timestamp: string;
}

export interface ToolExecution {
  id: string;
  agent_id: string;
  tool_name: string;
  permitted: boolean;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  duration_ms: number;
  created_at: string;
}

export interface VerificationResult {
  id: string;
  task_id: string;
  verifier_agent_id: string;
  passed: boolean;
  method: string;
  expected_summary: Record<string, unknown>;
  analyst_summary: Record<string, unknown>;
  discrepancies_found: Array<Record<string, unknown>>;
  fabricated_references: string[];
  notes: string;
  created_at: string;
}

export interface Task {
  id: string;
  title: string;
  description: string;
  task_type: string;
  status: string;
  dataset_name: string;
  input_payload: Record<string, unknown>;
  input_hash: string;
  discovery_summary: Record<string, unknown>;
  final_output: Record<string, unknown> | null;
  execution_mode: string;
  failure_reason: string | null;
  cancellation_reason: string | null;
  is_attack_simulation: boolean;
  participants: TaskParticipant[];
  messages: AgentMessage[];
  tool_executions: ToolExecution[];
  verification: VerificationResult | null;
  receipt_id: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface FeedItem {
  id: string;
  kind: "TASK" | "REPUTATION" | "SECURITY";
  title: string;
  summary: string;
  ref_id: string;
  timestamp: string;
}

export interface SecurityEvent {
  id: string;
  event_type: string;
  severity: string;
  claimed_agent_id: string | null;
  actual_agent_id: string | null;
  task_id: string | null;
  blocked: boolean;
  summary: string;
  evidence: Record<string, unknown>;
  is_attack_fixture: boolean;
  created_at: string;
}

export interface AttackResult {
  attack_type: "impersonation" | "fake_reviews" | "bad_work";
  attempted: string;
  network_response: string;
  attack_succeeded: boolean;
  reputation_before: Record<string, number>;
  reputation_after: Record<string, number>;
  accepted_attempts: number;
  rejected_attempts: number;
  evidence: Record<string, unknown>;
  limitations: string[];
}

export interface ReceiptVerifyResult {
  receipt_id: string;
  valid: boolean;
  signature_valid: boolean;
  payload_hash_valid: boolean;
  tamper_detected: boolean;
  reason: string;
  receipt: Record<string, unknown>;
}

export interface NetworkGraph {
  nodes: Array<{
    id: string;
    display_name: string;
    role: string;
    reputation_score: number;
    availability: string;
    is_suspended: boolean;
    verified_work_count: number;
  }>;
  edges: Array<{
    id: string;
    source: string;
    target: string;
    collaboration_count: number;
    successful_count: number;
    last_task_id: string;
  }>;
}
