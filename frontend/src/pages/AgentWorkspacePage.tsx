import { ArrowRight, Play, ShieldAlert } from "lucide-react";
import { useState, type FormEvent } from "react";
import { ApprovalCard } from "../components/ApprovalCard";
import { Panel } from "../components/Panel";
import { StatusBadge } from "../components/StatusBadge";
import type { TaskItem } from "../types/jarvis";

const PIPELINE_STAGES = [
  "intent_understanding",
  "context_retrieval",
  "task_planning",
  "tool_selection",
  "permission_check",
  "execution",
  "result_validation",
  "memory_update",
  "final_report",
];

export function AgentWorkspacePage({
  tasks,
  selectedTaskId,
  canOperate,
  canAdmin,
  onSelectTask,
  onCreateTask,
  onDecideApproval,
}: {
  tasks: TaskItem[];
  selectedTaskId: string | null;
  canOperate: boolean;
  canAdmin: boolean;
  onSelectTask: (id: string) => void;
  onCreateTask: (requestText: string) => Promise<void>;
  onDecideApproval: (id: number, decision: "approve" | "reject", note: string) => Promise<void>;
}) {
  const [goal, setGoal] = useState("");
  const [busy, setBusy] = useState(false);

  const active = tasks.find((t) => t.id === selectedTaskId) || tasks[0] || null;
  const trace = active?.report_json?.pipeline_trace || [];
  const seenStages = new Map<string, { status: string; detail: string }>();
  trace.forEach((entry) => seenStages.set(entry.stage, { status: entry.status, detail: entry.detail }));

  const launch = async (e: FormEvent) => {
    e.preventDefault();
    if (!goal.trim() || !canOperate) return;
    setBusy(true);
    try {
      await onCreateTask(goal.trim());
      setGoal("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <Panel title="Launch Autonomous Task" subtitle="Runs LangGraph pipeline with structured planning, RBAC checks, and verification">
        <form onSubmit={launch} className="flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            disabled={!canOperate || busy}
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
            placeholder="Describe a task (e.g. 'Read welcome.md' or 'Run command git status')..."
            className="flex-1 rounded-lg bg-navy-950 border border-slate-700/70 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-400/70"
          />
          <button
            type="submit"
            disabled={!canOperate || busy || !goal.trim()}
            className="inline-flex items-center justify-center gap-1.5 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-4 py-2 text-xs shadow-[inset_0_1px_0_rgba(255,255,255,0.2)] disabled:opacity-40"
          >
            <Play className="w-3.5 h-3.5" /> {busy ? "Executing..." : "Execute Task"}
          </button>
        </form>
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel title="Recent Tasks" className="lg:col-span-4">
          <div className="space-y-1.5 max-h-[540px] overflow-y-auto pr-1">
            {tasks.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-6">No tasks yet.</p>
            ) : (
              tasks.map((t) => (
                <button
                  key={t.id}
                  onClick={() => onSelectTask(t.id)}
                  className={`w-full text-left rounded-lg border px-3 py-2.5 transition-colors ${
                    active?.id === t.id
                      ? "bg-cyan-500/10 border-cyan-500/40"
                      : "bg-navy-950/50 border-slate-800 hover:bg-navy-850"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs text-slate-100 truncate font-medium">{t.user_request}</span>
                    <StatusBadge label={t.status} />
                  </div>
                  <p className="text-[10px] font-mono text-slate-500 mt-1">
                    {t.intent} · {t.steps.length} step(s) · {t.total_latency_ms}ms
                  </p>
                </button>
              ))
            )}
          </div>
        </Panel>

        <div className="lg:col-span-8 space-y-4">
          {!active ? (
            <Panel title="Pipeline Inspector">
              <p className="text-xs text-slate-400 py-10 text-center">Select or launch a task to inspect execution.</p>
            </Panel>
          ) : (
            <>
              <Panel
                title="LangGraph Execution Pipeline"
                subtitle={`Task ${active.id.slice(0, 8)} · ${active.planner_mode} · ${active.total_latency_ms}ms`}
                right={<StatusBadge label={active.status} />}
              >
                <div className="flex flex-wrap items-center gap-1.5 mb-4">
                  {PIPELINE_STAGES.map((stage, i) => {
                    const hit = seenStages.get(stage);
                    const cls = hit
                      ? hit.status === "error"
                        ? "border-rose-500/50 bg-rose-950/30 text-rose-200"
                        : hit.status === "warning"
                          ? "border-amber-500/50 bg-amber-950/30 text-amber-200"
                          : "border-cyan-500/45 bg-cyan-950/25 text-cyan-200"
                      : "border-slate-700/50 bg-navy-950/50 text-slate-500";
                    return (
                      <div key={stage} className="inline-flex items-center gap-1">
                        <span
                          className={`px-2 py-1 rounded-md border text-[10px] font-mono transition-all duration-200 ${cls} ${
                            hit && active.status === "RUNNING" ? "shadow-[0_0_12px_var(--glow-primary)]" : ""
                          }`}
                        >
                          {stage.replace(/_/g, " ")}
                        </span>
                        {i < PIPELINE_STAGES.length - 1 && (
                          <ArrowRight
                            className={`w-3 h-3 transition-colors ${
                              hit ? "text-cyan-400/75" : "text-slate-600"
                            }`}
                          />
                        )}
                      </div>
                    );
                  })}
                </div>

                {active.report_json?.injection_warnings && active.report_json.injection_warnings.length > 0 && (
                  <div className="rounded-lg border border-amber-500/40 bg-amber-950/25 p-2.5 text-xs text-amber-200 mb-3 flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 shrink-0" />
                    <span>
                      Quarantined prompt-injection markers from retrieved documents:{" "}
                      <code className="font-mono">{active.report_json.injection_warnings.join(", ")}</code>
                    </span>
                  </div>
                )}

                <div className="rounded-lg border border-slate-700/35 bg-navy-950/80 p-3 text-xs text-slate-200 whitespace-pre-wrap">
                  {active.summary || "Processing..."}
                </div>
              </Panel>

              {active.approvals.length > 0 && (
                <Panel title="Approval Checkpoints">
                  <div className="space-y-2.5">
                    {active.approvals.map((a) => (
                      <ApprovalCard key={a.id} approval={a} canDecide={canAdmin} onDecide={onDecideApproval} />
                    ))}
                  </div>
                </Panel>
              )}

              <Panel title={`Execution Steps (${active.steps.length})`}>
                {active.steps.length === 0 ? (
                  <p className="text-xs text-slate-400">Direct reasoning response — no tools executed.</p>
                ) : (
                  <div className="space-y-3">
                    {active.steps.map((s) => (
                      <div
                        key={s.id}
                        className="rounded-lg border border-slate-700/40 bg-navy-950/70 p-3 space-y-2 animate-msg-enter panel-card-interactive"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <p className="text-xs font-semibold text-slate-100">
                              Step {s.step_index + 1}: {s.title}
                            </p>
                            <p className="text-[10px] font-mono text-slate-400">
                              tool={s.tool_name} · latency={s.latency_ms}ms · retries={s.retries} · validation={s.validation_status}
                            </p>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <StatusBadge label={s.risk_level} />
                            <StatusBadge label={s.outcome_kind} />
                            <StatusBadge label={s.status} />
                          </div>
                        </div>
                        {s.error_message && (
                          <p className="text-xs text-rose-300 font-mono">{s.error_message}</p>
                        )}
                        {Object.keys(s.output_json || {}).length > 0 && (
                          <pre className="text-[10px] font-mono bg-navy-900/90 border border-slate-800 rounded-md p-2 overflow-x-auto max-h-48 text-slate-300">
                            {JSON.stringify(s.output_json, null, 2)}
                          </pre>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
