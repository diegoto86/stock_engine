import { useState } from "react";
import { api, type StockDetail as StockDetailType } from "../api/client";
import { useAsync } from "../hooks/useAsync";

export default function StockDetail() {
  const [symbol, setSymbol] = useState("AAPL");
  const [query, setQuery] = useState("AAPL");
  const { data, error, loading } = useAsync<StockDetailType>(() => api.stock(query), [query]);

  return (
    <section>
      <p className="eyebrow">Single name research</p>
      <h2>Stock Detail</h2>
      <form className="inline-form" onSubmit={(event) => { event.preventDefault(); setQuery(symbol.toUpperCase()); }}>
        <input value={symbol} onChange={(event) => setSymbol(event.target.value)} />
        <button type="submit">Load</button>
      </form>
      {loading && <p>Loading stock detail...</p>}
      {error && <p className="error">{error}</p>}
      {data?.latest_score && (
        <div className="metric-grid">
          <article><span>Composite</span><strong>{data.latest_score.composite_score.toFixed(1)}</strong></article>
          <article><span>Action</span><strong>{data.latest_score.action_label}</strong></article>
          <article><span>As of</span><strong>{data.latest_score.snapshot_date}</strong></article>
        </div>
      )}
      {data?.latest_technical && <pre>{JSON.stringify(data.latest_technical, null, 2)}</pre>}
      {data?.latest_score?.reasons?.length ? <ul>{data.latest_score.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul> : null}
    </section>
  );
}
