"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { BarChart3, Calendar, Clock, Info, Layers, TrendingDown, TrendingUp } from "lucide-react";
import StatChart from "@/components/StatChart";
import DetailPanel from "@/components/DetailPanel";
import { fetchStats } from "@/lib/api";
import type { ModuleKey, Pivot, StatsResponse, Trend } from "@/lib/types";

const ASSETS = [
  { id: "BTC-USD", name: "Bitcoin" },
  { id: "ETH-USD", name: "Ethereum" },
  { id: "NQ=F", name: "Nasdaq 100 futures" },
  { id: "ES=F", name: "S&P 500 futures" },
  { id: "GC=F", name: "Gold futures" },
  { id: "EURUSD=X", name: "EUR/USD" },
];

const LOOKBACKS = [
  { days: 90, label: "3 months" },
  { days: 180, label: "6 months" },
  { days: 365, label: "1 year" },
  { days: 700, label: "~2 years" },
];

interface ModuleConfig {
  title: string;
  icon: ReactNode;
  pivotLabels: Record<Pivot, string>;
  chartTitle: string;
  explanation: (pivot: Pivot, trend: Trend) => string;
}

const MODULES: Record<ModuleKey, ModuleConfig> = {
  daily_sweep: {
    title: "Daily sweep",
    icon: <Calendar size={16} />,
    pivotLabels: { low: "Previous day low swept", high: "Previous day high swept" },
    chartTitle: "Previous-day sweep frequency by weekday",
    explanation: (pivot, trend) =>
      `For each New York calendar day: did price trade ${
        pivot === "low" ? "below the previous day's low" : "above the previous day's high"
      }? Shown as the share of ${trend} days, per weekday.`,
  },
  block_12h: {
    title: "12H block sweep",
    icon: <Layers size={16} />,
    pivotLabels: { low: "Previous 12H low swept", high: "Previous 12H high swept" },
    chartTitle: "Previous 12H block sweep frequency",
    explanation: (pivot, trend) =>
      `Each day is split into a 00:00-11:59 and a 12:00-23:59 New York block. Among ${trend} blocks, how often did a block trade ${
        pivot === "low" ? "below the previous block's low" : "above the previous block's high"
      }?`,
  },
  hourly_pivot: {
    title: "Hourly pivot",
    icon: <Clock size={16} />,
    pivotLabels: { low: "Low of the day", high: "High of the day" },
    chartTitle: "Which New York hour forms the day's extreme?",
    explanation: (pivot, trend) =>
      `Among ${trend} days, in which New York hour did the day's ${pivot} form? Shown as the share of those days.`,
  },
};

/** Appears when a request takes long, e.g. while the free-tier backend wakes up from sleep. */
function SlowStartHint() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const id = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(id);
  }, []);
  if (!slow) return null;
  return (
    <p className="mt-4 max-w-sm text-center text-xs font-medium text-slate-400">
      The demo server runs on a free plan and goes to sleep when idle. The first request can take up to a minute to
      wake it up. After that, results load quickly.
    </p>
  );
}

interface Result {
  key: string;
  data?: StatsResponse;
  error?: string;
}

