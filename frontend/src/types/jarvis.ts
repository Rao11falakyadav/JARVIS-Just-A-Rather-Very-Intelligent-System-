export type TaskStatus =
  | "PENDING"
  | "PLANNING"
  | "RUNNING"
  | "WAITING_FOR_APPROVAL"
  | "COMPLETED"
  | "FAILED";

export type RiskLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export type PageId =
  | "dashboard"
  | "chat"
  | "agent"
  | "tasks"
  | "memory"
  | "integrations"
  | "monitor"
  | "settings";

export interface User {
  id: number;
  username: string;
  role: "viewer" | "operator" | "admin";
  is_active: boolean;
  created_at: string;
  last_login_at?: string | null;
}

export interface SystemSnapshot {
  timestamp: string;
  os: string;
  architecture: string;
  python_version: string;
  cpu_count: number;
  cpu_percent: number;
  ram_total_mb: number;
  ram_used_mb: number;
  ram_available_mb: number;
  ram_percent: number;
  swap_used_mb: number;
  swap_total_mb: number;
  disk_total_gb: number;
  disk_free_gb: number;
  disk_percent: number;
  process_rss_mb: number;
  uptime_seconds: number;
  low_memory_warning: boolean;
}

export interface OllamaStatus {
  online: boolean;
  base_url: string;
  configured_model: string;
  configured_model_installed: boolean;
  installed_models: {
    name: string;
    size_bytes: number;
    parameter_size: string;
    quantization: string;
    family: string;
  }[];
  loaded_models: {
    name: string;
    size_vram: number;
    size: number;
    expires_at?: string;
  }[];
  probe_latency_ms: number;
  last_inference_latency_ms: number | null;
  max_concurrent_models: number;
  error?: string;
}

export interface VoiceStatus {
  stt: {
    configured_provider: string;
    faster_whisper_installed: boolean;
    model_name: string;
    model_loaded_in_ram: boolean;
    active_backend: string;
    text_fallback_available: boolean;
    note: string;
  };
  tts: {
    configured_provider: string;
    piper_binary_found: boolean;
    piper_model_configured: boolean;
    active_backend: string;
    interruptible: boolean;
    note: string;
  };
}

export interface HealthStatus {
  status: string;
  env: string;
  database: { ok: boolean; dialect: string };
  ollama: OllamaStatus;
  voice: VoiceStatus;
  websocket_clients: number;
  system: SystemSnapshot;
}

export interface TaskStep {
  id: number;
  step_index: number;
  title: string;
  description: string;
  tool_name: string;
  arguments_json: Record<string, unknown>;
  risk_level: RiskLevel;
  outcome_kind: string;
  status: string;
  validation_status: string;
  output_json: Record<string, unknown>;
  error_message?: string | null;
  latency_ms: number;
  retries: number;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface ApprovalRequest {
  id: number;
  task_id: string;
  step_id: number;
  tool_name: string;
  risk_level: RiskLevel;
  reason: string;
  arguments_json: Record<string, unknown>;
  preview_text: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  requested_by: string;
  decided_by?: string | null;
  decision_note?: string | null;
  created_at: string;
  decided_at?: string | null;
}

export interface PipelineTraceEntry {
  stage: string;
  status: string;
  detail: string;
  ts: string;
}

export interface TaskItem {
  id: string;
  conversation_id?: number | null;
  user_request: string;
  project_scope: string;
  intent: string;
  status: TaskStatus;
  planner_mode: string;
  plan_json: Record<string, unknown>;
  report_json: {
    pipeline_trace?: PipelineTraceEntry[];
    counts?: Record<string, number>;
    injection_warnings?: string[];
    memory_updated?: boolean;
    planner_mode?: string;
    errors?: string[];
  };
  summary: string;
  error_message?: string | null;
  retry_count: number;
  max_retries: number;
  total_latency_ms: number;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  steps: TaskStep[];
  approvals: ApprovalRequest[];
}

export interface Conversation {
  id: number;
  title: string;
  project_scope: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatMessage {
  id: number;
  conversation_id?: number;
  role: string;
  content: string;
  input_mode?: string;
  task_id?: string | null;
  metadata_json?: Record<string, unknown>;
  created_at: string;
}

export interface ToolSpec {
  name: string;
  description: string;
  category: string;
  risk_level: RiskLevel;
  requires_approval: boolean;
  min_role: string;
  parameters_schema: Record<string, unknown>;
  available: boolean;
  availability_note: string;
}

export interface MemoryItem {
  id: number;
  tier: string;
  key: string;
  content: string;
  project_scope: string;
  tags_json: string[];
  source: string;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface DocumentItem {
  id: number;
  filename: string;
  mime_type: string;
  size_bytes: number;
  project_scope: string;
  chunk_count: number;
  injection_flags: string[];
  ingested_by: string;
  created_at: string;
}

export interface IntegrationItem {
  name: string;
  display_name: string;
  category: string;
  required_env_vars: string[];
  capabilities: string[];
  configured: boolean;
  enabled: boolean;
  requires_approval_for_writes: boolean;
  last_check_status: string;
  last_check_at?: string | null;
  last_check_message: string;
}

export interface MonitoringOverview {
  system: SystemSnapshot;
  ollama: OllamaStatus;
  llm?: {
    calls: number;
    requests: number;
    errors: number;
    avg_latency_ms: number | null;
    last_latency_ms: number | null;
    avg_ttft_ms: number | null;
    last_ttft_ms: number | null;
    prompt_tokens: number;
    output_tokens: number;
  };
  agent: {
    generated_at: string;
    total_tasks: number;
    task_completion_rate?: number | null;
    retry_count?: number;
    tasks_by_status: Record<string, number>;
    task_latency: { avg_ms: number; p50_ms: number; p95_ms: number; max_ms: number };
    total_tool_events: number;
    tool_errors: number;
    tool_success_rate?: number | null;
    tool_latency: { avg_ms: number; p50_ms: number; p95_ms: number; max_ms: number };
    tool_stats: {
      tool_name: string;
      calls: number;
      executed: number;
      succeeded: number;
      failed: number;
      denied: number;
      approval_required: number;
      avg_ms: number;
    }[];
    latest_eval: {
      id: number;
      total_cases: number;
      passed_cases: number;
      pass_rate: number;
      model_used: string;
      created_at: string;
    } | null;
    metric_history: {
      ts: string;
      cpu_percent: number;
      ram_percent: number;
      ram_used_mb: number;
      process_rss_mb: number;
      ollama_online: boolean;
      ollama_loaded_model: string;
    }[];
    recent_errors: {
      id: number;
      tool_name: string;
      error_message: string;
      task_id?: string | null;
      created_at: string;
    }[];
    recent_audits: {
      id: number;
      actor: string;
      actor_role: string;
      action: string;
      resource_type: string;
      resource_id: string;
      status: string;
      details: Record<string, unknown>;
      created_at: string;
    }[];
  };
}
