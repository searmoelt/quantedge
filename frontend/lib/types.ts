export type Trend = "bullish" | "bearish";
export type Pivot = "low" | "high";
export type ModuleKey = "daily_sweep" | "block_12h" | "hourly_pivot";

export interface StatRow {
  label: string;
  count: number;
  total: number;
  percentage: number;
  /** 95% Wilson interval bounds in percent, null when total is 0 */
  ci_low: number | null;
  ci_high: number | null;
  dates: string[];
}

export type TrendPivotTable = Record<Trend, Record<Pivot, StatRow[]>>;

export interface StatsMeta {
  symbol: string;
  is_crypto: boolean;
  timezone: string;
  days_requested: number;
  first_day: string;
  last_day: string;
  first_bar: string;
  last_bar: string;
  hourly_bars: number;
  daily_observations: number;
  block_observations: number;
  generated_at: string;
}

export interface StatsResponse {
  meta: StatsMeta;
  daily_sweep: TrendPivotTable;
  block_12h: TrendPivotTable;
  hourly_pivot: TrendPivotTable;
}
