"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AuditResponse } from "@/lib/types";
import { weight } from "@/lib/format";

export default function HoldingsChart({ audit }: { audit: AuditResponse }) {
  const current = audit.reproducibility.inputs.current_weights;
  const proposed = audit.reproducibility.inputs.proposed_weights;
  const recommended = audit.action.weights;

  const tickers = Object.keys(current);
  const data = tickers.map((t) => ({
    ticker: t,
    Current: current[t] ?? 0,
    Proposed: proposed[t] ?? 0,
    Recommended: recommended[t] ?? 0,
  }));

  return (
    <section className="mt-6 rounded-xl border border-gray-700 p-6">
      <h2 className="mb-1 text-xl font-semibold">Allocation</h2>
      <p className="mb-4 text-sm text-gray-400">
        Current vs. proposed vs. recommended weights
      </p>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis dataKey="ticker" stroke="#9ca3af" />
            <YAxis
              stroke="#9ca3af"
              tickFormatter={(v: number) => weight(v, 0)}
            />
            <Tooltip
              formatter={(v) => weight(Number(v))}
              contentStyle={{ background: "#111827", border: "1px solid #374151" }}
            />
            <Legend />
            <Bar dataKey="Current" fill="#6b7280" />
            <Bar dataKey="Proposed" fill="#ef4444" />
            <Bar dataKey="Recommended" fill="#22c55e" />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}