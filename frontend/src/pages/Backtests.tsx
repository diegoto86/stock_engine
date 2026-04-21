import { useState } from "react";
import { api, type BacktestResult } from "../api/client";
import { useAsync } from "../hooks/useAsync";

export default function Backtests() {
  const [symbol, setSymbol] = useState("AAPL");
  const [status, setStatus] = useState<string | null>(null);
  const { data, error, loading, setData } = useAsync<BacktestResult[]>(() => api.backtests(), []);
  const rows = dedupeBacktests(data ?? []);

  async function run() {
    setStatus("Running default backtest...");
    const result = await api.runBacktest(symbol);
    setData(isBacktestResult(result) ? [result] : []);
    setStatus(isBacktestResult(result) ? `${historyLabel(result)} backtest complete.` : insufficientDataStatus(result));
  }

  async function compare() {
    setStatus("Running comparison...");
    const result = await api.compareBacktests(symbol);
    setData(result.items);
    setStatus(`Compared ${result.compared} symbols.`);
  }

  async function runLongHistory() {
    setStatus("Refreshing 10y history and running backtest...");
    const result = await api.runBacktest(symbol, "10y");
    setData(isBacktestResult(result) ? [result] : []);
    setStatus("10y backtest complete.");
  }

  async function compareLongHistory() {
    setStatus("Refreshing 10y history and running comparison...");
    const result = await api.compareBacktests(symbol, "10y");
    setData(result.items);
    setStatus(`Compared ${result.compared} symbols with 10y history refresh.`);
  }

  async function compareTopTenLongHistory() {
    setStatus("Loading top 10 opportunities and running 10y comparison...");
    const opportunities = await api.opportunities(10);
    const symbols = opportunities.map((item) => item.ticker.symbol).join(",");
    if (!symbols) {
      setData([]);
      setStatus("No scored opportunities available for top 10 backtest.");
      return;
    }
    setSymbol(symbols);
    const result = await api.compareBacktests(symbols, "10y");
    setData(result.items);
    setStatus(`Compared top ${result.compared} dashboard symbols with 10y history refresh.`);
  }

  function clearResults() {
    setData([]);
    setStatus(null);
  }

  return (
    <section>
      <p className="eyebrow">Rule validation</p>
      <h2>Backtests</h2>
      <div className="inline-form">
        <input value={symbol} onChange={(event) => setSymbol(event.target.value)} />
        <button onClick={run} type="button">Run backtest</button>
        <button onClick={compare} type="button">Compare symbols</button>
        <button onClick={runLongHistory} type="button">Run 10y</button>
        <button onClick={compareLongHistory} type="button">Compare 10y</button>
        <button onClick={compareTopTenLongHistory} type="button">Backtest top 10 10y</button>
        <button onClick={clearResults} type="button">Clear results</button>
      </div>
      {status && <p className="success">{status}</p>}
      {loading && <p>Loading backtests...</p>}
      {error && <p className="error">{error}</p>}
      <table className="compact-opportunity-table backtest-table">
        <thead>
          <tr>
            <th>Symbol</th>
            <th>Strategy</th>
            <th>Window</th>
            <th>Return</th>
            <th>Ann.</th>
            <th>Buy-hold</th>
            <th>Alpha</th>
            <th>Win</th>
            <th>Max DD</th>
            <th>PF</th>
            <th>Exp.</th>
            <th>Sharpe</th>
            <th>Trades</th>
            <th>Sample</th>
            <th>Exposure</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.run_id}>
              <td>{row.symbol}</td>
              <td>{row.strategy_name}</td>
              <td>{historyLabel(row)}</td>
              <td>{pct(row.total_return)}</td>
              <td>{pct(metric(row, "annualized_return"))}</td>
              <td>{pct(metric(row, "buy_hold_return"))}</td>
              <td>{pct(metric(row, "benchmark_delta"))}</td>
              <td>{pct(row.win_rate)}</td>
              <td>{pct(row.max_drawdown)}</td>
              <td>{ratio(metric(row, "profit_factor"))}</td>
              <td>{pct(metric(row, "expectancy"))}</td>
              <td>{ratio(metric(row, "sharpe"))}</td>
              <td>{row.trade_count}</td>
              <td title={sampleTitle(row)}>{sampleLabel(row)}</td>
              <td>{pct(metric(row, "exposure_pct"))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

type BacktestStatus = { status: string; symbol: string; history_period?: string; bar_count?: number };

function isBacktestResult(value: BacktestResult | BacktestStatus): value is BacktestResult {
  return "run_id" in value;
}

function insufficientDataStatus(value: BacktestStatus) {
  const window = value.history_period ? ` for ${value.history_period}` : "";
  const bars = typeof value.bar_count === "number" ? ` (${value.bar_count} bars)` : "";
  return `${value.symbol} has insufficient data${window}${bars}.`;
}

function dedupeBacktests(rows: BacktestResult[]) {
  const latest = new Map<string, BacktestResult>();
  for (const row of rows) {
    const key = `${row.symbol ?? ""}:${row.strategy_name}`;
    if (!latest.has(key)) {
      latest.set(key, row);
    }
  }
  return [...latest.values()];
}

function metric(row: BacktestResult, key: string) {
  const value = row.details?.[key];
  return typeof value === "number" ? value : null;
}

function pct(value?: number | null) {
  return value === null || value === undefined ? "n/a" : `${(value * 100).toFixed(1)}%`;
}

function ratio(value?: number | null) {
  return value === null || value === undefined ? "n/a" : value.toFixed(2);
}

function sampleLabel(row: BacktestResult) {
  return typeof row.details?.reliability === "string" ? row.details.reliability.replace("_", " ") : "n/a";
}

function sampleTitle(row: BacktestResult) {
  const years = metric(row, "history_years");
  const bars = metric(row, "bar_count");
  return `${years?.toFixed(1) ?? "n/a"} years, ${bars?.toFixed(0) ?? "n/a"} bars`;
}

function historyLabel(row: BacktestResult) {
  const period = row.details?.history_period;
  if (typeof period === "string") {
    return period;
  }
  const years = metric(row, "history_years");
  return typeof years === "number" ? `${years.toFixed(1)}y` : "n/a";
}
