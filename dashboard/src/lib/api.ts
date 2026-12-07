export type Decision = "allow" | "ask" | "deny";

export interface Approval {
  id: string;
  agent: string;
  session_id: string;
  tool_name: string;
  workspace: string;
  summary: string;
  decision: Decision;
  decision_reason: string;
  policy_id: string;
  policy_version: number;
  status: string;
  created_at: string;
  resolved_at: string | null;
}

export interface ActivityEntry {
  id: number;
  created_at: string;
  kind: string;
  message: string;
  request_id: string | null;
}

export interface PolicyRule {
  id: string;
  tier: "hard_deny" | "mandatory_ask" | "allow";
  action: string;
  match: Record<string, unknown>;
  decision: Decision;
  reason: string;
}

export interface PolicyDocument {
  version: number;
  rules: PolicyRule[];
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(token: string, path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Avyra-Token": token,
      ...(init.headers ?? {}),
    },
  });
  if (!response.ok) {
    throw new ApiError(response.status, `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => fetch("/api/v1/health").then((r) => r.ok),
  status: (token: string) => request<{ paused: boolean }>(token, "/system/status"),
  pause: (token: string) => request<{ paused: boolean }>(token, "/system/pause", { method: "POST" }),
  resume: (token: string) => request<{ paused: boolean }>(token, "/system/resume", { method: "POST" }),
  approvals: (token: string, status?: string) =>
    request<Approval[]>(token, status ? `/approvals?status=${status}` : "/approvals"),
  decide: (token: string, id: string, outcome: "approved" | "rejected") =>
    request<Approval>(token, `/approvals/${id}/decision`, {
      method: "POST",
      body: JSON.stringify({ outcome }),
    }),
  activity: (token: string, kind?: string) =>
    request<ActivityEntry[]>(token, kind ? `/activity?limit=100&kind=${kind}` : "/activity?limit=100"),
  policy: (token: string) => request<PolicyDocument>(token, "/policy"),
};