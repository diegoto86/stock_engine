import { api, type Opportunity } from "../api/client";
import { useAsync } from "../hooks/useAsync";

type DashboardProps = {
  apiStatus: string;
};

export default function Dashboard({ apiStatus }: DashboardProps) {
  const { data, error, loading, setData } = useAsync<Opportunity[]>(() => api.opportunities(), []);

  async function runDaily() {
    await api.runDaily();
    setData(await api.opportunities());
  }

  async function seedAndRefresh() {
    await api.seedUniverse();
    await api.refreshMarketData();
    await runDaily();
  }

  const top = data?.slice(0, 5) ?? [];

  return (
    <section>
      <p className="eyebrow">Daily scan</p>
      <h2>Research dashboard</h2>
      <div className="actions">
        <button onClick={seedAndRefresh} type="button">Seed, refresh, run daily</button>
        <button onClick={runDaily} type="button">Run daily job</button>
      </div>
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
