import type { AuditResponse } from "@/lib/types";
import { pct } from "@/lib/format";

function Row({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <div className="rounded-lg border border-gray-700 p-3">
      <div className="text-xs text-gray-400">{label}</div>
      <div className="text-lg font-semibold">{value}</div>
      {note && <div className="mt-1 text-xs text-gray-400">{note}</div>}
    </div>
  );
}

export default function BreakevenCard({ audit }: { audit: AuditResponse }) {
  const { thresholds, assumptions } = audit;
  const ret = thresholds.return_breakeven;
  const risk = thresholds.risk_aversion_breakeven;
  const cost = thresholds.cost_breakeven_bps;

  let riskValue = "Not available";
  if (risk) {
    if (risk.status === "threshold") {
      riskValue = `${risk.helps_when} ${risk.value.toFixed(1)}`;
    } else if (risk.status === "never") {
      riskValue = "Never helps";
    } else {
      riskValue = "Helps at any level";
    }
  }

  return (
    <section className="mt-6 rounded-xl border border-gray-700 p-6">
      <h2 className="mb-1 text-xl font-semibold">
        What needs to be true for the change to help
      </h2>
      <p className="mb-4 text-sm text-gray-400">
        Each condition holds your other assumptions at the base case.
      </p>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {ret ? (
          <Row
            label={`${thresholds.focus} return needed`}
            value={`${pct(ret.required_focus_return)}/yr`}
            note={`Model assumes ${pct(ret.assumed_focus_return)}/yr`}
          />
        ) : (
          <Row label={`${thresholds.focus} return needed`} value="Not applicable" />
        )}

        <Row
          label="Risk aversion needed"
          value={riskValue}
          note={`You set ${assumptions.risk_aversion}`}
        />

        <Row
          label="Trading costs"
          value={cost === null ? "Not the constraint" : `${cost.toFixed(0)} bps or less`}
          note={
            cost === null
              ? "It doesn't help even at zero cost"
              : `You set ${assumptions.cost_bps} bps`
          }
        />
      </div>
    </section>
  );
}