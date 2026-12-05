"use client";

import type { Assumptions, MuMode, UniverseWindow } from "@/lib/types";

interface Props {
  value: Assumptions;
  windows: UniverseWindow[];
  onChange: (next: Assumptions) => void;
}

interface SliderProps {
  label: string;
  display: string;
  min: number;
  max: number;
  step: number;
  value: number;
  onChange: (v: number) => void;
}

function Slider({ label, display, min, max, step, value, onChange }: SliderProps) {
  return (
    <label className="block">
      <div className="mb-1 flex justify-between text-sm">
        <span className="text-gray-300">{label}</span>
        <span className="font-semibold">{display}</span>
      </div>
      <input
        type="range"
        className="w-full"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </label>
  );
}

export default function AssumptionsPanel({ value, windows, onChange }: Props) {
  const set = <K extends keyof Assumptions>(key: K, v: Assumptions[K]) =>
    onChange({ ...value, [key]: v });

  return (
    <section className="mb-6 rounded-xl border border-gray-700 p-6">
      <h2 className="mb-1 text-xl font-semibold">Assumptions</h2>
      <p className="mb-4 text-sm text-gray-400">
        Change these and the whole audit updates.
      </p>

      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <Slider
          label="Risk aversion"
          display={value.risk_aversion.toFixed(1)}
          min={0.5}
          max={10}
          step={0.1}
          value={value.risk_aversion}
          onChange={(v) => set("risk_aversion", v)}
        />
        <Slider
          label="Trading cost"
          display={`${value.cost_bps} bps`}
          min={0}
          max={100}
          step={1}
          value={value.cost_bps}
          onChange={(v) => set("cost_bps", v)}
        />
        <Slider
          label="Return shift on focus asset"
          display={`${value.return_shift > 0 ? "+" : ""}${value.return_shift.toFixed(2)} pp`}
          min={-5}
          max={5}
          step={0.25}
          value={value.return_shift}
          onChange={(v) => set("return_shift", v)}
        />
        <Slider
          label="Horizon"
          display={`${value.horizon_years} yrs`}
          min={1}
          max={10}
          step={0.5}
          value={value.horizon_years}
          onChange={(v) => set("horizon_years", v)}
        />
        <Slider
          label="Weight on history (vs long-run assumptions)"
          display={`${Math.round(value.blend_weight * 100)}%`}
          min={0}
          max={1}
          step={0.05}
          value={value.blend_weight}
          onChange={(v) => set("blend_weight", v)}
        />
        <Slider
          label="Neutral band"
          display={`${value.neutral_band.toFixed(2)}% / yr`}
          min={0}
          max={1}
          step={0.05}
          value={value.neutral_band}
          onChange={(v) => set("neutral_band", v)}
        />

        <label className="block">
          <div className="mb-1 text-sm text-gray-300">Historical window</div>
          <select
            className="w-full rounded-lg border border-gray-700 bg-black p-2"
            value={value.window}
            onChange={(e) => set("window", e.target.value)}
          >
            {windows.map((w) => (
              <option key={w.id} value={w.id}>
                {w.label}
              </option>
            ))}
          </select>
        </label>

        <label className="block">
          <div className="mb-1 text-sm text-gray-300">Expected returns based on</div>
          <select
            className="w-full rounded-lg border border-gray-700 bg-black p-2"
            value={value.mu_mode}
            onChange={(e) => set("mu_mode", e.target.value as MuMode)}
          >
            <option value="blend">Blend of both</option>
            <option value="historical">History only</option>
            <option value="assumptions">Long-run assumptions only</option>
          </select>
        </label>
      </div>
    </section>
  );
}