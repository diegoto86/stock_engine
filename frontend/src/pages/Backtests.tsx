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

type PipelineProgress = {
  label: string;
  detail: string;
  value: number;
  indeterminate?: boolean;
};

type BacktestFilter = "with_backtest" | "all" | "missing_backtest";

const VALIDATION_COUNT = 100;
const BACKTEST_PERIOD = "10y";

export default function Backtests() {
  const [status, setStatus] = useState<string | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<PipelineProgress | null>(null);
  const [rows, setRows] = useState<PipelineRow[]>([]);
  const [lastUniverse, setLastUniverse] = useState<UniverseSummary | null>(null);
  const [decisionFilter, setDecisionFilter] = useState<FinalDecision | "all">("all");
  const [backtestFilter, setBacktestFilter] = useState<BacktestFilter>("all");
  const [search, setSearch] = useState("");
  const { data: initialOpportunities } = useAsync<Opportunity[]>(() => api.opportunities(VALIDATION_COUNT), []);
  const { data: savedBacktests } = useAsync<BacktestResult[]>(() => api.backtests(250), []);

  const visibleRows = rows.length
    ? rows
    : mergeRows(initialOpportunities ?? [], latestBacktestsBySymbol(savedBacktests ?? []));
  const filteredRows = useMemo(
    () => filterRows(visibleRows, decisionFilter, backtestFilter, search),
    [visibleRows, decisionFilter, backtestFilter, search]
  );
  const summary = useMemo(() => summarizeRows(visibleRows), [visibleRows]);

  async function prepareTopCandidates() {
    setRunning(true);
    setErrorText(null);
    setProgress({
      label: "Prepare Top 100",
      detail: "Refreshing market data, fundamentals, technicals, news, scores, and trade plans.",
      value: 8,
      indeterminate: true,
    });
    const started = performance.now();
    setStatus("Preparing the top scored candidates across the active universe.");
    try {
      const job = await api.runDaily();
      setProgress({
        label: "Prepare Top 100",
        detail: "Pipeline completed. Loading universe funnel.",
        value: 72,
      });
      const universe = await api.universe();
      setLastUniverse(universe);
      setProgress({
        label: "Prepare Top 100",
        detail: `Loading top ${VALIDATION_COUNT} scored candidates.`,
        value: 88,
      });
      const opportunities = await api.opportunities(VALIDATION_COUNT);
      setRows(rankRows(opportunities.map((opportunity) => ({ opportunity }))));
      setBacktestFilter("all");
      setProgress({
        label: "Prepare Top 100",
        detail: `Prepared ${opportunities.length} scored candidates. Backtests were not run.`,
        value: 100,
      });
      setStatus(`${job.message}. Prepared ${opportunities.length} scored candidates without running backtests in ${elapsedSeconds(started)}s.`);
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Top 100 preparation failed");
      setProgress((current) => current ? { ...current, detail: "Failed before completion.", indeterminate: false } : null);
      setStatus(null);
    } finally {
      setRunning(false);
    }
  }

  async function backtestTopCandidates() {
    setRunning(true);
    setErrorText(null);
    setProgress({
      label: "Backtest Top 100",
      detail: `Loading top ${VALIDATION_COUNT} scored candidates.`,
      value: 15,
    });
    const started = performance.now();
    setStatus(`Backtesting the top ${VALIDATION_COUNT} scored opportunities over 10 years.`);
    try {
      const opportunities = await api.opportunities(VALIDATION_COUNT);
      const symbols = opportunities.map((item) => item.ticker.symbol).join(",");
      setProgress({
        label: "Backtest Top 100",
        detail: `Running 10y multi-strategy backtests for ${opportunities.length} candidates.`,
        value: 35,
        indeterminate: true,
      });
      const backtests = await api.compareBacktests(symbols, BACKTEST_PERIOD, { mode: "multi", limit: VALIDATION_COUNT });
      setProgress({
        label: "Backtest Top 100",
        detail: "Ranking final decisions and gates.",
        value: 88,
      });
      const bySymbol = new Map(backtests.items.map((item) => [item.symbol, item]));
      setRows(rankRows(opportunities.map((opportunity) => ({ opportunity, backtest: bySymbol.get(opportunity.ticker.symbol) }))));
      setBacktestFilter("with_backtest");
      setProgress({
        label: "Backtest Top 100",
        detail: `Completed ${backtests.items.length} backtests from ${backtests.compared} attempted candidates.`,
        value: 100,
      });
      setStatus(`Backtested ${backtests.items.length}/${backtests.compared} top candidates and ranked ${opportunities.length} scored candidates in ${elapsedSeconds(started)}s.`);
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Top 100 backtest failed");
      setProgress((current) => current ? { ...current, detail: "Failed before completion.", indeterminate: false } : null);
      setStatus(null);
    } finally {
      setRunning(false);
    }
  }

  const funnel = useMemo(() => lastUniverse?.funnel, [lastUniverse]);
  const exportRows = filteredRows;

  return (
    <section className="pipeline-page">
      <p className="eyebrow">Decision screener</p>
      <h2>Top Picks</h2>
      <article className="pipeline-control">
        <span>Universe to final picks</span>
        <strong>Top {VALIDATION_COUNT} scored candidates with optional 10y backtest validation</strong>
        <div className="inline-form">
          <button
            disabled={running}
            onClick={prepareTopCandidates}
            title="Refreshes the active universe data, fundamentals, technicals, news, scores, and trade plans, then loads the top 100 scored candidates. It does not run backtests."
            type="button"
          >
            {running ? "Running..." : "Prepare Top 100"}
          </button>
          <button
            disabled={running}
            onClick={backtestTopCandidates}
            title="Runs 10y multi-strategy backtests for the current top 100 scored candidates and updates final ranking, gates, and decisions."
            type="button"
          >
            Backtest Top 100
          </button>
          <button
            disabled={!exportRows.length}
            onClick={() => downloadCsv(exportRows)}
            title="Downloads the currently visible Top Picks rows as a CSV file."
            type="button"
          >
            Download CSV
          </button>
        </div>
        {progress && <PipelineProgressBar progress={progress} running={running} />}
        <div className="screener-summary">
          <article><span>Top picks</span><strong>{summary.topPick}</strong></article>
          <article><span>Candidates</span><strong>{summary.candidate}</strong></article>
          <article><span>Watch</span><strong>{summary.watch}</strong></article>
          <article><span>Backtested</span><strong>{summary.backtested}/{summary.total}</strong></article>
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
          <select
            aria-label="Backtest filter"
            value={backtestFilter}
            onChange={(event) => setBacktestFilter(event.target.value as BacktestFilter)}
          >
            <option value="with_backtest">Backtested only</option>
            <option value="all">All scored candidates</option>
            <option value="missing_backtest">Missing backtest</option>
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
        <PipelineTable rows={filteredRows} emptyMessage={emptyTableMessage(backtestFilter)} />
      </div>
    </section>
  );
}

