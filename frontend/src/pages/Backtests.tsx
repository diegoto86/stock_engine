import { useMemo, useState } from "react";
import { api, type BacktestResult, type Opportunity, type UniverseSummary } from "../api/client";
import { useAsync } from "../hooks/useAsync";

type PipelineRow = {
  opportunity: Opportunity;
  backtest?: BacktestResult;
  finalScore: number;
  decision: FinalDecision;
  gates: PipelineGate[];
};

type FinalDecision =
  | "top_pick"
  | "candidate"
  | "watch"
  | "wait_for_setup"
  | "insufficient_evidence"
  | "blocked_by_news"
  | "reject";

type PipelineGate = {
  label: string;
  pass: boolean;
};

const VALIDATION_COUNT = 100;
const DISPLAY_COUNT = 30;
const BACKTEST_PERIOD = "10y";

export default function Backtests() {
  const [status, setStatus] = useState<string | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [rows, setRows] = useState<PipelineRow[]>([]);
  const [lastUniverse, setLastUniverse] = useState<UniverseSummary | null>(null);
  const [decisionFilter, setDecisionFilter] = useState<FinalDecision | "all">("all");
  const [search, setSearch] = useState("");
  const { data: initialOpportunities } = useAsync<Opportunity[]>(() => api.opportunities(VALIDATION_COUNT), []);
  const { data: savedBacktests } = useAsync<BacktestResult[]>(() => api.backtests(250), []);

  const visibleRows = rows.length
    ? rows
    : mergeRows(initialOpportunities ?? [], latestBacktestsBySymbol(savedBacktests ?? []));
  const filteredRows = useMemo(
    () => filterRows(visibleRows, decisionFilter, search),
    [visibleRows, decisionFilter, search]
  );
  const summary = useMemo(() => summarizeRows(visibleRows), [visibleRows]);

  async function runPipeline() {
    setRunning(true);
    setErrorText(null);
    const started = performance.now();
    setStatus("Running full analysis pipeline across the active universe.");
    try {
      const job = await api.runDaily();
      const universe = await api.universe();
      setLastUniverse(universe);
      setStatus(`Scoring complete. Backtesting top ${VALIDATION_COUNT} candidates over 10 years.`);
      const opportunities = await api.opportunities(VALIDATION_COUNT);
      const symbols = opportunities.map((item) => item.ticker.symbol).join(",");
      const backtests = symbols
        ? await api.compareBacktests(symbols, BACKTEST_PERIOD, { mode: "multi", limit: VALIDATION_COUNT })
        : { items: [] as BacktestResult[], compared: 0 };
      const bySymbol = new Map(backtests.items.map((item) => [item.symbol, item]));
      setRows(rankRows(opportunities.map((opportunity) => ({ opportunity, backtest: bySymbol.get(opportunity.ticker.symbol) }))));
      setStatus(`${job.message}. Ranked ${opportunities.length} candidates after scoring, trade planning, strategy selection, and backtesting in ${elapsedSeconds(started)}s.`);
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Pipeline failed");
      setStatus(null);
    } finally {
      setRunning(false);
    }
  }

  async function refreshCurrentTop() {
    setRunning(true);
    setErrorText(null);
    const started = performance.now();
    setStatus(`Backtesting current top ${VALIDATION_COUNT} scored opportunities over 10 years.`);
    try {
      const opportunities = await api.opportunities(VALIDATION_COUNT);
      const symbols = opportunities.map((item) => item.ticker.symbol).join(",");
      const backtests = await api.compareBacktests(symbols, BACKTEST_PERIOD, { mode: "multi", limit: VALIDATION_COUNT });
      const bySymbol = new Map(backtests.items.map((item) => [item.symbol, item]));
      setRows(rankRows(opportunities.map((opportunity) => ({ opportunity, backtest: bySymbol.get(opportunity.ticker.symbol) }))));
      setStatus(`Ranked current top ${opportunities.length} opportunities with 10y multi-strategy backtests in ${elapsedSeconds(started)}s.`);
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Backtest refresh failed");
      setStatus(null);
    } finally {
      setRunning(false);
    }
  }

  const funnel = useMemo(() => lastUniverse?.funnel, [lastUniverse]);

  return (
    <section className="pipeline-page">
      <p className="eyebrow">Decision screener</p>
      <h2>Top Picks</h2>
      <article className="pipeline-control">
        <span>Universe to final picks</span>
        <strong>Top {DISPLAY_COUNT} decisions from {VALIDATION_COUNT} scored candidates, validated with 10y backtests</strong>
        <div className="inline-form">
          <button disabled={running} onClick={runPipeline} type="button">
            {running ? "Running..." : "Run full pipeline"}
          </button>
          <button disabled={running} onClick={refreshCurrentTop} type="button">
            Backtest current top
          </button>
        </div>
        <div className="screener-summary">
          <article><span>Top picks</span><strong>{summary.topPick}</strong></article>
          <article><span>Candidates</span><strong>{summary.candidate}</strong></article>
          <article><span>Watch</span><strong>{summary.watch}</strong></article>
          <article><span>Avg rank score</span><strong>{summary.avgScore.toFixed(1)}</strong></article>
        </div>
        <div className="screener-filters">
          <input
            aria-label="Search symbol"
            placeholder="Search symbol"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <select
            aria-label="Decision filter"
            value={decisionFilter}
            onChange={(event) => setDecisionFilter(event.target.value as FinalDecision | "all")}
          >
            <option value="all">All decisions</option>
            <option value="top_pick">Top pick</option>
            <option value="candidate">Candidate</option>
            <option value="watch">Watch</option>
            <option value="wait_for_setup">Wait for setup</option>
            <option value="insufficient_evidence">Insufficient evidence</option>
            <option value="blocked_by_news">Blocked by news</option>
            <option value="reject">Reject</option>
          </select>
        </div>
        {funnel && (
          <div className="pipeline-funnel">
            <span>Universe {funnel.universe}</span>
            <span>Prices {funnel.with_price_data}</span>
            <span>Fundamentals {funnel.with_fundamentals}</span>
            <span>Technicals {funnel.with_technicals}</span>
            <span>Scores {funnel.with_scores}</span>
          </div>
        )}
        {status && <p className="success">{status}</p>}
        {errorText && <p className="error">{errorText}</p>}
      </article>
      <div className="table-scroll">
        <PipelineTable rows={filteredRows.slice(0, DISPLAY_COUNT)} />
      </div>
    </section>
  );
}

