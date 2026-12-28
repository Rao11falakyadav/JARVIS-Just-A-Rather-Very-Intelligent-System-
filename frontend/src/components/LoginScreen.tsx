import { Eye, EyeOff, Loader2, Lock, ShieldCheck, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, setStoredToken } from "../lib/api";
import type { User } from "../types/jarvis";

export function LoginScreen({
  theme,
  onToggleTheme,
  onAuthenticated,
}: {
  theme: "doomsday" | "stark";
  onToggleTheme: () => void;
  onAuthenticated: (user: User) => void;
}) {
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.login(username.trim(), password);
      setStoredToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen login-grid-bg flex items-center justify-center p-4 relative">
      <button
        type="button"
        onClick={onToggleTheme}
        className="absolute top-5 right-5 inline-flex items-center gap-1.5 rounded-md border border-slate-600/70 bg-navy-900/80 px-3 py-1.5 text-[10px] font-mono uppercase tracking-[0.18em] text-slate-300 hover:border-cyan-400/55 hover:text-cyan-100 transition-all backdrop-blur-md"
      >
        <Sparkles className="w-3 h-3" />
        {theme === "doomsday" ? "Doomsday Skin" : "Stark HUD Skin"}
      </button>

      <div className="w-full max-w-md panel-surface hud-corners rounded-lg p-8 space-y-6 animate-panel-enter">
        <div className="space-y-3 text-center">
          <div className="relative inline-flex items-center justify-center w-20 h-20">
            <svg viewBox="0 0 80 80" className="absolute inset-0 w-full h-full orb-spin-slow">
              <circle
                cx="40"
                cy="40"
                r="36"
                fill="none"
                stroke="rgb(var(--pri-400))"
                strokeOpacity="0.55"
                strokeWidth="1.5"
                strokeDasharray="24 18 10 18"
              />
            </svg>
            <svg viewBox="0 0 80 80" className="absolute inset-1.5 w-[calc(100%-12px)] h-[calc(100%-12px)] orb-spin-rev">
              <polygon
                points="40,8 68,24 68,56 40,72 12,56 12,24"
                fill="none"
                stroke="rgb(var(--sec-400))"
                strokeOpacity="0.55"
                strokeWidth="1.2"
              />
            </svg>
            <div className="inline-flex items-center justify-center w-11 h-11 rounded-xl bg-cyan-500/15 border border-cyan-400/40 text-cyan-300 shadow-[0_0_24px_var(--glow-primary)]">
              <ShieldCheck className="w-5 h-5" />
            </div>
          </div>
          <div>
            <p className="text-[9px] font-mono uppercase tracking-[0.28em] text-slate-400 mb-1">
              {theme === "doomsday" ? "JARVIS · Crimson Command Console" : "JARVIS · Stark HUD Console"}
            </p>
            <h1 className="font-display text-3xl font-bold tracking-[0.32em] text-white">J.A.R.V.I.S.</h1>
            <p className="text-xs text-slate-400 mt-1">
              Local-First Autonomous AI Operating System
            </p>
          </div>
        </div>

        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono uppercase tracking-[0.16em] text-slate-400">
              Operator ID
            </label>
            <input
              type="text"
              required
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full rounded-lg bg-navy-950/90 border border-slate-700/70 px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-cyan-400/75 focus:ring-2 focus:ring-cyan-500/20 transition-all"
            />
          </div>
          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono uppercase tracking-[0.16em] text-slate-400">
              Authorization Key
            </label>
            <div className="relative">
              <input
                type={showPw ? "text" : "password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg bg-navy-950/90 border border-slate-700/70 pl-3.5 pr-10 py-2.5 text-sm text-slate-100 focus:outline-none focus:border-cyan-400/75 focus:ring-2 focus:ring-cyan-500/20 transition-all"
              />
              <button
                type="button"
                onClick={() => setShowPw(!showPw)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-500 hover:text-cyan-300 transition-colors p-1"
                aria-label={showPw ? "Hide password" : "Show password"}
              >
                {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>
          {error && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-3 py-2 text-xs text-rose-200 animate-msg-enter">
              {error}
            </div>
          )}
          <button
            type="submit"
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold py-2.5 text-sm tracking-wide transition-all shadow-[inset_0_1px_0_rgba(255,255,255,0.22),0_8px_24px_-8px_var(--glow-primary)] active:scale-[0.99] disabled:opacity-50"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Lock className="w-4 h-4" />}
            {loading ? "Verifying Clearance..." : "Engage Command Console"}
          </button>
        </form>

        <div className="rounded-lg border border-slate-700/40 bg-navy-950/80 p-3 text-[11px] text-slate-400 leading-relaxed">
          Bootstrap credentials are saved locally in{" "}
          <code className="text-cyan-300">data/initial_admin_credentials.txt</code> when{" "}
          <code className="text-blue-300">JARVIS_ADMIN_PASSWORD</code> is blank in{" "}
          <code className="text-slate-200">.env</code>.
        </div>
      </div>
    </div>
  );
}
