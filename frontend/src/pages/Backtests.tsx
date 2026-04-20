import { useState } from "react";
import { api, type BacktestResult } from "../api/client";
import { useAsync } from "../hooks/useAsync";

export default function Backtests() {
  const [symbol, setSymbol] = useState("AAPL");
  const { data, error, loading, setData } = useAsync<BacktestResult[]>(() => api.backtests(), []);

  async function run() {
    await api.runBacktest(symbol.toUpperCase());
    setData(await api.backtests());
  }

  return (
    <section>
      <p className="eyebrow">Rule validation</p>
      <h2>Backtests</h2>
      <div className="inline-form">
        <input value={symbol} onChange={(event) => setSymbol(event.target.value)} />
        <button onClick={run} type="button">Run backtest</button>
      </div>
      {loading && <p>Loading backtests...</p>}
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>Symbol</th><th>Return</th><th>Win rate</th><th>Max DD</th><th>Trades</th><th>Avg days</th></tr></thead>
        <tbody>
          {(data ?? []).map((row) => (
            <tr key={row.run_id}>
              <td>{row.symbol}</td>
              <td>{pct(row.total_return)}</td>
              <td>{pct(row.win_rate)}</td>
              <td>{pct(row.max_drawdown)}</td>
              <td>{row.trade_count}</td>
              <td>{row.average_trade_duration?.toFixed(1) ?? "n/a"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function pct(value?: number | null) {
  return value === null || value === undefined ? "n/a" : `${(value * 100).toFixed(1)}%`;
}
