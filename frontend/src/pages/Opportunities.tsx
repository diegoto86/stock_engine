import { api, type Opportunity } from "../api/client";
import { useAsync } from "../hooks/useAsync";

export default function Opportunities() {
  const { data, error, loading } = useAsync<Opportunity[]>(() => api.opportunities(), []);

  return (
    <section>
      <p className="eyebrow">Candidates</p>
      <h2>Opportunities</h2>
      {loading && <p>Loading ranked opportunities...</p>}
      {error && <p className="error">{error}</p>}
      <table>
        <thead>
          <tr><th>Symbol</th><th>Composite</th><th>Fundamental</th><th>Technical</th><th>Context</th><th>Action</th><th>Reasons</th></tr>
        </thead>
        <tbody>
          {(data ?? []).map((item) => (
            <tr key={item.ticker.symbol}>
              <td>{item.ticker.symbol}</td>
              <td>{item.score.composite_score.toFixed(1)}</td>
              <td>{item.score.fundamental_score.toFixed(1)}</td>
              <td>{item.score.technical_score.toFixed(1)}</td>
              <td>{item.score.context_score.toFixed(1)}</td>
              <td>{item.score.action_label}</td>
              <td>{item.score.reasons.slice(0, 3).join("; ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
