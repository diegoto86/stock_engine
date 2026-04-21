import { useState } from "react";
import { api, type Opportunity, type UniverseSummary } from "../api/client";
import { useAsync } from "../hooks/useAsync";

export default function Dashboard() {
  const { data, error, loading, setData } = useAsync<Opportunity[]>(() => api.opportunities(), []);
  const { data: universe, error: universeError, setData: setUniverse } = useAsync<UniverseSummary>(() => api.universe(), []);
  const [jobStatus, setJobStatus] = useState<string | null>(null);
  const [jobError, setJobError] = useState<string | null>(null);
  const [runningAction, setRunningAction] = useState<"daily" | "setup" | "outcomes" | null>(null);

  async function runDaily() {
    setRunningAction("daily");
    setJobError(null);
    setJobStatus("Running daily update. This can take a minute while market data, fundamentals, news, scoring, and the report refresh.");
    try {
      const result = await api.runDaily();
      const updated = await api.opportunities();
      const updatedUniverse = await api.universe();
      setData(updated);
      setUniverse(updatedUniverse);
      setJobStatus(`${result.message}. Report ${result.report_id ?? "not generated"}. Scored ${updatedUniverse.funnel.with_scores} of ${updatedUniverse.funnel.universe} active symbols.`);
    } catch (err) {
      setJobError(err instanceof Error ? err.message : "Daily update failed");
      setJobStatus(null);
    } finally {
      setRunningAction(null);
    }
  }

  async function seedAndRefresh() {
    setRunningAction("setup");
    setJobError(null);
    setJobStatus("Seeding universe and refreshing initial market data.");
    try {
      await api.seedUniverse();
      await api.refreshMarketData();
      setUniverse(await api.universe());
      setRunningAction(null);
      await runDaily();
    } catch (err) {
      setJobError(err instanceof Error ? err.message : "Seed and refresh failed");
      setJobStatus(null);
      setRunningAction(null);
    }
  }

  async function refreshOutcomes() {
    setRunningAction("outcomes");
    setJobError(null);
    setJobStatus("Refreshing forward outcome tracking.");
    try {
      const result = await api.refreshOutcomes();
      setJobStatus(`Outcome refresh complete. Upserted ${result.upserted}; pending ${result.pending}.`);
    } catch (err) {
      setJobError(err instanceof Error ? err.message : "Outcome refresh failed");
      setJobStatus(null);
    } finally {
      setRunningAction(null);
    }
  }

  const top = data?.slice(0, 10) ?? [];
  const isRunning = runningAction !== null;

  return (
    <section>
      <div className="dashboard-heading">
        <div>
          <p className="eyebrow">Daily scan</p>
          <h2>Research dashboard</h2>
        </div>
        <article className="latest-analysis">
          <span>Latest analysis</span>
          <strong>{top[0]?.score.snapshot_date ?? "None"}</strong>
        </article>
      </div>
      <article className="daily-update">
        <span>Daily update</span>
        <strong>Refresh tomorrow's suggestions</strong>
        <p>
          Run this once per market day after new prices are available. It refreshes yfinance data,
          Finnhub news, scores, and the daily report.
        </p>
        <div className="actions">
          <button disabled={isRunning} onClick={runDaily} type="button">
            {runningAction === "daily" ? "Running daily job..." : "Run daily job"}
          </button>
          <button disabled={isRunning} onClick={refreshOutcomes} type="button">
            {runningAction === "outcomes" ? "Refreshing outcomes..." : "Refresh outcomes"}
          </button>
          <button disabled={isRunning} onClick={seedAndRefresh} type="button">
            {runningAction === "setup" ? "Preparing data..." : "Seed, refresh, run daily"}
          </button>
        </div>
        {jobStatus && <p className="success">{jobStatus}</p>}
        {jobError && <p className="error">{jobError}</p>}
      </article>
      {universeError && <p className="error">{universeError}</p>}
      {universe && <UniverseFunnel universe={universe} />}
      {loading && <p>Loading opportunities...</p>}
      {error && <p className="error">{error}</p>}
      <OpportunityTable items={top} />
    </section>
  );
}

function OpportunityTable({ items }: { items: Opportunity[] }) {
  if (!items.length) return <p>No scores yet. Seed the universe and run the daily job.</p>;
  return (
    <table className="compact-opportunity-table">
      <thead>
        <tr>
          <th>Symbol</th>
          <th>Score</th>
          <th>Fund.</th>
          <th>Tech.</th>
          <th>Ctx.</th>
          <th>Entry</th>
          <th>Target</th>
          <th>Action</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.ticker.symbol}>
            <td>
              <span className="ticker-symbol" title={item.ticker.name ?? item.ticker.symbol}>
                {item.ticker.symbol}
              </span>
            </td>
            <td>{item.score.composite_score.toFixed(1)}</td>
            <td>{item.score.fundamental_score.toFixed(1)}</td>
            <td>{item.score.technical_score.toFixed(1)}</td>
            <td>{item.score.context_score.toFixed(1)}</td>
            <td>
              <RangeCell
                high={item.trade_plan?.entry_high}
                low={item.trade_plan?.entry_low}
                title={item.trade_plan?.basis}
              />
            </td>
            <td>
              <RangeCell
                high={item.trade_plan?.exit_high}
                low={item.trade_plan?.exit_low}
                title={item.trade_plan?.basis ?? "Suggested target range"}
              />
            </td>
            <td>{item.score.action_label}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function RangeCell({ low, high, title }: { low?: number; high?: number; title?: string }) {
  if (low == null || high == null) return <span className="muted">-</span>;
  return (
    <span className="price-range" title={title}>
      {formatPrice(low)}-{formatPrice(high)}
    </span>
  );
}

function formatPrice(value: number) {
  return value >= 100 ? value.toFixed(0) : value.toFixed(2);
}

function UniverseFunnel({ universe }: { universe: UniverseSummary }) {
  const phases = [
    ["Universe", universe.funnel.universe],
    ["Price data", universe.funnel.with_price_data],
    ["Fundamentals", universe.funnel.with_fundamentals],
    ["Technicals", universe.funnel.with_technicals],
    ["News", universe.funnel.with_news],
    ["Scores", universe.funnel.with_scores],
    ["Quality OK", universe.funnel.data_quality_acceptable],
  ];

  return (
    <article className="funnel-panel">
      <div className="funnel-heading">
        <span>Universe funnel</span>
        <strong>{universe.total_active} active</strong>
      </div>
      <div className="funnel-grid">
        {phases.map(([label, value]) => (
          <div key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <details>
        <summary>Show current universe symbols</summary>
        <p className="symbol-list">
          {universe.symbols.map((item) => `${item.symbol} (${item.universe})`).join(", ")}
        </p>
      </details>
    </article>
  );
}
