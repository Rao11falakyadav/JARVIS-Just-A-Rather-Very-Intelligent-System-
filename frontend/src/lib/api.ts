import type {
  ApprovalRequest,
  ChatMessage,
  Conversation,
  DocumentItem,
  HealthStatus,
  IntegrationItem,
  MemoryItem,
  MonitoringOverview,
  TaskItem,
  ToolSpec,
  User,
  VoiceStatus,
} from "../types/jarvis";

const TOKEN_KEY = "jarvis_access_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(init.body instanceof FormData) && !headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }

  const resp = await fetch(path, { ...init, headers });
  if (!resp.ok) {
    let message = `Request failed (${resp.status})`;
    try {
      const data = await resp.json();
      message = data?.error?.message || data?.detail || message;
    } catch {
      // ignore non-JSON body
    }
    const err = new Error(message) as Error & { status?: number };
    err.status = resp.status;
    throw err;
  }
  return resp.json() as Promise<T>;
}

export const api = {
  login: (username: string, password: string) =>
    request<{ access_token: string; expires_in: number; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  me: () => request<User>("/api/auth/me"),
  changePassword: (current_password: string, new_password: string) =>
    request<{ updated: boolean }>("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password }),
    }),
  listUsers: () => request<User[]>("/api/auth/users"),
  createUser: (username: string, password: string, role: "viewer" | "operator" | "admin") =>
    request<User>("/api/auth/users", {
      method: "POST",
      body: JSON.stringify({ username, password, role }),
    }),

  healthStatus: () => request<HealthStatus>("/api/health/status"),

  listConversations: () => request<Conversation[]>("/api/chat/conversations"),
  getMessages: (convId: number) => request<ChatMessage[]>(`/api/chat/conversations/${convId}/messages`),
  deleteConversation: (convId: number) =>
    request<{ deleted: boolean }>(`/api/chat/conversations/${convId}`, { method: "DELETE" }),
  sendChat: (payload: {
    message: string;
    conversation_id?: number | null;
    project_scope?: string;
    input_mode?: "text" | "voice";
  }) =>
    request<{
      conversation_id: number;
      user_message: ChatMessage;
      assistant_message: ChatMessage | null;
      task: TaskItem;
    }>("/api/chat/send", { method: "POST", body: JSON.stringify(payload) }),

  listTasks: (status?: string) =>
    request<TaskItem[]>(status ? `/api/tasks?status=${encodeURIComponent(status)}` : "/api/tasks"),
  getTask: (id: string) => request<TaskItem>(`/api/tasks/${encodeURIComponent(id)}`),
  createTask: (requestText: string, project_scope = "default") =>
    request<TaskItem>("/api/tasks", {
      method: "POST",
      body: JSON.stringify({ request: requestText, project_scope }),
    }),
  listPendingApprovals: () => request<ApprovalRequest[]>("/api/tasks/approvals/pending"),
  decideApproval: (approvalId: number, decision: "approve" | "reject", note = "") =>
    request<TaskItem>(`/api/tasks/approvals/${approvalId}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    }),

  listTools: () => request<{ tools: ToolSpec[] }>("/api/tools"),
  getMcpSchema: () => request<{ protocol: string; tools: Record<string, unknown>[] }>("/api/tools/mcp-schema"),
  invokeTool: (tool_name: string, argumentsObj: Record<string, unknown>) =>
    request<{ tool_name: string; permission_decision: string; latency_ms: number; result: Record<string, unknown> }>(
      "/api/tools/invoke",
      { method: "POST", body: JSON.stringify({ tool_name, arguments: argumentsObj }) }
    ),

  memoryStats: () =>
    request<{
      tier_counts: Record<string, number>;
      total_memory_items: number;
      document_count: number;
      vector_count: number;
      vector_backend: string;
      embedding_provider: string;
      embedding_dim: number;
    }>("/api/memory/stats"),
  listMemories: (tier?: string, q?: string) => {
    const params = new URLSearchParams();
    if (tier) params.set("tier", tier);
    if (q) params.set("q", q);
    const qs = params.toString();
    return request<MemoryItem[]>(qs ? `/api/memory/items?${qs}` : "/api/memory/items");
  },
  addMemory: (payload: { tier: string; key: string; content: string; project_scope?: string; tags?: string[] }) =>
    request<MemoryItem>("/api/memory/items", { method: "POST", body: JSON.stringify(payload) }),
  deleteMemory: (id: number) => request<{ deleted: boolean }>(`/api/memory/items/${id}`, { method: "DELETE" }),
  searchMemory: (query: string, include_documents = true) =>
    request<{
      memories: Record<string, unknown>[];
      documents: {
        document_id: number;
        filename: string;
        score: number;
        content: string;
        injection_flags: string[];
      }[];
    }>("/api/memory/search", { method: "POST", body: JSON.stringify({ query, include_documents }) }),
  listDocuments: () => request<DocumentItem[]>("/api/memory/documents"),
  uploadDocument: (file: File, project_scope = "default") => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("project_scope", project_scope);
    return request<DocumentItem>("/api/memory/documents/upload", { method: "POST", body: fd });
  },
  deleteDocument: (id: number) => request<{ deleted: boolean }>(`/api/memory/documents/${id}`, { method: "DELETE" }),

  voiceStatus: () => request<VoiceStatus>("/api/voice/status"),
  transcribeWav: (wavBlob: Blob) => {
    const fd = new FormData();
    fd.append("file", wavBlob, "recording.wav");
    return request<{
      transcribed: boolean;
      engine: string;
      text: string;
      message?: string;
      vad?: { duration_s?: number; has_speech?: boolean; peak_rms?: number; segments?: { start_s: number; end_s: number }[] };
    }>("/api/voice/transcribe", { method: "POST", body: fd });
  },
  synthesize: async (text: string): Promise<{ engine: string; audioUrl?: string; fallback?: boolean }> => {
    const token = getStoredToken();
    const resp = await fetch("/api/voice/synthesize", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ text }),
    });
    const ct = resp.headers.get("content-type") || "";
    if (ct.includes("audio/wav")) {
      const blob = await resp.blob();
      return { engine: resp.headers.get("X-Voice-Engine") || "piper", audioUrl: URL.createObjectURL(blob) };
    }
    const meta = await resp.json();
    return { engine: meta.engine || "browser_speech_synthesis", fallback: true };
  },

  listIntegrations: () => request<IntegrationItem[]>("/api/integrations"),
  checkIntegration: (name: string) =>
    request<{ name: string; status: string; message: string }>(`/api/integrations/${encodeURIComponent(name)}/check`, {
      method: "POST",
    }),
  updateIntegration: (name: string, enabled: boolean, config: Record<string, unknown> = {}) =>
    request(`/api/integrations/${encodeURIComponent(name)}`, {
      method: "PUT",
      body: JSON.stringify({ enabled, config }),
    }),

  monitoringOverview: () => request<MonitoringOverview>("/api/monitoring/overview"),
  runEvals: () =>
    request<{
      id: number;
      total_cases: number;
      passed_cases: number;
      pass_rate: number;
      model_used: string;
      cases: { name: string; category: string; passed: boolean; detail: string }[];
    }>("/api/monitoring/evals/run", { method: "POST" }),

  getSettings: () => request<Record<string, unknown>>("/api/settings"),
  updateSettings: (payload: Record<string, unknown>) =>
    request<Record<string, unknown>>("/api/settings", { method: "PATCH", body: JSON.stringify(payload) }),
};
