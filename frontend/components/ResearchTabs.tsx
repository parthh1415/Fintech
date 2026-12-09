
"use client";

import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { USE_SAMPLES, postMap, postValidate, postReportMd } from "@/lib/api";
import type {
  Assumptions,
  AuditResponse,
  MapAxis,
  MapResponse,
  UniverseResponse,
  ValidateResponse,
} from "@/lib/types";

type Props = {
  tab: string;
  universe: UniverseResponse;
  assumptions: Assumptions;
  audit: AuditResponse;
};

const pct = (value: number, digits = 2) =>
  `${(value * 100).toFixed(digits)}%`;

const signed = (value: number) =>
  `${value > 0 ? "+" : ""}${pct(value)}`;

const money = (value: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);

const axes: { value: MapAxis; label: string }[] = [
  { value: "return_shift", label: "Return shift (pp)" },
  { value: "risk_aversion", label: "Risk aversion" },
  { value: "cost_bps", label: "Transaction cost (bps)" },
  { value: "horizon_years", label: "Horizon (years)" },
  { value: "blend_weight", label: "Historical blend weight" },
  { value: "window", label: "Estimation window" },
];

const strategyKeys = ["follow", "audited", "do_nothing"] as const;
const historyMetrics = [
  ["cagr", "CAGR"], ["volatility", "Volatility"], ["max_drawdown", "Maximum drawdown"],
  ["total_turnover", "Turnover"], ["total_cost", "Total cost"], ["trades", "Number of trades"],
  ["allocation_instability", "Allocation instability"],
] as const;

const card =
  "research-card rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5";

const muted = "text-xs leading-5 text-[var(--muted)]";

const label =
  "text-[10px] font-semibold uppercase tracking-[.18em] text-[var(--accent)]";

const button =
  "rounded-lg border border-[var(--accent)]/40 bg-[var(--accent-soft)] px-4 py-2.5 text-xs font-semibold text-[var(--accent)] transition hover:brightness-125 disabled:cursor-not-allowed disabled:opacity-50";

function Metric({
  title,
  value,
  sub,
}: {
  title: string;
  value: string;
  sub?: string;
}) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--background)] p-4">
      <div className={label}>{title}</div>

      <div className="mt-2 text-2xl font-semibold tracking-tight">
        {value}
      </div>

      {sub && <div className={`mt-1 ${muted}`}>{sub}</div>}
    </div>
  );
}

function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-[var(--border)] p-8 text-center text-sm text-[var(--muted)]">
      {children}
    </div>
  );
}

function axisIndices(values: (string | number)[], base: string | number | undefined, expanded: boolean) {
  const all = values.map((_, index) => index);
  if (expanded || values.length <= 7) return all;
  const last = values.length - 1;
  const indices = Array.from({ length: 7 }, (_, i) => Math.round(i * last / 6));
  const baseIndex = base === undefined ? -1 : values.indexOf(base);
  if (baseIndex >= 0 && !indices.includes(baseIndex)) {
    const interior = indices.slice(1, -1);
    const nearest = interior.reduce((a, b) => Math.abs(a - baseIndex) <= Math.abs(b - baseIndex) ? a : b);
    indices[indices.indexOf(nearest)] = baseIndex;
  }
  return indices.sort((a, b) => a - b);
}

function formatAxis(value: number | string) {
  return typeof value === "number"
    ? Number(value.toFixed(2)).toString()
    : value;
}

