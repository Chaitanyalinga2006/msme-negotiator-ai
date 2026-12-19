import React, { useEffect, useState } from "react";
import { Building2, CheckCircle2, Loader2, Plus, RefreshCw, Shield } from "lucide-react";
import { api, ApiError } from "../api/client";
import type { Business, SystemDiagnostics } from "../types";

export const SettingsPage: React.FC<{
  business: Business | null;
  diagnostics: SystemDiagnostics | null;
  onBusinessCreated: (b: Business) => Promise<void>;
  onBusinessUpdated: (b: Business) => Promise<void>;
  onRefreshHealth: () => Promise<void>;
}> = ({ business, diagnostics, onBusinessCreated, onBusinessUpdated, onRefreshHealth }) => {
  // Onboarding form
  const [newName, setNewName] = useState("");
  const [newIndustry, setNewIndustry] = useState("Precision Manufacturing");
  const [newLocation, setNewLocation] = useState("Bengaluru, India");
  const [newCurrency, setNewCurrency] = useState("₹");
  const [newStyle, setNewStyle] = useState<
    "collaborative-firm" | "aggressive-cost" | "relationship-first"
  >("collaborative-firm");
  const [newMargin, setNewMargin] = useState(18);
  const [newTolerance, setNewTolerance] = useState(5);
  const [newTerms, setNewTerms] = useState("Net 45");

  // Active business policy edit
  const [editStyle, setEditStyle] = useState(business?.negotiation_style || "collaborative-firm");
  const [editMargin, setEditMargin] = useState(business?.target_margin_pct || 18);
  const [editTolerance, setEditTolerance] = useState(business?.max_price_tolerance_pct || 5);
  const [editTerms, setEditTerms] = useState(business?.preferred_payment_terms || "Net 45");

  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (business) {
      setEditStyle(business.negotiation_style);
      setEditMargin(business.target_margin_pct);
      setEditTolerance(business.max_price_tolerance_pct);
      setEditTerms(business.preferred_payment_terms);
    }
  }, [business?.id]);

  const handleCreateBusiness = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const created = await api.createBusiness({
        name: newName,
        industry: newIndustry,
        location: newLocation,
        currency: newCurrency,
        negotiation_style: newStyle,
        target_margin_pct: newMargin,
        max_price_tolerance_pct: newTolerance,
        preferred_payment_terms: newTerms,
      });
      setNewName("");
      setStatusMsg(`Onboarded '${created.name}' with isolated bank '${created.hindsight_bank_id}'.`);
      await onBusinessCreated(created);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to onboard business.");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdatePolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!business) return;
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const updated = await api.updateCurrentBusiness({
        negotiation_style: editStyle,
        target_margin_pct: editMargin,
        max_price_tolerance_pct: editTolerance,
        preferred_payment_terms: editTerms,
      });
      setStatusMsg("Business negotiation policy updated and synced with Hindsight.");
      await onBusinessUpdated(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update policy.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">
            Business Onboarding &amp; Platform Settings
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Onboard isolated MSME workspaces, configure negotiation guardrails, and inspect
            PostgreSQL / Hindsight / Groq connectivity.
          </p>
        </div>
        <button onClick={onRefreshHealth} className="btn-secondary">
          <RefreshCw className="h-4 w-4" />
          Re-check Services
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          {error}
        </div>
      )}
      {statusMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          {statusMsg}
        </div>
      )}

      {/* Service Health Cards */}
      {diagnostics && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {[
            { name: `Database (${diagnostics.database_engine || "PostgreSQL"})`, s: diagnostics.database },
            { name: "Hindsight Memory", s: diagnostics.hindsight },
            {
              name: `LLM ${(diagnostics.active_llm_provider || "gemini").toUpperCase()} (${
                diagnostics.active_llm_model || diagnostics.active_groq_model
              })`,
              s: diagnostics.llm_provider || diagnostics.groq,
            },
          ].map((svc) => (
            <div key={svc.name} className="surface-card p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-white">{svc.name}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                    svc.s.operational ?? svc.s.reachable
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "bg-rose-500/15 text-rose-300"
                  }`}
                >
                  {svc.s.status}
                </span>
              </div>
              <div className="mt-2 flex flex-wrap gap-2 font-mono text-[10px] text-zinc-400">
                <span>configured: {String(svc.s.configured)}</span>
                <span>reachable: {String(svc.s.reachable)}</span>
                <span>auth: {String(svc.s.authenticated ?? false)}</span>
                <span>operational: {String(svc.s.operational ?? svc.s.reachable)}</span>
              </div>
              <p className="mt-2 text-xs text-zinc-400">{svc.s.detail}</p>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Onboard New Business */}
        <form onSubmit={handleCreateBusiness} className="surface-card-glow space-y-4 p-5">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
            <Building2 className="h-4 w-4 text-violet-400" />
            Onboard New Business Workspace
          </h2>
          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2 sm:col-span-1">
              <label className="mb-1 block text-xs text-zinc-400">Business Name</label>
              <input
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                required
                placeholder="e.g., Nova Auto Parts"
                className="input-field"
              />
            </div>
            <div className="col-span-2 sm:col-span-1">
              <label className="mb-1 block text-xs text-zinc-400">Industry</label>
              <input
                value={newIndustry}
                onChange={(e) => setNewIndustry(e.target.value)}
                required
                className="input-field"
              />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div className="col-span-2">
              <label className="mb-1 block text-xs text-zinc-400">Location</label>
              <input
                value={newLocation}
                onChange={(e) => setNewLocation(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Currency</label>
              <input
                value={newCurrency}
                onChange={(e) => setNewCurrency(e.target.value)}
                className="input-field font-mono"
              />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Style</label>
              <select
                value={newStyle}
                onChange={(e) =>
                  setNewStyle(
                    e.target.value as
                      | "collaborative-firm"
                      | "aggressive-cost"
                      | "relationship-first"
                  )
                }
                className="input-field"
              >
                <option value="collaborative-firm">Collaborative Firm</option>
                <option value="aggressive-cost">Aggressive Cost</option>
                <option value="relationship-first">Relationship First</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Margin (%)</label>
              <input
                type="number"
                value={newMargin}
                onChange={(e) => setNewMargin(Number(e.target.value))}
                className="input-field font-mono"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-400">Max Hike (%)</label>
              <input
                type="number"
                value={newTolerance}
                onChange={(e) => setNewTolerance(Number(e.target.value))}
                className="input-field font-mono"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs text-zinc-400">Preferred Payment Terms</label>
            <input
              value={newTerms}
              onChange={(e) => setNewTerms(e.target.value)}
              className="input-field"
            />
          </div>
          <button type="submit" disabled={busy} className="btn-primary w-full">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Create Isolated Business &amp; Hindsight Bank
          </button>
        </form>

        {/* Update Current Business Policy */}
        <form onSubmit={handleUpdatePolicy} className="surface-card space-y-4 p-5">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
            <Shield className="h-4 w-4 text-violet-400" />
            Active Workspace Policy ({business?.name || "None"})
          </h2>
          {business ? (
            <>
              <div className="rounded-lg border border-zinc-800 bg-[#08080e] p-3 font-mono text-xs text-zinc-400">
                <div>Business ID: {business.id}</div>
                <div className="mt-1 text-violet-300">
                  Hindsight Bank: {business.hindsight_bank_id}
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs text-zinc-400">Negotiation Style</label>
                <select
                  value={editStyle}
                  onChange={(e) =>
                    setEditStyle(
                      e.target.value as
                        | "collaborative-firm"
                        | "aggressive-cost"
                        | "relationship-first"
                    )
                  }
                  className="input-field"
                >
                  <option value="collaborative-firm">Collaborative Firm</option>
                  <option value="aggressive-cost">Aggressive Cost</option>
                  <option value="relationship-first">Relationship First</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs text-zinc-400">Target Margin (%)</label>
                  <input
                    type="number"
                    value={editMargin}
                    onChange={(e) => setEditMargin(Number(e.target.value))}
                    className="input-field font-mono"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs text-zinc-400">Max Hike Tolerance (%)</label>
                  <input
                    type="number"
                    value={editTolerance}
                    onChange={(e) => setEditTolerance(Number(e.target.value))}
                    className="input-field font-mono"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs text-zinc-400">Preferred Payment Terms</label>
                <input
                  value={editTerms}
                  onChange={(e) => setEditTerms(e.target.value)}
                  className="input-field"
                />
              </div>
              <button type="submit" disabled={busy} className="btn-secondary w-full">
                Save Policy &amp; Sync Hindsight
              </button>
            </>
          ) : (
            <div className="text-xs text-zinc-500">Onboard or select a business first.</div>
          )}
        </form>
      </div>
    </div>
  );
};
