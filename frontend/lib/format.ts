// API outputs are annual decimals (0.01 = 1%/yr) and weights are fractions.
// Use these everywhere so units never drift.

export function pct(decimal: number, digits = 1, signed = false): string {
  const value = decimal * 100;
  const sign = signed && value > 0 ? "+" : "";
  return `${sign}${value.toFixed(digits)}%`;
}

export function bps(decimal: number, signed = false): string {
  const value = decimal * 10000;
  const sign = signed && value > 0 ? "+" : "";
  return `${sign}${Math.round(value)} bps`;
}

export function weight(fraction: number, digits = 1): string {
  return `${(fraction * 100).toFixed(digits)}%`;
}