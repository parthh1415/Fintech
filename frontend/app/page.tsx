"use client";

import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { USE_SAMPLES, getHealth, getUniverse, postAudit } from "@/lib/api";
import ResearchTabs from "@/components/ResearchTabs";
import type { Assumptions, AuditResponse, HealthResponse, UniverseResponse } from "@/lib/types";

type Tab = "Investment Audit" | "Assumption Map" | "Scenario Tests" | "Audit Report" | "History Check" | "Methodology";
const tabs: Tab[] = ["Investment Audit", "Assumption Map", "Scenario Tests", "Audit Report", "History Check", "Methodology"];
const money = (value: number) => new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
const pct = (value: number, digits = 2) => `${(value * 100).toFixed(digits)}%`;
const signedMoney = (value: number) => `${value > 0 ? "+" : value < 0 ? "−" : ""}${money(Math.abs(value))}`;
const outcomeLabel = (value?: string) => value ? value.replaceAll("_", " ").toUpperCase() : "PENDING";

function Shield() {
  return <svg viewBox="0 0 32 32" aria-hidden="true" className="h-8 w-8"><path d="M16 3 27 8v8c0 7-4.7 11.5-11 14C9.7 27.5 5 23 5 16V8l11-5Z" fill="none" stroke="#54d9bd" strokeWidth="1.8"/><path d="m10.5 16 3.5 3.5 8-9" fill="none" stroke="#e8bd68" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>;
}
function Eyebrow({ children }: { children: React.ReactNode }) { return <div className="eyebrow">{children}</div>; }
function Panel({ children, className = "" }: { children: React.ReactNode; className?: string }) { return <section className={`panel ${className}`}>{children}</section>; }
function Slider({ label, value, min, max, step, display, minLabel, maxLabel, onChange }: { label: string; value: number; min: number; max: number; step: number; display: string; minLabel: string; maxLabel: string; onChange: (v: number) => void }) {
  return <label className="control"><span className="control-heading"><span>{label}</span><strong>{display}</strong></span><input type="range" min={min} max={max} step={step} value={value} onChange={e => onChange(Number(e.target.value))}/><span className="range-ends"><span>{minLabel}</span><span>{maxLabel}</span></span></label>;
}
function SelectField({ label, value, onChange, children }: { label: string; value: string; onChange: (v: string) => void; children: React.ReactNode }) {
  return <label className="field"><span>{label}</span><select value={value} onChange={e => onChange(e.target.value)}>{children}</select></label>;
}

