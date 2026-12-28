import type { ReactNode } from "react";

export function Panel({
  title,
  subtitle,
  right,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  right?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel-surface hud-corners rounded-lg overflow-hidden animate-panel-enter ${className}`}>
      {(title || right) && (
        <header className="flex items-center justify-between gap-3 border-b border-slate-700/35 px-4 py-3 bg-navy-950/45">
          <div className="min-w-0 flex items-center gap-2.5">
            {title && (
              <span className="w-0.5 h-3.5 bg-gradient-to-b from-cyan-300 to-cyan-600 shrink-0" />
            )}
            <div className="min-w-0">
              {title && (
                <h2 className="font-display text-[13px] font-semibold uppercase tracking-[0.18em] text-slate-100 truncate">
                  {title}
                </h2>
              )}
              {subtitle && <p className="text-[11px] text-slate-400 truncate mt-0.5">{subtitle}</p>}
            </div>
          </div>
          {right && <div className="shrink-0">{right}</div>}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}