export default function Page() {
  const [symbol, setSymbol] = useState(ASSETS[0].id);
  const [days, setDays] = useState(365);
  const [module, setModule] = useState<ModuleKey>("daily_sweep");
  const [trend, setTrend] = useState<Trend>("bullish");
  const [pivot, setPivot] = useState<Pivot>("low");
  const [retry, setRetry] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const [selected, setSelected] = useState<{ ctx: string; label: string } | null>(null);

  const requestKey = `${symbol}|${days}|${retry}`;

  useEffect(() => {
    const controller = new AbortController();
    fetchStats(symbol, days, controller.signal)
      .then((data) => setResult({ key: requestKey, data }))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setResult({ key: requestKey, error: err instanceof Error ? err.message : "Unknown error" });
      });
    return () => controller.abort();
  }, [symbol, days, requestKey]);

  const loading = result?.key !== requestKey;
  const data = !loading ? result?.data : undefined;
  const error = !loading ? result?.error : undefined;

  const rows = useMemo(() => data?.[module][trend][pivot] ?? [], [data, module, trend, pivot]);
  const ctx = `${requestKey}|${module}|${trend}|${pivot}`;
  const selectedRow = selected?.ctx === ctx ? (rows.find((r) => r.label === selected.label) ?? null) : null;
  const config = MODULES[module];

  const toggle = (active: boolean, activeClass: string) =>
    `flex flex-1 items-center justify-center gap-2 rounded-xl py-3 text-xs font-bold transition-all ${
      active ? activeClass : "text-slate-400 hover:bg-slate-50"
    }`;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-50 border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-20 w-full max-w-7xl items-center justify-between gap-4 px-6">
          <div>
            <h1 className="text-xl font-black tracking-tighter text-slate-800">
              Quant<span className="italic text-blue-600">Edge</span>
            </h1>
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">
              Liquidity sweep statistics · New York time
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <label className="text-xs font-semibold text-slate-500">
              <span className="sr-only">Asset</span>
              <select
                value={symbol}
                onChange={(e) => setSymbol(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700"
              >
                {ASSETS.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name} ({a.id})
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs font-semibold text-slate-500">
              <span className="sr-only">Lookback</span>
              <select
                value={days}
                onChange={(e) => setDays(Number(e.target.value))}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700"
              >
                {LOOKBACKS.map((l) => (
                  <option key={l.days} value={l.days}>
                    Last {l.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
      </header>

      <div className="mx-auto mt-6 max-w-7xl px-6">
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <Info size={18} className="mt-0.5 shrink-0" />
          <p>
            <span className="font-bold">Descriptive statistics, not a forecast or trading advice.</span>{" "}
            Numbers describe what happened in the sample. A &ldquo;day&rdquo; is a New York calendar day, not an exchange session, and
            small samples are noisy, so every bar comes with its sample size and a 95% interval.
          </p>
        </div>
        {data && (
          <p className="mt-3 text-xs text-slate-500">
            {data.meta.symbol} · {data.meta.first_day} to {data.meta.last_day} ·{" "}
            {data.meta.daily_observations} daily and {data.meta.block_observations} 12H observations ·{" "}
            {data.meta.is_crypto ? "7 days a week" : "weekends excluded"}
          </p>
        )}
      </div>

      <main className="mx-auto grid max-w-7xl grid-cols-12 gap-10 px-6 py-6">
        <div className="col-span-12 space-y-6 lg:col-span-8">
          <div className="grid grid-cols-3 gap-4">
            {(Object.keys(MODULES) as ModuleKey[]).map((key) => (
              <button
                key={key}
                onClick={() => setModule(key)}
                className={`flex flex-col items-center gap-1 rounded-2xl border p-4 text-xs font-black uppercase tracking-wider transition-all ${
                  module === key ? "bg-slate-900 text-white shadow-lg" : "bg-white text-slate-500 hover:bg-slate-50"
                }`}
              >
                <span className={module === key ? "text-blue-400" : "text-slate-300"}>{MODULES[key].icon}</span>
                {MODULES[key].title}
              </button>
            ))}
          </div>

          <div className="flex flex-col gap-4 md:flex-row">
            <div className="flex flex-1 rounded-2xl border border-slate-200 bg-white p-2">
              <button onClick={() => setTrend("bullish")} className={toggle(trend === "bullish", "bg-blue-600 text-white shadow-lg")}>
                <TrendingUp size={15} /> Bullish
              </button>
              <button onClick={() => setTrend("bearish")} className={toggle(trend === "bearish", "bg-red-600 text-white shadow-lg")}>
                <TrendingDown size={15} /> Bearish
              </button>
            </div>
            <div className="flex flex-1 rounded-2xl border border-slate-200 bg-white p-2">
              <button onClick={() => setPivot("low")} className={toggle(pivot === "low", "bg-slate-800 text-white")}>
                {config.pivotLabels.low}
              </button>
              <button onClick={() => setPivot("high")} className={toggle(pivot === "high", "bg-slate-800 text-white")}>
                {config.pivotLabels.high}
              </button>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-600">
            {config.explanation(pivot, trend)}
          </div>

          <div className="rounded-[32px] border border-slate-200 bg-white p-8 shadow-sm">
            <h3 className="mb-2 flex items-center gap-2 text-xl font-bold text-slate-800">
              <BarChart3 className="text-blue-600" size={24} />
              {config.chartTitle}
            </h3>
            <p className="mb-8 text-xs font-medium uppercase tracking-widest text-slate-400">
              {trend} · {config.pivotLabels[pivot]} · faded bars have fewer than 10 observations
            </p>

            {loading && (
              <div className="flex h-[380px] flex-col items-center justify-center">
                <div className="mb-4 h-12 w-12 animate-spin rounded-full border-4 border-blue-600 border-t-transparent" />
                <p className="animate-pulse text-sm font-bold text-slate-500">Loading market data…</p>
                <SlowStartHint />
              </div>
            )}
            {error && (
              <div className="flex h-[380px] flex-col items-center justify-center gap-4 text-center">
                <p className="max-w-md text-sm font-semibold text-red-600">{error}</p>
                <button
                  onClick={() => setRetry((n) => n + 1)}
                  className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-bold text-white hover:bg-slate-700"
                >
                  Try again
                </button>
              </div>
            )}
            {data && (
              <StatChart
                rows={rows}
                trend={trend}
                fixedScale={module !== "hourly_pivot"}
                selectedLabel={selectedRow?.label ?? null}
                onSelect={(label) => setSelected({ ctx, label })}
              />
            )}
          </div>
        </div>

        <div className="col-span-12 space-y-6 lg:col-span-4">
          <DetailPanel row={selectedRow} module={module} trend={trend} pivot={pivot} />
        </div>
      </main>
    </div>
  );
}