function PipelineProgressBar({ progress, running }: { progress: PipelineProgress; running: boolean }) {
  const value = clamp(progress.value, 0, 100);
  return (
    <div className="pipeline-progress" aria-live="polite">
      <div className="progress-copy">
        <strong>{progress.label}</strong>
        <span>{progress.detail}</span>
        <em>{running ? `${Math.round(value)}%` : value >= 100 ? "Done" : `${Math.round(value)}%`}</em>
      </div>
      <div
        aria-label={progress.label}
        aria-valuemax={100}
        aria-valuemin={0}
        aria-valuenow={Math.round(value)}
        className={`progress-track ${progress.indeterminate && running ? "is-indeterminate" : ""}`}
        role="progressbar"
      >
        <span style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}

function PipelineTable({ rows, emptyMessage }: { rows: PipelineRow[]; emptyMessage: string }) {
  if (!rows.length) return <p>{emptyMessage}</p>;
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

function downloadCsv(rows: PipelineRow[]) {
  const headers = [
    "rank",
    "symbol",
    "name",
    "decision",
    "rank_score",
    "composite_score",
    "fundamental_score",
    "technical_score",
    "context_score",
    "score_signal",
    "gates_passed",
    "gates_total",
    "entry_low",
    "entry_high",
    "target_low",
    "target_high",
    "strategy",
    "regime",
    "backtest_return",
    "alpha",
    "max_drawdown",
    "win_rate",
    "profit_factor",
    "sharpe",
    "trades",
    "sample",
  ];
  const records = rows.map((row, index) => [
    index + 1,
    row.opportunity.ticker.symbol,
    row.opportunity.ticker.name ?? "",
    label(row.decision),
    row.finalScore,
    row.opportunity.score.composite_score,
    row.opportunity.score.fundamental_score,
    row.opportunity.score.technical_score,
    row.opportunity.score.context_score,
    label(row.opportunity.score.action_label),
    row.gates.filter((gate) => gate.pass).length,
    row.gates.length,
    row.opportunity.trade_plan?.entry_low ?? "",
    row.opportunity.trade_plan?.entry_high ?? "",
    row.opportunity.trade_plan?.exit_low ?? "",
    row.opportunity.trade_plan?.exit_high ?? "",
    strategyLabel(row.backtest?.strategy_name),
    regimeLabel(row.backtest),
    row.backtest?.total_return ?? "",
    metric(row.backtest, "benchmark_delta") ?? "",
    row.backtest?.max_drawdown ?? "",
    row.backtest?.win_rate ?? "",
    metric(row.backtest, "profit_factor") ?? "",
    metric(row.backtest, "sharpe") ?? "",
    row.backtest?.trade_count ?? "",
    sampleLabel(row.backtest),
  ]);
  const csv = [headers, ...records].map((record) => record.map(csvCell).join(",")).join("\r\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `top-picks-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

function csvCell(value: string | number) {
  const text = String(value);
  if (/[",\r\n]/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`;
  }
  return text;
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

function filterRows(rows: PipelineRow[], decision: FinalDecision | "all", backtestFilter: BacktestFilter, search: string) {
  const normalizedSearch = search.trim().toUpperCase();
  return rows.filter((row) => {
    const matchesDecision = decision === "all" || row.decision === decision;
    const matchesBacktest =
      backtestFilter === "all" ||
      (backtestFilter === "with_backtest" && Boolean(row.backtest)) ||
      (backtestFilter === "missing_backtest" && !row.backtest);
    const matchesSearch = !normalizedSearch || row.opportunity.ticker.symbol.includes(normalizedSearch);
    return matchesDecision && matchesBacktest && matchesSearch;
  });
}

function summarizeRows(rows: PipelineRow[]) {
  const avgScore = rows.length ? rows.reduce((total, row) => total + row.finalScore, 0) / rows.length : 0;
  return {
    topPick: rows.filter((row) => row.decision === "top_pick").length,
    candidate: rows.filter((row) => row.decision === "candidate").length,
    watch: rows.filter((row) => row.decision === "watch").length,
    backtested: rows.filter((row) => row.backtest).length,
    total: rows.length,
    avgScore,
  };
}

function emptyTableMessage(backtestFilter: BacktestFilter) {
  if (backtestFilter === "with_backtest") {
    return "No backtested candidates are available for the current filters. Run Backtest Top 100 or switch to All scored candidates.";
  }
  if (backtestFilter === "missing_backtest") {
    return "No candidates are missing backtest results for the current filters.";
  }
  return "No scored opportunities yet. Run Prepare Top 100 first.";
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
