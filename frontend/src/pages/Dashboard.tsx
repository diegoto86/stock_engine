import { useState } from "react";
import { api, type Opportunity } from "../api/client";
import { useAsync } from "../hooks/useAsync";

type DashboardProps = {
  apiStatus: string;
};

export default function Dashboard({ apiStatus }: DashboardProps) {
  const { data, error, loading, setData } = useAsync<Opportunity[]>(() => api.opportunities(), []);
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
      setData(updated);
      setJobStatus(`${result.message}. Report ${result.report_id ?? "not generated"}. Loaded ${updated.length} opportunities.`);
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

  const top = data?.slice(0, 5) ?? [];
  const isRunning = runningAction !== null;

  return (
    <section>
      <p className="eyebrow">Daily scan</p>
      <h2>Research dashboard</h2>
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
      <div className="metric-grid">
        <article><span>API status</span><strong>{apiStatus}</strong></article>
        <article><span>Opportunity candidates</span><strong>{data?.length ?? 0}</strong></article>
        <article><span>Latest analysis</span><strong>{top[0]?.score.snapshot_date ?? "None"}</strong></article>
      </div>
      {loading && <p>Loading opportunities...</p>}
      {error && <p className="error">{error}</p>}
      <OpportunityTable items={top} />
    </section>
  );
}

function OpportunityTable({ items }: { items: Opportunity[] }) {
  if (!items.length) return <p>No scores yet. Seed the universe and run the daily job.</p>;
  return (
    <table>
      <thead><tr><th>Symbol</th><th>Composite</th><th>Fund.</th><th>Tech.</th><th>Context</th><th>Action</th></tr></thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.ticker.symbol}>
            <td>{item.ticker.symbol}</td>
            <td>{item.score.composite_score.toFixed(1)}</td>
            <td>{item.score.fundamental_score.toFixed(1)}</td>
            <td>{item.score.technical_score.toFixed(1)}</td>
            <td>{item.score.context_score.toFixed(1)}</td>
            <td>{item.score.action_label}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
