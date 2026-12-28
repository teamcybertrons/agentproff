const LABEL_MAP: Record<string, string> = {
  TASK: "Collaboration",
  REPUTATION: "Reputation",
  SECURITY: "Security",
  BAD_WORK_REJECTED: "Bad Work Blocked",
  FAKE_REVIEW_BLOCKED: "Fake Review Blocked",
  INVALID_SIGNATURE: "Invalid Signature",
  IMPERSONATION_ATTEMPT: "Impersonation",
  FAKE_REVIEW_ATTEMPT: "Fake Review",
  BAD_WORK: "Bad Work",
  VERIFIED_WORK: "Verified Work",
  DUPLICATE_RECEIPT: "Duplicate Limit",
  PROMPT_INJECTION_DETECTED: "Prompt Injection Isolated",
  UNAUTHORIZED_TOOL_ATTEMPT: "Unauthorized Tool Blocked",
  TASK_DELEGATION: "Task Delegation",
  ANALYSIS_SUBMISSION: "Analysis Submitted",
  VERIFICATION_REQUEST: "Verification Request",
  VERIFICATION_VERDICT: "Verification Verdict",
};

export function formatEventLabel(raw: string): string {
  if (LABEL_MAP[raw]) return LABEL_MAP[raw];
  return raw
    .toLowerCase()
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

export function formatAgentLabel(id: string | null | undefined): string {
  if (!id) return "System";
  return id
    .replace(/^agent-/, "")
    .split("-")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}
