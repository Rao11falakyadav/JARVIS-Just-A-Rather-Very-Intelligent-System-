import { ShieldAlert, Check, X } from "lucide-react";
import { useState } from "react";
import type { ApprovalRequest } from "../types/jarvis";
import { StatusBadge } from "./StatusBadge";

export function ApprovalCard({
  approval,
  canDecide,
  onDecide,
}: {
  approval: ApprovalRequest;
  canDecide: boolean;
  onDecide: (id: number, decision: "approve" | "reject", note: string) => Promise<void>;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const act = async (decision: "approve" | "reject") => {
    setBusy(true);
    try {
      await onDecide(approval.id, decision, note);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="rounded-lg border border-amber-500/35 bg-amber-950/20 p-3.5 space-y-2.5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
          <span className="text-xs font-semibold text-amber-200 font-mono">{approval.tool_name}</span>
          <StatusBadge label={approval.risk_level} />
        </div>
        <span className="text-[10px] font-mono text-slate-400">#{approval.id}</span>
      </div>
      <p className="text-xs text-slate-300">{approval.reason}</p>
      <pre className="text-[11px] font-mono bg-navy-950/90 border border-slate-700/40 rounded-md p-2.5 overflow-x-auto text-slate-200 whitespace-pre-wrap">
        {approval.preview_text}
      </pre>
      {approval.status === "PENDING" && canDecide ? (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Optional reviewer note..."
            className="flex-1 min-w-[160px] rounded-md bg-navy-950 border border-slate-700/60 px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500/60"
          />
          <button
            disabled={busy}
            onClick={() => act("approve")}
            className="inline-flex items-center gap-1.5 rounded-md bg-emerald-600/90 hover:bg-emerald-500 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
          >
            <Check className="w-3.5 h-3.5" /> Approve & Execute
          </button>
          <button
            disabled={busy}
            onClick={() => act("reject")}
            className="inline-flex items-center gap-1.5 rounded-md bg-rose-600/80 hover:bg-rose-500 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
          >
            <X className="w-3.5 h-3.5" /> Reject
          </button>
        </div>
      ) : approval.status === "PENDING" ? (
        <p className="text-[11px] text-amber-300/80">Administrator role required to approve or reject this action.</p>
      ) : (
        <div className="flex items-center gap-2 text-[11px] text-slate-400">
          <StatusBadge label={approval.status} />
          <span>by {approval.decided_by || "reviewer"}</span>
        </div>
      )}
    </div>
  );
}
