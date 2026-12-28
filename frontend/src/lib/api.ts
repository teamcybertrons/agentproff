import type {
  Agent,
  AttackResult,
  FeedItem,
  NetworkGraph,
  ReceiptVerifyResult,
  ReputationEvent,
  SecurityEvent,
  Task,
  TrustDNA,
} from "@/types/api";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  (process.env.NODE_ENV === "production" ? "" : "http://127.0.0.1:8000");

function getOperatorSession(): string {
  if (typeof window === "undefined") return "ssr";
  try {
    let sid = sessionStorage.getItem("agentproof-operator-session");
    if (!sid) {
      sid = `op-${crypto.randomUUID().slice(0, 12)}`;
      sessionStorage.setItem("agentproof-operator-session", sid);
    }
    return sid;
  } catch {
    return "browser-default";
  }
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Operator-Session": getOperatorSession(),
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    apiFetch<{ status: string; llm_provider: string; llm_model: string }>("/health"),
  listAgents: (params?: {
    search?: string;
    capability?: string;
    availability?: string;
    min_reputation?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.capability) sp.set("capability", params.capability);
    if (params?.availability) sp.set("availability", params.availability);
    if (params?.min_reputation !== undefined)
      sp.set("min_reputation", String(params.min_reputation));
    const q = sp.toString();
    return apiFetch<Agent[]>(`/api/agents${q ? `?${q}` : ""}`);
  },
  registerAgent: (body: {
    display_name: string;
    role: string;
    description: string;
    owner_id: string;
    capabilities: string[];
  }) =>
    apiFetch<Agent>("/api/agents", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getAgent: (id: string) => apiFetch<Agent>(`/api/agents/${id}`),
  getAgentReputation: (id: string) =>
    apiFetch<{
      agent_id: string;
      reputation_score: number;
      tier: string;
      trust_dna: TrustDNA;
      events: ReputationEvent[];
    }>(`/api/agents/${id}/reputation`),
  suspendAgent: (id: string, suspended: boolean, reason: string) =>
    apiFetch<{ agent_id: string; is_suspended: boolean; identity_status: string }>(
      `/api/agents/${id}/suspend`,
      {
        method: "POST",
        body: JSON.stringify({ suspended, reason }),
      }
    ),
  setAvailability: (id: string, availability: "AVAILABLE" | "BUSY" | "OFFLINE") =>
    apiFetch<{ agent_id: string; availability: string }>(
      `/api/agents/${id}/availability`,
      {
        method: "POST",
        body: JSON.stringify({ availability }),
      }
    ),
  listTasks: () => apiFetch<Task[]>("/api/tasks"),
  getTask: (id: string) => apiFetch<Task>(`/api/tasks/${id}`),
  createTask: (body: {
    title: string;
    description: string;
    dataset_name: string;
    custom_input?: Record<string, unknown>;
  }) =>
    apiFetch<Task>("/api/tasks", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  cancelTask: (id: string, reason: string) =>
    apiFetch<Task>(`/api/tasks/${id}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  getReceipt: (id: string) =>
    apiFetch<Record<string, unknown>>(`/api/receipts/${id}`),
  verifyReceipt: (id: string, tampered_payload?: Record<string, unknown>) =>
    apiFetch<ReceiptVerifyResult>(`/api/receipts/${id}/verify`, {
      method: "POST",
      body: JSON.stringify(tampered_payload ? { tampered_payload } : {}),
    }),
  getFeed: () => apiFetch<FeedItem[]>("/api/feed"),
  getNetwork: () => apiFetch<NetworkGraph>("/api/network"),
  getSecurityEvents: () => apiFetch<SecurityEvent[]>("/api/security/events"),
  runAttack: (type: "impersonation" | "fake-reviews" | "bad-work") =>
    apiFetch<AttackResult>(`/api/security/attacks/${type}`, { method: "POST" }),
  resetAttacks: () =>
    apiFetch<{ reset_agents: number }>("/api/security/attacks/reset", {
      method: "POST",
    }),
};
