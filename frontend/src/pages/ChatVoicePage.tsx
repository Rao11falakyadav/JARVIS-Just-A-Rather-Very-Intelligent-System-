import { Mic, Plus, Send, Trash2, Volume2, VolumeX } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Panel } from "../components/Panel";
import { StatusBadge } from "../components/StatusBadge";
import { VoiceOrb } from "../components/VoiceOrb";
import { api } from "../lib/api";
import { speakText, stopSpeaking, type VoiceState } from "../lib/voice";
import type { ChatMessage, Conversation, HealthStatus, TaskItem } from "../types/jarvis";

export function ChatVoicePage({
  health,
  canOperate,
  voiceState,
  voiceLevel,
  interimTranscript,
  lastVadNote,
  onStartVoice,
  onStopVoice,
  onStopSpeak,
  onTaskUpdated,
}: {
  health: HealthStatus | null;
  canOperate: boolean;
  voiceState: VoiceState;
  voiceLevel: number;
  interimTranscript: string;
  lastVadNote: string;
  onStartVoice: () => void;
  onStopVoice: () => Promise<string>;
  onStopSpeak: () => void;
  onTaskUpdated: (task: TaskItem) => void;
}) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const loadConversations = async () => {
    try {
      const list = await api.listConversations();
      setConversations(list);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    if (activeConvId === null) {
      setMessages([]);
      return;
    }
    api
      .getMessages(activeConvId)
      .then(setMessages)
      .catch(() => setMessages([]));
  }, [activeConvId]);

  const sendText = async (text: string, mode: "text" | "voice" = "text") => {
    if (!text.trim() || !canOperate) return;
    setError("");
    setSending(true);
    try {
      const res = await api.sendChat({
        message: text.trim(),
        conversation_id: activeConvId,
        input_mode: mode,
      });
      setActiveConvId(res.conversation_id);
      const updatedMsgs = await api.getMessages(res.conversation_id);
      setMessages(updatedMsgs);
      onTaskUpdated(res.task);
      await loadConversations();
      if (autoSpeak && res.assistant_message?.content) {
        await speakText(res.assistant_message.content);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const txt = draft;
    setDraft("");
    await sendText(txt, "text");
  };

  const handleToggleListen = async () => {
    if (voiceState === "listening") {
      const transcript = await onStopVoice();
      if (transcript.trim()) {
        await sendText(transcript.trim(), "voice");
      }
    } else {
      onStartVoice();
    }
  };

  const deleteConv = async (id: number) => {
    await api.deleteConversation(id);
    if (activeConvId === id) {
      setActiveConvId(null);
      setMessages([]);
    }
    loadConversations();
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 h-[calc(100vh-120px)] min-h-[540px]">
      {/* Left: Conversations */}
      <Panel
        title="Conversations"
        className="lg:col-span-3 flex flex-col"
        right={
          <button
            onClick={() => setActiveConvId(null)}
            className="inline-flex items-center gap-1 text-[11px] text-cyan-300 hover:underline"
          >
            <Plus className="w-3.5 h-3.5" /> New
          </button>
        }
      >
        <div className="space-y-1.5 max-h-[460px] overflow-y-auto">
          {conversations.length === 0 ? (
            <p className="text-xs text-slate-400 py-4 text-center">No saved threads yet.</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                className={`group flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 border text-xs cursor-pointer ${
                  activeConvId === c.id
                    ? "bg-cyan-500/10 border-cyan-500/40 text-cyan-100"
                    : "bg-navy-950/50 border-slate-800/80 text-slate-300 hover:bg-navy-850"
                }`}
                onClick={() => setActiveConvId(c.id)}
              >
                <div className="min-w-0">
                  <p className="truncate font-medium">{c.title}</p>
                  <p className="text-[10px] font-mono text-slate-500">{c.message_count} msg(s)</p>
                </div>
                {canOperate && (
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteConv(c.id);
                    }}
                    className="opacity-0 group-hover:opacity-100 text-slate-500 hover:text-rose-400 p-1"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </Panel>

      {/* Center: Thread */}
      <div className="lg:col-span-6 panel-surface hud-corners rounded-lg flex flex-col overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-700/35 px-4 py-3">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-200">
              JARVIS Dialogue Channel
            </h2>
            <p className="text-[11px] text-slate-400">
              Every request runs through the autonomous planning & permission pipeline.
            </p>
          </div>
          <button
            onClick={() => {
              if (autoSpeak) stopSpeaking();
              setAutoSpeak(!autoSpeak);
            }}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-700/60 bg-navy-950 px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-500/40"
          >
            {autoSpeak ? <Volume2 className="w-3.5 h-3.5 text-cyan-300" /> : <VolumeX className="w-3.5 h-3.5 text-slate-500" />}
            {autoSpeak ? "Auto-Speak On" : "Muted"}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 space-y-2">
              <Mic className="w-7 h-7 text-cyan-500/60" />
              <p className="text-sm text-slate-300">Start speaking or enter an instruction below.</p>
              <p className="text-xs max-w-sm">
                JARVIS distinguishes planned, executed, failed, and approval-required actions honestly.
              </p>
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`flex flex-col animate-msg-enter ${m.role === "user" ? "items-end" : "items-start"}`}
              >
                <div
                  className={`max-w-[88%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed border whitespace-pre-wrap ${
                    m.role === "user"
                      ? "bg-cyan-500/15 border-cyan-500/35 text-cyan-50"
                      : "bg-navy-950/90 border-slate-700/50 text-slate-200"
                  }`}
                >
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                      {m.role === "user" ? `You · ${m.input_mode || "text"}` : "JARVIS"}
                    </span>
                    {Boolean(m.metadata_json?.status) && (
                      <StatusBadge label={String(m.metadata_json?.status)} />
                    )}
                    {Boolean(m.metadata_json?.planner_mode) && (
                      <span className="text-[10px] font-mono text-slate-500">
                        {String(m.metadata_json?.planner_mode)}
                      </span>
                    )}
                  </div>
                  {m.content}
                </div>
              </div>
            ))
          )}
          {sending && (
            <div className="inline-flex items-center gap-2 rounded-lg border border-cyan-500/25 bg-cyan-950/20 px-3 py-2 text-xs font-mono text-cyan-200 animate-msg-enter">
              <span className="inline-flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 typing-dot-1" />
                <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 typing-dot-2" />
                <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 typing-dot-3" />
              </span>
              Running LangGraph pipeline (intent → context → plan → permission → execution)
            </div>
          )}
          {error && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-950/30 p-2.5 text-xs text-rose-200">
              {error}
            </div>
          )}
        </div>

        <form onSubmit={handleSubmit} className="border-t border-slate-700/35 p-3 flex items-center gap-2 bg-navy-900/60">
          <input
            type="text"
            disabled={!canOperate || sending}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Message JARVIS or use the Voice Orb →"
            className="flex-1 rounded-lg bg-navy-950 border border-slate-700/70 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-400/70"
          />
          <button
            type="submit"
            disabled={!canOperate || sending || !draft.trim()}
            className="inline-flex items-center gap-1.5 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-3.5 py-2 text-xs shadow-[inset_0_1px_0_rgba(255,255,255,0.2)] disabled:opacity-40"
          >
            <Send className="w-3.5 h-3.5" /> Send
          </button>
        </form>
      </div>

      {/* Right: Voice Intelligence Panel */}
      <Panel title="Voice Intelligence" subtitle="Interruptible barge-in TTS & live RMS VAD" className="lg:col-span-3">
        <div className="flex flex-col items-center space-y-5">
          <VoiceOrb
            state={voiceState}
            level={voiceLevel}
            onToggleListen={handleToggleListen}
            onStopSpeak={onStopSpeak}
          />
          {interimTranscript && (
            <div className="w-full rounded-lg border border-cyan-500/30 bg-cyan-950/20 p-2.5">
              <p className="text-[10px] font-mono uppercase text-cyan-300">Live Transcript</p>
              <p className="text-xs text-slate-100 mt-1">{interimTranscript}</p>
            </div>
          )}
          {lastVadNote && (
            <div className="w-full rounded-lg border border-slate-700/40 bg-navy-950/70 p-2.5 text-[11px] font-mono text-slate-300">
              {lastVadNote}
            </div>
          )}
          <div className="w-full space-y-2 pt-2 border-t border-slate-700/35 text-[11px]">
            <div>
              <p className="font-mono uppercase text-slate-500 text-[10px]">STT Engine</p>
              <p className="text-slate-200 font-mono">{health?.voice.stt.active_backend || "—"}</p>
              <p className="text-slate-400 text-[10px] mt-0.5">{health?.voice.stt.note}</p>
            </div>
            <div>
              <p className="font-mono uppercase text-slate-500 text-[10px]">TTS Engine</p>
              <p className="text-slate-200 font-mono">{health?.voice.tts.active_backend || "—"}</p>
              <p className="text-slate-400 text-[10px] mt-0.5">{health?.voice.tts.note}</p>
            </div>
          </div>
        </div>
      </Panel>
    </div>
  );
}