export default function Home() {
  const [tab, setTab] = useState<Tab>("Investment Audit");
  const [universe, setUniverse] = useState<UniverseResponse | null>(null);
  const [assumptions, setAssumptions] = useState<Assumptions | null>(null);
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [portfolioValue, setPortfolioValue] = useState("1000000");
  const [rerunKey, setRerunKey] = useState(0);

  useEffect(() => {
    let alive = true;
    Promise.all([getUniverse(), getHealth()]).then(([u, h]) => {
      if (!alive) return;
      setUniverse(u); setAssumptions(u.defaults); setHealth(h);
    }).catch(e => alive && setError(e instanceof Error ? e.message : "Unable to load portfolio data."));
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    if (!universe || !assumptions) return;
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      setLoading(true);
      try {
        const result = await postAudit({ current: universe.demo.current, change: universe.demo.change, assumptions });
        if (!cancelled) { setAudit(result); setError(null); }
      } catch (e) { if (!cancelled) setError(e instanceof Error ? e.message : "Audit request failed."); }
      finally { if (!cancelled) setLoading(false); }
    }, 220);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [universe, assumptions, rerunKey]);

  const update = <K extends keyof Assumptions>(key: K, value: Assumptions[K]) => setAssumptions(old => old ? { ...old, [key]: value } : old);
  const breakEven = audit?.thresholds.return_breakeven;
  const focus = audit?.focus ?? universe?.demo.change.ticker ?? "XLK";
  const net = audit?.base.net_benefit;
  const outcome = audit?.base.outcome ?? "neutral";
  const tone = outcome === "helps" ? "positive" : outcome === "hurts" ? "negative" : "neutral";
  const currentReturn = breakEven?.assumed_focus_return;
  const curve = useMemo(() => (audit?.return_curve ?? []).map(p => ({ ...p, x: p.focus_expected_return * 100, y: p.net_benefit * Number(portfolioValue || 0) })), [audit, portfolioValue]);
  const intro: Record<Tab, string> = {
    "Investment Audit": "Understand the trade-off. Challenge the assumptions. Know when the decision changes.",
    "Assumption Map": "Explore how combinations of assumptions change the decision.",
    "Scenario Tests": "Challenge the recommendation one assumption at a time.",
    "Audit Report": "A clear, inspectable record of the decision and its assumptions.",
    "History Check": "Compare the original recommendation, audited recommendation, and buy-and-hold baseline.",
    "Methodology": "Understand the calculations, assumptions, and limitations behind the audit.",
  };

  return <main className="app-shell">
    <header className="topbar">
      <div className="topbar-inner">
        <div className="brand"><Shield/><div><div className="brand-name">HedgeWise <span>AI</span></div><div className="brand-sub">INVESTMENT DECISION INTELLIGENCE</div></div></div>
        <nav className="tabs" aria-label="Main navigation">{tabs.map(item => <button key={item} className={tab === item ? "tab active" : "tab"} onClick={() => setTab(item)}>{item}</button>)}</nav>
        <div className="status"><i className={health?.ok ? "status-dot" : "status-dot pending"}/>{USE_SAMPLES ? "DEMO" : health?.ok ? "API CONNECTED" : "API STATUS"}</div>
      </div>
    </header>

    <div className="content">
      <div className="demo-line"><span className="demo-pill"><i/> {USE_SAMPLES ? "DEMO ENVIRONMENT" : "LIVE ENVIRONMENT"}</span><span className="disclaimer">ILLUSTRATIVE DATA · NOT INVESTMENT ADVICE</span></div>
      <div className="page-heading"><div><Eyebrow>PORTFOLIO INTELLIGENCE / DECISION RESEARCH</Eyebrow><h1>{tab}</h1><p>{intro[tab]}</p></div></div>

      {error && <div className="error-banner">{error}</div>}

      {tab === "Investment Audit" ? <>
        {!universe || !assumptions || !audit ? <Panel className="loading-panel"><div className="spinner"/><p>Loading portfolio data and running the investment audit…</p></Panel> : <>
          <Panel className="setup-panel">
            <div className="setup-title"><Shield/><div><strong>Portfolio Setup</strong><small>Illustrative USD portfolio</small></div></div>
            <label className="field"><span>Portfolio value ($)</span><input value={portfolioValue} inputMode="numeric" onChange={e => setPortfolioValue(e.target.value.replace(/[^0-9]/g, ""))}/></label>
            <SelectField label="Proposed investment change" value={universe.demo.change.ticker} onChange={() => {}}><option value={universe.demo.change.ticker}>{focus === "XLK" ? "Technology allocation increase" : `${focus} allocation change`}</option></SelectField>
          </Panel>

          <Panel className="breaking-panel">
            <div className="breaking-header"><div><Eyebrow>DECISION SENSITIVITY / 01</Eyebrow><h2>Breaking Point Analysis</h2><p>Every investment decision has a limit. Find yours.</p></div><span className="live-pill"><i/> INTERACTIVE DEMO</span></div>
            <div className="analysis-grid">
              <div className="assumption-column"><div className="column-title"><span className="sliders-icon">☷</span><strong>Test your assumptions</strong></div>
                <Slider label="Expected-return adjustment" value={assumptions.return_shift} min={-5} max={5} step={0.1} display={`${assumptions.return_shift > 0 ? "+" : ""}${assumptions.return_shift.toFixed(1)} pp`} minLabel="−5.0 pp" maxLabel="+5.0 pp" onChange={v => update("return_shift", v)}/>
                <Slider label="Transaction cost" value={assumptions.cost_bps} min={0} max={200} step={1} display={`${assumptions.cost_bps} bps`} minLabel="0 bps" maxLabel="200 bps" onChange={v => update("cost_bps", v)}/>
                <Slider label="Risk aversion" value={assumptions.risk_aversion} min={0.5} max={10} step={0.1} display={assumptions.risk_aversion.toFixed(1)} minLabel="0.5 · Less risk-averse" maxLabel="10 · More risk-averse" onChange={v => update("risk_aversion", v)}/>
                <Slider label="Investment horizon" value={assumptions.horizon_years} min={0.5} max={10} step={0.5} display={`${assumptions.horizon_years.toFixed(1)} years`} minLabel="0.5 years" maxLabel="10 years" onChange={v => update("horizon_years", v)}/>
                <div className="select-stack"><SelectField label="Evaluation window" value={assumptions.window} onChange={v => update("window", v)}>{universe.windows.map(w => <option key={w.id} value={w.id}>{w.label}</option>)}</SelectField><SelectField label="Expected-return model" value={assumptions.mu_mode} onChange={v => update("mu_mode", v as Assumptions["mu_mode"])}><option value="blend">Blended estimate</option><option value="historical">Historical returns</option><option value="assumptions">Long-run assumptions</option></SelectField></div>
              </div>

              <div className="results-column"><div className="result-top"><Eyebrow>ANNUAL NET BENEFIT</Eyebrow><span className={`outcome-badge ${tone}`}>{outcomeLabel(outcome)}</span></div>
                <div className="benefit-row"><div><div className={`benefit-number ${tone}`}>{net == null ? "—" : signedMoney(net * Number(portfolioValue || 0))}<small> /year</small></div><p>Risk-adjusted, after annualized transaction costs</p></div><span className="calc-state">{loading ? "RECALCULATING…" : "CURRENT ASSUMPTIONS"}</span></div>
                <div className="threshold-grid"><div><span>BREAK-EVEN RETURN</span><strong>{breakEven ? pct(breakEven.required_focus_return) : "N/A"}</strong></div><div><span>MEANINGFUL IMPROVEMENT</span><strong>{breakEven ? pct(breakEven.required_focus_return_to_help) : "N/A"}</strong></div><div><span>CURRENT ASSUMPTION</span><strong className="accent-text">{currentReturn != null ? pct(currentReturn) : "N/A"}</strong></div></div>
                <div className="chart-heading"><strong>Expected return vs. annual net benefit</strong><span>ALL OTHER ASSUMPTIONS HELD CONSTANT</span></div>
                <div className="chart-wrap">{curve.length > 1 ? <ResponsiveContainer width="100%" height="100%"><LineChart data={curve} margin={{ top: 12, right: 16, bottom: 8, left: 8 }}><CartesianGrid stroke="#243544" strokeDasharray="3 5"/><XAxis dataKey="x" type="number" domain={["dataMin", "dataMax"]} tickFormatter={v => `${Number(v).toFixed(0)}%`} stroke="#91a1b3" tick={{ fontSize: 10 }}/><YAxis tickFormatter={v => money(Number(v))} stroke="#91a1b3" tick={{ fontSize: 10 }} width={66}/><Tooltip contentStyle={{ background: "#101b28", border: "1px solid #314657", borderRadius: 8, color: "#edf3fa" }} labelFormatter={v => `Expected return: ${Number(v).toFixed(2)}%`} formatter={v => [money(Number(v)), "Annual net benefit"]}/>{breakEven && <ReferenceLine x={breakEven.required_focus_return * 100} stroke="#d6e0e8" strokeDasharray="4 4"/>}<Line type="monotone" dataKey="y" stroke="#69a9df" strokeWidth={2.5} dot={false} activeDot={{ r: 5, fill: "#4bd9b9" }}/></LineChart></ResponsiveContainer> : <div className="chart-empty">Return sensitivity curve is not available in this response.</div>}</div>
                <div className="chart-legend"><span><i className="legend-blue"/> Helps</span><span><i className="legend-gray"/> Neutral zone</span><span><i className="legend-orange"/> Hurts</span><span><i className="legend-white"/> Break-even</span><span><i className="legend-teal"/> Current assumption</span></div>
                <div className="decision-note"><strong><span>ⓘ</span> Where the decision changes</strong>{breakEven ? <p>The proposed change reaches break-even at an expected annual return of <b>{pct(breakEven.required_focus_return)}</b>. Meaningful improvement begins at <b>{pct(breakEven.required_focus_return_to_help)}</b>. At the current assumption, estimated net benefit is <b>{net == null ? "unavailable" : signedMoney(net * Number(portfolioValue || 0)) + " per year"}</b>.</p> : <p>A return break-even threshold is not available under the current assumptions.</p>}</div>
              </div>
            </div>
            <div className="breaking-footer"><div><strong>Ready to apply these assumptions?</strong><span>Update the audit verdict using the current settings.</span></div><button className="primary-button" onClick={() => setRerunKey(key => key + 1)} disabled={loading}>Re-run Full Audit With These Settings <span>→</span></button></div>
          </Panel>

          <Panel className="verdict-panel"><div><Eyebrow>DECISION SUMMARY / 02</Eyebrow><h2>Audit Verdict</h2></div><div className="verdict-content"><span className={`outcome-badge ${tone}`}>{outcomeLabel(outcome)}</span><h3>{audit.verdict.headline}</h3><p>{audit.explanation.summary}</p><div className="verdict-metrics"><div><span>SCENARIO HIT RATE</span><b>{pct(audit.verdict.hit_rate)}</b></div><div><span>SCENARIO HURT RATE</span><b>{pct(audit.verdict.hurt_rate)}</b></div><div><span>SCENARIOS TESTED</span><b>{audit.smaller_steps.scenario_count}</b></div></div></div></Panel>
        </>}
      </> : universe && assumptions && audit ? <ResearchTabs tab={tab} universe={universe} assumptions={assumptions} audit={audit}/> : <Panel className="loading-panel"><div className="spinner"/><p>Loading the audit data needed for this workspace…</p></Panel>}

      <footer className="footer"><span>HEDGEWISE AI / RESEARCH CONSOLE</span><span>{USE_SAMPLES ? "Illustrative calculations only · Sample data · No live market data" : "Backend-connected analysis · Not investment advice"}</span></footer>
    </div>
  </main>;
}