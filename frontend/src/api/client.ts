const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(options?.headers ?? {}) },
    ...options
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || response.statusText);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string }>("/api/v1/health"),
  settings: () => request<AppSettings>("/api/v1/settings"),
  universe: () => request<UniverseSummary>("/api/v1/universe"),
  opportunities: (limit = 500) => request<Opportunity[]>(`/api/v1/opportunities/latest?limit=${limit}`),
  stock: (ticker: string) => request<StockDetail>(`/api/v1/stocks/${ticker}`),
  reports: () => request<Report[]>("/api/v1/reports"),
  latestReport: () => request<Report>("/api/v1/reports/latest"),
  backtests: () => request<BacktestResult[]>("/api/v1/backtests"),
  seedUniverse: () => request<{ seeded: number; universes: string[] }>("/api/v1/universe/seed", { method: "POST" }),
  refreshMarketData: (symbols?: string[]) =>
    request<{ refreshed: number }>("/api/v1/market-data/refresh", {
      method: "POST",
      body: JSON.stringify({ symbols, period: "2y", limit: undefined })
    }),
  runDaily: () => request<{ status: string; message: string; report_id?: number }>("/api/v1/jobs/run-daily", { method: "POST" }),
  runWeekly: () => request<{ status: string; message: string; report_id?: number }>("/api/v1/jobs/run-weekly", { method: "POST" }),
  refreshOutcomes: () => request<{ status: string; upserted: number; pending: number }>("/api/v1/outcomes/refresh?limit=500", { method: "POST" }),
  generateReport: () => request<{ report_id: number; email_status: string; email_preview: string }>("/api/v1/reports/generate", { method: "POST" }),
  runBacktest: (ticker: string, historyPeriod?: string) =>
    request<BacktestResult | { status: string; symbol: string; history_period?: string; bar_count?: number }>(
      `/api/v1/backtests/${encodeURIComponent(ticker)}${historyPeriod ? `?history_period=${encodeURIComponent(historyPeriod)}` : ""}`,
      { method: "POST" }
    ),
  compareBacktests: (symbols?: string, historyPeriod?: string) =>
    request<{ compared: number; items: BacktestResult[] }>(
      `/api/v1/backtests/compare?limit=25${symbols ? `&symbols=${encodeURIComponent(symbols)}` : ""}${historyPeriod ? `&history_period=${encodeURIComponent(historyPeriod)}` : ""}`,
      { method: "POST" }
    )
};

export type Ticker = {
  id: number;
  symbol: string;
  name?: string | null;
  exchange?: string | null;
  region?: string | null;
  universe: string;
  is_active: boolean;
};

export type Score = {
  snapshot_date: string;
  fundamental_score: number;
  technical_score: number;
  context_score: number;
  composite_score: number;
  action_label: string;
  reasons: string[];
};

export type TradePlan = {
  entry_low: number;
  entry_high: number;
  exit_low: number;
  exit_high: number;
  basis: string;
};

export type Opportunity = {
  ticker: Ticker;
  score: Score;
  trade_plan?: TradePlan | null;
};

export type UniverseSymbol = {
  symbol: string;
  name?: string | null;
  region?: string | null;
  universe: string;
};

export type UniverseSummary = {
  total_active: number;
  by_universe: Record<string, number>;
  funnel: {
    universe: number;
    with_price_data: number;
    with_fundamentals: number;
    with_technicals: number;
    with_news: number;
    with_scores: number;
    data_quality_acceptable: number;
  };
  symbols: UniverseSymbol[];
};

export type StockDetail = {
  ticker: Ticker;
  latest_score?: Score | null;
  latest_fundamental?: Record<string, unknown> | null;
  latest_technical?: Record<string, unknown> | null;
  recent_news: Array<Record<string, unknown>>;
  recent_prices: Array<Record<string, unknown>>;
};

export type Report = {
  id: number;
  report_type: string;
  generated_at: string;
  json_path: string;
  html_path: string;
  summary: Record<string, unknown>;
};

export type BacktestResult = {
  run_id: number;
  symbol?: string | null;
  strategy_name: string;
  total_return?: number | null;
  win_rate?: number | null;
  max_drawdown?: number | null;
  trade_count: number;
  average_trade_duration?: number | null;
  details?: {
    annualized_return?: number | null;
    buy_hold_return?: number | null;
    buy_hold_annualized?: number | null;
    benchmark_delta?: number | null;
    profit_factor?: number | null;
    average_win?: number | null;
    average_loss?: number | null;
    expectancy?: number | null;
    sharpe?: number | null;
    sortino?: number | null;
    calmar?: number | null;
    largest_win?: number | null;
    largest_loss?: number | null;
    reliability?: string | null;
    bar_count?: number | null;
    history_period?: string | null;
    history_years?: number | null;
    avg_trade_return_ci?: { low: number; high: number } | null;
    yearly?: Array<{ year: number; return: number; max_drawdown: number }>;
    exposure_pct?: number | null;
    [key: string]: unknown;
  } | null;
};

export type AppSettings = {
  app_name: string;
  environment: string;
  api_prefix: string;
  database_url_configured: boolean;
  finnhub_configured: boolean;
  smtp_configured: boolean;
  data_dir: string;
};
