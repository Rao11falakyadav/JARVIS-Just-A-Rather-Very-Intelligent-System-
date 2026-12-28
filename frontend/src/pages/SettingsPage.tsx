import { KeyRound, Save, UserPlus } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Panel } from "../components/Panel";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../lib/api";
import type { User } from "../types/jarvis";

export function SettingsPage({ currentUser }: { currentUser: User }) {
  const isAdmin = currentUser.role === "admin";
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [ollamaModel, setOllamaModel] = useState("");
  const [numCtx, setNumCtx] = useState(2048);
  const [autoMemory, setAutoMemory] = useState(true);
  const [browserAuto, setBrowserAuto] = useState(true);
  const [desktopAuto, setDesktopAuto] = useState(false);
  const [msg, setMsg] = useState("");

  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [newUsername, setNewUsername] = useState("");
  const [newUserPw, setNewUserPw] = useState("");
  const [newUserRole, setNewUserRole] = useState<"viewer" | "operator" | "admin">("operator");

  useEffect(() => {
    api.getSettings().then((s) => {
      setSettings(s);
      setOllamaModel(String(s.ollama_model || ""));
      setNumCtx(Number(s.ollama_num_ctx || 2048));
      setAutoMemory(Boolean(s.auto_memory_enabled));
      setBrowserAuto(Boolean(s.enable_browser_automation));
      setDesktopAuto(Boolean(s.enable_desktop_automation));
    });
    if (isAdmin) {
      api.listUsers().then(setUsers).catch(() => {});
    }
  }, [isAdmin]);

  const saveRuntime = async (e: FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      const updated = await api.updateSettings({
        ollama_model: ollamaModel.trim(),
        ollama_num_ctx: numCtx,
        auto_memory_enabled: autoMemory,
        enable_browser_automation: browserAuto,
        enable_desktop_automation: desktopAuto,
      });
      setSettings(updated);
      setMsg("Runtime settings saved and audited.");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Save failed");
    }
  };

  const changePw = async (e: FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await api.changePassword(curPw, newPw);
      setCurPw("");
      setNewPw("");
      setMsg("Password updated.");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Password change failed");
    }
  };

  const addUser = async (e: FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await api.createUser(newUsername.trim(), newUserPw, newUserRole);
      setNewUsername("");
      setNewUserPw("");
      setUsers(await api.listUsers());
      setMsg("User created.");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "User creation failed");
    }
  };

  return (
    <div className="space-y-4">
      {msg && (
        <div className="rounded-lg border border-cyan-500/40 bg-cyan-950/30 px-3.5 py-2 text-xs text-cyan-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel title="Environment & Runtime Configuration" subtitle="Safe non-secret view of active deployment config" className="lg:col-span-7">
          <form onSubmit={saveRuntime} className="space-y-3 text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="space-y-1">
                <span className="text-[10px] font-mono uppercase text-slate-400">Ollama Model</span>
                <input
                  disabled={!isAdmin}
                  value={ollamaModel}
                  onChange={(e) => setOllamaModel(e.target.value)}
                  className="w-full rounded-lg bg-navy-950 border border-slate-700 px-3 py-2 font-mono text-slate-100 disabled:opacity-60"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[10px] font-mono uppercase text-slate-400">Context Window (num_ctx)</span>
                <input
                  type="number"
                  disabled={!isAdmin}
                  min={512}
                  max={16384}
                  step={512}
                  value={numCtx}
                  onChange={(e) => setNumCtx(Number(e.target.value))}
                  className="w-full rounded-lg bg-navy-950 border border-slate-700 px-3 py-2 font-mono text-slate-100 disabled:opacity-60"
                />
              </label>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
              <label className="flex items-center gap-2 rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
                <input type="checkbox" disabled={!isAdmin} checked={autoMemory} onChange={(e) => setAutoMemory(e.target.checked)} />
                <span>Auto Execution Memory</span>
              </label>
              <label className="flex items-center gap-2 rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
                <input type="checkbox" disabled={!isAdmin} checked={browserAuto} onChange={(e) => setBrowserAuto(e.target.checked)} />
                <span>Browser Tool</span>
              </label>
              <label className="flex items-center gap-2 rounded-lg bg-navy-950/60 border border-slate-800 p-2.5">
                <input type="checkbox" disabled={!isAdmin} checked={desktopAuto} onChange={(e) => setDesktopAuto(e.target.checked)} />
                <span>Desktop PyAutoGUI</span>
              </label>
            </div>

            {isAdmin && (
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-4 py-2 text-xs shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]"
              >
                <Save className="w-3.5 h-3.5" /> Save Runtime Settings
              </button>
            )}
          </form>

          {settings && (
            <div className="mt-4 pt-4 border-t border-slate-700/35 space-y-2 text-[11px] font-mono text-slate-300">
              <p>
                <span className="text-slate-500">Environment:</span> {String(settings.env)} ·{" "}
                <span className="text-slate-500">Database:</span> {String(settings.database_dialect)}
              </p>
              <p>
                <span className="text-slate-500">Allowed Dirs:</span> {(settings.allowed_dirs as string[])?.join(", ")}
              </p>
              <p>
                <span className="text-slate-500">Allowed Commands:</span>{" "}
                {(settings.allowed_commands as string[])?.join(", ")}
              </p>
            </div>
          )}
        </Panel>

        <Panel title="Account Security" subtitle={`Signed in as ${currentUser.username} (${currentUser.role})`} className="lg:col-span-5">
          <form onSubmit={changePw} className="space-y-2.5 text-xs">
            <input
              type="password"
              required
              value={curPw}
              onChange={(e) => setCurPw(e.target.value)}
              placeholder="Current password"
              className="w-full rounded-lg bg-navy-950 border border-slate-700 px-3 py-2 text-slate-100"
            />
            <input
              type="password"
              required
              minLength={8}
              value={newPw}
              onChange={(e) => setNewPw(e.target.value)}
              placeholder="New password (min 8 chars)"
              className="w-full rounded-lg bg-navy-950 border border-slate-700 px-3 py-2 text-slate-100"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-600 bg-navy-800 hover:border-cyan-500/40 text-slate-100 font-medium px-3.5 py-2 text-xs"
            >
              <KeyRound className="w-3.5 h-3.5" /> Update Password
            </button>
          </form>
        </Panel>
      </div>

      {isAdmin && (
        <Panel title="RBAC User Management" subtitle="Create least-privilege viewer, operator, or admin accounts">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <form onSubmit={addUser} className="lg:col-span-5 space-y-2.5 text-xs">
              <input
                type="text"
                required
                minLength={3}
                value={newUsername}
                onChange={(e) => setNewUsername(e.target.value)}
                placeholder="Username"
                className="w-full rounded-lg bg-navy-950 border border-slate-700 px-3 py-2 text-slate-100"
              />
              <input
                type="password"
                required
                minLength={8}
                value={newUserPw}
                onChange={(e) => setNewUserPw(e.target.value)}
                placeholder="Password (min 8 chars)"
                className="w-full rounded-lg bg-navy-950 border border-slate-700 px-3 py-2 text-slate-100"
              />
              <select
                value={newUserRole}
                onChange={(e) => setNewUserRole(e.target.value as "viewer" | "operator" | "admin")}
                className="w-full rounded-lg bg-navy-950 border border-slate-700 px-3 py-2 text-slate-100"
              >
                <option value="viewer">viewer (read-only)</option>
                <option value="operator">operator (tasks, chat, low-risk tools)</option>
                <option value="admin">admin (approvals, users, settings)</option>
              </select>
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-3.5 py-2 text-xs shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]"
              >
                <UserPlus className="w-3.5 h-3.5" /> Create User
              </button>
            </form>
            <div className="lg:col-span-7 overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-700/40 text-[10px] font-mono uppercase text-slate-400">
                    <th className="py-2 pr-3">Username</th>
                    <th className="py-2 pr-3">Role</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="py-2 pr-3 font-mono text-slate-200">{u.username}</td>
                      <td className="py-2 pr-3 font-mono text-cyan-300">{u.role}</td>
                      <td className="py-2">
                        <StatusBadge label={u.is_active ? "ok" : "offline"} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Panel>
      )}
    </div>
  );
}
