import { api, type AppSettings } from "../api/client";
import { useAsync } from "../hooks/useAsync";

export default function Settings() {
  const { data, error, loading } = useAsync<AppSettings>(() => api.settings(), []);

  return (
    <section>
      <p className="eyebrow">Configuration</p>
      <h2>Settings</h2>
      {loading && <p>Loading settings...</p>}
      {error && <p className="error">{error}</p>}
      {data && (
        <table>
          <tbody>
            <tr><th>Environment</th><td>{data.environment}</td></tr>
            <tr><th>API prefix</th><td>{data.api_prefix}</td></tr>
            <tr><th>Database URL</th><td>{data.database_url_configured ? "configured" : "missing"}</td></tr>
            <tr><th>Finnhub</th><td>{data.finnhub_configured ? "configured" : "not configured"}</td></tr>
            <tr><th>SMTP</th><td>{data.smtp_configured ? "configured" : "preview only"}</td></tr>
            <tr><th>Data directory</th><td>{data.data_dir}</td></tr>
          </tbody>
        </table>
      )}
    </section>
  );
}
