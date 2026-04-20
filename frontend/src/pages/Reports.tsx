import { api, type Report } from "../api/client";
import { useAsync } from "../hooks/useAsync";

export default function Reports() {
  const { data, error, loading, setData } = useAsync<Report[]>(() => api.reports(), []);

  async function generate() {
    await api.generateReport();
    setData(await api.reports());
  }

  return (
    <section>
      <p className="eyebrow">Daily output</p>
      <h2>Reports</h2>
      <button onClick={generate} type="button">Generate report preview</button>
      {loading && <p>Loading reports...</p>}
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>Type</th><th>Generated</th><th>JSON</th><th>HTML</th></tr></thead>
        <tbody>
          {(data ?? []).map((report) => (
            <tr key={report.id}>
              <td>{report.report_type}</td>
              <td>{new Date(report.generated_at).toLocaleString()}</td>
              <td>{report.json_path}</td>
              <td>{report.html_path}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
