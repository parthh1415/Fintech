"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AuditResponse, Outcome } from "@/lib/types";
import { pct } from "@/lib/format";

const COLORS: Record<Outcome, string> = {
  helps: "#22c55e",
  neutral: "#9ca3af",
  hurts: "#ef4444",
};

export default function WindowsChart({ audit }: { audit: AuditResponse }) {
  const data = audit.windows.map((w) => ({
    label: w.label,
    net_benefit: w.net_benefit,
    outcome: w.outcome,
  }));

  return (
    <section className="mt-6 rounded-xl border border-gray-700 p-6">
      <h2 className="mb-1 text-xl font-semibold">
        Does it depend on the historical period?
      </h2>
      <p className="mb-4 text-sm text-gray-400">
        Net benefit per year of the change, re-estimated on different slices of
        history. Green helps, red hurts, gray makes little difference.
      </p>
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ left: 20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis
              type="number"
              stroke="#9ca3af"
              tickFormatter={(v: number) => pct(v, 1)}
            />
            <YAxis
              type="category"
              dataKey="label"
              stroke="#9ca3af"
              width={230}
              tick={{ fontSize: 12 }}
            />
            <Tooltip
              formatter={(v) => pct(Number(v), 2, true) + "/yr"}
              contentStyle={{ background: "#111827", border: "1px solid #374151" }}
            />
            <Bar dataKey="net_benefit">
              {data.map((d) => (
                <Cell key={d.label} fill={COLORS[d.outcome]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}