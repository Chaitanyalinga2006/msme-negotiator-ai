import React from "react";

interface TimelinePoint {
  id: string;
  title: string;
  supplier_name: string;
  quoted_price: number;
  target_price: number;
  effective_price?: number | null;
  savings: number;
  status: string;
}

export const PriceComparisonChart: React.FC<{
  data: TimelinePoint[];
  currency: string;
}> = ({ data, currency }) => {
  if (!data.length) {
    return (
      <div className="flex h-52 items-center justify-center rounded-lg border border-dashed border-zinc-800 text-xs text-zinc-500">
        No deal price telemetry recorded yet. Run a negotiation or the Two-Deal Demo to populate.
      </div>
    );
  }

  const slice = data.slice(-6);
  const maxVal = Math.max(
    ...slice.flatMap((d) => [d.quoted_price, d.target_price, d.effective_price || 0]),
    10
  );

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-end gap-4 text-[11px] text-zinc-400">
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-zinc-600" /> Supplier Quote
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-violet-500" /> Negotiated / AI Counter
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500/80" /> Target
        </span>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {slice.map((item) => {
          const quoteW = Math.max(8, (item.quoted_price / maxVal) * 100);
          const effVal = item.effective_price ?? item.quoted_price;
          const effW = Math.max(8, (effVal / maxVal) * 100);
          const targetW = Math.max(8, (item.target_price / maxVal) * 100);

          return (
            <div
              key={item.id}
              className="rounded-lg border border-zinc-800/80 bg-[#08080e] p-3"
            >
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="truncate text-xs font-medium text-zinc-200">
                  {item.supplier_name}
                </span>
                <span className="rounded bg-violet-500/15 px-1.5 py-0.5 font-mono text-[10px] text-violet-300">
                  {item.status}
                </span>
              </div>
              <div className="space-y-1.5 font-mono text-[11px]">
                <div className="flex items-center gap-2">
                  <span className="w-12 text-zinc-500">Quote</span>
                  <div className="h-2 flex-1 rounded-full bg-zinc-900">
                    <div
                      className="h-2 rounded-full bg-zinc-500"
                      style={{ width: `${quoteW}%` }}
                    />
                  </div>
                  <span className="w-14 text-right text-zinc-300">
                    {currency}
                    {item.quoted_price}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-12 text-violet-400">Deal</span>
                  <div className="h-2 flex-1 rounded-full bg-zinc-900">
                    <div
                      className="h-2 rounded-full bg-gradient-to-r from-violet-600 to-purple-400"
                      style={{ width: `${effW}%` }}
                    />
                  </div>
                  <span className="w-14 text-right text-violet-300">
                    {currency}
                    {effVal}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-12 text-emerald-400">Target</span>
                  <div className="h-2 flex-1 rounded-full bg-zinc-900">
                    <div
                      className="h-2 rounded-full bg-emerald-500/80"
                      style={{ width: `${targetW}%` }}
                    />
                  </div>
                  <span className="w-14 text-right text-emerald-300">
                    {currency}
                    {item.target_price}
                  </span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const SavingsBarChart: React.FC<{
  suppliers: Array<{
    supplier_id: string;
    supplier_name: string;
    total_savings: number;
    deals_count: number;
  }>;
  currency: string;
}> = ({ suppliers, currency }) => {
  const maxSavings = Math.max(...suppliers.map((s) => s.total_savings), 1);

  if (!suppliers.length) {
    return (
      <div className="flex h-40 items-center justify-center rounded-lg border border-dashed border-zinc-800 text-xs text-zinc-500">
        No supplier savings recorded yet.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {suppliers.map((sup) => {
        const pct = Math.max(4, (sup.total_savings / maxSavings) * 100);
        return (
          <div key={sup.supplier_id} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-zinc-200">{sup.supplier_name}</span>
              <span className="font-mono text-violet-300">
                {currency}
                {sup.total_savings.toLocaleString()} ({sup.deals_count} deals)
              </span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-900">
              <div
                className="h-full rounded-full bg-gradient-to-r from-violet-600 via-purple-500 to-fuchsia-500"
                style={{ width: sup.total_savings > 0 ? `${pct}%` : "2%" }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};
