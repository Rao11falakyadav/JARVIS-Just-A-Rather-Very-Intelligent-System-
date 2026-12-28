import { useState } from "react";
import { Panel } from "../components/Panel";
import { StatusBadge } from "../components/StatusBadge";
import type { PageId, TaskItem } from "../types/jarvis";

const FILTERS = ["ALL", "PENDING", "PLANNING", "RUNNING", "WAITING_FOR_APPROVAL", "COMPLETED", "FAILED"];

export function TaskHistoryPage({
  tasks,
  onSelectTask,
  onNavigate,
}: {
  tasks: TaskItem[];
  onSelectTask: (id: string) => void;
  onNavigate: (page: PageId) => void;
}) {
  const [filter, setFilter] = useState("ALL");
  const filtered = filter === "ALL" ? tasks : tasks.filter((t) => t.status === filter);

  return (
    <div className="space-y-4">
      <Panel
        title="Task Execution History"
        subtitle={`${filtered.length} record(s) shown · Strictly distinguishes executed, failed, skipped, and approval-gated actions`}
      >
        <div className="flex flex-wrap gap-1.5 mb-4">
          {FILTERS.map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-2.5 py-1 rounded-md text-[10px] font-mono uppercase border transition-colors ${
                filter === f
                  ? "bg-cyan-500/15 border-cyan-400/50 text-cyan-200"
                  : "bg-navy-950/60 border-slate-700/50 text-slate-400 hover:text-slate-200"
              }`}
            >
              {f.replace(/_/g, " ")}
            </button>
          ))}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-700/40 text-[10px] font-mono uppercase tracking-wider text-slate-400">
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Request</th>
                <th className="py-2 pr-3">Intent</th>
                <th className="py-2 pr-3">Planner</th>
                <th className="py-2 pr-3">Steps</th>
                <th className="py-2 pr-3">Latency</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 text-xs">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">
                    No tasks match this filter.
                  </td>
                </tr>
              ) : (
                filtered.map((t) => (
                  <tr key={t.id} className="hover:bg-navy-850/60">
                    <td className="py-2.5 pr-3">
                      <StatusBadge label={t.status} />
                    </td>
                    <td className="py-2.5 pr-3 max-w-xs truncate text-slate-200">{t.user_request}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-400">{t.intent}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-400">{t.planner_mode}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-300">{t.steps.length}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-300">{t.total_latency_ms}ms</td>
                    <td className="py-2.5">
                      <button
                        onClick={() => {
                          onSelectTask(t.id);
                          onNavigate("agent");
                        }}
                        className="text-[11px] text-cyan-300 hover:underline"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
