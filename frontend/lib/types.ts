// Types for the Hedgewise API (contract v1.2).
// Inputs use human units (bps, pp, %). Outputs are annual decimals and weight fractions.

export type Outcome = "helps" | "neutral" | "hurts";
export type Weights = Record<string, number>;
export type MuMode = "historical" | "assumptions" | "blend";

export interface Assumptions {
  mu_mode: MuMode;
  blend_weight: number; // 0-1, weight on history
  window: string; // window id from /api/universe
  risk_aversion: number;
  cost_bps: number; // bps
  horizon_years: number;
  return_shift: number; // percentage points, applied to the focus asset
  neutral_band: number; // % per year
}

// ---------- Requests ----------

export interface ChangeSpec {
  ticker: string;
  target_weight: number; // percent, e.g. 40
}

// Send exactly one of `proposed` or `change`.
export interface AuditRequest {
  current: Weights;
  proposed?: Weights;
  change?: ChangeSpec;
  focus?: string;
  assumptions?: Partial<Assumptions>;
}

export type MapAxis =
  | "return_shift"
  | "cost_bps"
  | "risk_aversion"
  | "horizon_years"
  | "blend_weight"
  | "window";

export interface MapRequest extends AuditRequest {
  x_axis: MapAxis;
  y_axis: MapAxis;
  x_values?: (number | string)[];
  y_values?: (number | string)[];
}

export interface ValidateRequest {
  current: Weights;
  assumptions?: Partial<Assumptions>;
  lookback_years?: number;
  rebalance_months?: number;
  max_weight?: number;
}

// ---------- Shared pieces ----------

export interface PortfolioStats {
  expected_return: number;
  volatility: number;
  variance: number;
}

// `base` in /api/audit and `result` in /api/evaluate
export interface EvalResult {
  current: PortfolioStats;
  proposed: PortfolioStats;
  utility_current: number;
  utility_proposed: number;
  delta_expected_return: number;
  delta_volatility: number;
  delta_risk_penalty: number;
  gross_benefit: number;
  turnover: number;
  one_off_cost: number;
  cost_drag: number;
  net_benefit: number;
  outcome: Outcome;
  focus_expected_return: number;
}

export interface ReturnBreakeven {
  required_focus_return: number; // net = 0
  required_focus_return_to_help: number; // net = +band
  assumed_focus_return: number;
  shift_to_breakeven: number;
  shift_to_help: number;
  direction: "above" | "below";
}

export interface RiskAversionBreakeven {
  value: number; // only meaningful when status is "threshold"
  helps_when: "below" | "above";
  status: "threshold" | "never" | "always";
}

export interface Thresholds {
  focus: string;
  focus_weight_change: number;
  gross_benefit: number;
  return_breakeven: ReturnBreakeven | null;
  cost_breakeven_bps: number | null;
  risk_aversion_breakeven: RiskAversionBreakeven | null;
  min_horizon_years: number | null;
}

// ---------- /api/audit ----------

export interface PortfolioSummary {
  weights: Weights;
  expected_return: number;
  volatility: number;
  risk_adjusted_return: number;
  largest_holding: string;
  largest_weight: number;
  effective_holdings: number;
  group_weights: Record<string, number>;
}

export interface WindowRow {
  id: string;
  label: string;
  start: string;
  end: string;
  is_base: boolean;
  net_benefit: number;
  delta_expected_return: number;
  delta_volatility: number;
  outcome: Outcome;
  focus_historical_return: number;
  focus_expected_return: number;
}

export interface ReturnCurvePoint {
  shift: number;
  focus_expected_return: number;
  net_benefit: number;
  outcome: Outcome;
}

export interface CostPoint {
  cost_bps: number;
  is_base: boolean;
  one_off_cost: number;
  net_benefit: number;
  outcome: Outcome;
}

export interface SmallerStepRow {
  alpha: number;
  weights: Weights;
  base_net_benefit: number;
  share_of_full_benefit: number | null;
  turnover: number;
  largest_weight: number;
  hit_rate: number;
  hurt_rate: number;
  p25_net_benefit: number;
  median_net_benefit: number;
  worst_net_benefit: number;
}

export interface SmallerSteps {
  rows: SmallerStepRow[];
  recommended_alpha: number;
  smallest_alpha_for_80pct: number | null;
  scenario_count: number;
}

