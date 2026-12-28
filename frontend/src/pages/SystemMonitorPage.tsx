import { Play, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Panel } from "../components/Panel";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../lib/api";
import type { MonitoringOverview } from "../types/jarvis";

function Sparkline({
  data,
  color,
  label,
  unit = "%",
}: {
  data: number[];
  color: string;
  label: string;
  unit?: string;
}) {
  const w = 320;
  const h = 72;
  const gradId = `spark-${label.replace(/\W+/g, "").toLowerCase()}`;
  const clean = data.map((v) => (Number.isFinite(v) ? v : 0));
  const max = Math.max(100, ...clean, 1);
  const coords =
    clean.length > 1
      ? clean.map((v, i) => ({
          x: (i / (clean.length - 1)) * w,
          y: h - (v / max) * (h - 10) - 5,
        }))
      : [
          { x: 0, y: h - 5 },
          { x: w, y: h - 5 },
        ];
  const pts = coords.map((p) => `${p.x},${p.y}`).join(" ");
  const areaPts = `0,${h} ${pts} ${w},${h}`;
  const last = coords[coords.length - 1];
  const latest = clean.length ? clean[clean.length - 1] : 0;

  return (
    <div className="rounded-lg bg-navy-950/75 border border-slate-700/35 p-3 panel-card-interactive">
      <div className="flex items-center justify-between text-xs mb-2">
        <span className="text-slate-300 font-medium">{label}</span>
        <span className="font-mono text-white">
          {latest.toFixed(1)}
          {unit}
        </span>
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-16 overflow-visible">
        <defs>
          <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.28" />
            <stop offset="100%" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        <line x1="0" y1={h * 0.5} x2={w} y2={h * 0.5} stroke="rgba(100,116,139,0.16)" strokeDasharray="3 4" />
        <polygon fill={`url(#${gradId})`} points={areaPts} />
        <polyline fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" points={pts} />
        <circle cx={last.x} cy={last.y} r="3" fill={color} />
      </svg>
    </div>
  );
}

