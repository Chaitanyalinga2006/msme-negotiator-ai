import React from "react";
import {
  ArrowUpRight,
  Brain,
  CheckCircle2,
  FlaskConical,
  IndianRupee,
  Layers,
  MessageSquareCode,
  TrendingDown,
  Users,
} from "lucide-react";
import type { AppTab, DashboardData, SystemDiagnostics } from "../types";
import { PriceComparisonChart, SavingsBarChart } from "../components/Charts";

interface DashboardPageProps {
  data: DashboardData | null;
  diagnostics: SystemDiagnostics | null;
  loading: boolean;
  onNavigate: (tab: AppTab) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  data,
  diagnostics,
  loading,
  onNavigate,
}) => {
  const cur = data?.business.currency || "₹";
  const kpis = data?.kpis;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">
            Procurement Intelligence Overview
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Real-time deal savings, supplier leverage, and Hindsight memory telemetry for{" "}
            <span className="text-violet-300">{data?.business.name || "your business"}</span>.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button onClick={() => onNavigate("demo")} className="btn-secondary">
            <FlaskConical className="h-4 w-4" />
            Run Two-Deal Demo
          </button>
          <button onClick={() => onNavigate("negotiate")} className="btn-primary">
            <MessageSquareCode className="h-4 w-4" />
            New AI Negotiation
          </button>
        </div>
      </div>

      {/* Diagnostic banner if database or external services are disconnected/unconfigured */}
      {diagnostics &&
        (!diagnostics.database.reachable ||
          !diagnostics.hindsight.operational ||
          !(diagnostics.llm_provider || diagnostics.groq).operational) && (
        <div className="surface-card border-amber-500/30 bg-amber-500/5 p-4 text-sm">
          <div className="font-medium text-amber-300">Infrastructure &amp; Service Diagnostics</div>
          <div className="mt-1 grid gap-1 text-xs text-zinc-300 md:grid-cols-3">
            <div>• {diagnostics.database_engine || "Database"}: {diagnostics.database.detail}</div>
            <div>• Hindsight: {diagnostics.hindsight.detail}</div>
            <div>
              • LLM ({(diagnostics.active_llm_provider || "gemini").toUpperCase()}):{" "}
              {(diagnostics.llm_provider || diagnostics.groq).detail}
            </div>
          </div>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="surface-card-glow p-5">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-400">
            <span>Total Negotiated Savings</span>
            <IndianRupee className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-3 font-mono text-2xl font-semibold text-white">
            {loading ? "..." : `${cur}${(kpis?.total_savings || 0).toLocaleString()}`}
          </div>
          <div className="mt-1 text-xs text-emerald-400">
            {kpis?.closed_won_deals || 0} closed-won deals
          </div>
        </div>

        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-400">
            <span>Avg Supplier Concession</span>
            <TrendingDown className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-3 font-mono text-2xl font-semibold text-white">
            {loading ? "..." : `${kpis?.avg_concession_pct || 0}%`}
          </div>
          <div className="mt-1 text-xs text-zinc-400">
            {kpis?.active_deals || 0} active negotiations
          </div>
        </div>

        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-400">
            <span>Hindsight Memory Cycles</span>
            <Brain className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-3 font-mono text-2xl font-semibold text-white">
            {loading
              ? "..."
              : (kpis?.hindsight_retains || 0) +
                (kpis?.hindsight_recalls || 0) +
                (kpis?.hindsight_reflects || 0)}
          </div>
          <div className="mt-1 text-xs text-violet-300">
            {kpis?.hindsight_retains || 0} retain · {kpis?.hindsight_recalls || 0} recall ·{" "}
            {kpis?.hindsight_reflects || 0} reflect
          </div>
        </div>

        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-400">
            <span>Tracked Suppliers</span>
            <Users className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-3 font-mono text-2xl font-semibold text-white">
            {loading ? "..." : kpis?.total_suppliers || 0}
          </div>
          <div className="mt-1 text-xs text-zinc-400">
            {kpis?.total_deals || 0} total procurement deals
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="surface-card p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white">Quote vs Negotiated Price Benchmark</h2>
              <p className="text-xs text-zinc-400">
                Historical concessions and AI-recommended counteroffers across deals
              </p>
            </div>
            <Layers className="h-4 w-4 text-violet-400" />
          </div>
          <PriceComparisonChart data={data?.deal_timeline || []} currency={cur} />
        </div>

        <div className="surface-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white">Savings by Supplier</h2>
              <p className="text-xs text-zinc-400">Cumulative value captured</p>
            </div>
            <button
              onClick={() => onNavigate("reports")}
              className="inline-flex items-center gap-1 text-xs text-violet-400 hover:text-violet-300"
            >
              Reports <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <SavingsBarChart suppliers={data?.supplier_breakdown || []} currency={cur} />
        </div>
      </div>

      {/* Recent Deals Table */}
      <div className="surface-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-zinc-800/80 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-white">Recent Procurement Deals</h2>
          <button
            onClick={() => onNavigate("deals")}
            className="text-xs font-medium text-violet-400 hover:text-violet-300"
          >
            View all deals
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#090910] text-zinc-400">
              <tr>
                <th className="px-5 py-3 font-medium">Deal</th>
                <th className="px-5 py-3 font-medium">Supplier</th>
                <th className="px-5 py-3 font-medium">Quote</th>
                <th className="px-5 py-3 font-medium">Target</th>
                <th className="px-5 py-3 font-medium">Final / AI</th>
                <th className="px-5 py-3 font-medium">Hindsight</th>
                <th className="px-5 py-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60">
              {(data?.deal_timeline || []).slice().reverse().slice(0, 6).map((deal) => (
                <tr key={deal.id} className="hover:bg-violet-500/5">
                  <td className="px-5 py-3 font-medium text-zinc-100">{deal.title}</td>
                  <td className="px-5 py-3 text-zinc-300">{deal.supplier_name}</td>
                  <td className="px-5 py-3 font-mono text-zinc-300">
                    {cur}
                    {deal.quoted_price}
                  </td>
                  <td className="px-5 py-3 font-mono text-emerald-300">
                    {cur}
                    {deal.target_price}
                  </td>
                  <td className="px-5 py-3 font-mono text-violet-300">
                    {deal.effective_price ? `${cur}${deal.effective_price}` : "—"}
                  </td>
                  <td className="px-5 py-3">
                    {deal.hindsight_retained ? (
                      <span className="inline-flex items-center gap-1 text-emerald-400">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Retained
                      </span>
                    ) : (
                      <span className="text-zinc-500">Pending</span>
                    )}
                  </td>
                  <td className="px-5 py-3">
                    <span className="rounded-full border border-violet-500/25 bg-violet-500/10 px-2 py-0.5 text-[11px] text-violet-300">
                      {deal.status}
                    </span>
                  </td>
                </tr>
              ))}
              {(!data?.deal_timeline || data.deal_timeline.length === 0) && (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-zinc-500">
                    No deals yet. Launch the Two-Deal Demo or create a negotiation.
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