export type VerdictCode =
  | "HURTS"
  | "NO_MEANINGFUL_BENEFIT"
  | "ROBUST"
  | "FRAGILE"
  | "TOO_UNCERTAIN";

export interface Verdict {
  code: VerdictCode;
  headline: string;
  hit_rate: number;
  hurt_rate: number;
}

export interface Action {
  kind: "keep_current" | "smaller_change" | "proposed_change";
  alpha: number;
  weights: Weights;
  row: SmallerStepRow;
}

export type FindingId =
  | "base_case"
  | "what_needs_to_be_true"
  | "windows"
  | "robustness"
  | "smaller_change"
  | "limits";

export interface Finding {
  id: FindingId;
  title: string;
  text: string;
  evidence: unknown; // shape differs per finding id
}

export interface Explanation {
  summary: string;
  findings: Finding[];
}

export interface DataFingerprint {
  prices_sha256: string;
  universe_sha256: string;
  first_date: string;
  last_date: string;
  trading_days: number;
  tickers: string[];
  source: string;
  assumption_source: string;
}

export interface Reproducibility {
  report_id: string;
  engine_version: string;
  engine_source: "standin" | "team";
  generated_at: string;
  inputs: {
    current_weights: Weights;
    proposed_weights: Weights;
    focus: string;
    assumptions: Assumptions;
  };
  data: DataFingerprint;
  model: Record<string, unknown>;
  units: string;
  disclaimer: string;
}

export interface AuditResponse {
  focus: string;
  assumptions: Assumptions;
  base: EvalResult;
  portfolios: {
    current: PortfolioSummary;
    proposed: PortfolioSummary;
    recommended: PortfolioSummary;
  };
  thresholds: Thresholds;
  windows: WindowRow[];
  return_curve: ReturnCurvePoint[];
  costs: CostPoint[];
  smaller_steps: SmallerSteps;
  verdict: Verdict;
  action: Action;
  explanation: Explanation;
  reproducibility: Reproducibility;
}

// ---------- /api/evaluate ----------

export interface EvaluateResponse {
  focus: string;
  assumptions: Assumptions;
  result: EvalResult;
  thresholds: Thresholds;
}

// ---------- /api/health and /api/universe ----------

export interface HealthResponse {
  ok: boolean;
  version: string;
  engine_source: "standin" | "team";
  data_through: string;
}

export interface UniverseAsset {
  ticker: string;
  name: string;
  group: string;
  expected_return: number; // in %, not a decimal
}

export interface UniverseWindow {
  id: string;
  label: string;
  start: string;
  end: string;
}

export interface UniverseResponse {
  assets: UniverseAsset[];
  assumption_note: string;
  windows: UniverseWindow[];
  defaults: Assumptions;
  map_axes: Record<string, { label: string; default: (number | string)[] }>;
  data: DataFingerprint;
  demo: { current: Weights; change: ChangeSpec; story: string };
}

// ---------- /api/map ----------

export interface MapAxisValues {
  axis: MapAxis;
  label: string;
  values: (number | string)[];
}

export interface MapResponse {
  focus: string;
  x: MapAxisValues;
  y: MapAxisValues;
  net_benefit: number[][]; // rows = y, columns = x
  outcome: Outcome[][];
  base_point: { x: number | string; y: number | string };
  counts: { helps: number; neutral: number; hurts: number };
  model: string;
  assumptions: Assumptions;
  notes: string[];
}

// ---------- /api/validate ----------

export interface CurvePoint {
  date: string;
  value: number;
}

export interface StrategyResult {
  cagr: number;
  volatility: number;
  return_per_risk: number | null;
  max_drawdown: number;
  total_turnover: number;
  total_cost: number;
  trades: number;
  allocation_instability: number;
  final_value: number; // growth of 1.0
  curve: CurvePoint[];
}

export interface ValidateResponse {
  period: { start: string; end: string };
  rebalances: number;
  strategies: {
    do_nothing: StrategyResult;
    follow: StrategyResult;
    audited: StrategyResult;
  };
  decisions: {
    date: string;
    data_through: string;
    recommended: Weights;
    audited_alpha: number;
  }[];
  recommender: string;
  notes: string[];
}