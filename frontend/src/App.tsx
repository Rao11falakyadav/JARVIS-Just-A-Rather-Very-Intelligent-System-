import {
  Activity,
  Bot,
  Brain,
  Cpu,
  History,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Plug,
  Settings,
  ShieldAlert,
  Sparkles,
  Wifi,
  WifiOff,
} from "lucide-react";
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { LoginScreen } from "./components/LoginScreen";
import { api, getStoredToken, setStoredToken } from "./lib/api";
import { startMicSession, stopSpeaking, type MicSession, type VoiceState } from "./lib/voice";
import { wsClient } from "./lib/ws";
const AgentWorkspacePage = lazy(() => import("./pages/AgentWorkspacePage").then((m) => ({ default: m.AgentWorkspacePage })));
const ChatVoicePage = lazy(() => import("./pages/ChatVoicePage").then((m) => ({ default: m.ChatVoicePage })));
const DashboardPage = lazy(() => import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const IntegrationsPage = lazy(() => import("./pages/IntegrationsPage").then((m) => ({ default: m.IntegrationsPage })));
const MemoryManagerPage = lazy(() => import("./pages/MemoryManagerPage").then((m) => ({ default: m.MemoryManagerPage })));
const SettingsPage = lazy(() => import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage })));
const SystemMonitorPage = lazy(() => import("./pages/SystemMonitorPage").then((m) => ({ default: m.SystemMonitorPage })));
const TaskHistoryPage = lazy(() => import("./pages/TaskHistoryPage").then((m) => ({ default: m.TaskHistoryPage })));
import type {
  ApprovalRequest,
  HealthStatus,
  IntegrationItem,
  PageId,
  TaskItem,
  ToolSpec,
  User,
} from "./types/jarvis";