export function SystemMonitorPage({ canAdmin }: { canAdmin: boolean }) {
  const [data, setData] = useState<MonitoringOverview | null>(null);
  const [error, setError] = useState<string>("");
  const [evalOutput, setEvalOutput] = useState<{
    pass_rate: number;
    passed_cases: number;
    total_cases: number;
    cases: { name: string; category: string; passed: boolean; detail: string }[];
  } | null>(null);
  const [runningEval, setRunningEval] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const res = await api.monitoringOverview();
      setData(res);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load monitoring telemetry.");
    }
  }, []);

  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const res = await api.monitoringOverview();
        if (active) {
          setData(res);
          setError("");
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load monitoring telemetry.");
        }
      }
    };
    poll();
    const id = setInterval(poll, 10000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, []);

  const triggerEvals = async () => {
    setRunningEval(true);
    setError("");
    try {
      const res = await api.runEvals();
      setEvalOutput(res);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run evaluation suite.");
    } finally {
      setRunningEval(false);
    }
  };

  const history = data?.agent?.metric_history || [];
  const llm = data?.llm;
  const agent = data?.agent;
  const totalTokens = (llm?.prompt_tokens ?? 0) + (llm?.output_tokens ?? 0);

  return (
    <div className="space-y-4">
      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-3.5 py-2.5 text-xs text-rose-200">
          {error}
        </div>
      )}

      <Panel
        title="Real-Time Resource Telemetry"
        subtitle="Measured directly via psutil & SQLite metric samples (auto-refreshes every 10s)"
        right={
          <button
            onClick={refresh}
            className="inline-flex items-center gap-1 rounded-md border border-slate-700 px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-500/40"
          >
            <RefreshCw className="w-3 h-3" /> Refresh
          </button>
        }
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <Sparkline data={history.map((h) => h.cpu_percent)} color="var(--spark-primary)" label="CPU Usage" />
          <Sparkline data={history.map((h) => h.ram_percent)} color="var(--spark-secondary)" label="RAM Usage" />
          <Sparkline data={history.map((h) => h.process_rss_mb)} color="var(--spark-tertiary)" label="Backend RSS" unit=" MB" />
        </div>
        {data && (
          <div className="mt-3 grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
            <div className="rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
              <p className="text-[10px] text-slate-500">LLM Avg Latency / TTFT</p>
              <p className="text-slate-100 mt-0.5">
                {llm?.avg_latency_ms ?? "—"} / {llm?.avg_ttft_ms ?? "—"} ms
              </p>
            </div>
            <div className="rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
              <p className="text-[10px] text-slate-500">LLM Calls / Errors / Tokens</p>
              <p className="text-slate-100 mt-0.5">
                {llm ? `${llm.requests} / ${llm.errors} / ${totalTokens}` : "— (restart backend)"}
              </p>
            </div>
            <div className="rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
              <p className="text-[10px] text-slate-500">Task Avg / P95</p>
              <p className="text-slate-100 mt-0.5">
                {agent?.task_latency?.avg_ms ?? 0} / {agent?.task_latency?.p95_ms ?? 0} ms
              </p>
            </div>
            <div className="rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
              <p className="text-[10px] text-slate-500">Tool Avg / P95</p>
              <p className="text-slate-100 mt-0.5">
                {agent?.tool_latency?.avg_ms ?? 0} / {agent?.tool_latency?.p95_ms ?? 0} ms
              </p>
            </div>
            <div className="rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
              <p className="text-[10px] text-slate-500">Task Completion / Retries</p>
              <p className="text-slate-100 mt-0.5">
                {agent?.task_completion_rate == null ? "—" : `${agent.task_completion_rate}%`} / {agent?.retry_count ?? 0}
              </p>
            </div>
            <div className="rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
              <p className="text-[10px] text-slate-500">Tool Success / Errors</p>
              <p className="text-slate-100 mt-0.5">
                {agent?.tool_success_rate == null ? "—" : `${agent.tool_success_rate}%`} / {agent?.tool_errors ?? 0}
              </p>
            </div>
            <div className="rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
              <p className="text-[10px] text-slate-500">Ollama Model</p>
              <p className="text-slate-100 mt-0.5">{data.ollama?.configured_model || "—"}</p>
            </div>
          </div>
        )}
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel title="Tool Execution Statistics" className="lg:col-span-7">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-slate-700/40 text-[10px] font-mono uppercase text-slate-400">
                  <th className="py-2 pr-2">Tool</th>
                  <th className="py-2 pr-2">Calls</th>
                  <th className="py-2 pr-2">OK</th>
                  <th className="py-2 pr-2">Fail</th>
                  <th className="py-2 pr-2">Denied</th>
                  <th className="py-2">Avg ms</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 font-mono text-[11px]">
                {(agent?.tool_stats || []).length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-slate-400 font-sans">
                      No tool executions recorded yet.
                    </td>
                  </tr>
                ) : (
                  agent?.tool_stats.map((ts) => (
                    <tr key={ts.tool_name}>
                      <td className="py-2 pr-2 text-cyan-200">{ts.tool_name}</td>
                      <td className="py-2 pr-2">{ts.calls}</td>
                      <td className="py-2 pr-2 text-emerald-300">{ts.succeeded}</td>
                      <td className="py-2 pr-2 text-rose-300">{ts.failed}</td>
                      <td className="py-2 pr-2 text-amber-300">{ts.denied}</td>
                      <td className="py-2">{ts.avg_ms}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel
          title="Agent Evaluation Suite"
          subtitle={
            agent?.latest_eval
              ? `Last run: ${agent.latest_eval.passed_cases}/${agent.latest_eval.total_cases} (${agent.latest_eval.pass_rate}%)`
              : "No eval runs yet"
          }
          className="lg:col-span-5"
          right={
            canAdmin && (
              <button
                disabled={runningEval}
                onClick={triggerEvals}
                className="inline-flex items-center gap-1 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-2.5 py-1 text-[11px] shadow-[inset_0_1px_0_rgba(255,255,255,0.2)] disabled:opacity-50"
              >
                <Play className="w-3 h-3" /> {runningEval ? "Running..." : "Run Evals"}
              </button>
            )
          }
        >
          {evalOutput ? (
            <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
              {evalOutput.cases.map((c) => (
                <div key={c.name} className="rounded bg-navy-950/70 border border-slate-800 px-2.5 py-1.5 flex items-center justify-between gap-2 text-[11px]">
                  <div className="min-w-0">
                    <p className="font-mono text-slate-200 truncate">{c.name}</p>
                    <p className="text-[10px] text-slate-400 truncate">{c.detail}</p>
                  </div>
                  <StatusBadge label={c.passed ? "ok" : "failed"} />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400 py-6 text-center">
              Tests path sandboxing, shell-chaining rejection, RBAC least privilege, prompt-injection defense, secret redaction, and MCP schemas.
            </p>
          )}
        </Panel>
      </div>

      <Panel title="Security & Operational Audit Trail" subtitle="Most recent 50 sensitive events">
        <div className="overflow-x-auto max-h-72 overflow-y-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-700/40 text-[10px] font-mono uppercase text-slate-400">
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Role</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Resource</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 font-mono text-[11px]">
              {(agent?.recent_audits || []).map((a) => (
                <tr key={a.id}>
                  <td className="py-1.5 pr-3 text-slate-200">{a.actor}</td>
                  <td className="py-1.5 pr-3 text-slate-400">{a.actor_role}</td>
                  <td className="py-1.5 pr-3 text-cyan-200">{a.action}</td>
                  <td className="py-1.5 pr-3 text-slate-400">
                    {a.resource_type}:{a.resource_id}
                  </td>
                  <td className="py-1.5">
                    <StatusBadge label={a.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
