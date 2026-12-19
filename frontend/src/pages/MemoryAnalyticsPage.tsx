import React, { useEffect, useState } from "react";
import { Brain, Database, Loader2, Search, ShieldCheck, Sparkles } from "lucide-react";
import { api, ApiError } from "../api/client";
import type { Business, MemoryAuditLog, RetrievedMemoryItem } from "../types";

export const MemoryAnalyticsPage: React.FC<{ business: Business | null }> = ({ business }) => {
  const [query, setQuery] = useState("What previous negotiated prices and concessions were achieved?");
  const [supplierFilter, setSupplierFilter] = useState("");
  const [recallResults, setRecallResults] = useState<RetrievedMemoryItem[]>([]);
  const [reflectionText, setReflectionText] = useState<string | null>(null);
  const [noteContent, setNoteContent] = useState("");
  const [analytics, setAnalytics] = useState<{
    hindsight_bank_id: string;
    isolation_mode: string;
    operations_breakdown: Array<{
      operation: string;
      status: string;
      count: number;
      avg_latency_ms: number;
      total_items: number;
    }>;
    recent_operations: MemoryAuditLog[];
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = async () => {
    if (!business) return;
    try {
      const data = await api.getMemoryAnalytics();
      setAnalytics(data);
    } catch {
      // ignore initial load error
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, [business?.id]);

  const handleRecall = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.recallMemories({
        query,
        supplier_name: supplierFilter.trim() || undefined,
        budget: "mid",
      });
      setRecallResults(res.results);
      await loadAnalytics();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Hindsight recall failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleReflect = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.reflectMemories({
        query,
        supplier_name: supplierFilter.trim() || undefined,
        budget: "mid",
      });
      setReflectionText(res.text);
      await loadAnalytics();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Hindsight reflect failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleRetainNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteContent.trim()) return;
    setLoading(true);
    setError(null);
    try {
      await api.retainMemory({
        content: noteContent.trim(),
        context: "Manual procurement intelligence note",
      });
      setNoteContent("");
      await loadAnalytics();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Hindsight retain failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">
            Hindsight Memory Engine &amp; Analytics
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Inspect isolated bank telemetry, test TEMPR recall &amp; reflect synthesis, and retain
            procurement rules directly to Hindsight.
          </p>
        </div>
        <div className="inline-flex items-center gap-2 rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-300">
          <ShieldCheck className="h-4 w-4" />
          Bank Isolation: <span className="font-mono">{business?.hindsight_bank_id || "N/A"}</span>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      {/* Operations Breakdown */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {(analytics?.operations_breakdown || []).map((op, i) => (
          <div key={i} className="surface-card p-4">
            <div className="flex items-center justify-between text-xs">
              <span className="font-mono uppercase text-violet-400">{op.operation}</span>
              <span
                className={`rounded px-1.5 py-0.5 text-[10px] ${
                  op.status === "success"
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-rose-500/15 text-rose-300"
                }`}
              >
                {op.status}
              </span>
            </div>
            <div className="mt-2 font-mono text-2xl font-semibold text-white">{op.count}</div>
            <div className="mt-1 text-[11px] text-zinc-400">
              Avg latency {op.avg_latency_ms}ms · {op.total_items} items
            </div>
          </div>
        ))}
        {(!analytics || analytics.operations_breakdown.length === 0) && (
          <div className="surface-card col-span-full p-5 text-xs text-zinc-500">
            No Hindsight operations logged yet for {business?.name}. Run Recall, Reflect, or a Deal
            to populate live memory telemetry.
          </div>
        )}
      </div>

      {/* Interactive Recall & Reflect Console */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="surface-card space-y-4 p-5 lg:col-span-7">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
            <Brain className="h-4 w-4 text-violet-400" />
            Live Hindsight Recall &amp; Reflect Console
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs text-zinc-400">Query</label>
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Supplier Filter (optional)</label>
              <input
                value={supplierFilter}
                onChange={(e) => setSupplierFilter(e.target.value)}
                placeholder="XYZ Components"
                className="input-field"
              />
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={handleRecall} disabled={loading} className="btn-primary">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              Run Hindsight Recall
            </button>
            <button onClick={handleReflect} disabled={loading} className="btn-secondary">
              <Sparkles className="h-4 w-4" />
              Run Hindsight Reflect
            </button>
          </div>

          {reflectionText && (
            <div className="rounded-lg border border-purple-500/30 bg-purple-950/20 p-3.5 text-xs">
              <div className="mb-1 font-semibold text-purple-300">Reflect Synthesis</div>
              <p className="leading-relaxed text-zinc-200">{reflectionText}</p>
            </div>
          )}

          {recallResults.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-medium text-zinc-400">
                Recalled Memory Units ({recallResults.length})
              </div>
              {recallResults.map((m, i) => (
                <div key={i} className="rounded-lg border border-zinc-800 bg-[#08080e] p-3 text-xs">
                  <span className="mr-2 rounded bg-violet-500/20 px-1.5 py-0.5 font-mono text-[10px] text-violet-300">
                    {m.memory_type}
                  </span>
                  <span className="text-zinc-200">{m.text}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Manual Retain Note */}
        <form onSubmit={handleRetainNote} className="surface-card space-y-3 p-5 lg:col-span-5">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
            <Database className="h-4 w-4 text-violet-400" />
            Retain Business Knowledge to Hindsight
          </h2>
          <p className="text-xs text-zinc-400">
            Store supplier directives, commodity rules, or seasonal constraints directly into{" "}
            <span className="font-mono text-violet-300">{business?.hindsight_bank_id}</span>.
          </p>
          <textarea
            rows={4}
            value={noteContent}
            onChange={(e) => setNoteContent(e.target.value)}
            placeholder="e.g., XYZ Components offers an extra 3% rebate when quarterly PO volume exceeds 1,000 units."
            className="input-field"
          />
          <button type="submit" disabled={loading || !noteContent.trim()} className="btn-primary w-full">
            Retain to Hindsight Bank
          </button>
        </form>
      </div>

      {/* Recent Audit Log Table */}
      <div className="surface-card overflow-hidden">
        <div className="border-b border-zinc-800/80 px-5 py-3.5 text-sm font-semibold text-white">
          Hindsight API Execution Audit Log
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#090910] text-zinc-400">
              <tr>
                <th className="px-4 py-2.5 font-medium">Operation</th>
                <th className="px-4 py-2.5 font-medium">Bank ID</th>
                <th className="px-4 py-2.5 font-medium">Query / Summary</th>
                <th className="px-4 py-2.5 font-medium">Items</th>
                <th className="px-4 py-2.5 font-medium">Latency</th>
                <th className="px-4 py-2.5 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60">
              {(analytics?.recent_operations || []).map((log) => (
                <tr key={log.id} className="hover:bg-violet-500/5">
                  <td className="px-4 py-2.5 font-mono text-violet-300">{log.operation}</td>
                  <td className="px-4 py-2.5 font-mono text-zinc-400">{log.bank_id}</td>
                  <td className="max-w-md truncate px-4 py-2.5 text-zinc-200">
                    {log.query_or_summary}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-zinc-300">{log.result_count}</td>
                  <td className="px-4 py-2.5 font-mono text-zinc-400">{log.latency_ms}ms</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] ${
                        log.status === "success"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      {log.status}
                    </span>
                  </td>
                </tr>
              ))}
              {(!analytics || analytics.recent_operations.length === 0) && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-zinc-500">
                    No Hindsight operations logged yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
