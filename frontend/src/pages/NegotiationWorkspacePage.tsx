import React, { useState } from "react";
import {
  AlertCircle,
  Brain,
  CheckCircle2,
  Copy,
  Loader2,
  Send,
  Sparkles,
} from "lucide-react";
import { api, ApiError } from "../api/client";
import type { Business, NegotiationAnalysis, Supplier } from "../types";

interface NegotiationWorkspacePageProps {
  business: Business | null;
  suppliers: Supplier[];
  onDealUpdated: () => Promise<void>;
}

export const NegotiationWorkspacePage: React.FC<NegotiationWorkspacePageProps> = ({
  business,
  suppliers,
  onDealUpdated,
}) => {
  const cur = business?.currency || "₹";
  const [supplierId, setSupplierId] = useState<string>(suppliers[0]?.id || "");
  const [itemName, setItemName] = useState("Precision CNC Fasteners");
  const [quantity, setQuantity] = useState(500);
  const [unit, setUnit] = useState("unit");
  const [quotedPrice, setQuotedPrice] = useState(110);
  const [targetPrice, setTargetPrice] = useState(92);
  const [paymentTerms, setPaymentTerms] = useState(business?.preferred_payment_terms || "Net 45");
  const [supplierMessage, setSupplierMessage] = useState(
    "We are revising our rate to ₹110/unit due to raw material cost escalation."
  );

  const [loading, setLoading] = useState(false);
  const [closing, setClosing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<NegotiationAnalysis | null>(null);
  const [finalPrice, setFinalPrice] = useState<number>(95);
  const [outcomeNotes, setOutcomeNotes] = useState("");
  const [outcomeSaved, setOutcomeSaved] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const activeSupplierId = supplierId || suppliers[0]?.id || "";

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeSupplierId) {
      setError("Please add or select a supplier first.");
      return;
    }
    setLoading(true);
    setError(null);
    setOutcomeSaved(null);
    try {
      const res = await api.analyzeNegotiation({
        supplier_id: activeSupplierId,
        item_name: itemName,
        quantity,
        unit,
        quoted_price: quotedPrice,
        target_price: targetPrice,
        supplier_message: supplierMessage,
        payment_terms: paymentTerms,
        create_or_update_deal: true,
      });
      setAnalysis(res);
      setFinalPrice(res.counteroffer.recommended_counteroffer);
      await onDealUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Negotiation analysis failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleCloseDeal = async () => {
    if (!analysis?.deal_id) return;
    setClosing(true);
    setError(null);
    try {
      await api.recordDealOutcome(analysis.deal_id, {
        status: "closed_won",
        final_price: finalPrice,
        payment_terms: paymentTerms,
        outcome_notes:
          outcomeNotes.trim() ||
          `Closed via AI Negotiation Workspace at ${cur}${finalPrice}/${unit}.`,
        retain_to_hindsight: true,
      });
      setOutcomeSaved(
        `Deal closed at ${cur}${finalPrice}/${unit} and retained to Hindsight bank '${analysis.hindsight_bank_id}'.`
      );
      await onDealUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to record deal outcome.");
    } finally {
      setClosing(false);
    }
  };

  const handleCopyDraft = async () => {
    if (!analysis?.draft_reply_to_supplier) return;
    await navigator.clipboard.writeText(analysis.draft_reply_to_supplier);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">
          AI Negotiation Workspace
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Pipeline: Business Context → Hindsight Recall &amp; Reflect → Groq Counteroffer Reasoning →
          Outcome Retention.
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {outcomeSaved && (
        <div className="flex items-center gap-2.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>{outcomeSaved}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Form */}
        <form onSubmit={handleAnalyze} className="surface-card space-y-4 p-5 lg:col-span-5">
          <h2 className="text-sm font-semibold text-white">Supplier Quote Input</h2>

          <div>
            <label className="mb-1 block text-xs text-zinc-400">Supplier</label>
            <select
              value={activeSupplierId}
              onChange={(e) => setSupplierId(e.target.value)}
              className="input-field"
            >
              {suppliers.length === 0 && <option value="">No suppliers available</option>}
              {suppliers.map((s) => (
                <option key={s.id} value={s.id} className="bg-[#0d0d16]">
                  {s.name} ({s.category})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Item / SKU</label>
              <input
                value={itemName}
                onChange={(e) => setItemName(e.target.value)}
                required
                className="input-field"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs text-zinc-400">Qty</label>
                <input
                  type="number"
                  min={1}
                  value={quantity}
                  onChange={(e) => setQuantity(Number(e.target.value))}
                  required
                  className="input-field font-mono"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-zinc-400">Unit</label>
                <input
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                  required
                  className="input-field"
                />
              </div>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Quoted ({cur})</label>
              <input
                type="number"
                step="0.01"
                min={0.01}
                value={quotedPrice}
                onChange={(e) => setQuotedPrice(Number(e.target.value))}
                required
                className="input-field font-mono"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Target ({cur})</label>
              <input
                type="number"
                step="0.01"
                min={0.01}
                value={targetPrice}
                onChange={(e) => setTargetPrice(Number(e.target.value))}
                required
                className="input-field font-mono"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Terms</label>
              <input
                value={paymentTerms}
                onChange={(e) => setPaymentTerms(e.target.value)}
                className="input-field"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs text-zinc-400">
              Supplier Message / Context
            </label>
            <textarea
              rows={3}
              value={supplierMessage}
              onChange={(e) => setSupplierMessage(e.target.value)}
              className="input-field"
              placeholder="Paste supplier email or WhatsApp quote message..."
            />
          </div>

          <button type="submit" disabled={loading || !activeSupplierId} className="btn-primary w-full">
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            Run Hindsight Recall + Groq Negotiation AI
          </button>
        </form>

        {/* Right Analysis Output */}
        <div className="space-y-5 lg:col-span-7">
          {!analysis ? (
            <div className="surface-card flex h-full min-h-[340px] flex-col items-center justify-center p-8 text-center">
              <Brain className="h-10 w-10 text-violet-500/60" />
              <h3 className="mt-3 text-base font-medium text-zinc-200">
                Ready for Memory-Grounded Negotiation
              </h3>
              <p className="mt-1 max-w-md text-xs text-zinc-400">
                Submit a supplier quote to retrieve historical deals from{" "}
                <span className="font-mono text-violet-300">
                  {business?.hindsight_bank_id || "Hindsight"}
                </span>{" "}
                and generate a Groq-powered counteroffer ladder.
              </p>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="surface-card p-3.5">
                  <div className="text-[11px] text-zinc-400">Supplier Quote</div>
                  <div className="mt-1 font-mono text-lg font-semibold text-white">
                    {cur}
                    {analysis.current_quoted_price}
                  </div>
                </div>
                <div className="surface-card p-3.5">
                  <div className="text-[11px] text-zinc-400">Prev. Negotiated</div>
                  <div className="mt-1 font-mono text-lg font-semibold text-emerald-300">
                    {analysis.previous_negotiated_price != null
                      ? `${cur}${analysis.previous_negotiated_price}`
                      : "None"}
                  </div>
                </div>
                <div className="surface-card-glow p-3.5">
                  <div className="text-[11px] text-violet-300">AI Counteroffer</div>
                  <div className="mt-1 font-mono text-lg font-semibold text-white">
                    {cur}
                    {analysis.counteroffer.recommended_counteroffer}
                  </div>
                </div>
                <div className="surface-card p-3.5">
                  <div className="text-[11px] text-zinc-400">Est. Total Savings</div>
                  <div className="mt-1 font-mono text-lg font-semibold text-violet-300">
                    {cur}
                    {analysis.counteroffer.expected_total_savings.toLocaleString()}
                  </div>
                </div>
              </div>

              <div className="surface-card p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-white">AI Strategy &amp; Historical Reasoning</h3>
                  <span className="rounded-full bg-violet-500/15 px-2.5 py-0.5 font-mono text-[11px] text-violet-300">
                    Confidence {Math.round(analysis.confidence_score * 100)}%
                  </span>
                </div>
                <p className="text-sm leading-relaxed text-zinc-200">{analysis.reasoning}</p>

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <div className="rounded-lg border border-zinc-800 bg-[#08080e] p-3">
                    <div className="mb-1.5 text-xs font-semibold text-violet-300">
                      Hindsight Memories Used ({analysis.retrieved_memories.length})
                    </div>
                    {analysis.retrieved_memories.length === 0 ? (
                      <div className="text-xs text-zinc-500">
                        First recorded interaction with this supplier in Hindsight.
                      </div>
                    ) : (
                      <ul className="space-y-1.5 text-xs text-zinc-300">
                        {analysis.retrieved_memories.map((m, i) => (
                          <li key={i} className="border-l-2 border-violet-500/40 pl-2">
                            {m.text}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>

                  <div className="rounded-lg border border-zinc-800 bg-[#08080e] p-3">
                    <div className="mb-1.5 text-xs font-semibold text-purple-300">
                      Non-Price Levers
                    </div>
                    <ul className="space-y-1 text-xs text-zinc-300">
                      {analysis.non_price_levers.map((lev, i) => (
                        <li key={i}>• {lev}</li>
                      ))}
                    </ul>
                  </div>
                </div>

                {analysis.draft_reply_to_supplier && (
                  <div className="rounded-lg border border-violet-500/20 bg-[#08080e] p-3.5">
                    <div className="mb-1.5 flex items-center justify-between">
                      <span className="text-xs font-semibold text-violet-300">
                        Draft Reply to {analysis.supplier_name}
                      </span>
                      <button
                        type="button"
                        onClick={handleCopyDraft}
                        className="inline-flex items-center gap-1 text-xs text-zinc-400 hover:text-white"
                      >
                        <Copy className="h-3.5 w-3.5" />
                        {copied ? "Copied" : "Copy"}
                      </button>
                    </div>
                    <p className="whitespace-pre-wrap text-xs leading-relaxed text-zinc-200">
                      {analysis.draft_reply_to_supplier}
                    </p>
                  </div>
                )}

                {/* Outcome Capture & Hindsight Retention */}
                {analysis.deal_id && (
                  <div className="border-t border-zinc-800 pt-4">
                    <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                      Record Deal Outcome &amp; Retain to Hindsight
                    </div>
                    <div className="flex flex-wrap items-end gap-3">
                      <div className="w-36">
                        <label className="mb-1 block text-[11px] text-zinc-400">
                          Final Price ({cur})
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          value={finalPrice}
                          onChange={(e) => setFinalPrice(Number(e.target.value))}
                          className="input-field font-mono"
                        />
                      </div>
                      <div className="min-w-[200px] flex-1">
                        <label className="mb-1 block text-[11px] text-zinc-400">
                          Outcome Notes
                        </label>
                        <input
                          value={outcomeNotes}
                          onChange={(e) => setOutcomeNotes(e.target.value)}
                          placeholder="e.g., Agreed at counteroffer with Net 45"
                          className="input-field"
                        />
                      </div>
                      <button
                        type="button"
                        onClick={handleCloseDeal}
                        disabled={closing}
                        className="btn-primary"
                      >
                        {closing ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Send className="h-4 w-4" />
                        )}
                        Close &amp; Retain Memory
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
