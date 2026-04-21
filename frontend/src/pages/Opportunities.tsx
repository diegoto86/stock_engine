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
      <table className="compact-opportunity-table opportunities-table">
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
            <th>Reasons</th>
          </tr>
        </thead>
        <tbody>
          {(data ?? []).map((item) => (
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
              <td><ReasonGroups reasons={item.score.reasons} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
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

function ReasonGroups({ reasons }: { reasons: string[] }) {
  const grouped = {
    fundamental: reasons.filter(isFundamentalReason).slice(0, 2),
    technical: reasons.filter(isTechnicalReason).slice(0, 2),
    context: reasons.filter(isContextReason).slice(0, 1),
    quality: reasons.filter((reason) => reason.startsWith("Data quality")).slice(0, 1),
  };

  return (
    <div className="reason-groups">
      {grouped.quality.map((reason) => <ReasonPill key={reason} label="Quality" reason={reason} />)}
      {grouped.fundamental.map((reason) => <ReasonPill key={reason} label="Fund." reason={reason} />)}
      {grouped.technical.map((reason) => <ReasonPill key={reason} label="Tech." reason={reason} />)}
      {grouped.context.map((reason) => <ReasonPill key={reason} label="Context" reason={reason} />)}
    </div>
  );
}

function ReasonPill({ label, reason }: { label: string; reason: string }) {
  return (
    <span className="reason-pill" title={reason}>
      <strong>{label}</strong> {reason}
    </span>
  );
}

function isFundamentalReason(reason: string) {
  return /Revenue|Earnings|Operating margin|Trailing PE|ROE|free cash flow/i.test(reason);
}

function isTechnicalReason(reason: string) {
  return /SMA|RSI|Drawdown|momentum|trend|volatility|relative volume/i.test(reason);
}

function isContextReason(reason: string) {
  return /news|risk|caution|positive|neutral/i.test(reason);
}
