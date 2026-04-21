# Backtesting Guide

This guide explains when to run backtests in `stock_engine`, which tickers to test, and how to interpret the results.

`stock_engine` backtests are research tools. They do not predict future returns and should not be treated as trading instructions.

## When To Run Backtests

Run backtests in three situations:

1. Before trusting a new rule or engine change.
2. Before acting on a `buy_now` or `watch_closely` suggestion.
3. Weekly or monthly as model hygiene.

After changing scoring, technical indicators, entry/target logic, costs, or filters, run a comparison batch before relying on new suggestions.

## Which Tickers To Test

Use a mix of strong, weak, and reference names.

### Current Top Suggestions

Backtest the top names from Dashboard or Opportunities first. These are the symbols the engine is actively promoting.

Example:

```text
AMGN,TRV,BMY,AAPL,TJX,CCEP,NEE,FAST,INGA.AS,PEP
```

### Lower-Ranked Or Rejected Names

Also test a few weak or rejected stocks. This checks whether the model separates good setups from bad ones.

If low-ranked names backtest better than top-ranked names, the score rules may need review.

### Reference Symbols

Use benchmarks and stable large caps for context:

```text
AAPL,MSFT,NVDA,JPM,XOM,KO,PG,SPY,QQQ
```

## Suggested Routine

Daily:

```text
Backtest only new top 5-10 suggestions.
```

Weekly:

```text
Compare top 20-25 opportunities.
Compare a few low-score names.
Review sector concentration.
```

After strategy changes:

```text
Compare 25-50 symbols across sectors.
Include top suggestions, rejected names, and benchmark/reference symbols.
```

## How To Use The Backtests Page

Single-symbol test:

```text
AAPL
```

Comparison test:

```text
AMGN,TRV,BMY,AAPL,TJX,CCEP,NEE,FAST,PEP,MSFT,NVDA,JPM,XOM,KO,PG
```

Click `Run backtest` for one symbol or `Compare symbols` for a comma-separated list.

`Run backtest` and `Compare symbols` use the configured default backtest window
currently `2y`. The app may have longer history stored locally, but the default
buttons still limit the simulation to that recent window.

For statistically stronger runs, use:

```text
Run 10y
Compare 10y
```

These actions refresh longer yfinance history before running the backtest. They are slower than normal backtests but produce more meaningful sample sizes when enough historical data exists.

## Metrics

Return:

```text
Compounded strategy return over the available data. If a position is still open on
the final bar, the engine closes it at that final adjusted close so return and
equity metrics use the same endpoint.
```

Annualized:

```text
Strategy return annualized over the test period.
```

Buy-hold:

```text
Return from simply holding the stock over the same period.
The engine uses adjusted close when available, with close as a fallback, so this
is closer to total-return history than raw price-only history.
```

Alpha:

```text
Strategy return minus buy-and-hold return.
```

Win:

```text
Percentage of closed trades with positive net return.
```

Max DD:

```text
Maximum drawdown of the strategy trade equity curve.
```

PF:

```text
Profit factor: total gains divided by total losses.
```

Exp.:

```text
Expectancy per trade, calculated from win rate, average win, and average loss.
```

Sharpe:

```text
Annualized risk-adjusted return from the daily marked-to-market equity curve.
```

Trades:

```text
Number of closed trades.
```

Exposure:

```text
Approximate percentage of the test period spent in trades.
```

Sample:

```text
Statistical reliability label based on trade count and history depth.
```

Sample labels:

```text
low sample  fewer than 10 trades or less than about 3 years of data
weak        10-29 trades
useful      30-99 trades
strong      100+ trades
```

## Interpreting Results

Prefer candidates where:

- Strategy return is positive.
- Alpha is not deeply negative.
- Max drawdown is acceptable.
- Trade count is high enough to be meaningful.
- Profit factor is above `1.2`.
- Expectancy is positive.
- Sharpe is positive and preferably above `0.5`.
- Exposure is not excessive.
- Sample is `useful` or `strong`.
- Results make sense relative to the current score and chart.

Be cautious when:

- There are very few trades.
- Buy-and-hold strongly beats the strategy.
- Max drawdown is large.
- Profit factor is below `1.0`.
- Results are driven by one unusual trade.
- The ticker has incomplete or stale data.

## Important Limitations

Backtests currently use a deterministic rule strategy and historical OHLCV snapshots. They include commission and slippage assumptions, but they do not fully model:

- Intraday execution.
- Partial fills.
- Bid/ask spread changes.
- Tax impact.
- Corporate action edge cases.
- Survivorship bias in curated universes.
- Future market regime changes.

Use backtests as validation evidence, not as a decision by themselves.

## Practical Decision Rule

Before considering a stock seriously, check that the opportunity has:

```text
Good score + sensible entry/target range + acceptable backtest + acceptable current chart
```

If one of those four is weak, treat the stock as a watchlist candidate rather than an immediate action candidate.
