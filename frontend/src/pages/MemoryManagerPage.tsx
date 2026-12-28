import { Database, FileText, Plus, Search, ShieldAlert, Trash2, Upload } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Panel } from "../components/Panel";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../lib/api";
import type { DocumentItem, MemoryItem } from "../types/jarvis";

const TIERS = ["all", "preference", "project", "execution", "short_term", "document"];

export function MemoryManagerPage({ canOperate }: { canOperate: boolean }) {
  const [tier, setTier] = useState("all");
  const [stats, setStats] = useState<{
    tier_counts: Record<string, number>;
    total_memory_items: number;
    document_count: number;
    vector_count: number;
    vector_backend: string;
    embedding_provider: string;
    embedding_dim: number;
  } | null>(null);
  const [items, setItems] = useState<MemoryItem[]>([]);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [searchQ, setSearchQ] = useState("");
  const [searchResults, setSearchResults] = useState<{
    memories: Record<string, unknown>[];
    documents: { document_id: number; filename: string; score: number; content: string; injection_flags: string[] }[];
  } | null>(null);
  const [newTier, setNewTier] = useState("preference");
  const [newKey, setNewKey] = useState("");
  const [newContent, setNewContent] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const loadAll = async () => {
    const [s, list, dList] = await Promise.all([
      api.memoryStats(),
      api.listMemories(tier === "all" ? undefined : tier),
      api.listDocuments(),
    ]);
    setStats(s);
    setItems(list);
    setDocs(dList);
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, [tier]);

  const handleAdd = async (e: FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      await api.addMemory({ tier: newTier, key: newKey.trim(), content: newContent.trim() });
      setNewKey("");
      setNewContent("");
      setFeedback({ type: "ok", text: "Memory stored in SQLite." });
      loadAll();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof Error ? err.message : "Blocked by policy" });
    }
  };

  const handleUpload = async (file: File) => {
    setFeedback(null);
    try {
      const doc = await api.uploadDocument(file);
      const warn = doc.injection_flags.length
        ? ` (Quarantined injection markers: ${doc.injection_flags.join(", ")})`
        : "";
      setFeedback({
        type: "ok",
        text: `Ingested '${doc.filename}' into ${doc.chunk_count} vector chunk(s)${warn}.`,
      });
      loadAll();
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof Error ? err.message : "Upload failed" });
    }
  };

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    if (!searchQ.trim()) return;
    const res = await api.searchMemory(searchQ.trim(), true);
    setSearchResults(res);
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="panel-surface hud-corners rounded-lg p-3.5">
          <p className="text-[10px] font-mono uppercase text-slate-400">Stored Items</p>
          <p className="text-lg font-mono text-white mt-0.5">{stats?.total_memory_items ?? "—"}</p>
        </div>
        <div className="panel-surface hud-corners rounded-lg p-3.5">
          <p className="text-[10px] font-mono uppercase text-slate-400">RAG Documents</p>
          <p className="text-lg font-mono text-white mt-0.5">{stats?.document_count ?? "—"}</p>
        </div>
        <div className="panel-surface hud-corners rounded-lg p-3.5">
          <p className="text-[10px] font-mono uppercase text-slate-400">Indexed Vectors</p>
          <p className="text-lg font-mono text-cyan-300 mt-0.5">{stats?.vector_count ?? "—"}</p>
        </div>
        <div className="panel-surface hud-corners rounded-lg p-3.5">
          <p className="text-[10px] font-mono uppercase text-slate-400">Vector Backend</p>
          <p className="text-sm font-mono text-white mt-1">
            {stats ? `${stats.vector_backend} · ${stats.embedding_provider}` : "—"}
          </p>
        </div>
      </div>

      {feedback && (
        <div
          className={`rounded-lg border px-3.5 py-2.5 text-xs ${
            feedback.type === "ok"
              ? "border-emerald-500/40 bg-emerald-950/30 text-emerald-200"
              : "border-rose-500/40 bg-rose-950/30 text-rose-200"
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Semantic Search */}
      <Panel title="Semantic Memory & RAG Search" subtitle="Searches SQLite memory tiers and FAISS vector chunks">
        <form onSubmit={handleSearch} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="Query preferences, project notes, executions, or ingested documents..."
              className="w-full rounded-lg bg-navy-950 border border-slate-700/70 pl-9 pr-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-400/70"
            />
          </div>
          <button
            type="submit"
            className="rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-4 py-2 text-xs shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]"
          >
            Search
          </button>
        </form>
        {searchResults && (
          <div className="mt-3 grid grid-cols-1 lg:grid-cols-2 gap-3">
            <div className="space-y-2">
              <p className="text-[10px] font-mono uppercase text-slate-400">
                Memory Hits ({searchResults.memories.length})
              </p>
              {searchResults.memories.map((m, idx) => (
                <div key={idx} className="rounded-lg bg-navy-950/80 border border-slate-700/40 p-2.5 text-xs">
                  <p className="font-mono text-[10px] text-cyan-300">
                    {String(m.tier)} · {String(m.key)}
                  </p>
                  <p className="text-slate-200 mt-1">{String(m.content)}</p>
                </div>
              ))}
            </div>
            <div className="space-y-2">
              <p className="text-[10px] font-mono uppercase text-slate-400">
                Document Chunks ({searchResults.documents.length})
              </p>
              {searchResults.documents.map((d, idx) => (
                <div key={idx} className="rounded-lg bg-navy-950/80 border border-slate-700/40 p-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] text-blue-300">
                      {d.filename} (score {d.score})
                    </span>
                    {d.injection_flags.length > 0 && <StatusBadge label="warning" />}
                  </div>
                  <p className="text-slate-300 mt-1 line-clamp-4">{d.content}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left: Memory items */}
        <Panel
          title="Persistent Memory Inspector"
          subtitle="Secrets, passwords, API keys, and tokens are automatically blocked"
          className="lg:col-span-7"
        >
          <div className="flex flex-wrap gap-1.5 mb-3">
            {TIERS.map((t) => (
              <button
                key={t}
                onClick={() => setTier(t)}
                className={`px-2 py-1 rounded text-[10px] font-mono uppercase border ${
                  tier === t
                    ? "bg-cyan-500/15 border-cyan-400/50 text-cyan-200"
                    : "bg-navy-950/50 border-slate-700/50 text-slate-400"
                }`}
              >
                {t}
              </button>
            ))}
          </div>

          {canOperate && (
            <form onSubmit={handleAdd} className="mb-4 rounded-lg border border-slate-700/40 bg-navy-950/60 p-3 space-y-2">
              <div className="flex gap-2">
                <select
                  value={newTier}
                  onChange={(e) => setNewTier(e.target.value)}
                  className="rounded-md bg-navy-900 border border-slate-700 px-2 py-1.5 text-xs text-slate-200"
                >
                  <option value="preference">preference</option>
                  <option value="project">project</option>
                  <option value="short_term">short_term</option>
                </select>
                <input
                  type="text"
                  required
                  value={newKey}
                  onChange={(e) => setNewKey(e.target.value)}
                  placeholder="Key (e.g. response_style)"
                  className="flex-1 rounded-md bg-navy-900 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-200"
                />
              </div>
              <textarea
                rows={2}
                required
                value={newContent}
                onChange={(e) => setNewContent(e.target.value)}
                placeholder="Memory value (do not store credentials or private tokens)..."
                className="w-full rounded-md bg-navy-900 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-200"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-md bg-gradient-to-b from-cyan-400 to-cyan-600 hover:brightness-110 text-white font-semibold px-3 py-1.5 text-xs shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]"
              >
                <Plus className="w-3.5 h-3.5" /> Save Memory
              </button>
            </form>
          )}

          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {items.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-6">No memory entries in this tier.</p>
            ) : (
              items.map((m) => (
                <div key={m.id} className="rounded-lg bg-navy-950/60 border border-slate-700/35 p-3 flex justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <Database className="w-3 h-3 text-cyan-400 shrink-0" />
                      <span className="text-xs font-mono font-medium text-slate-200 truncate">{m.key}</span>
                      <StatusBadge label={m.tier} />
                    </div>
                    <p className="text-xs text-slate-300 mt-1 whitespace-pre-wrap">{m.content}</p>
                    <p className="text-[10px] font-mono text-slate-500 mt-1">
                      scope={m.project_scope} · source={m.source}
                    </p>
                  </div>
                  {canOperate && (
                    <button
                      onClick={async () => {
                        await api.deleteMemory(m.id);
                        loadAll();
                      }}
                      className="text-slate-500 hover:text-rose-400 p-1 shrink-0"
                      title="Delete memory"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        </Panel>

        {/* Right: RAG Documents */}
        <Panel
          title="RAG Document Knowledge"
          subtitle="PDF, TXT, MD, CSV, JSON, code · Auto-quarantines prompt injection"
          className="lg:col-span-5"
          right={
            canOperate && (
              <>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".pdf,.txt,.md,.csv,.json,.log,.py,.ts,.yaml,.yml"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleUpload(f);
                    e.target.value = "";
                  }}
                />
                <button
                  onClick={() => fileRef.current?.click()}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-600 bg-navy-800 hover:border-cyan-500/45 text-slate-100 px-2.5 py-1 text-[11px] font-medium"
                >
                  <Upload className="w-3 h-3" /> Upload Doc
                </button>
              </>
            )
          }
        >
          <div className="space-y-2 max-h-[480px] overflow-y-auto pr-1">
            {docs.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-8">
                No documents indexed yet. Upload a Markdown, TXT, or PDF file to enable RAG retrieval.
              </p>
            ) : (
              docs.map((d) => (
                <div key={d.id} className="rounded-lg bg-navy-950/60 border border-slate-700/35 p-3 flex justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <FileText className="w-3.5 h-3.5 text-blue-400 shrink-0" />
                      <span className="text-xs font-medium text-slate-200 truncate">{d.filename}</span>
                    </div>
                    <p className="text-[10px] font-mono text-slate-400 mt-1">
                      {d.chunk_count} chunk(s) · {(d.size_bytes / 1024).toFixed(1)} KB · scope={d.project_scope}
                    </p>
                    {d.injection_flags.length > 0 && (
                      <p className="text-[10px] text-amber-300 mt-1 inline-flex items-center gap-1">
                        <ShieldAlert className="w-3 h-3" /> Quarantined: {d.injection_flags.join(", ")}
                      </p>
                    )}
                  </div>
                  {canOperate && (
                    <button
                      onClick={async () => {
                        await api.deleteDocument(d.id);
                        loadAll();
                      }}
                      className="text-slate-500 hover:text-rose-400 p-1 shrink-0"
                      title="Delete document & vectors"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}