function PipelineTable({ rows }: { rows: PipelineRow[] }) {
  if (!rows.length) return <p>No scored opportunities yet. Run the full pipeline first.</p>;
  return (
    <table className="compact-opportunity-table pipeline-table">
      <thead>
        <tr>
          <th className="col-rank">Rank</th>
          <th className="col-symbol">Symbol</th>
          <th className="col-score numeric">Rank Score</th>
          <th className="col-decision">Decision</th>
          <th className="col-score numeric">Composite</th>
          <th className="col-score numeric">Fund.</th>
          <th className="col-score numeric">Tech.</th>
          <th className="col-signal">Score Signal</th>
          <th className="col-gates">Gates</th>
          <th className="col-range">Entry</th>
          <th className="col-range">Target</th>
          <th className="col-strategy">Strategy</th>
          <th className="col-regime">Regime</th>
          <th className="col-metric numeric">BT Ret.</th>
          <th className="col-metric numeric">Alpha</th>
          <th className="col-metric numeric">DD</th>
          <th className="col-metric numeric">Win</th>
          <th className="col-small numeric">PF</th>
          <th className="col-small numeric">Sharpe</th>
          <th className="col-small numeric">Trades</th>
          <th className="col-sample">Sample</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row, index) => (
          <tr key={row.opportunity.ticker.symbol}>
            <td className="rank-cell col-rank">{index + 1}</td>
            <td className="sticky-symbol col-symbol">
              <span className="ticker-symbol" title={row.opportunity.ticker.name ?? row.opportunity.ticker.symbol}>
                {row.opportunity.ticker.symbol}
              </span>
            </td>
            <td className="numeric strong-score col-score">{row.finalScore.toFixed(1)}</td>
            <td className="col-decision"><span className={`pill decision-${row.decision}`}>{label(row.decision)}</span></td>
            <td className="numeric col-score">{row.opportunity.score.composite_score.toFixed(1)}</td>
            <td className="numeric col-score">{row.opportunity.score.fundamental_score.toFixed(1)}</td>
            <td className="numeric col-score">{row.opportunity.score.technical_score.toFixed(1)}</td>
            <td className="col-signal"><span className={`pill action-${row.opportunity.score.action_label}`}>{label(row.opportunity.score.action_label)}</span></td>
            <td className="col-gates" title={gateTitle(row)}><span className={`pill gate-pill ${allCoreGatesPass(row) ? "gate-pass" : "gate-fail"}`}>{gateSummary(row)}</span></td>
            <td className="range-col col-range"><RangeCell low={row.opportunity.trade_plan?.entry_low} high={row.opportunity.trade_plan?.entry_high} /></td>
            <td className="range-col col-range"><RangeCell low={row.opportunity.trade_plan?.exit_low} high={row.opportunity.trade_plan?.exit_high} /></td>
            <td className="col-strategy"><span className="pill strategy-pill">{strategyLabel(row.backtest?.strategy_name)}</span></td>
            <td className="col-regime" title={selectionReason(row.backtest)}><span className="pill regime-pill">{regimeLabel(row.backtest)}</span></td>
            <td className={`${numberClass(row.backtest?.total_return)} col-metric`}>{pct(row.backtest?.total_return)}</td>
            <td className={`${numberClass(metric(row.backtest, "benchmark_delta"))} col-metric`}>{pct(metric(row.backtest, "benchmark_delta"))}</td>
            <td className={`${numberClass(row.backtest?.max_drawdown, true)} col-metric`}>{pct(row.backtest?.max_drawdown)}</td>
            <td className="numeric col-metric">{pct(row.backtest?.win_rate)}</td>
            <td className="numeric col-small">{ratio(metric(row.backtest, "profit_factor"))}</td>
            <td className="numeric col-small">{ratio(metric(row.backtest, "sharpe"))}</td>
            <td className="numeric col-small">{row.backtest?.trade_count ?? "n/a"}</td>
            <td className="col-sample"><span className="pill regime-pill">{sampleLabel(row.backtest)}</span></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function rankRows(rows: Array<{ opportunity: Opportunity; backtest?: BacktestResult }>): PipelineRow[] {
  return rows
    .map((row) => {
      const gates = pipelineGates(row.opportunity, row.backtest);
      const decision = finalDecision(row.opportunity, row.backtest, gates);
      return {
        ...row,
        gates,
        decision,
        finalScore: rankScore(row.opportunity, row.backtest, gates, decision),
      };
    })
    .sort((a, b) => decisionPriority(a.decision) - decisionPriority(b.decision) || b.finalScore - a.finalScore);
}

function filterRows(rows: PipelineRow[], decision: FinalDecision | "all", search: string) {
  const normalizedSearch = search.trim().toUpperCase();
  return rows.filter((row) => {
    const matchesDecision = decision === "all" || row.decision === decision;
    const matchesSearch = !normalizedSearch || row.opportunity.ticker.symbol.includes(normalizedSearch);
    return matchesDecision && matchesSearch;
  });
}

function summarizeRows(rows: PipelineRow[]) {
  const avgScore = rows.length ? rows.reduce((total, row) => total + row.finalScore, 0) / rows.length : 0;
  return {
    topPick: rows.filter((row) => row.decision === "top_pick").length,
    candidate: rows.filter((row) => row.decision === "candidate").length,
    watch: rows.filter((row) => row.decision === "watch").length,
    avgScore,
  };
}

function mergeRows(opportunities: Opportunity[], backtestsBySymbol: Map<string, BacktestResult>) {
  return rankRows(
    opportunities.map((opportunity) => ({
      opportunity,
      backtest: backtestsBySymbol.get(opportunity.ticker.symbol),
    }))
  );
}

function latestBacktestsBySymbol(backtests: BacktestResult[]) {
  const latest = new Map<string, BacktestResult>();
  for (const backtest of backtests) {
    if (!backtest.symbol) continue;
    const existing = latest.get(backtest.symbol);
    if (!existing || backtest.run_id > existing.run_id) {
      latest.set(backtest.symbol, backtest);
    }
  }
  return latest;
}

function elapsedSeconds(started: number) {
  return ((performance.now() - started) / 1000).toFixed(1);
}

function rankScore(
  opportunity: Opportunity,
  backtest: BacktestResult | undefined,
  gates: PipelineGate[],
  decision: FinalDecision
) {
  const score = opportunity.score;
  const quality = score.fundamental_score;
  const setup = score.technical_score;
  const strategyReturn = normalizeMetric(backtest?.total_return, -0.50, 2.00);
  const drawdown = normalizeMetric(backtest?.max_drawdown, -0.70, 0, true);
  const profitFactor = normalizeMetric(metric(backtest, "profit_factor"), 0.5, 3.0);
  const sharpe = normalizeMetric(metric(backtest, "sharpe"), -0.5, 1.5);
  const alpha = normalizeMetric(metric(backtest, "benchmark_delta"), -3.0, 0.50);
  const raw =
    quality * 0.30 +
    setup * 0.20 +
    strategyReturn * 0.18 +
    drawdown * 0.12 +
    profitFactor * 0.08 +
    sharpe * 0.07 +
    alpha * 0.05;
  const gatePenalty = gates.filter((gate) => !gate.pass).length * 8;
  const decisionPenalty = decisionPriority(decision) * 3;
  return clamp(raw - gatePenalty - decisionPenalty, 0, 100);
}

function normalizeMetric(value: number | null | undefined, low: number, high: number, lowerIsBetter = false) {
  if (value === null || value === undefined) return 50;
  const normalized = clamp((value - low) / (high - low), 0, 1);
  return (lowerIsBetter ? 1 - normalized : normalized) * 100;
}

function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(max, value));
}

