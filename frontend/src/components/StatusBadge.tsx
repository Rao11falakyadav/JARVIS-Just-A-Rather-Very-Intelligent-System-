const STATUS_STYLES: Record<string, string> = {
  COMPLETED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  executed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  verified: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  connected: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  ok: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  APPROVED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  online: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",

  RUNNING: "bg-cyan-500/15 text-cyan-200 border-cyan-400/40",
  PLANNING: "bg-blue-500/15 text-blue-200 border-blue-400/40",
  configured: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  configured_webhook: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  configured_pending_oauth: "bg-blue-500/15 text-blue-300 border-blue-500/30",

  WAITING_FOR_APPROVAL: "bg-amber-500/15 text-amber-200 border-amber-400/45",
  approval_required: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  PENDING: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  planned: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  unconfigured: "bg-slate-500/15 text-slate-400 border-slate-600/30",
  warning: "bg-amber-500/15 text-amber-300 border-amber-500/35",

  FAILED: "bg-rose-500/15 text-rose-300 border-rose-500/35",
  failed: "bg-rose-500/15 text-rose-300 border-rose-500/35",
  REJECTED: "bg-rose-500/15 text-rose-300 border-rose-500/35",
  skipped: "bg-amber-500/10 text-amber-300 border-amber-500/30",
  error: "bg-rose-500/15 text-rose-300 border-rose-500/35",
  offline: "bg-rose-500/15 text-rose-300 border-rose-500/35",
  denied: "bg-rose-500/15 text-rose-300 border-rose-500/35",

  LOW: "bg-emerald-500/10 text-emerald-300 border-emerald-500/25",
  MEDIUM: "bg-blue-500/10 text-blue-300 border-blue-500/30",
  HIGH: "bg-amber-500/15 text-amber-300 border-amber-500/35",
  CRITICAL: "bg-rose-500/20 text-rose-200 border-rose-500/45",
};

const LIVE_DOT_COLORS: Record<string, string> = {
  RUNNING: "bg-cyan-400",
  PLANNING: "bg-blue-400",
  WAITING_FOR_APPROVAL: "bg-amber-400",
  online: "bg-emerald-400",
  connected: "bg-emerald-400",
};

export function StatusBadge({ label, className = "" }: { label: string; className?: string }) {
  const style = STATUS_STYLES[label] || "bg-slate-500/15 text-slate-300 border-slate-500/30";
  const pingColor = LIVE_DOT_COLORS[label];
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md border text-[10px] font-mono font-medium uppercase tracking-wider whitespace-nowrap transition-colors ${style} ${className}`}
    >
      {pingColor && (
        <span className="relative flex w-1.5 h-1.5">
          <span className={`absolute inline-flex h-full w-full rounded-full opacity-75 status-ping-ring ${pingColor}`} />
          <span className={`relative inline-flex rounded-full h-1.5 w-1.5 ${pingColor}`} />
        </span>
      )}
      {label.replace(/_/g, " ")}
    </span>
  );
}
