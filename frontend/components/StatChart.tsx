"use client";

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { StatRow, Trend } from "@/lib/types";

export const LOW_SAMPLE = 10;

interface Props {
  rows: StatRow[];
  trend: Trend;
  selectedLabel: string | null;
  /** true: y axis is 0-100%; false: scaled to the data (hourly shares are small) */
  fixedScale: boolean;
  onSelect: (label: string) => void;
}

function RowTooltip({ active, payload }: { active?: boolean; payload?: ReadonlyArray<{ payload: StatRow }> }) {
  if (!active || !payload || payload.length === 0) return null;
  const row = payload[0].payload;
  return (
    <div className="rounded-2xl bg-white p-3 text-xs shadow-xl ring-1 ring-slate-100">
      <p className="mb-1 font-bold text-slate-800">{row.label}</p>
      <p className="text-slate-600">
        {row.count} of {row.total} ({row.percentage}%)
      </p>
      {row.ci_low !== null && row.ci_high !== null && (
        <p className="text-slate-400">95% interval: {row.ci_low}% – {row.ci_high}%</p>
      )}
      {row.total < LOW_SAMPLE && <p className="mt-1 font-semibold text-amber-600">Small sample (n &lt; {LOW_SAMPLE})</p>}
    </div>
  );
}

export default function StatChart({ rows, trend, selectedLabel, fixedScale, onSelect }: Props) {
  const accent = trend === "bullish" ? "#2563eb" : "#dc2626";
  const reliable = rows.filter((r) => r.total >= LOW_SAMPLE);
  const maxPct = reliable.length ? Math.max(...reliable.map((r) => r.percentage)) : null;

  if (rows.every((r) => r.total === 0)) {
    return (
      <div className="flex h-[380px] items-center justify-center text-sm italic text-slate-400">
        No observations for this selection.
      </div>
    );
  }

  return (
    <div className="h-[380px]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
          <XAxis
            dataKey="label"
            axisLine={false}
            tickLine={false}
            interval={0}
            angle={-45}
            textAnchor="end"
            height={60}
            tick={{ fill: "#94a3b8", fontWeight: 600, fontSize: 10 }}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            domain={fixedScale ? [0, 100] : [0, (dataMax: number) => Math.min(100, Math.max(5, Math.ceil((dataMax * 1.25) / 5) * 5))]}
            tickFormatter={(v: number) => `${v}%`}
            tick={{ fill: "#94a3b8" }}
          />
          <Tooltip cursor={{ fill: "#f8fafc" }} content={<RowTooltip />} />
          <Bar dataKey="percentage" radius={[10, 10, 0, 0]} onClick={(bar) => {
              // Use the clicked bar's own row. The index Recharts passes counts only drawn
              // bars, so empty (0%) rows before the click would shift it to the wrong label.
              const row = bar.payload as StatRow | undefined;
              if (row) onSelect(row.label);
            }}>
            {rows.map((row) => {
              const isSelected = row.label === selectedLabel;
              const isTop = maxPct !== null && row.total >= LOW_SAMPLE && row.percentage === maxPct && maxPct > 0;
              const fill = isSelected ? "#0f172a" : isTop ? accent : "#cbd5e1";
              return (
                <Cell
                  key={row.label}
                  fill={fill}
                  fillOpacity={row.total < LOW_SAMPLE ? 0.45 : 1}
                  className="cursor-pointer transition-opacity hover:opacity-80"
                />
              );
            })}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
