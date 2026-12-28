import {
  Activity,
  Brain,
  Cpu,
  HardDrive,
  Plug,
  Send,
  ShieldAlert,
  Terminal,
  Wrench,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { ApprovalCard } from "../components/ApprovalCard";
import { Panel } from "../components/Panel";
import { StatusBadge } from "../components/StatusBadge";
import { VoiceOrb } from "../components/VoiceOrb";
import type { VoiceState } from "../lib/voice";
import type {
  ApprovalRequest,
  HealthStatus,
  IntegrationItem,
  PageId,
  TaskItem,
  ToolSpec,
} from "../types/jarvis";

function MeterBar({ label, value, detail, warn }: { label: string; value: number; detail: string; warn?: boolean }) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-[11px]">
        <span className="text-slate-300 font-medium">{label}</span>
        <span className={`font-mono ${warn ? "text-amber-300" : "text-slate-400"}`}>{detail}</span>
      </div>
      <div className="h-1.5 rounded-full bg-navy-800/90 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ease-out ${
            warn
              ? "bg-gradient-to-r from-amber-500 to-amber-300"
              : value > 85
                ? "bg-gradient-to-r from-rose-500 to-rose-300"
                : "bg-gradient-to-r from-blue-500 to-cyan-400"
          }`}
          style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
        />
      </div>
    </div>
  );
}

export function DashboardPage({
  health,
  tasks,
  pendingApprovals,
  tools,
  integrations,
  memoryStats,
  voiceState,
  voiceLevel,
  canOperate,
  canAdmin,
  onToggleListen,
  onStopSpeak,
  onQuickCommand,
  onDecideApproval,
  onNavigate,
  onSelectTask,
}: {
  health: HealthStatus | null;
  tasks: TaskItem[];
  pendingApprovals: ApprovalRequest[];
  tools: ToolSpec[];
  integrations: IntegrationItem[];
  memoryStats: {
    total_memory_items: number;
    document_count: number;
    vector_count: number;
    vector_backend: string;
    embedding_provider: string;
  } | null;
  voiceState: VoiceState;
  voiceLevel: number;
  canOperate: boolean;
  canAdmin: boolean;
  onToggleListen: () => void;
  onStopSpeak: () => void;
  onQuickCommand: (text: string) => Promise<void>;
  onDecideApproval: (id: number, decision: "approve" | "reject", note: string) => Promise<void>;
  onNavigate: (page: PageId) => void;
  onSelectTask: (taskId: string) => void;
}) {
  const [command, setCommand] = useState("");
  const [sending, setSending] = useState(false);

  const activeTask =
    tasks.find((t) => ["RUNNING", "PLANNING", "WAITING_FOR_APPROVAL"].includes(t.status)) || tasks[0] || null;
  const sys = health?.system;
  const ollama = health?.ollama;

  const submitCommand = async (e: FormEvent) => {
    e.preventDefault();
    if (!command.trim() || !canOperate) return;
    setSending(true);
    try {
      await onQuickCommand(command.trim());
      setCommand("");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Row 1: Identity Strip & Key Live Telemetry */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
        <div className="panel-surface hud-corners panel-card-interactive animate-panel-enter stagger-1 rounded-lg p-3.5 flex items-center justify-between">
          <div>
            <p className="text-[10px] font-mono uppercase tracking-[0.14em] text-slate-400">Inference Engine</p>
            <p className="text-sm font-semibold text-white mt-0.5 font-mono">
              {ollama?.configured_model || "—"}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {ollama?.online
                ? ollama.loaded_models?.length
                  ? `Loaded in RAM · ${ollama.probe_latency_ms}ms`
                  : `Standby · ${ollama.probe_latency_ms}ms`
                : "Ollama unreachable"}
            </p>
          </div>
          <StatusBadge label={ollama?.online ? "online" : "offline"} />
        </div>

        <div className="panel-surface hud-corners panel-card-interactive animate-panel-enter stagger-2 rounded-lg p-3.5 flex items-center justify-between">
          <div>
            <p className="text-[10px] font-mono uppercase tracking-[0.14em] text-slate-400">Host Memory</p>
            <p className="text-sm font-semibold text-white mt-0.5 font-mono">
              {sys ? `${(sys.ram_used_mb / 1024).toFixed(2)} / ${(sys.ram_total_mb / 1024).toFixed(2)} GB` : "—"}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {sys ? `${(sys.ram_available_mb / 1024).toFixed(2)} GB free · RSS ${sys.process_rss_mb} MB` : "Loading..."}
            </p>
          </div>
          <div className={`w-9 h-9 rounded-lg flex items-center justify-center border ${sys?.low_memory_warning ? "bg-amber-500/10 border-amber-500/30 text-amber-300" : "bg-cyan-500/10 border-cyan-500/25 text-cyan-300"}`}>
            <Cpu className="w-4 h-4" />
          </div>
        </div>

        <div className="panel-surface hud-corners panel-card-interactive animate-panel-enter stagger-3 rounded-lg p-3.5 flex items-center justify-between">
          <div>
            <p className="text-[10px] font-mono uppercase tracking-[0.14em] text-slate-400">Memory & RAG</p>
            <p className="text-sm font-semibold text-white mt-0.5 font-mono">
              {memoryStats ? `${memoryStats.total_memory_items} items · ${memoryStats.vector_count} vecs` : "—"}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {memoryStats ? `${memoryStats.vector_backend} · ${memoryStats.document_count} doc(s)` : "Loading..."}
            </p>
          </div>
          <div className="w-9 h-9 rounded-lg flex items-center justify-center border bg-blue-500/10 border-blue-500/25 text-blue-300">
            <Brain className="w-4 h-4" />
          </div>
        </div>

        <div className="panel-surface hud-corners panel-card-interactive animate-panel-enter stagger-4 rounded-lg p-3.5 flex items-center justify-between">
          <div>
            <p className="text-[10px] font-mono uppercase tracking-[0.14em] text-slate-400">Pending Approvals</p>
            <p className="text-sm font-semibold text-white mt-0.5 font-mono">
              {pendingApprovals.length} action{pendingApprovals.length === 1 ? "" : "s"}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {pendingApprovals.length > 0 ? "Human gate active" : "No blocked operations"}
            </p>
          </div>
          <div className={`w-9 h-9 rounded-lg flex items-center justify-center border ${pendingApprovals.length > 0 ? "bg-amber-500/10 border-amber-500/35 text-amber-300" : "bg-slate-500/10 border-slate-700/40 text-slate-500"}`}>
            <ShieldAlert className="w-4 h-4" />
          </div>
        </div>
      </div>

      {/* Pending Approvals Banner */}
      {pendingApprovals.length > 0 && (
        <Panel title="Human Approval Queue" subtitle="Restricted operations paused awaiting explicit decision">
          <div className="space-y-3">
            {pendingApprovals.slice(0, 2).map((a) => (
              <ApprovalCard key={a.id} approval={a} canDecide={canAdmin} onDecide={onDecideApproval} />
            ))}
          </div>
        </Panel>
      )}

      {/* Row 2: Central Voice & Command Console + Current Task Execution */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel
          title="Command & Voice Interface"
          subtitle={`STT: ${health?.voice.stt.active_backend || "—"} · TTS: ${health?.voice.tts.active_backend || "—"}`}
          className="lg:col-span-5"
          right={
            <button onClick={() => onNavigate("chat")} className="text-[11px] text-cyan-300 hover:underline">
              Open Chat & Voice →
            </button>
          }
        >
          <div className="flex flex-col items-center py-2 space-y-5">
            <VoiceOrb
              state={voiceState}
              level={voiceLevel}
              onToggleListen={onToggleListen}
              onStopSpeak={onStopSpeak}
            />
            <form onSubmit={submitCommand} className="w-full flex items-center gap-2">
              <div className="relative flex-1">
                <Terminal className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  disabled={!canOperate || sending}
                  value={command}
                  onChange={(e) => setCommand(e.target.value)}
                  placeholder={canOperate ? "Give JARVIS a task (e.g. Check system CPU and RAM)..." : "Viewer role is read-only"}
                  className="w-full rounded-lg bg-navy-950 border border-slate-700/70 pl-9 pr-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-400/70 disabled:opacity-50"
                />
              </div>
              <button
                type="submit"
                disabled={!canOperate || sending || !command.trim()}
                className="inline-flex items-center gap-1.5 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-3.5 py-2 text-xs transition-all shadow-[inset_0_1px_0_rgba(255,255,255,0.2)] active:scale-95 disabled:opacity-40"
              >
                <Send className="w-3.5 h-3.5" /> {sending ? "Running" : "Run"}
              </button>
            </form>
            <div className="w-full flex flex-wrap gap-1.5">
              {[
                "Show system CPU and RAM resource usage",
                "Search files matching *.md",
                "Create file status_note.txt with content: JARVIS verified",
              ].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  disabled={!canOperate || sending}
                  onClick={() => setCommand(preset)}
                  className="text-[10px] font-mono px-2 py-1 rounded-md border border-slate-700/60 bg-navy-950/60 text-slate-300 hover:border-cyan-500/40 hover:text-cyan-200 disabled:opacity-40"
                >
                  {preset}
                </button>
              ))}
            </div>
          </div>
        </Panel>

        <Panel
          title="Current Task Execution"
          subtitle={activeTask ? `${activeTask.intent} · planner=${activeTask.planner_mode}` : "No tasks executed yet"}
          className="lg:col-span-7"
          right={
            activeTask && (
              <div className="flex items-center gap-2">
                <StatusBadge label={activeTask.status} />
                <button
                  onClick={() => {
                    onSelectTask(activeTask.id);
                    onNavigate("agent");
                  }}
                  className="text-[11px] text-cyan-300 hover:underline"
                >
                  Inspect →
                </button>
              </div>
            )
          }
        >
          {activeTask ? (
            <div className="space-y-3">
              <div className="rounded-lg bg-navy-950/70 border border-slate-700/35 p-3">
                <p className="text-[10px] font-mono uppercase text-slate-500">Request</p>
                <p className="text-xs text-slate-100 mt-0.5">{activeTask.user_request}</p>
                {activeTask.summary && (
                  <p className="text-xs text-slate-300 mt-2 pt-2 border-t border-slate-700/30 whitespace-pre-wrap">
                    {activeTask.summary}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <p className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                  Agent Activity Timeline ({activeTask.steps.length} step{activeTask.steps.length === 1 ? "" : "s"})
                </p>
                {activeTask.steps.length === 0 ? (
                  <p className="text-xs text-slate-400">No tool steps were needed for this request.</p>
                ) : (
                  <div className="space-y-1.5">
                    {activeTask.steps.map((s) => (
                      <div
                        key={s.id}
                        className="flex items-center justify-between gap-2 rounded-lg bg-navy-950/50 border border-slate-700/30 px-3 py-2"
                      >
                        <div className="min-w-0">
                          <p className="text-xs text-slate-200 truncate">
                            {s.step_index + 1}. {s.title}
                          </p>
                          <p className="text-[10px] font-mono text-slate-400">
                            {s.tool_name} · {s.latency_ms}ms · {s.validation_status}
                          </p>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <StatusBadge label={s.risk_level} />
                          <StatusBadge label={s.outcome_kind} />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="py-10 text-center space-y-2">
              <Activity className="w-7 h-7 text-slate-600 mx-auto" />
              <p className="text-xs text-slate-400">Submit a command or voice prompt to launch the LangGraph pipeline.</p>
            </div>
          )}
        </Panel>
      </div>

      {/* Row 3: Resource Monitoring, Tools/Integrations, Recent History */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel
          title="System Resources"
          subtitle={sys ? `${sys.os} · Python ${sys.python_version}` : "Collecting psutil snapshot"}
          className="lg:col-span-4"
          right={
            <button onClick={() => onNavigate("monitor")} className="text-[11px] text-cyan-300 hover:underline">
              Monitor →
            </button>
          }
        >
          {sys ? (
            <div className="space-y-3">
              <MeterBar label="CPU Utilization" value={sys.cpu_percent} detail={`${sys.cpu_percent}% (${sys.cpu_count} vCPU)`} />
              <MeterBar
                label="RAM Usage"
                value={sys.ram_percent}
                detail={`${sys.ram_percent}% (${(sys.ram_available_mb / 1024).toFixed(2)} GB free)`}
                warn={sys.low_memory_warning}
              />
              <MeterBar
                label="Disk Usage"
                value={sys.disk_percent}
                detail={`${sys.disk_percent}% (${sys.disk_free_gb} GB free)`}
              />
              <div className="pt-2 border-t border-slate-700/30 flex items-center justify-between text-[11px] text-slate-400 font-mono">
                <span className="inline-flex items-center gap-1">
                  <HardDrive className="w-3.5 h-3.5" /> DB: {health?.database.dialect || "sqlite"}
                </span>
                <span>Uptime: {Math.floor(sys.uptime_seconds / 60)}m {Math.floor(sys.uptime_seconds % 60)}s</span>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-400">Waiting for telemetry...</p>
          )}
        </Panel>

        <Panel
          title="Tools & Integrations"
          subtitle={`${tools.filter((t) => t.available).length}/${tools.length} tools active · ${integrations.filter((i) => i.configured).length}/${integrations.length} connectors configured`}
          className="lg:col-span-4"
          right={
            <button onClick={() => onNavigate("integrations")} className="text-[11px] text-cyan-300 hover:underline">
              Manage →
            </button>
          }
        >
          <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
            {integrations.map((i) => (
              <div key={i.name} className="flex items-center justify-between text-xs py-1 border-b border-slate-800/60 last:border-0">
                <span className="inline-flex items-center gap-1.5 text-slate-300">
                  <Plug className="w-3 h-3 text-slate-500" /> {i.display_name}
                </span>
                <StatusBadge label={i.last_check_status || (i.configured ? "configured" : "unconfigured")} />
              </div>
            ))}
            <div className="pt-1 flex items-center gap-1.5 text-[11px] text-slate-400">
              <Wrench className="w-3 h-3 text-cyan-400" />
              <span>MCP-compatible schema active for {tools.length} local tools.</span>
            </div>
          </div>
        </Panel>

        <Panel
          title="Recent Execution History"
          subtitle="Verified tasks stored in database"
          className="lg:col-span-4"
          right={
            <button onClick={() => onNavigate("tasks")} className="text-[11px] text-cyan-300 hover:underline">
              View All →
            </button>
          }
        >
          {tasks.length === 0 ? (
            <p className="text-xs text-slate-400 py-4 text-center">No task records yet.</p>
          ) : (
            <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
              {tasks.slice(0, 6).map((t) => (
                <button
                  key={t.id}
                  onClick={() => {
                    onSelectTask(t.id);
                    onNavigate("agent");
                  }}
                  className="w-full text-left rounded-lg bg-navy-950/50 hover:bg-navy-850 border border-slate-700/30 px-2.5 py-2 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs text-slate-200 truncate">{t.user_request}</span>
                    <StatusBadge label={t.status} />
                  </div>
                  <p className="text-[10px] font-mono text-slate-500 mt-0.5">
                    {t.intent} · {t.total_latency_ms}ms · {t.planner_mode}
                  </p>
                </button>
              ))}
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
