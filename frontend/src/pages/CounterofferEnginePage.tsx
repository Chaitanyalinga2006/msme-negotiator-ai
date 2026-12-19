import React, { useState } from "react";
import { Calculator, Loader2 } from "lucide-react";
import { api, ApiError } from "../api/client";
import type { Business, Supplier } from "../types";

export const CounterofferEnginePage: React.FC<{
  business: Business | null;
  suppliers: Supplier[];
}> = ({ business, suppliers }) => {
  const cur = business?.currency || "₹";
  const [supplierId, setSupplierId] = useState(suppliers[0]?.id || "");
  const [quotedPrice, setQuotedPrice] = useState(110);
  const [targetPrice, setTargetPrice] = useState(90);
  const [quantity, setQuantity] = useState(500);
  const [paymentTerms, setPaymentTerms] = useState(business?.preferred_payment_terms || "Net 45");
  const [bulkLever, setBulkLever] = useState(true);
  const [earlyPayLever, setEarlyPayLever] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{
    supplier_name: string;
    previous_negotiated_price?: number | null;
    hindsight_status: string;
    memories_used: number;
    rounds: Array<{
      round: number;
      label: string;
      price: number;
      savings_per_unit: number;
      total_savings: number;
      tactic: string;
    }>;
  } | null>(null);

  const activeSupplierId = supplierId || suppliers[0]?.id || "";

  const handleSimulate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeSupplierId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.simulateCounteroffer({
        supplier_id: activeSupplierId,
        quoted_price: quotedPrice,
        target_price: targetPrice,
        quantity,
        payment_terms: paymentTerms,
        bulk_discount_lever: bulkLever,
        early_payment_lever: earlyPayLever,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Simulation failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">
          Smart Counteroffer Engine
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Model multi-round concession ladders calibrated against Hindsight supplier history and{" "}
          {business?.name || "business"} margin tolerances.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form onSubmit={handleSimulate} className="surface-card space-y-4 p-5 lg:col-span-4">
          <div>
            <label className="mb-1 block text-xs text-zinc-400">Supplier</label>
            <select
              value={activeSupplierId}
              onChange={(e) => setSupplierId(e.target.value)}
              className="input-field"
            >
              {suppliers.map((s) => (
                <option key={s.id} value={s.id} className="bg-[#0d0d16]">
                  {s.name}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Quoted ({cur})</label>
              <input
                type="number"
                step="0.01"
                value={quotedPrice}
                onChange={(e) => setQuotedPrice(Number(e.target.value))}
                className="input-field font-mono"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Target ({cur})</label>
              <input
                type="number"
                step="0.01"
                value={targetPrice}
                onChange={(e) => setTargetPrice(Number(e.target.value))}
                className="input-field font-mono"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Quantity</label>
              <input
                type="number"
                min={1}
                value={quantity}
                onChange={(e) => setQuantity(Number(e.target.value))}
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

          <div className="space-y-2 pt-1 text-xs text-zinc-300">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={bulkLever}
                onChange={(e) => setBulkLever(e.target.checked)}
                className="accent-violet-600"
              />
              Quarterly volume commitment lever (-2.5%)
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={earlyPayLever}
                onChange={(e) => setEarlyPayLever(e.target.checked)}
                className="accent-violet-600"
              />
              Accelerated settlement discount lever (-2.0%)
            </label>
          </div>

          <button type="submit" disabled={loading || !activeSupplierId} className="btn-primary w-full">
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Calculator className="h-4 w-4" />}
            Compute Counteroffer Ladder
          </button>
        </form>

        <div className="surface-card p-5 lg:col-span-8">
          {!result ? (
            <div className="flex h-64 items-center justify-center text-xs text-zinc-500">
              Configure quote parameters and click Compute Counteroffer Ladder.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800 pb-3 text-xs">
                <span className="font-semibold text-white">
                  Concession Ladder for {result.supplier_name}
                </span>
                <span className="font-mono text-violet-300">
                  Hindsight: {result.hindsight_status} ({result.memories_used} memories) · Prev:{" "}
                  {result.previous_negotiated_price != null
                    ? `${cur}${result.previous_negotiated_price}`
                    : "N/A"}
                </span>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                {result.rounds.map((r) => (
                  <div
                    key={r.round}
                    className={`rounded-xl border p-4 ${
                      r.round === 2
                        ? "border-violet-500/40 bg-violet-950/20 shadow-glow-sm"
                        : "border-zinc-800 bg-[#08080e]"
                    }`}
                  >
                    <div className="font-mono text-[11px] uppercase text-violet-400">
                      Round {r.round}
                    </div>
                    <div className="mt-1 text-sm font-semibold text-white">{r.label}</div>
                    <div className="mt-3 font-mono text-2xl font-bold text-white">
                      {cur}
                      {r.price}
                    </div>
                    <div className="mt-1 text-xs text-emerald-400">
                      Saves {cur}
                      {r.total_savings.toLocaleString()} ({cur}
                      {r.savings_per_unit}/unit)
                    </div>
                    <p className="mt-3 text-xs leading-relaxed text-zinc-400">{r.tactic}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
