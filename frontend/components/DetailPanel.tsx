import { Calendar, Database, TrendingUp } from "lucide-react";
import type { ModuleKey, Pivot, StatRow, Trend } from "@/lib/types";
import { LOW_SAMPLE } from "./StatChart";

interface Props {
  row: StatRow | null;
  module: ModuleKey;
  trend: Trend;
  pivot: Pivot;
}

function sentence(row: StatRow, module: ModuleKey, trend: Trend, pivot: Pivot): string {
  const side = pivot === "low" ? "low" : "high";
  if (module === "daily_sweep") {
    return `Of ${row.total} ${trend} ${row.label}s in the sample, ${row.count} (${row.percentage}%) traded ${
      pivot === "low" ? "below" : "above"
    } the previous day's ${side}.`;
  }
  if (module === "block_12h") {
    return `Of ${row.total} ${trend} ${row.label} NY blocks, ${row.count} (${row.percentage}%) traded ${
      pivot === "low" ? "below" : "above"
    } the previous 12H block's ${side}.`;
  }
  return `On ${row.count} of ${row.total} ${trend} days (${row.percentage}%), the day's ${side} formed in the ${row.label} NY hour.`;
}

export default function DetailPanel({ row, module, trend, pivot }: Props) {
  const tone = trend === "bullish" ? "bg-blue-600" : "bg-red-600";
  const toneText = trend === "bullish" ? "text-blue-600" : "text-red-600";

  return (
    <>
      <div className="overflow-hidden rounded-[32px] border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between bg-slate-900 p-6 text-white">
          <div>
            <p className="mb-1 text-[10px] font-bold uppercase tracking-widest text-blue-400">Data inspector</p>
            <h4 className="text-lg font-bold">Matching dates</h4>
          </div>
          <Database size={20} className="text-slate-600" />
        </div>
        <div className="max-h-[250px] overflow-y-auto p-6">
          {row ? (
            <div className="space-y-2">
              <div className="mb-2 flex items-center justify-between rounded-xl border border-blue-100 bg-blue-50 p-3">
                <span className="text-sm font-black text-blue-700">{row.label}</span>
                <span className="rounded-full bg-blue-600 px-2 py-0.5 text-xs font-bold text-white">{row.count}×</span>
              </div>
              {row.dates.length === 0 && <p className="py-6 text-center text-xs italic text-slate-400">No matching dates.</p>}
              {row.dates.map((date) => (
                <div key={date} className="flex items-center justify-between rounded-xl border border-slate-50 bg-slate-50/50 p-3">
                  <span className="font-mono text-xs font-semibold text-slate-600">{date}</span>
                  <Calendar size={12} className="text-slate-300" />
                </div>
              ))}
            </div>
          ) : (
            <p className="py-12 text-center text-xs italic text-slate-400">Click a bar to list the dates behind it.</p>
          )}
        </div>
      </div>

      <div className="overflow-hidden rounded-[32px] border border-slate-200 bg-white shadow-sm">
        <div className={`flex items-center justify-between p-6 text-white ${tone}`}>
          <div>
            <p className="mb-1 text-[10px] font-bold uppercase tracking-widest text-white/70">Sample statistics</p>
            <h4 className="text-lg font-bold">Frequency &amp; uncertainty</h4>
          </div>
          <TrendingUp size={20} className="text-white/70" />
        </div>
        <div className="p-6">
          {row ? (
            <div className="space-y-4">
              <div className="flex items-end justify-between">
                <span className="text-[10px] font-black uppercase tracking-wider text-slate-400">Observed frequency</span>
                <span className={`text-3xl font-black ${toneText}`}>{row.percentage}%</span>
              </div>
              <div className="h-3 overflow-hidden rounded-full bg-slate-100">
                <div className={`h-full rounded-full ${tone}`} style={{ width: `${row.percentage}%` }} />
              </div>
              {row.ci_low !== null && row.ci_high !== null && (
                <p className="text-center text-xs text-slate-500">
                  95% interval: <span className="font-bold">{row.ci_low}% – {row.ci_high}%</span>
                </p>
              )}
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-center">
                  <p className="text-[9px] font-bold uppercase text-slate-400">Occurrences</p>
                  <p className="text-xl font-black text-slate-800">{row.count}</p>
                </div>
                <div className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-center">
                  <p className="text-[9px] font-bold uppercase text-slate-400">Sample size (n)</p>
                  <p className="text-xl font-black text-slate-800">{row.total}</p>
                </div>
              </div>
              <p className="text-center text-[11px] italic text-slate-500">{sentence(row, module, trend, pivot)}</p>
              {row.total < LOW_SAMPLE && (
                <p className="rounded-xl bg-amber-50 p-3 text-center text-xs font-semibold text-amber-700">
                  Fewer than {LOW_SAMPLE} observations: treat this number as noise.
                </p>
              )}
            </div>
          ) : (
            <p className="py-12 text-center text-xs text-slate-400">Select a bar to see its sample size and interval.</p>
          )}
        </div>
      </div>
    </>
  );
}
