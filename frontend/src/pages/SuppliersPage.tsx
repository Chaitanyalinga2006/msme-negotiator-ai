import React, { useState } from "react";
import { Brain, Loader2, Plus, Trash2 } from "lucide-react";
import { api, ApiError } from "../api/client";
import type { RetrievedMemoryItem, Supplier } from "../types";

export const SuppliersPage: React.FC<{
  suppliers: Supplier[];
  onChanged: () => Promise<void>;
}> = ({ suppliers, onChanged }) => {
  const [name, setName] = useState("");
  const [category, setCategory] = useState("Components");
  const [email, setEmail] = useState("");
  const [terms, setTerms] = useState("Net 30");
  const [leadDays, setLeadDays] = useState(14);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedSupplier, setSelectedSupplier] = useState<Supplier | null>(null);
  const [memories, setMemories] = useState<RetrievedMemoryItem[]>([]);
  const [loadingMemories, setLoadingMemories] = useState(false);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.createSupplier({
        name,
        category,
        contact_email: email,
        payment_terms: terms,
        lead_time_days: leadDays,
      });
      setName("");
      setEmail("");
      await onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create supplier.");
    } finally {
      setBusy(false);
    }
  };

  const handleInspectMemories = async (sup: Supplier) => {
    setSelectedSupplier(sup);
    setLoadingMemories(true);
    setError(null);
    try {
      const res = await api.recallMemories({
        query: `All past deals, prices, concessions, and terms with ${sup.name}`,
        supplier_name: sup.name,
        budget: "mid",
      });
      setMemories(res.results);
    } catch (err) {
      setMemories([]);
      setError(err instanceof ApiError ? err.message : "Failed to query Hindsight.");
    } finally {
      setLoadingMemories(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await api.deleteSupplier(id);
      if (selectedSupplier?.id === id) setSelectedSupplier(null);
      await onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete supplier.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">
          Supplier Management
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Manage business-scoped suppliers and inspect their Hindsight negotiation memories.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form onSubmit={handleCreate} className="surface-card space-y-3 p-5 lg:col-span-4">
          <h2 className="text-sm font-semibold text-white">Add Supplier</h2>
          <div>
            <label className="mb-1 block text-xs text-zinc-400">Supplier Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              placeholder="e.g., Precision Alloys Pvt Ltd"
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-zinc-400">Category</label>
            <input
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              required
              className="input-field"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Payment Terms</label>
              <input
                value={terms}
                onChange={(e) => setTerms(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Lead Time (days)</label>
              <input
                type="number"
                min={1}
                value={leadDays}
                onChange={(e) => setLeadDays(Number(e.target.value))}
                className="input-field font-mono"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs text-zinc-400">Contact Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="sales@supplier.com"
              className="input-field"
            />
          </div>
          <button type="submit" disabled={busy} className="btn-primary w-full">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Create Supplier
          </button>
        </form>

        <div className="space-y-4 lg:col-span-8">
          <div className="surface-card overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#090910] text-zinc-400">
                <tr>
                  <th className="px-4 py-3 font-medium">Supplier</th>
                  <th className="px-4 py-3 font-medium">Category</th>
                  <th className="px-4 py-3 font-medium">Terms</th>
                  <th className="px-4 py-3 font-medium">Lead Time</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60">
                {suppliers.map((s) => (
                  <tr key={s.id} className="hover:bg-violet-500/5">
                    <td className="px-4 py-3 font-medium text-white">
                      {s.name}{" "}
                      {s.is_demo && (
                        <span className="ml-1 rounded bg-violet-500/20 px-1.5 py-0.5 text-[10px] text-violet-300">
                          Demo
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-zinc-300">{s.category}</td>
                    <td className="px-4 py-3 text-zinc-300">{s.payment_terms}</td>
                    <td className="px-4 py-3 font-mono text-zinc-300">{s.lead_time_days}d</td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          onClick={() => handleInspectMemories(s)}
                          className="btn-secondary px-2.5 py-1 text-xs"
                        >
                          <Brain className="h-3.5 w-3.5" />
                          Memory
                        </button>
                        <button
                          onClick={() => handleDelete(s.id)}
                          aria-label={`Delete ${s.name}`}
                          className="rounded-md p-1.5 text-zinc-500 hover:bg-rose-500/10 hover:text-rose-400"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {suppliers.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-8 text-center text-zinc-500">
                      No suppliers yet in this business workspace.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {selectedSupplier && (
            <div className="surface-card-glow p-5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">
                  Hindsight Recall: {selectedSupplier.name}
                </h3>
                {loadingMemories && <Loader2 className="h-4 w-4 animate-spin text-violet-400" />}
              </div>
              <div className="mt-3 space-y-2 text-xs">
                {memories.length === 0 && !loadingMemories && (
                  <div className="text-zinc-500">
                    No Hindsight memories recalled yet for {selectedSupplier.name}.
                  </div>
                )}
                {memories.map((m, i) => (
                  <div key={i} className="rounded-lg border border-zinc-800 bg-[#08080e] p-3">
                    <span className="mr-2 rounded bg-violet-500/20 px-1.5 py-0.5 font-mono text-[10px] text-violet-300">
                      {m.memory_type}
                    </span>
                    <span className="text-zinc-200">{m.text}</span>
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
