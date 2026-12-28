import { RefreshCw, Code2, Plug } from "lucide-react";
import { useEffect, useState } from "react";
import { Panel } from "../components/Panel";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../lib/api";
import type { IntegrationItem, ToolSpec } from "../types/jarvis";

export function IntegrationsPage({
  integrations,
  tools,
  canOperate,
  onRefresh,
}: {
  integrations: IntegrationItem[];
  tools: ToolSpec[];
  canOperate: boolean;
  onRefresh: () => Promise<void>;
}) {
  const [checking, setChecking] = useState<string | null>(null);
  const [checkNotes, setCheckNotes] = useState<Record<string, string>>({});
  const [mcpJson, setMcpJson] = useState<string>("");

  useEffect(() => {
    api
      .getMcpSchema()
      .then((res) => setMcpJson(JSON.stringify(res, null, 2)))
      .catch(() => {});
  }, []);

  const probe = async (name: string) => {
    setChecking(name);
    try {
      const res = await api.checkIntegration(name);
      setCheckNotes((prev) => ({ ...prev, [name]: res.message }));
      await onRefresh();
    } catch (err) {
      setCheckNotes((prev) => ({ ...prev, [name]: err instanceof Error ? err.message : "Probe failed" }));
    } finally {
      setChecking(null);
    }
  };

  return (
    <div className="space-y-4">
      <Panel
        title="Enterprise Integration Connectors"
        subtitle="Modular adapters configured solely via environment variables — zero hardcoded secrets"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
          {integrations.map((i, idx) => (
            <div
              key={i.name}
              style={{ animationDelay: `${idx * 45}ms` }}
              className="rounded-lg bg-navy-950/80 border border-slate-700/50 p-3.5 flex flex-col justify-between gap-3 animate-panel-enter panel-card-interactive shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]"
            >
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Plug className="w-4 h-4 text-cyan-400" />
                    <div>
                      <p className="text-xs font-semibold text-white">{i.display_name}</p>
                      <p className="text-[10px] font-mono text-slate-500">{i.category}</p>
                    </div>
                  </div>
                  <StatusBadge label={i.last_check_status || (i.configured ? "configured" : "unconfigured")} />
                </div>
                <div className="text-[10px] font-mono text-slate-400">
                  Env vars: {i.required_env_vars.join(", ")}
                </div>
                <div className="flex flex-wrap gap-1">
                  {i.capabilities.map((cap) => (
                    <span
                      key={cap}
                      className="text-[10px] px-1.5 py-0.5 rounded bg-navy-900 border border-slate-700/50 text-slate-300"
                    >
                      {cap}
                    </span>
                  ))}
                </div>
                {(checkNotes[i.name] || i.last_check_message) && (
                  <p className="text-[11px] text-slate-300 bg-navy-900/70 rounded p-2 border border-slate-800">
                    {checkNotes[i.name] || i.last_check_message}
                  </p>
                )}
              </div>
              {canOperate && (
                <button
                  disabled={checking === i.name}
                  onClick={() => probe(i.name)}
                  className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-700/70 hover:border-cyan-500/50 bg-navy-900 px-3 py-1.5 text-[11px] text-slate-200 disabled:opacity-50"
                >
                  <RefreshCw className={`w-3 h-3 ${checking === i.name ? "animate-spin" : ""}`} />
                  Test Live Connection
                </button>
              )}
            </div>
          ))}
        </div>
      </Panel>

      <Panel title="Registered Tool Policy Matrix" subtitle="Least-privilege RBAC and explicit approval requirements">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-700/40 text-[10px] font-mono uppercase text-slate-400">
                <th className="py-2 pr-3">Tool</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Risk</th>
                <th className="py-2 pr-3">Min Role</th>
                <th className="py-2 pr-3">Approval</th>
                <th className="py-2">Availability</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {tools.map((t) => (
                <tr key={t.name}>
                  <td className="py-2 pr-3 font-mono text-cyan-200">{t.name}</td>
                  <td className="py-2 pr-3 text-slate-400">{t.category}</td>
                  <td className="py-2 pr-3">
                    <StatusBadge label={t.risk_level} />
                  </td>
                  <td className="py-2 pr-3 font-mono text-[11px] text-slate-300">{t.min_role}</td>
                  <td className="py-2 pr-3">
                    <StatusBadge label={t.requires_approval ? "approval_required" : "ok"} />
                  </td>
                  <td className="py-2 text-[11px] text-slate-400">
                    {t.available ? "Ready" : t.availability_note || "Disabled"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel
        title="MCP-Compatible Tool Schema Export"
        subtitle="JSON-RPC 2.0 `tools/list` definitions"
        right={<Code2 className="w-4 h-4 text-cyan-400" />}
      >
        <pre className="text-[10px] font-mono bg-navy-950 border border-slate-800 rounded-lg p-3 overflow-x-auto max-h-64 text-slate-300">
          {mcpJson || "Loading schema..."}
        </pre>
      </Panel>
    </div>
  );
}
