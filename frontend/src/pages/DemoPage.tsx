import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Brain,
  CheckCircle2,
  Loader2,
  Play,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { api, ApiError } from "../api/client";
import type { SecondDealDemoResult } from "../types";

interface DemoPageProps {
  onWorkspaceActivated: () => Promise<void>;
}

export const DemoPage: React.FC<DemoPageProps> = ({ onWorkspaceActivated }) => {
  const [busy, setBusy] = useState<"setup" | "deal1" | "deal2" | "reset" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedAction, setLastFailedAction] = useState<"deal1" | "deal2" | null>(null);
  const [deal1Result, setDeal1Result] = useState<{
    deal_id: string;
    session_id: string;
    business_name: string;
    supplier_name: string;
    quoted_price: number;
    target_price: number;
    final_negotiated_price: number;
    database_persistence_status: string;
    database_engine: string;
    hindsight_bank_id: string;
    memory_retention_status: string;
    retained_memory_info: { document_id?: string; items_count?: number; summary: string };
    execution_timestamp: string;
  } | null>(null);
  const [deal2Quote, setDeal2Quote] = useState<number>(110);
  const [deal2Result, setDeal2Result] = useState<SecondDealDemoResult | null>(null);

  const handleDeal1 = async () => {
    setBusy("deal1");
    setError(null);
    setLastFailedAction(null);
    try {
      const res = await api.runFirstDealDemo();
      setDeal1Result(res);
      await onWorkspaceActivated();
    } catch (err) {
      setLastFailedAction("deal1");
      setError(err instanceof ApiError ? err.message : "Failed to run First Deal.");
    } finally {
      setBusy(null);
    }
  };

  const handleDeal2 = async () => {
    setBusy("deal2");
    setError(null);
    setLastFailedAction(null);
    try {
      const res = await api.runSecondDealDemo(deal2Quote);
      setDeal2Result(res);
      await onWorkspaceActivated();
    } catch (err) {
      setLastFailedAction("deal2");
      setError(err instanceof ApiError ? err.message : "Failed to run Second Deal.");
    } finally {
      setBusy(null);
    }
  };

  const handleReset = async () => {
    setBusy("reset");
    setError(null);
    setLastFailedAction(null);
    try {
      await api.resetDemo();
      setDeal1Result(null);
      setDeal2Result(null);
      await onWorkspaceActivated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to reset demo.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-violet-500/30 bg-violet-500/10 px-2.5 py-0.5 text-[11px] font-medium text-violet-300">
            <Brain className="h-3.5 w-3.5" /> Phase 7 Mandatory Verification
          </span>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-white">
            Two-Negotiation Hindsight Memory Demonstration
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Demonstrates real cross-session learning: Deal #1 is persisted in PostgreSQL and retained
            in Hindsight, then Deal #2 in a new session retrieves that memory and synthesizes a Groq counteroffer.
          </p>
        </div>
        <button onClick={handleReset} disabled={busy !== null} className="btn-secondary">
          <RotateCcw className="h-4 w-4" />
          Reset Local Demo Deals
        </button>
      </div>

      {error && (
        <div className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
            <div>
              <div className="font-semibold">Execution Blocked (Real Integration Check)</div>
              <div className="mt-0.5 text-xs text-rose-200/90">{error}</div>
            </div>
          </div>
          {lastFailedAction && (
            <button
              onClick={lastFailedAction === "deal1" ? handleDeal1 : handleDeal2}
              className="btn-secondary text-xs"
            >
              Retry
            </button>
          )}
        </div>
      )}

      {/* Step 1 & Step 2 Controls */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="surface-card-glow p-5">
          <div className="flex items-center justify-between">
            <span className="font-mono text-xs font-semibold uppercase tracking-wider text-violet-400">
              Deal #1 · Learning Phase
            </span>
            {deal1Result && (
              <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
                <CheckCircle2 className="h-4 w-4" /> {deal1Result.memory_retention_status}
              </span>
            )}
          </div>
          <h2 className="mt-2 text-lg font-semibold text-white">
            ABC Manufacturing × XYZ Components
          </h2>
          <div className="mt-3 grid grid-cols-3 gap-3 rounded-lg border border-zinc-800 bg-[#08080e] p-3 text-xs">
            <div>
              <div className="text-zinc-500">Original Quote</div>
              <div className="mt-0.5 font-mono text-base font-semibold text-zinc-200">₹100</div>
            </div>
            <div>
              <div className="text-zinc-500">Target Price</div>
              <div className="mt-0.5 font-mono text-base font-semibold text-emerald-300">₹80</div>
            </div>
            <div>
              <div className="text-zinc-500">Final Negotiated</div>
              <div className="mt-0.5 font-mono text-base font-semibold text-violet-300">₹90</div>
            </div>
          </div>
          <p className="mt-3 text-xs text-zinc-400">
            Saves the negotiation transcript and ₹90/unit outcome in PostgreSQL and retains it into
            ABC Manufacturing&apos;s Hindsight bank via <code className="text-violet-300">aretain()</code>.
          </p>
          <button
            onClick={handleDeal1}
            disabled={busy !== null}
            className="btn-primary mt-4 w-full"
          >
            {busy === "deal1" ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            Execute &amp; Retain Deal #1 (₹100 → ₹90)
          </button>
          {deal1Result && (
            <div className="mt-3 space-y-1 rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3 font-mono text-[11px] text-emerald-300">
              <div>
                DB: {deal1Result.database_engine} ({deal1Result.database_persistence_status}) ·
                Hindsight: {deal1Result.memory_retention_status}
              </div>
              <div>
                Session: {deal1Result.session_id} · Deal: {deal1Result.deal_id}
              </div>
              <div>Bank: {deal1Result.hindsight_bank_id}</div>
            </div>
          )}
        </div>

        <div className="surface-card-glow p-5">
          <div className="flex items-center justify-between">
            <span className="font-mono text-xs font-semibold uppercase tracking-wider text-purple-400">
              Deal #2 · Memory-Powered Negotiation
            </span>
            {deal2Result && (
              <span className="inline-flex items-center gap-1 text-xs text-violet-300">
                <Sparkles className="h-4 w-4" />{" "}
                {(deal2Result.llm_provider_used || "llm").toUpperCase()}:{" "}
                {deal2Result.llm_model_used || deal2Result.groq_model_used}
              </span>
            )}
          </div>
          <h2 className="mt-2 text-lg font-semibold text-white">
            New Session · Same Supplier (XYZ Components)
          </h2>
          <div className="mt-3 flex items-center gap-3">
            <div className="flex-1">
              <label className="mb-1 block text-xs text-zinc-400">
                New Supplier Quoted Price (₹)
              </label>
              <input
                type="number"
                min={1}
                value={deal2Quote}
                onChange={(e) => setDeal2Quote(Number(e.target.value))}
                className="input-field font-mono"
              />
            </div>
            <div className="pt-5">
              <ArrowRight className="h-4 w-4 text-zinc-500" />
            </div>
            <div className="flex-1 rounded-lg border border-zinc-800 bg-[#08080e] px-3 py-2 text-xs">
              <div className="text-zinc-500">Pipeline</div>
              <div className="mt-0.5 font-medium text-violet-300">
                Hindsight Recall + Reflect → Groq
              </div>
            </div>
          </div>
          <p className="mt-3 text-xs text-zinc-400">
            Starts a new negotiation session, recalls historical deals from Hindsight, extracts the
            previous settled price dynamically, and executes Groq reasoning.
          </p>
          <button
            onClick={handleDeal2}
            disabled={busy !== null}
            className="btn-primary mt-4 w-full"
          >
            {busy === "deal2" ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            Analyze Deal #2 (Quote ₹{deal2Quote}) via Hindsight + LLM
          </button>
          {deal2Result && (
            <div className="mt-3 space-y-1 rounded-lg border border-violet-500/25 bg-violet-500/5 p-3 font-mono text-[11px] text-violet-300">
              <div>
                Memory: {deal2Result.memory_retrieval_status} · AI: {deal2Result.ai_execution_status}
              </div>
              <div>
                New Session: {deal2Result.session_id} · Deal: {deal2Result.deal_id}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Deal #2 Verification Output */}
      {deal2Result && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="surface-card p-4">
              <div className="text-xs text-zinc-400">1. Current Supplier Quote</div>
              <div className="mt-2 font-mono text-2xl font-semibold text-white">
                ₹{deal2Result.current_supplier_quote}
              </div>
              {deal2Result.price_delta_pct !== null && deal2Result.price_delta_pct !== undefined && (
                <div className="mt-1 text-xs text-rose-400">
                  +{deal2Result.price_delta_pct}% vs previous deal
                </div>
              )}
            </div>

            <div className="surface-card p-4">
              <div className="text-xs text-zinc-400">
                2. Previous Negotiated Price (from Hindsight)
              </div>
              <div className="mt-2 font-mono text-2xl font-semibold text-emerald-300">
                {deal2Result.previous_negotiated_price !== null &&
                deal2Result.previous_negotiated_price !== undefined
                  ? `₹${deal2Result.previous_negotiated_price}`
                  : "Not found in memory"}
              </div>
              <div className="mt-1 text-xs text-zinc-400">
                Bank: <span className="font-mono text-violet-300">{deal2Result.hindsight_bank_id}</span>
              </div>
            </div>

            <div className="surface-card-glow p-4">
              <div className="flex items-center justify-between text-xs text-violet-300">
                <span>4. AI Counteroffer Ladder</span>
                {deal2Result.ai_generated_counteroffer.risk_level && (
                  <span className="rounded bg-violet-500/20 px-1.5 py-0.5 font-mono text-[10px] uppercase">
                    Risk: {deal2Result.ai_generated_counteroffer.risk_level}
                  </span>
                )}
              </div>
              <div className="mt-2 font-mono text-2xl font-semibold text-white">
                ₹{deal2Result.ai_generated_counteroffer.recommended_counteroffer}
              </div>
              <div className="mt-1 font-mono text-xs text-zinc-400">
                Initial: ₹{deal2Result.ai_generated_counteroffer.opening_counteroffer} · Range: ₹
                {deal2Result.ai_generated_counteroffer.acceptable_range_min ??
                  deal2Result.ai_generated_counteroffer.opening_counteroffer}
                –₹
                {deal2Result.ai_generated_counteroffer.acceptable_range_max ??
                  deal2Result.ai_generated_counteroffer.walk_away_price}{" "}
                · Max: ₹{deal2Result.ai_generated_counteroffer.walk_away_price}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="surface-card p-5">
              <h3 className="text-sm font-semibold text-white">
                3. Retrieved Hindsight Memory ({deal2Result.retrieved_memory.length} units)
              </h3>
              <div className="mt-3 space-y-2.5">
                {deal2Result.retrieved_memory.map((mem, i) => (
                  <div
                    key={mem.memory_id || i}
                    className="rounded-lg border border-violet-500/20 bg-[#08080e] p-3 text-xs"
                  >
                    <div className="mb-1 flex items-center justify-between">
                      <span className="rounded bg-violet-500/15 px-1.5 py-0.5 font-mono text-[10px] text-violet-300">
                        {mem.memory_type}
                        {mem.relevance_score != null ? ` · score ${mem.relevance_score}` : ""}
                      </span>
                      {mem.context && <span className="text-zinc-500">{mem.context}</span>}
                    </div>
                    <p className="leading-relaxed text-zinc-200">{mem.text}</p>
                  </div>
                ))}
                {deal2Result.hindsight_reflection && (
                  <div className="rounded-lg border border-purple-500/25 bg-purple-950/20 p-3 text-xs">
                    <div className="mb-1 font-semibold text-purple-300">Hindsight Reflect Synthesis</div>
                    <p className="leading-relaxed text-zinc-200">{deal2Result.hindsight_reflection}</p>
                  </div>
                )}
              </div>
            </div>

            <div className="surface-card p-5">
              <h3 className="text-sm font-semibold text-white">
                5. Historical Reasoning &amp; Strategy
              </h3>
              {deal2Result.recommended_strategy && (
                <div className="mt-2 rounded-md border border-violet-500/20 bg-violet-500/5 px-3 py-2 text-xs text-violet-200">
                  <strong>Strategy:</strong> {deal2Result.recommended_strategy}
                </div>
              )}
              <p className="mt-3 text-sm leading-relaxed text-zinc-200">{deal2Result.reasoning}</p>

              {deal2Result.reasoning_breakdown && (
                <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
                  <div className="rounded-lg border border-zinc-800 bg-[#08080e] p-3">
                    <div className="mb-1 font-semibold text-emerald-300">Historical Facts</div>
                    <ul className="space-y-1 text-zinc-300">
                      {deal2Result.reasoning_breakdown.historical_facts.map((f, i) => (
                        <li key={i}>• {f}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-[#08080e] p-3">
                    <div className="mb-1 font-semibold text-violet-300">AI Estimates</div>
                    <ul className="space-y-1 text-zinc-300">
                      {deal2Result.reasoning_breakdown.ai_estimates.map((e, i) => (
                        <li key={i}>• {e}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              {deal2Result.draft_reply_to_supplier && (
                <div className="mt-4 rounded-lg border border-zinc-800 bg-[#08080e] p-3">
                  <div className="mb-1 text-xs font-semibold text-violet-300">
                    Ready-to-Send Supplier Counteroffer Draft
                  </div>
                  <p className="whitespace-pre-wrap text-xs leading-relaxed text-zinc-300">
                    {deal2Result.draft_reply_to_supplier}
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
