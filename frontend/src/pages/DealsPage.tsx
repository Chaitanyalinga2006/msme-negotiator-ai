import React, { useState } from "react";
import { CheckCircle2, Eye, Loader2 } from "lucide-react";
import { api, ApiError } from "../api/client";
import type { Business, Deal } from "../types";

export const DealsPage: React.FC<{
  business: Business | null;
  deals: Deal[];
  onChanged: () => Promise<void>;
}> = ({ business, deals, onChanged }) => {
  const cur = business?.currency || "₹";
  const [selectedDeal, setSelectedDeal] = useState<Deal | null>(null);
  const [finalPrice, setFinalPrice] = useState<number>(90);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const openDealDetail = async (id: string) => {
    setError(null);
    try {
      const detail = await api.getDeal(id);
      setSelectedDeal(detail);
      setFinalPrice(detail.final_price || detail.ai_recommended_counteroffer || detail.quoted_price);
      setNotes(detail.outcome_notes || "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load deal detail.");
    }
  };

  const handleCloseDeal = async (status: "closed_won" | "closed_lost") => {
    if (!selectedDeal) return;
    setSaving(true);
    setError(null);
    try {
      await api.recordDealOutcome(selectedDeal.id, {
        status,
        final_price: status === "closed_won" ? finalPrice : undefined,
        outcome_notes: notes,
        retain_to_hindsight: true,
      });
      await openDealDetail(selectedDeal.id);
      await onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update outcome.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Deal Management</h1>
        <p className="mt-1 text-sm text-zinc-400">
          Review negotiation transcripts, close outcomes, and retain final benchmarks to Hindsight.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="surface-card overflow-hidden lg:col-span-7">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#090910] text-zinc-400">
              <tr>
                <th className="px-4 py-3 font-medium">Deal</th>
                <th className="px-4 py-3 font-medium">Quote</th>
                <th className="px-4 py-3 font-medium">Final</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 text-right font-medium">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60">
              {deals.map((d) => (
                <tr key={d.id} className="hover:bg-violet-500/5">
                  <td className="px-4 py-3">
                    <div className="font-medium text-white">{d.title}</div>
                    <div className="text-[11px] text-zinc-400">
                      {d.supplier_name} · {d.quantity} {d.unit}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-zinc-300">
                    {cur}
                    {d.quoted_price}
                  </td>
                  <td className="px-4 py-3 font-mono text-violet-300">
                    {d.final_price != null ? `${cur}${d.final_price}` : "—"}
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded-full border border-violet-500/25 bg-violet-500/10 px-2 py-0.5 text-[11px] text-violet-300">
                      {d.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => openDealDetail(d.id)}
                      className="btn-secondary px-2.5 py-1 text-xs"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      Open
                    </button>
                  </td>
                </tr>
              ))}
              {deals.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-zinc-500">
                    No deals recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="surface-card p-5 lg:col-span-5">
          {!selectedDeal ? (
            <div className="flex h-64 items-center justify-center text-xs text-zinc-500">
              Select a deal to inspect transcript and record final outcome.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-white">{selectedDeal.title}</h2>
                  <p className="text-xs text-zinc-400">
                    {selectedDeal.supplier_name} · Quote {cur}
                    {selectedDeal.quoted_price} · Target {cur}
                    {selectedDeal.target_price}
                  </p>
                </div>
                {selectedDeal.hindsight_retained && (
                  <span className="inline-flex items-center gap-1 text-[11px] text-emerald-400">
                    <CheckCircle2 className="h-3.5 w-3.5" /> Retained
                  </span>
                )}
              </div>

              <div className="max-h-56 space-y-2 overflow-y-auto rounded-lg border border-zinc-800 bg-[#08080e] p-3 text-xs">
                {(selectedDeal.messages || []).map((m) => (
                  <div key={m.id} className="border-b border-zinc-800/60 pb-2 last:border-0 last:pb-0">
                    <span className="mr-1.5 font-mono text-[10px] uppercase text-violet-400">
                      [{m.role}]
                    </span>
                    <span className="text-zinc-200">{m.content}</span>
                  </div>
                ))}
                {(!selectedDeal.messages || selectedDeal.messages.length === 0) && (
                  <div className="text-zinc-500">No transcript messages recorded.</div>
                )}
              </div>

              <div className="space-y-3 border-t border-zinc-800 pt-3">
                <div>
                  <label className="mb-1 block text-xs text-zinc-400">
                    Final Negotiated Price ({cur})
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={finalPrice}
                    onChange={(e) => setFinalPrice(Number(e.target.value))}
                    className="input-field font-mono"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs text-zinc-400">Outcome Notes</label>
                  <input
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Summary for Hindsight memory..."
                    className="input-field"
                  />
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleCloseDeal("closed_won")}
                    disabled={saving}
                    className="btn-primary flex-1"
                  >
                    {saving && <Loader2 className="h-4 w-4 animate-spin" />}
                    Close Won &amp; Retain
                  </button>
                  <button
                    onClick={() => handleCloseDeal("closed_lost")}
                    disabled={saving}
                    className="btn-secondary"
                  >
                    Close Lost
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
