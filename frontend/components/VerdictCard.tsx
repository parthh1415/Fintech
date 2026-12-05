import type { AuditResponse, Outcome } from "@/lib/types";
import { pct } from "@/lib/format";

const BADGE: Record<Outcome, string> = {
  helps: "bg-green-100 text-green-800",
  neutral: "bg-gray-200 text-gray-800",
  hurts: "bg-red-100 text-red-800",
};

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-gray-200 p-3">
      <div className="text-xs text-gray-500">{label}</div>
      <div className="text-lg font-semibold">{value}</div>
    </div>
  );
}

export default function VerdictCard({ audit }: { audit: AuditResponse }) {
  const { verdict, base, explanation } = audit;

  return (
    <section className="rounded-xl border border-gray-700 p-6">
      <div className="mb-3 flex items-center gap-3">
        <span
          className={`rounded-full px-3 py-1 text-sm font-medium ${BADGE[base.outcome]}`}
        >
          {base.outcome}
        </span>
        <span className="text-sm text-gray-400">{verdict.code}</span>
      </div>

      <h2 className="mb-2 text-xl font-semibold">{verdict.headline}</h2>
      <p className="mb-5 text-gray-300">{explanation.summary}</p>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Net benefit" value={pct(base.net_benefit, 2, true) + "/yr"} />
        <Stat
          label="Expected return change"
          value={pct(base.delta_expected_return, 2, true)}
        />
        <Stat
          label="Volatility change"
          value={pct(base.delta_volatility, 2, true)}
        />
        <Stat label="Trading cost drag" value={pct(base.cost_drag, 3) + "/yr"} />
      </div>
    </section>
  );
}