function metric(row: BacktestResult | undefined, key: string) {
  const value = row?.details?.[key];
  return typeof value === "number" ? value : null;
}

function pct(value?: number | null) {
  return value === null || value === undefined ? "n/a" : `${(value * 100).toFixed(1)}%`;
}

function ratio(value?: number | null) {
  return value === null || value === undefined ? "n/a" : value.toFixed(2);
}

function label(value: string) {
  return value.replace(/_/g, " ");
}

function strategyLabel(value?: string) {
  if (!value) return "pending";
  if (value === "trend_compounder_v1") return "trend";
  if (value === "quality_pullback_v2") return "pullback v2";
  if (value === "quality_pullback_v1") return "pullback v1";
  if (value === "mean_reversion_v1") return "reversion";
  return label(value);
}

function regimeLabel(row?: BacktestResult) {
  const regime = row?.details?.regime;
  return typeof regime === "string" ? label(regime) : "n/a";
}

function selectionReason(row?: BacktestResult) {
  const reasoning = row?.details?.strategy_selection_reasoning;
  return Array.isArray(reasoning) ? reasoning.join(" ") : "";
}

function sampleLabel(row?: BacktestResult) {
  const reliability = row?.details?.reliability;
  return typeof reliability === "string" ? label(reliability) : "n/a";
}

