import React from "react";
import {
  Activity,
  BarChart3,
  Brain,
  Briefcase,
  Building2,
  Calculator,
  FlaskConical,
  LayoutDashboard,
  MessageSquareCode,
  Settings,
  Users,
} from "lucide-react";
import type { AppTab, Business, SystemDiagnostics } from "../types";

interface LayoutProps {
  activeTab: AppTab;
  onTabChange: (tab: AppTab) => void;
  businesses: Business[];
  activeBusiness: Business | null;
  onSelectBusiness: (business: Business) => void;
  diagnostics: SystemDiagnostics | null;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{ id: AppTab; label: string; icon: React.ComponentType<{ className?: string }>; badge?: string }> = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "demo", label: "Two-Deal Demo", icon: FlaskConical, badge: "Live" },
  { id: "negotiate", label: "Negotiation AI", icon: MessageSquareCode },
  { id: "counteroffer", label: "Counteroffer Engine", icon: Calculator },
  { id: "suppliers", label: "Suppliers", icon: Users },
  { id: "deals", label: "Deals", icon: Briefcase },
  { id: "memory", label: "Hindsight Memory", icon: Brain },
  { id: "reports", label: "Reports", icon: BarChart3 },
  { id: "settings", label: "Settings", icon: Settings },
];

function StatusPill({
  label,
  ok,
  warn,
}: {
  label: string;
  ok: boolean;
  warn?: boolean;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
        ok
          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
          : warn
          ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
          : "border-rose-500/30 bg-rose-500/10 text-rose-300"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          ok ? "bg-emerald-400" : warn ? "bg-amber-400" : "bg-rose-400"
        }`}
      />
      {label}
    </span>
  );
}

export const Layout: React.FC<LayoutProps> = ({
  activeTab,
  onTabChange,
  businesses,
  activeBusiness,
  onSelectBusiness,
  diagnostics,
  children,
}) => {
  return (
    <div className="flex min-h-screen bg-[#06060a] text-zinc-100">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-violet-500/15 bg-[#090910]/95 md:flex">
        <div className="flex items-center gap-3 border-b border-violet-500/15 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-purple-700 shadow-glow-sm">
            <Brain className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-white">
              MSME Negotiator
            </div>
            <div className="text-[11px] text-violet-400">Hindsight + Groq AI</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onTabChange(item.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                  active
                    ? "border border-violet-500/35 bg-gradient-to-r from-violet-600/20 to-purple-600/10 text-white shadow-glow-sm"
                    : "text-zinc-400 hover:bg-zinc-900/70 hover:text-zinc-100"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon
                    className={`h-4 w-4 ${active ? "text-violet-400" : "text-zinc-500"}`}
                  />
                  {item.label}
                </span>
                {item.badge && (
                  <span className="rounded-full bg-violet-500/20 px-2 py-0.5 text-[10px] font-semibold text-violet-300">
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-violet-500/15 p-4 text-xs">
          <div className="mb-1.5 flex items-center gap-1.5 font-medium text-zinc-300">
            <Activity className="h-3.5 w-3.5 text-violet-400" />
            Isolated Memory Bank
          </div>
          <div className="truncate rounded-md border border-zinc-800 bg-[#06060a] px-2.5 py-1.5 font-mono text-[11px] text-violet-300">
            {activeBusiness?.hindsight_bank_id || "No business selected"}
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Topbar */}
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-violet-500/15 bg-[#08080e]/90 px-4 py-3 backdrop-blur-md md:px-6">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#0d0d16] px-2.5 py-1.5">
              <Building2 className="h-4 w-4 text-violet-400" />
              <select
                aria-label="Active Business Workspace"
                value={activeBusiness?.id || ""}
                onChange={(e) => {
                  const found = businesses.find((b) => b.id === e.target.value);
                  if (found) onSelectBusiness(found);
                }}
                className="bg-transparent text-sm font-medium text-zinc-100 outline-none"
              >
                {businesses.length === 0 && <option value="">No business onboarded</option>}
                {businesses.map((b) => (
                  <option key={b.id} value={b.id} className="bg-[#0d0d16] text-zinc-100">
                    {b.name} {b.is_demo ? "(Demo)" : ""}
                  </option>
                ))}
              </select>
            </div>
            {activeBusiness && (
              <span className="hidden rounded-md border border-violet-500/20 bg-violet-500/10 px-2 py-1 text-[11px] text-violet-300 sm:inline-block">
                {activeBusiness.negotiation_style} · {activeBusiness.currency}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <StatusPill
              label={diagnostics ? "Backend: Online" : "Backend: Offline"}
              ok={Boolean(diagnostics)}
            />
            <StatusPill
              label={`${diagnostics?.database_engine || "PostgreSQL"}: ${
                diagnostics?.database.reachable ? "Connected" : "Disconnected"
              }`}
              ok={Boolean(diagnostics?.database.reachable)}
            />
            <StatusPill
              label={`Hindsight: ${
                diagnostics?.hindsight.operational ? "Connected" : "Disconnected"
              }`}
              ok={Boolean(diagnostics?.hindsight.operational)}
              warn={Boolean(diagnostics?.hindsight.configured && !diagnostics?.hindsight.operational)}
            />
            <StatusPill
              label={(() => {
                const llm = diagnostics?.llm_provider || diagnostics?.groq;
                const prov = (diagnostics?.active_llm_provider || "gemini").toUpperCase();
                const mod = diagnostics?.active_llm_model || diagnostics?.active_groq_model || "";
                if (!llm) return "LLM: Checking";
                if (llm.operational) return `${prov} Operational (${mod})`;
                if (llm.configured) return `${prov}: Unavailable`;
                return `${prov}: Not Configured`;
              })()}
              ok={Boolean((diagnostics?.llm_provider || diagnostics?.groq)?.operational)}
              warn={!((diagnostics?.llm_provider || diagnostics?.groq)?.configured)}
            />
          </div>
        </header>

        {/* Mobile Nav */}
        <div className="flex gap-1.5 overflow-x-auto border-b border-violet-500/10 bg-[#090910] px-3 py-2 md:hidden">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              onClick={() => onTabChange(item.id)}
              className={`shrink-0 rounded-md px-2.5 py-1.5 text-xs font-medium ${
                activeTab === item.id
                  ? "bg-violet-600 text-white"
                  : "bg-zinc-900 text-zinc-400"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <main className="flex-1 p-4 md:p-6">{children}</main>
      </div>
    </div>
  );
};