const NAV_ITEMS: { id: PageId; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "chat", label: "Chat & Voice", icon: MessageSquare },
  { id: "agent", label: "Agent Workspace", icon: Bot },
  { id: "tasks", label: "Task History", icon: History },
  { id: "memory", label: "Memory Manager", icon: Brain },
  { id: "integrations", label: "Integrations", icon: Plug },
  { id: "monitor", label: "System Monitor", icon: Activity },
  { id: "settings", label: "Settings", icon: Settings },
];

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [page, setPage] = useState<PageId>("dashboard");
  const [wsConnected, setWsConnected] = useState(false);
  const [theme, setTheme] = useState<"doomsday" | "stark">(() => {
    const saved = localStorage.getItem("jarvis_theme");
    return saved === "stark" ? "stark" : "doomsday";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("jarvis_theme", theme);
  }, [theme]);

  const toggleTheme = () => setTheme((prev) => (prev === "doomsday" ? "stark" : "doomsday"));

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [pendingApprovals, setPendingApprovals] = useState<ApprovalRequest[]>([]);
  const [tools, setTools] = useState<ToolSpec[]>([]);
  const [integrations, setIntegrations] = useState<IntegrationItem[]>([]);
  const [memoryStats, setMemoryStats] = useState<{
    total_memory_items: number;
    document_count: number;
    vector_count: number;
    vector_backend: string;
    embedding_provider: string;
  } | null>(null);

  // Voice state shared across Dashboard & Chat/Voice
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const [voiceLevel, setVoiceLevel] = useState(0);
  const [interimTranscript, setInterimTranscript] = useState("");
  const [lastVadNote, setLastVadNote] = useState("");
  const micRef = useRef<MicSession | null>(null);

  const refreshCore = useCallback(async () => {
    const [h, t, a, tl, ig, ms] = await Promise.all([
      api.healthStatus(),
      api.listTasks(),
      api.listPendingApprovals(),
      api.listTools(),
      api.listIntegrations(),
      api.memoryStats(),
    ]);
    setHealth(h);
    setTasks(t);
    setPendingApprovals(a);
    setTools(tl.tools);
    setIntegrations(ig);
    setMemoryStats(ms);
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setAuthChecked(true);
      return;
    }
    api
      .me()
      .then((u) => {
        setUser(u);
      })
      .catch(() => {
        setStoredToken(null);
      })
      .finally(() => setAuthChecked(true));
  }, []);

  useEffect(() => {
    if (!user) return;
    refreshCore().catch(() => {});

    const offStatus = wsClient.onStatus(setWsConnected);
    const offEvent = wsClient.onEvent((evt) => {
      if (evt.type === "system.metrics" && evt.data.system) {
        setHealth((prev) =>
          prev
            ? {
                ...prev,
                system: evt.data.system as HealthStatus["system"],
                ollama: { ...prev.ollama, online: Boolean(evt.data.ollama_online) },
              }
            : prev
        );
      } else if (evt.type === "task.updated" || evt.type === "approval.requested") {
        api.listTasks().then(setTasks).catch(() => {});
        api.listPendingApprovals().then(setPendingApprovals).catch(() => {});
        api.memoryStats().then(setMemoryStats).catch(() => {});
      }
    });
    wsClient.connect();

    const timer = window.setInterval(() => {
      api.healthStatus().then(setHealth).catch(() => {});
    }, 15000);

    return () => {
      offStatus();
      offEvent();
      wsClient.disconnect();
      clearInterval(timer);
    };
  }, [user, refreshCore]);

  const handleTaskUpdated = (task: TaskItem) => {
    setTasks((prev) => {
      const rest = prev.filter((x) => x.id !== task.id);
      return [task, ...rest];
    });
    setSelectedTaskId(task.id);
    api.listPendingApprovals().then(setPendingApprovals).catch(() => {});
    api.memoryStats().then(setMemoryStats).catch(() => {});
  };

  const handleQuickCommand = async (text: string) => {
    const task = await api.createTask(text);
    handleTaskUpdated(task);
  };

  const handleDecideApproval = async (id: number, decision: "approve" | "reject", note: string) => {
    const task = await api.decideApproval(id, decision, note);
    handleTaskUpdated(task);
    await refreshCore();
  };

  const handleStartVoice = async () => {
    try {
      setInterimTranscript("");
      setVoiceState("listening");
      const session = await startMicSession({
        preferBrowserStt: true,
        onLevel: (lvl) => setVoiceLevel(lvl),
        onInterimTranscript: (txt) => setInterimTranscript(txt),
      });
      micRef.current = session;
    } catch (err) {
      setVoiceState("idle");
      setLastVadNote(`Microphone unavailable: ${err instanceof Error ? err.message : "permission denied"}`);
    }
  };

  const handleStopVoice = async (): Promise<string> => {
    const session = micRef.current;
    if (!session) {
      setVoiceState("idle");
      return "";
    }
    micRef.current = null;
    setVoiceState("processing");
    const res = await session.stop();
    setLastVadNote(res.vadSummary ? `${res.vadSummary} · STT=${res.engine}` : `STT=${res.engine}`);
    setVoiceState("idle");
    return res.transcript;
  };

  const handleToggleDashboardVoice = async () => {
    if (voiceState === "listening") {
      const transcript = await handleStopVoice();
      if (transcript.trim() && user && user.role !== "viewer") {
        await handleQuickCommand(transcript.trim());
      }
    } else {
      await handleStartVoice();
    }
  };

  const logout = () => {
    wsClient.disconnect();
    stopSpeaking();
    setStoredToken(null);
    setUser(null);
  };

  if (!authChecked) {
    return (
      <div className="min-h-screen bg-navy-950 flex items-center justify-center text-xs font-mono text-slate-400">
        Initializing JARVIS console...
      </div>
    );
  }

  if (!user) {
    return (
      <LoginScreen
        theme={theme}
        onToggleTheme={toggleTheme}
        onAuthenticated={(u) => setUser(u)}
      />
    );
  }

  const canOperate = user.role === "operator" || user.role === "admin";
  const canAdmin = user.role === "admin";

  const activeRunningTask = tasks.find((t) => t.status === "RUNNING" || t.status === "PLANNING");
  return (
    <div className="min-h-screen bg-navy-950 text-slate-100 flex">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 border-r border-slate-800/80 bg-navy-900/95 hidden md:flex flex-col shadow-[inset_-1px_0_0_rgba(255,255,255,0.03)]">
        <div className="px-5 py-4 border-b border-slate-800/80 bg-gradient-to-b from-white/[0.03] to-transparent">
          <div className="flex items-center gap-3">
            <div className="relative w-9 h-9 flex items-center justify-center">
              <svg viewBox="0 0 40 40" className="absolute inset-0 w-full h-full orb-spin-slow">
                <polygon
                  points="20,3 35,11.5 35,28.5 20,37 5,28.5 5,11.5"
                  fill="none"
                  stroke="rgb(var(--sec-400))"
                  strokeOpacity="0.7"
                  strokeWidth="1.2"
                />
              </svg>
              <div className="w-6 h-6 rounded-sm bg-cyan-500/15 border border-cyan-400/45 flex items-center justify-center shadow-[0_0_14px_var(--glow-primary)]">
                <Cpu className="w-3.5 h-3.5 text-cyan-300" />
              </div>
            </div>
            <div>
              <p className="font-display text-base font-bold tracking-[0.28em] text-white leading-none">JARVIS</p>
              <p className="text-[9px] font-mono uppercase tracking-[0.16em] text-slate-400 mt-1">
                {theme === "doomsday" ? "Crimson Command Skin" : "Stark HUD Skin"}
              </p>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = page === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setPage(item.id)}
                className={`relative w-full flex items-center justify-between rounded-md px-3 py-2 text-xs tracking-wide transition-all duration-150 ${
                  active
                    ? "bg-cyan-500/12 text-cyan-100 border border-cyan-500/35 shadow-[inset_0_1px_0_var(--panel-specular)]"
                    : "text-slate-400 hover:text-slate-100 hover:bg-navy-800/70 hover:translate-x-0.5 border border-transparent"
                }`}
              >
                {active && (
                  <span className="absolute left-0 top-1.5 bottom-1.5 w-0.5 bg-cyan-400 shadow-[0_0_10px_var(--glow-primary)]" />
                )}
                <span className="inline-flex items-center gap-2.5">
                  <Icon className={`w-4 h-4 transition-colors ${active ? "text-cyan-300" : ""}`} />
                  {item.label}
                </span>
                {item.id === "agent" && pendingApprovals.length > 0 && (
                  <span className="text-[10px] font-mono bg-amber-500/20 text-amber-300 border border-amber-500/40 rounded px-1.5">
                    {pendingApprovals.length}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800/80 space-y-2">
          <div className="px-2.5 py-2 rounded-lg bg-navy-950/70 border border-slate-800/80 text-[11px]">
            <p className="text-slate-200 font-medium truncate">{user.username}</p>
            <p className="font-mono text-[10px] text-cyan-300 uppercase">{user.role}</p>
          </div>
          <button
            onClick={logout}
            className="w-full flex items-center justify-center gap-2 rounded-lg border border-slate-700/60 hover:border-rose-500/40 hover:text-rose-300 py-1.5 text-xs text-slate-400 transition-colors"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 canvas-atmosphere">
        <header className="relative h-14 border-b border-slate-800/80 bg-navy-900/70 px-4 flex items-center justify-between gap-3 sticky top-0 z-20 backdrop-blur-md">
          {activeRunningTask && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-navy-800 bar-flow" />
          )}
          <div className="flex items-center gap-3 min-w-0">
            <h1 className="font-display text-base font-semibold tracking-[0.14em] uppercase text-white truncate">
              {NAV_ITEMS.find((n) => n.id === page)?.label}
            </h1>
            {/* Mobile quick nav */}
            <select
              value={page}
              onChange={(e) => setPage(e.target.value as PageId)}
              className="md:hidden rounded bg-navy-950 border border-slate-700 text-xs px-2 py-1 text-slate-200"
            >
              {NAV_ITEMS.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-3 text-[11px] font-mono">
            <button
              type="button"
              onClick={toggleTheme}
              title="Switch visual skin. JARVIS stays the assistant."
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-slate-600/70 bg-navy-950/80 text-slate-300 hover:border-cyan-400/55 hover:text-cyan-100 transition-all text-[10px] uppercase tracking-[0.14em]"
            >
              <Sparkles className="w-3 h-3" />
              {theme === "doomsday" ? "DOOMSDAY" : "STARK HUD"}
            </button>
            {pendingApprovals.length > 0 && (
              <button
                onClick={() => setPage("agent")}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-amber-500/45 bg-amber-950/35 text-amber-200 hover:bg-amber-900/40 transition-colors"
              >
                <ShieldAlert className="w-3.5 h-3.5 text-amber-400" /> {pendingApprovals.length} Approval
              </button>
            )}
            <span className="hidden sm:inline-flex items-center gap-2 text-slate-300">
              <span className="relative flex w-2 h-2">
                {health?.ollama.online && (
                  <span className="absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75 status-ping-ring" />
                )}
                <span
                  className={`relative inline-flex w-2 h-2 rounded-full ${health?.ollama.online ? "bg-emerald-400" : "bg-rose-400"}`}
                />
              </span>
              {health?.ollama.online ? health.ollama.configured_model : "Ollama Offline"}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded border transition-colors ${
                wsConnected
                  ? "border-cyan-500/35 bg-cyan-950/30 text-cyan-300"
                  : "border-slate-700 bg-navy-950 text-slate-500"
              }`}
            >
              {wsConnected ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
              {wsConnected ? "LIVE" : "RECONNECTING"}
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-5 overflow-y-auto">
          <ErrorBoundary resetKey={page} label={NAV_ITEMS.find((n) => n.id === page)?.label}>
          <Suspense fallback={<div className="p-8 text-xs font-mono text-cyan-300">Loading JARVIS module…</div>}>
          <div key={page} className="animate-page-enter">
          {page === "dashboard" && (
            <DashboardPage
              health={health}
              tasks={tasks}
              pendingApprovals={pendingApprovals}
              tools={tools}
              integrations={integrations}
              memoryStats={memoryStats}
              voiceState={voiceState}
              voiceLevel={voiceLevel}
              canOperate={canOperate}
              canAdmin={canAdmin}
              onToggleListen={handleToggleDashboardVoice}
              onStopSpeak={() => {
                stopSpeaking();
                setVoiceState("idle");
              }}
              onQuickCommand={handleQuickCommand}
              onDecideApproval={handleDecideApproval}
              onNavigate={setPage}
              onSelectTask={setSelectedTaskId}
            />
          )}
          {page === "chat" && (
            <ChatVoicePage
              health={health}
              canOperate={canOperate}
              voiceState={voiceState}
              voiceLevel={voiceLevel}
              interimTranscript={interimTranscript}
              lastVadNote={lastVadNote}
              onStartVoice={handleStartVoice}
              onStopVoice={handleStopVoice}
              onStopSpeak={() => {
                stopSpeaking();
                setVoiceState("idle");
              }}
              onTaskUpdated={handleTaskUpdated}
            />
          )}
          {page === "agent" && (
            <AgentWorkspacePage
              tasks={tasks}
              selectedTaskId={selectedTaskId}
              canOperate={canOperate}
              canAdmin={canAdmin}
              onSelectTask={setSelectedTaskId}
              onCreateTask={handleQuickCommand}
              onDecideApproval={handleDecideApproval}
            />
          )}
          {page === "tasks" && (
            <TaskHistoryPage tasks={tasks} onSelectTask={setSelectedTaskId} onNavigate={setPage} />
          )}
          {page === "memory" && <MemoryManagerPage canOperate={canOperate} />}
          {page === "integrations" && (
            <IntegrationsPage
              integrations={integrations}
              tools={tools}
              canOperate={canOperate}
              onRefresh={refreshCore}
            />
          )}
          {page === "monitor" && <SystemMonitorPage canAdmin={canAdmin} />}
          {page === "settings" && <SettingsPage currentUser={user} />}
          </div>
          </Suspense>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
export default App;