function finalDecision(opportunity: Opportunity, backtest: BacktestResult | undefined, gates: PipelineGate[]): FinalDecision {
  const score = opportunity.score;
  const alpha = metric(backtest, "benchmark_delta");
  const drawdown = backtest?.max_drawdown ?? null;
  const trades = backtest?.trade_count ?? 0;
  const reliability = backtest?.details?.reliability;
  if (score.context_score < 35) return "blocked_by_news";
  if (score.fundamental_score < 55) return "reject";
  if (score.technical_score < 55) return "wait_for_setup";
  if (!backtest || trades === 0) return "insufficient_evidence";
  if (trades < 10 || reliability === "low_sample" || reliability === "weak") return "watch";
  if (gates.every((gate) => gate.pass) && score.composite_score >= 80 && drawdown !== null && drawdown > -0.30) {
    return "top_pick";
  }
  if (gates.filter((gate) => gate.pass).length >= 4 && drawdown !== null && drawdown > -0.40) return "candidate";
  if (alpha !== null && alpha > -0.50 && drawdown !== null && drawdown > -0.45) return "watch";
  return "watch";
}

function gateSummary(row: PipelineRow) {
  return `${row.gates.filter((gate) => gate.pass).length}/${row.gates.length}`;
}

function gateTitle(row: PipelineRow) {
  return row.gates.map((gate) => `${gate.label}: ${gate.pass ? "pass" : "fail"}`).join(" | ");
}

function allCoreGatesPass(row: PipelineRow) {
  return row.gates.every((gate) => gate.pass);
}

function pipelineGates(opportunity: Opportunity, backtest?: BacktestResult): PipelineGate[] {
  const score = opportunity.score;
  const alpha = metric(backtest, "benchmark_delta");
  return [
    { label: "data", pass: Boolean(backtest && metric(backtest, "bar_count") !== null && (metric(backtest, "bar_count") ?? 0) >= 756) },
    { label: "fundamental", pass: score.fundamental_score >= 65 },
    { label: "technical", pass: score.technical_score >= 60 },
    { label: "backtest", pass: Boolean(backtest && (backtest.trade_count ?? 0) >= 10 && alpha !== null && alpha > -1.00) },
    { label: "sample", pass: Boolean(backtest?.details?.reliability === "useful" || backtest?.details?.reliability === "strong") },
    { label: "news", pass: score.context_score >= 35 },
  ];
}

function decisionPriority(decision: FinalDecision) {
  const priorities: Record<FinalDecision, number> = {
    top_pick: 0,
    candidate: 1,
    watch: 2,
    wait_for_setup: 3,
    insufficient_evidence: 4,
    blocked_by_news: 5,
    reject: 6,
  };
  return priorities[decision];
}

function numberClass(value?: number | null, negativeIsGood = false) {
  if (value === null || value === undefined) return "numeric muted";
  if (value === 0) return "numeric";
  const positive = negativeIsGood ? value < 0 : value > 0;
  return `numeric ${positive ? "positive-number" : "negative-number"}`;
}

function RangeCell({ low, high }: { low?: number; high?: number }) {
  if (low == null || high == null) return <span className="muted">-</span>;
  return <span className="price-range">{formatPrice(low)}-{formatPrice(high)}</span>;
}

function formatPrice(value: number) {
  return value >= 100 ? value.toFixed(0) : value.toFixed(2);
}