export default function ResearchTabs({
  tab,
  universe,
  assumptions,
  audit,
}: Props) {
  const [xAxis, setXAxis] = useState<MapAxis>("return_shift");
  const [yAxis, setYAxis] = useState<MapAxis>("cost_bps");

  const [expanded, setExpanded] = useState(false);
  const [mapData, setMapData] = useState<MapResponse | null>(null);
  const [mapBusy, setMapBusy] = useState(false);
  const [mapError, setMapError] = useState("");
  const [selectedCell, setSelectedCell] = useState<[number, number] | null>(
    null
  );

  const [history, setHistory] = useState<ValidateResponse | null>(null);
  const [historyBusy, setHistoryBusy] = useState(false);
  const [historyError, setHistoryError] = useState("");

  const [report, setReport] = useState("");
  const [reportBusy, setReportBusy] = useState(false);
  const [reportError, setReportError] = useState("");

  const { current: holdings, change } = universe.demo;
  const request = useMemo(
    () => ({
      current: holdings,
      change,
      assumptions,
    }),
    [holdings, change, assumptions]
  );

  useEffect(() => {
    if (tab !== "Assumption Map") return;
    let current = true;
    async function loadMap() {
      setMapBusy(true);
      setMapData(null);
      setMapError("");
      try {
        const result = await postMap({
          ...request, x_axis: xAxis, y_axis: yAxis,
          x_values: universe.map_axes[xAxis]?.default,
          y_values: universe.map_axes[yAxis]?.default,
        });
        if (!current) return;
        setMapData(result);
        const x = result.x.values.indexOf(result.base_point.x);
        const y = result.y.values.indexOf(result.base_point.y);
        setSelectedCell(x >= 0 && y >= 0 ? [x, y] : null);
      } catch (error) {
        if (current) setMapError(error instanceof Error ? error.message : "Could not load the assumption map.");
      } finally {
        if (current) setMapBusy(false);
      }
    }
    void loadMap();
    return () => { current = false; };
  }, [tab, request, universe, xAxis, yAxis]);

  async function runHistory() {
    setHistoryBusy(true);
    setHistoryError("");

    try {
      const result = await postValidate({
        current: universe.demo.current,
        assumptions,
        lookback_years: 3,
        rebalance_months: 12,
        max_weight: 0.6,
      });

      setHistory(result);
    } catch (error) {
      setHistoryError(
        error instanceof Error
          ? error.message
          : "Historical validation failed."
      );
    } finally {
      setHistoryBusy(false);
    }
  }

  async function generateReport() {
    setReportBusy(true);
    setReportError("");

    try {
      const result = await postReportMd(request);
      setReport(result);
    } catch (error) {
      setReportError(
        error instanceof Error
          ? error.message
          : "Could not generate the report."
      );
    } finally {
      setReportBusy(false);
    }
  }

  function downloadReport() {
    if (!report) return;

    const url = URL.createObjectURL(
      new Blob([report], { type: "text/markdown;charset=utf-8" })
    );

    const link = document.createElement("a");
    link.href = url;
    link.download = `hedgewise-${audit.reproducibility.report_id}.md`;
    link.click();

    URL.revokeObjectURL(url);
  }

  // --------------------------------------------------
  // ASSUMPTION MAP
  // --------------------------------------------------

  if (tab === "Assumption Map") {
    const xs = mapData?.x.values ?? [];
    const ys = mapData?.y.values ?? [];
    const columns = axisIndices(xs, mapData?.base_point.x, expanded);
    const rows = axisIndices(ys, mapData?.base_point.y, expanded).reverse();
    const counts = { helps: 0, neutral: 0, hurts: 0 };
    if (mapData) for (const y of rows) for (const x of columns) counts[mapData.outcome[y][x]]++;
    const selectedValue = selectedCell
      ? mapData?.net_benefit[selectedCell[1]]?.[selectedCell[0]]
      : undefined;

    const selectedOutcome = selectedCell
      ? mapData?.outcome[selectedCell[1]]?.[selectedCell[0]]
      : undefined;

    return (
      <div className="space-y-5">
        <section className={card}>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className={label}>SCENARIO RESEARCH / ASSUMPTION SENSITIVITY</div>
              <h2 className="mt-2 text-xl font-semibold">
                One decision. A spectrum of outcomes.
              </h2>
              <p className={`mt-1 max-w-2xl ${muted}`}>
                Explore how changing two assumptions affects the proposed
                investment decision. Select a cell to inspect its outcome.
              </p>
            </div>

            <span className={label} role="status">
              {mapBusy ? "Loading scenarios…" : USE_SAMPLES ? "Sample scenarios" : "Modelled scenarios"}
            </span>
          </div>

          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            <label className={muted}>
              Horizontal axis
              <select
                className="mt-2 w-full rounded-lg border border-[var(--border)] bg-[var(--background)] p-3 text-sm text-white"
                disabled={USE_SAMPLES}
                value={xAxis}
                onChange={(event) =>
                  setXAxis(event.target.value as MapAxis)
                }
              >
                {axes.filter(axis => axis.value !== yAxis).map((axis) => (
                  <option key={axis.value} value={axis.value}>
                    {axis.label}
                  </option>
                ))}
              </select>
            </label>

            <label className={muted}>
              Vertical axis
              <select
                className="mt-2 w-full rounded-lg border border-[var(--border)] bg-[var(--background)] p-3 text-sm text-white"
                disabled={USE_SAMPLES}
                value={yAxis}
                onChange={(event) =>
                  setYAxis(event.target.value as MapAxis)
                }
              >
                {axes.filter(axis => axis.value !== xAxis).map((axis) => (
                  <option key={axis.value} value={axis.value}>
                    {axis.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {mapError && (
            <p className="mt-4 text-sm text-[var(--danger)]">
              {mapError}
            </p>
          )}
        </section>

        {mapData ? (
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_220px]">
            <section className={card}>
              <div className="flex flex-wrap justify-between gap-2">
                <div>
                  <div className={label}>NET BENEFIT GRID</div>
                  <h3 className="mt-1 font-semibold">
                    {mapData.x.label} × {mapData.y.label}
                  </h3>
                </div>
                <span className={muted}>
                  {rows.length * columns.length} scenarios · {columns.length} × {rows.length}
                </span>
                {(xs.length > 7 || ys.length > 7) && <button className={button} onClick={() => {
                  setExpanded(!expanded);
                  setSelectedCell(null);
                }}>{expanded ? "Compact grid" : "Full grid"}</button>}
              </div>

              <div className="mt-5 overflow-x-auto">
                <div style={{ minWidth: 60 + columns.length * 70 }}>
                  <div
                    className="mb-2 grid gap-1"
                    style={{
                      gridTemplateColumns: `60px repeat(${columns.length}, minmax(0,1fr))`,
                    }}
                  >
                    <span />
                    {columns.map(index => (
                      <span
                        key={index}
                        className="text-center font-mono text-[10px] text-[var(--muted)]"
                      >
                        {formatAxis(xs[index])}
                      </span>
                    ))}
                  </div>

                  {rows.map(yIndex => (
                    <div
                      key={yIndex}
                      className="mb-1 grid gap-1"
                      style={{
                        gridTemplateColumns: `60px repeat(${columns.length}, minmax(0,1fr))`,
                      }}
                    >
                      <span className="flex items-center font-mono text-[10px] text-[var(--muted)]">
                        {formatAxis(ys[yIndex])}
                      </span>

                      {columns.map(xIndex => {
                        const value =
                          mapData.net_benefit[yIndex][xIndex];

                        const outcome =
                          mapData.outcome[yIndex][xIndex];

                        const active =
                          selectedCell?.[0] === xIndex &&
                          selectedCell?.[1] === yIndex;

                        const background =
                          outcome === "helps"
                            ? "#204f76"
                            : outcome === "hurts"
                            ? "#784725"
                            : "rgba(145,158,173,.48)";

                        return (
                          <button
                            key={xIndex}
                            title={`${formatAxis(xs[xIndex])}, ${formatAxis(ys[yIndex])} · ${pct(value)}`}
                            onClick={() =>
                              setSelectedCell([xIndex, yIndex])
                            }
                            className={`h-10 rounded-md border text-[10px] font-mono text-white transition hover:brightness-125 ${
                              active
                                ? "border-white ring-2 ring-white/40"
                                : "border-white/10"
                            }`}
                            aria-pressed={active}
                            style={{ background }}
                          >
                            <span className="block">{signed(value)}</span>
                            <span className="capitalize">{outcome}</span>
                          </button>
                        );
                      })}
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-4 flex flex-wrap gap-4 text-[10px] text-[var(--muted)]">
                <span>● Helps</span>
                <span>● Neutral</span>
                <span>● Hurts</span>
              </div>
            </section>

            <aside className={`${card} space-y-4`}>
              <div className={label}>SCENARIO COVERAGE</div>

              <Metric
                title="Helps"
                value={String(counts.helps)}
              />

              <Metric
                title="Neutral"
                value={String(counts.neutral)}
              />

              <Metric
                title="Hurts"
                value={String(counts.hurts)}
              />

              <div className="border-t border-[var(--border)] pt-4">
                <div className={label}>SELECTED SCENARIO</div>

                {selectedValue === undefined ? (
                  <p className={`mt-2 ${muted}`}>
                    Choose a cell in the map to inspect its result.
                  </p>
                ) : (
                  <>
                    <p className="mt-2 text-2xl font-semibold">
                      {signed(selectedValue)}
                    </p>
                    <p className={muted}>
                      {selectedOutcome?.toUpperCase()} ·{" "}
                      {mapData.x.label}:{" "}
                      {formatAxis(xs[selectedCell![0]])} ·{" "}
                      {mapData.y.label}:{" "}
                      {formatAxis(ys[selectedCell![1]])}
                    </p>
                  </>
                )}
              </div>

              <p className={muted}>{mapData.notes.join(" ")}</p>
            </aside>
          </div>
        ) : (
          <Empty>
            {mapError ? "The assumption grid is unavailable." : "Loading the assumption grid…"}
          </Empty>
        )}
      </div>
    );
  }

  // --------------------------------------------------
  // SCENARIO TESTS
  // --------------------------------------------------

  if (tab === "Scenario Tests") {
    const windowScale = Math.max(...audit.windows.map(row => Math.abs(row.net_benefit)), 0.000001);
    return (
      <div className="research-pair scenario-layout">
        <section className={card}>
          <div className={label}>ROBUSTNESS TESTS / 02</div>
          <h2 className="mt-2 text-xl font-semibold">
            Challenge the decision, one assumption at a time.
          </h2>
          <p className={`mt-1 ${muted}`}>
            Examine how the recommendation behaves across estimation
            windows, expected-return assumptions, transaction costs, and
            smaller allocation changes.
          </p>
        </section>

        <section className={card}>
          <div className={label}>ESTIMATION WINDOW SENSITIVITY</div>
          <h3 className="mt-1 font-semibold">
            Evaluation Windows
          </h3>

          <div className="window-bars">
            {audit.windows.map(row => <div className={row.is_base ? "window-base" : ""} key={row.id}>
              <span>{row.label}{row.is_base && " · Base"}</span><b>{signed(row.net_benefit)} · {row.outcome}</b>
              <div className="window-track"><i style={{
                width: `${50 * Math.abs(row.net_benefit) / windowScale}%`,
                [row.net_benefit < 0 ? "right" : "left"]: "50%",
                background: row.net_benefit < 0 ? "#a86437" : "#4387b9",
              }}/></div>
            </div>)}
          </div>
          <details><summary>Window details</summary>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[600px] text-left text-xs">
              <thead className="text-[var(--muted)]">
                <tr>
                  {[
                    "Window",
                    "Period",
                    "Net benefit",
                    "Expected return",
                    "Volatility",
                    "Outcome",
                  ].map((heading) => (
                    <th
                      key={heading}
                      className="border-b border-[var(--border)] p-3"
                    >
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {audit.windows.map((row) => (
                  <tr
                    key={row.id}
                    className={`border-b border-[var(--border)]/60 ${
                      row.is_base ? "bg-[var(--accent-soft)]" : ""
                    }`}
                  >
                    <td className="p-3 font-medium">
                      {row.label}
                      {row.is_base ? " · BASE" : ""}
                    </td>
                    <td className="p-3">
                      {row.start} – {row.end}
                    </td>
                    <td className="p-3 font-mono">
                      {signed(row.net_benefit)}
                    </td>
                    <td className="p-3 font-mono">
                      {signed(row.delta_expected_return)}
                    </td>
                    <td className="p-3 font-mono">
                      {signed(row.delta_volatility)}
                    </td>
                    <td className="p-3 uppercase">{row.outcome}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </details>
        </section>

        <section className={card}>
          <div className={label}>EXPECTED RETURN SENSITIVITY</div>
          <h3 className="mt-1 font-semibold">
            Return Sensitivity
          </h3>

          <div className="mt-4 h-[280px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={audit.return_curve}>
                <CartesianGrid
                  stroke="#263746"
                  strokeDasharray="3 5"
                />
                <XAxis
                  dataKey="shift"
                  tick={{ fontSize: 10, fill: "#91a1b3" }}
                  tickFormatter={(value) => `${value} pp`}
                />
                <YAxis
                  tick={{ fontSize: 10, fill: "#91a1b3" }}
                  tickFormatter={(value) => pct(value)}
                />
                <Tooltip
                  formatter={(value) =>
                    typeof value === "number" ? pct(value) : value
                  }
                  contentStyle={{
                    background: "#101b28",
                    border: "1px solid #314657",
                    borderRadius: 8,
                  }}
                />
                <Line
                  dataKey="net_benefit"
                  name="Net benefit"
                  stroke="#54d9bd"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {audit.thresholds.return_breakeven && (
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <Metric
                title="Break-even expected return"
                value={pct(
                  audit.thresholds.return_breakeven.required_focus_return
                )}
              />
              <Metric
                title="Return needed to meaningfully help"
                value={pct(
                  audit.thresholds.return_breakeven
                    .required_focus_return_to_help
                )}
              />
            </div>
          )}
        </section>

        <section className={card}>
          <div className={label}>TRANSACTION COST SENSITIVITY</div>
          <h3 className="mt-1 font-semibold">
            Transaction Costs
          </h3>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-[var(--muted)]">
                <tr>
                  <th className="border-b border-[var(--border)] p-3">
                    Cost (bps)
                  </th>
                  <th className="border-b border-[var(--border)] p-3">
                    One-off cost
                  </th>
                  <th className="border-b border-[var(--border)] p-3">
                    Net benefit
                  </th>
                  <th className="border-b border-[var(--border)] p-3">
                    Outcome
                  </th>
                </tr>
              </thead>

              <tbody>
                {audit.costs.map((row) => (
                  <tr
                    key={row.cost_bps}
                    className={`border-b border-[var(--border)]/60 ${
                      row.is_base ? "bg-[var(--accent-soft)]" : ""
                    }`}
                  >
                    <td className="p-3">
                      {row.cost_bps}
                      {row.is_base ? " · BASE" : ""}
                    </td>
                    <td className="p-3">{money(row.one_off_cost)}</td>
                    <td className="p-3 font-mono">
                      {signed(row.net_benefit)}
                    </td>
                    <td className="p-3 uppercase">{row.outcome}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {audit.thresholds.cost_breakeven_bps !== null && (
            <p className={`mt-3 ${muted}`}>
              Break-even transaction cost:{" "}
              <b>{audit.thresholds.cost_breakeven_bps.toFixed(1)} bps</b>
            </p>
          )}
        </section>

        <section className={card}>
          <div className={label}>SMALLER ALLOCATION CHANGES</div>
          <h3 className="mt-1 font-semibold">
            Smaller Allocation Steps
          </h3>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[600px] text-left text-xs">
              <thead className="text-[var(--muted)]">
                <tr>
                  {[
                    "Change size",
                    "Net benefit",
                    "Scenario hit rate",
                    "25th percentile",
                    "Turnover",
                    "Largest holding",
                  ].map((heading) => (
                    <th
                      key={heading}
                      className="border-b border-[var(--border)] p-3"
                    >
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {audit.smaller_steps.rows.map((row) => (
                  <tr
                    key={row.alpha}
                    className={`border-b border-[var(--border)]/60 ${
                      row.alpha === audit.smaller_steps.recommended_alpha
                        ? "bg-[var(--accent-soft)]"
                        : ""
                    }`}
                  >
                    <td className="p-3">
                      {(row.alpha * 100).toFixed(0)}%
                      {row.alpha === audit.smaller_steps.recommended_alpha
                        ? " · RECOMMENDED"
                        : ""}
                    </td>
                    <td className="p-3 font-mono">
                      {signed(row.base_net_benefit)}
                    </td>
                    <td className="p-3">{pct(row.hit_rate)}</td>
                    <td className="p-3 font-mono">
                      {signed(row.p25_net_benefit)}
                    </td>
                    <td className="p-3">{pct(row.turnover)}</td>
                    <td className="p-3">{pct(row.largest_weight)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    );
  }

  // --------------------------------------------------
  // AUDIT REPORT
  // --------------------------------------------------

  if (tab === "Audit Report") {
    const reproducibility = audit.reproducibility;

    const details = [
      ["Report ID", reproducibility.report_id],
      ["Engine", reproducibility.engine_version],
      ["Engine source", reproducibility.engine_source],
      ["Generated", reproducibility.generated_at],
      [
        "Data period",
        `${reproducibility.data.first_date} – ${reproducibility.data.last_date}`,
      ],
      ["Trading days", String(reproducibility.data.trading_days)],
      ["Price source", reproducibility.data.source],
      ["Assumption source", reproducibility.data.assumption_source],
      ["Price SHA-256", reproducibility.data.prices_sha256],
    ];

    return (
      <div className="research-pair report-layout">
        <section className={card}>
          <div className={label}>DECISION RECORD / 03</div>
          <h2 className="mt-2 text-xl font-semibold">A clear record of the decision.</h2>
          <p className={`mt-2 ${muted}`}>
            A reproducible explanation of the recommendation, its evidence,
            and the assumptions it depends on.
          </p>

          <div className="verdict-summary">
            <div><div className={label}>Audit verdict</div><h3>{audit.verdict.headline}</h3></div>
            <p>{audit.explanation.summary}</p>
          </div>
          <div className="mt-5 flex flex-wrap gap-3">
            <button
              className={button}
              onClick={generateReport}
              disabled={reportBusy}
            >
              {reportBusy
                ? "GENERATING..."
                : "Generate Markdown report"}
            </button>

            <button
              className={button}
              onClick={downloadReport}
              disabled={!report}
            >
              Download .md
            </button>
          </div>

          {reportError && (
            <p className="mt-3 text-sm text-[var(--danger)]">
              {reportError}
            </p>
          )}
        </section>

        <section className={card}>
          <h2>Audit Findings</h2>

          <div className="mt-4 space-y-4">
            {audit.explanation.findings.map((finding, index) => (
              <article
                key={finding.id}
                className="border-b border-[var(--border)]/60 pb-4 last:border-0"
              >
                <div className="font-mono text-[10px] text-[var(--accent)]">
                  0{index + 1} /{" "}
                  {finding.id.replaceAll("_", " ").toUpperCase()}
                </div>

                <h3 className="mt-1 font-semibold">
                  {finding.title}
                </h3>

                <p className={`mt-2 ${muted}`}>{finding.text}</p>
              </article>
            ))}
          </div>
        </section>

        <section className={card}>
          <div className={label}>Provenance &amp; Method</div>
          <h2>Reproducibility Information</h2>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-2">
            {details.map(([key, value]) => (
              <div
                key={key}
                className="rounded-lg bg-[var(--background)] p-3"
              >
                <div className={label}>{key}</div>
                <div className="mt-2 break-all font-mono text-xs">
                  {value || "Not supplied"}
                </div>
              </div>
            ))}
          </div>

          <p className={`mt-4 ${muted}`}>
            {reproducibility.disclaimer}
          </p>
        </section>

        {report && (
          <section className={card}>
            <div className={label}>GENERATED MARKDOWN</div>
            <pre className="mt-3 max-h-[520px] overflow-auto whitespace-pre-wrap text-xs leading-6 text-[var(--muted)]">
              {report}
            </pre>
          </section>
        )}
      </div>
    );
  }

  // --------------------------------------------------
  // HISTORICAL VALIDATION
  // --------------------------------------------------

  if (tab === "History Check") {
    const strategies = history?.strategies;

    const curves = strategies
      ? strategies.do_nothing.curve.map((point, index) => ({
          date: point.date,
          doNothing: point.value,
          follow: strategies.follow.curve[index]?.value,
          audited: strategies.audited.curve[index]?.value,
        }))
      : [];

    return (
      <div className="space-y-5">
        <section className={card}>
          <div className={label}>WALK-FORWARD VALIDATION / 04</div>

          <h2 className="mt-2 text-xl font-semibold">
            Compare three ways to invest
          </h2>

          <p className={`mt-1 max-w-3xl ${muted}`}>
            Compare doing nothing, following every recommendation, and
            applying the audited step rule. This is a retrospective
            simulation, not a forecast.
          </p>

          <button
            className={`${button} mt-5`}
            onClick={runHistory}
            disabled={historyBusy}
          >
            {historyBusy
              ? "RUNNING VALIDATION..."
              : "Run historical validation →"}
          </button>

          {historyError && (
            <p className="mt-3 text-sm text-[var(--danger)]">
              {historyError}
            </p>
          )}
        </section>

            <section className={card}>
              <div className={label}>GROWTH OF $1</div>
              <h3 className="mt-1 font-semibold">
                Equity Curves
              </h3>

              {history ? <div className="mt-4 h-[320px]">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={curves}>
                    <CartesianGrid
                      stroke="#263746"
                      strokeDasharray="3 5"
                    />

                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 10, fill: "#91a1b3" }}
                      minTickGap={45}
                    />

                    <YAxis
                      tick={{ fontSize: 10, fill: "#91a1b3" }}
                    />

                    <Tooltip
                      contentStyle={{
                        background: "#101b28",
                        border: "1px solid #314657",
                        borderRadius: 8,
                      }}
                    />

                    <Line
                      dataKey="doNothing"
                      name="Do nothing"
                      stroke="#a7b5c4"
                      dot={false}
                    />

                    <Line
                      dataKey="follow"
                      name="Follow"
                      stroke="#498bc1"
                      dot={false}
                    />

                    <Line
                      dataKey="audited"
                      name="Audited"
                      stroke="#54d9bd"
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div> : <div className="curve-placeholder"><span>{historyBusy ? "Running historical validation…" : "No historical curves available"}</span></div>}
            </section>

        <div className="history-details">
          <section className={card}>
            <div className={label}>Historical results</div><h2>Metrics Comparison</h2>
            <p className={muted}>{history ? `${history.period.start} – ${history.period.end} · ${history.rebalances} rebalances` : "Run validation to populate the table."}</p>
            <div className="overflow-x-auto"><table className="history-metrics">
              <thead><tr><th>Metric</th><th>Original</th><th>Audited</th><th>Buy &amp; hold</th></tr></thead>
              <tbody>{historyMetrics.map(([key, name]) => <tr key={key}>
                <th>{name}</th>{strategyKeys.map(strategy => {
                  const value = history?.strategies[strategy][key];
                  return <td key={strategy}>{value === undefined ? "—" : key === "trades" ? value : pct(value)}</td>;
                })}
              </tr>)}</tbody>
            </table></div>
          </section>
          <section className={card}>
            <div className={label}>Method &amp; limitations</div><h2>Recommender &amp; Validation Notes</h2>
            <p className={muted}>Compare the original recommendation, the audited adjustment, and holding the starting portfolio over the same historical period.</p>
            {history && <><p>{history.recommender}</p><ul>{history.notes.map((note, index) => <li key={index}>{note}</li>)}</ul></>}
          </section>
        </div>
      </div>
    );
  }

  // --------------------------------------------------
  // METHODOLOGY
  // --------------------------------------------------

  if (tab === "Methodology") {
    return (
      <div className="space-y-5">
        <section className={card}>
          <div className={label}>MODEL TRANSPARENCY / 05</div>

          <h2 className="mt-2 text-xl font-semibold">
            How HEDGEWISE evaluates a proposed change
          </h2>

          <p className={`mt-2 max-w-3xl ${muted}`}>
            HEDGEWISE is a decision-auditing layer. It does not predict
            markets or place trades. It tests whether a proposed allocation
            change remains defensible when key assumptions move.
          </p>
        </section>

        <div className="grid gap-5 lg:grid-cols-2">
          <section className={card}>
            <div className={label}>01 / OBJECTIVE</div>
            <h3 className="mt-2 font-semibold">Mean–variance utility</h3>

            <div className="my-4 rounded-lg bg-[var(--background)] p-4 text-center font-mono text-sm">
              U(w) = w·μ − (γ / 2) wᵀΣw
            </div>

            <p className={muted}>
              Expected portfolio return minus a risk penalty. The
              risk-aversion parameter γ controls how strongly risk is
              penalized.
            </p>
          </section>

          <section className={card}>
            <div className={label}>02 / NET BENEFIT</div>
            <h3 className="mt-2 font-semibold">
              Compare against doing nothing
            </h3>

            <div className="my-4 rounded-lg bg-[var(--background)] p-4 text-center font-mono text-sm">
              ΔU − transaction cost drag
            </div>

            <p className={muted}>
              The proposed allocation is evaluated against the current
              allocation. Turnover is the sum of absolute weight changes.
              Costs are expressed in basis points and annualized over the
              selected horizon.
            </p>
          </section>

          <section className={card}>
            <div className={label}>03 / EXPECTED RETURNS</div>
            <h3 className="mt-2 font-semibold">
              Three estimation modes
            </h3>

            <ul className={`mt-3 list-disc space-y-2 pl-5 ${muted}`}>
              <li>
                <b>Historical:</b> average returns in the selected window,
                annualized.
              </li>
              <li>
                <b>Assumptions:</b> long-run expected returns supplied
                with the asset universe.
              </li>
              <li>
                <b>Blend:</b> weighted combination of historical and
                long-run assumptions.
              </li>
            </ul>
          </section>

          <section className={card}>
            <div className={label}>04 / RISK</div>
            <h3 className="mt-2 font-semibold">
              Annualized covariance
            </h3>

            <p className={`mt-3 ${muted}`}>
              The covariance matrix is estimated from daily returns in
              the selected window and annualized by multiplying by 252
              trading days.
            </p>
          </section>

          <section className={card}>
            <div className={label}>05 / ROBUSTNESS</div>
            <h3 className="mt-2 font-semibold">
              Test assumptions that can reverse the result
            </h3>

            <p className={`mt-3 ${muted}`}>
              The audit evaluates alternative estimation windows,
              focus-asset return shifts, transaction costs, risk aversion,
              investment horizon, and smaller versions of the proposed
              change. The assumption map displays two dimensions at a
              time.
            </p>
          </section>

          <section className={card}>
            <div className={label}>06 / CLASSIFICATION</div>
            <h3 className="mt-2 font-semibold">
              Helps · Neutral · Hurts
            </h3>

            <p className={`mt-3 ${muted}`}>
              A neutral band prevents tiny differences from being
              presented as meaningful. Verdicts distinguish a base case
              that hurts, no meaningful benefit, robust support,
              fragility, and excessive uncertainty.
            </p>
          </section>
        </div>

        <section className={card}>
          <div className={label}>LIMITATIONS</div>

          <ul className={`mt-3 list-disc space-y-2 pl-5 ${muted}`}>
            <li>
              Historical returns and covariance do not guarantee future
              performance.
            </li>
            <li>
              Long-run expected returns are assumptions, not observable
              facts.
            </li>
            <li>
              Results depend on the chosen universe, data window, costs,
              and risk-aversion setting.
            </li>
            <li>
              Historical validation is a retrospective model test, not
              evidence of future outperformance.
            </li>
            <li>
              No brokerage import, individual stocks, tax modeling, live
              market data, or trade execution.
            </li>
          </ul>
        </section>
      </div>
    );
  }

  return null;
}
