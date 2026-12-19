import React from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import { api } from "../api/client";
import { PriceComparisonChart, SavingsBarChart } from "../components/Charts";
import type { Business, DashboardData } from "../types";

export const ReportsPage: React.FC<{
  business: Business | null;
  data: DashboardData | null;
}> = ({ business, data }) => {
  const cur = business?.currency || "₹";

  const handleDownloadCsv = async () => {
    if (!business) return;
    const res = await fetch(api.getExportCsvUrl(), {
      headers: {
        "X-Business-Id": business.id,
        ...(business.workspace_key ? { "X-Business-Key": business.workspace_key } : {}),
      },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `msme-negotiations-${business.name.toLowerCase().replace(/\s+/g, "-")}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">
            Negotiation Performance Reports
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Executive procurement savings, supplier concession ratios, and exportable audit CSVs.
          </p>
        </div>
        <button onClick={handleDownloadCsv} disabled={!business} className="btn-primary">
          <Download className="h-4 w-4" />
          Export Deals CSV
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="surface-card p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">
            Supplier Savings Leaderboard
          </h2>
          <SavingsBarChart suppliers={data?.supplier_breakdown || []} currency={cur} />
        </div>

        <div className="surface-card p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">
            Deal Quote vs Final Price Trajectory
          </h2>
          <PriceComparisonChart data={data?.deal_timeline || []} currency={cur} />
        </div>
      </div>

      <div className="surface-card overflow-hidden">
        <div className="flex items-center gap-2 border-b border-zinc-800/80 px-5 py-3.5 text-sm font-semibold text-white">
          <FileSpreadsheet className="h-4 w-4 text-violet-400" />
          Supplier Performance Matrix
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#090910] text-zinc-400">
              <tr>
                <th className="px-5 py-3 font-medium">Supplier</th>
                <th className="px-5 py-3 font-medium">Category</th>
                <th className="px-5 py-3 font-medium">Total Deals</th>
                <th className="px-5 py-3 font-medium">Closed Won</th>
                <th className="px-5 py-3 font-medium">Last Negotiated Price</th>
                <th className="px-5 py-3 font-medium">Total Savings</th>
                <th className="px-5 py-3 font-medium">Reliability</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60">
              {(data?.supplier_breakdown || []).map((row) => (
                <tr key={row.supplier_id} className="hover:bg-violet-500/5">
                  <td className="px-5 py-3 font-medium text-white">{row.supplier_name}</td>
                  <td className="px-5 py-3 text-zinc-300">{row.category}</td>
                  <td className="px-5 py-3 font-mono text-zinc-300">{row.deals_count}</td>
                  <td className="px-5 py-3 font-mono text-emerald-300">{row.won_count}</td>
                  <td className="px-5 py-3 font-mono text-violet-300">
                    {row.last_negotiated_price != null ? `${cur}${row.last_negotiated_price}` : "—"}
                  </td>
                  <td className="px-5 py-3 font-mono text-white">
                    {cur}
                    {row.total_savings.toLocaleString()}
                  </td>
                  <td className="px-5 py-3 font-mono text-zinc-300">{row.reliability_score}%</td>
                </tr>
              ))}
              {(!data?.supplier_breakdown || data.supplier_breakdown.length === 0) && (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-zinc-500">
                    No supplier data available for reporting.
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
