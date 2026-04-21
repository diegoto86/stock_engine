from datetime import date, datetime
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import (
    AppSetting,
    BacktestResult,
    BacktestRun,
    Company,
    FundamentalSnapshot,
    JobRun,
    NewsEvent,
    PriceBarDaily,
    PriceBarWeekly,
    Report,
    ScoreSnapshot,
    SignalOutcome,
    TechnicalSnapshot,
    Ticker,
)
from app.services.symbols.service import normalize_symbol


class MarketRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_tickers(self, active_only: bool = True, limit: int | None = None) -> list[Ticker]:
        stmt = select(Ticker).order_by(Ticker.symbol)
        if active_only:
            stmt = stmt.where(Ticker.is_active.is_(True))
        if limit:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt))

    def get_ticker(self, symbol: str) -> Ticker | None:
        return self.db.scalar(select(Ticker).where(Ticker.symbol == normalize_symbol(symbol)))

    def upsert_ticker(
        self,
        symbol: str,
        name: str | None = None,
        exchange: str | None = None,
        region: str | None = None,
        universe: str | None = "manual",
    ) -> Ticker:
        normalized_symbol = normalize_symbol(symbol)
        ticker = self.get_ticker(normalized_symbol)
        if ticker:
            ticker.name = name or ticker.name
            ticker.exchange = exchange or ticker.exchange
            ticker.region = region or ticker.region
            if universe and (universe != "manual" or ticker.universe == "manual"):
                ticker.universe = universe
            ticker.is_active = True
            return ticker
        ticker = Ticker(
            symbol=normalized_symbol,
            name=name,
            exchange=exchange,
            region=region,
            universe=universe,
            is_active=True,
        )
        self.db.add(ticker)
        self.db.flush()
        return ticker

    def upsert_company(self, ticker_id: int, values: dict[str, Any]) -> None:
        existing = self.db.scalar(select(Company).where(Company.ticker_id == ticker_id))
        if existing:
            for key, value in values.items():
                setattr(existing, key, value)
            return
        self.db.add(Company(ticker_id=ticker_id, **values))

    def upsert_daily_bars(self, rows: list[dict[str, Any]]) -> int:
        return self._upsert_rows(
            PriceBarDaily.__table__,
            rows,
            ["ticker_id", "date"],
            ["open", "high", "low", "close", "adjusted_close", "volume"],
        )

    def upsert_weekly_bars(self, rows: list[dict[str, Any]]) -> int:
        return self._upsert_rows(
            PriceBarWeekly.__table__,
            rows,
            ["ticker_id", "week_start"],
            ["open", "high", "low", "close", "adjusted_close", "volume"],
        )

    def _upsert_rows(
        self,
        table: Any,
        rows: list[dict[str, Any]],
        conflict_columns: list[str],
        update_columns: list[str],
    ) -> int:
        if not rows:
            return 0
        stmt = insert(table).values(rows)
        update_values = {column: getattr(stmt.excluded, column) for column in update_columns}
        update_values["updated_at"] = func.now()
        self.db.execute(stmt.on_conflict_do_update(index_elements=conflict_columns, set_=update_values))
        return len(rows)

    def get_daily_bars(self, ticker_id: int, limit: int | None = None) -> list[PriceBarDaily]:
        stmt = select(PriceBarDaily).where(PriceBarDaily.ticker_id == ticker_id).order_by(PriceBarDaily.date)
        if limit:
            stmt = stmt.order_by(None).order_by(desc(PriceBarDaily.date)).limit(limit)
            return list(reversed(list(self.db.scalars(stmt))))
        return list(self.db.scalars(stmt))

    def get_weekly_bars(self, ticker_id: int, limit: int | None = None) -> list[PriceBarWeekly]:
        stmt = select(PriceBarWeekly).where(PriceBarWeekly.ticker_id == ticker_id).order_by(PriceBarWeekly.week_start)
        if limit:
            stmt = stmt.order_by(None).order_by(desc(PriceBarWeekly.week_start)).limit(limit)
            return list(reversed(list(self.db.scalars(stmt))))
        return list(self.db.scalars(stmt))

    def upsert_fundamental(self, ticker_id: int, snapshot_date: date, values: dict[str, Any]) -> FundamentalSnapshot:
        return self._upsert_model(FundamentalSnapshot, ticker_id, snapshot_date, values)

    def upsert_technical(self, ticker_id: int, snapshot_date: date, values: dict[str, Any]) -> TechnicalSnapshot:
        return self._upsert_model(TechnicalSnapshot, ticker_id, snapshot_date, values)

    def upsert_score(self, ticker_id: int, snapshot_date: date, values: dict[str, Any]) -> ScoreSnapshot:
        return self._upsert_model(ScoreSnapshot, ticker_id, snapshot_date, values)

    def _upsert_model(self, model: type[Any], ticker_id: int, snapshot_date: date, values: dict[str, Any]) -> Any:
        existing = self.db.scalar(
            select(model).where(model.ticker_id == ticker_id, model.snapshot_date == snapshot_date)
        )
        if existing:
            for key, value in values.items():
                setattr(existing, key, value)
            return existing
        row = model(ticker_id=ticker_id, snapshot_date=snapshot_date, **values)
        self.db.add(row)
        self.db.flush()
        return row

    def latest_fundamental(self, ticker_id: int) -> FundamentalSnapshot | None:
        return self.db.scalar(
            select(FundamentalSnapshot)
            .where(FundamentalSnapshot.ticker_id == ticker_id)
            .order_by(desc(FundamentalSnapshot.snapshot_date))
            .limit(1)
        )

    def list_latest_fundamentals(self) -> list[tuple[Ticker, FundamentalSnapshot]]:
        latest_dates = (
            select(FundamentalSnapshot.ticker_id, FundamentalSnapshot.snapshot_date)
            .distinct(FundamentalSnapshot.ticker_id)
            .order_by(FundamentalSnapshot.ticker_id, desc(FundamentalSnapshot.snapshot_date))
            .subquery()
        )
        stmt = (
            select(Ticker, FundamentalSnapshot)
            .join(FundamentalSnapshot, FundamentalSnapshot.ticker_id == Ticker.id)
            .join(
                latest_dates,
                (latest_dates.c.ticker_id == FundamentalSnapshot.ticker_id)
                & (latest_dates.c.snapshot_date == FundamentalSnapshot.snapshot_date),
            )
        )
        return list(self.db.execute(stmt).all())

    def latest_technical(self, ticker_id: int) -> TechnicalSnapshot | None:
        return self.db.scalar(
            select(TechnicalSnapshot)
            .where(TechnicalSnapshot.ticker_id == ticker_id)
            .order_by(desc(TechnicalSnapshot.snapshot_date))
            .limit(1)
        )

    def latest_score(self, ticker_id: int) -> ScoreSnapshot | None:
        return self.db.scalar(
            select(ScoreSnapshot)
            .where(ScoreSnapshot.ticker_id == ticker_id)
            .order_by(desc(ScoreSnapshot.snapshot_date))
            .limit(1)
        )

    def list_score_snapshots(self, limit: int | None = None) -> list[tuple[Ticker, ScoreSnapshot]]:
        stmt = (
            select(Ticker, ScoreSnapshot)
            .join(ScoreSnapshot, ScoreSnapshot.ticker_id == Ticker.id)
            .order_by(desc(ScoreSnapshot.snapshot_date), desc(ScoreSnapshot.composite_score))
        )
        if limit:
            stmt = stmt.limit(limit)
        return list(self.db.execute(stmt).all())

    def list_latest_scores(self, limit: int = 50) -> list[tuple[Ticker, ScoreSnapshot]]:
        latest_dates = (
            select(ScoreSnapshot.ticker_id, ScoreSnapshot.snapshot_date)
            .distinct(ScoreSnapshot.ticker_id)
            .order_by(ScoreSnapshot.ticker_id, desc(ScoreSnapshot.snapshot_date))
            .subquery()
        )
        stmt = (
            select(Ticker, ScoreSnapshot)
            .join(ScoreSnapshot, ScoreSnapshot.ticker_id == Ticker.id)
            .join(
                latest_dates,
                (latest_dates.c.ticker_id == ScoreSnapshot.ticker_id)
                & (latest_dates.c.snapshot_date == ScoreSnapshot.snapshot_date),
            )
            .order_by(desc(ScoreSnapshot.composite_score))
            .limit(limit)
        )
        return list(self.db.execute(stmt).all())

    def upsert_signal_outcome(self, values: dict[str, Any]) -> SignalOutcome:
        existing = self.db.scalar(
            select(SignalOutcome).where(
                SignalOutcome.ticker_id == values["ticker_id"],
                SignalOutcome.signal_date == values["signal_date"],
                SignalOutcome.horizon_days == values["horizon_days"],
            )
        )
        if existing:
            for key, value in values.items():
                setattr(existing, key, value)
            return existing
        outcome = SignalOutcome(**values)
        self.db.add(outcome)
        self.db.flush()
        return outcome

    def list_signal_outcomes(self, limit: int = 100) -> list[tuple[Ticker, SignalOutcome]]:
        stmt = (
            select(Ticker, SignalOutcome)
            .join(SignalOutcome, SignalOutcome.ticker_id == Ticker.id)
            .order_by(desc(SignalOutcome.signal_date), SignalOutcome.horizon_days)
            .limit(limit)
        )
        return list(self.db.execute(stmt).all())

    def upsert_news(self, ticker_id: int, events: list[dict[str, Any]]) -> int:
        inserted = 0
        for event in events:
            exists = self.db.scalar(
                select(NewsEvent).where(
                    NewsEvent.ticker_id == ticker_id,
                    NewsEvent.source_url == event["source_url"],
                )
            )
            if exists:
                continue
            self.db.add(NewsEvent(ticker_id=ticker_id, **event))
            inserted += 1
        return inserted

    def recent_news(self, ticker_id: int, limit: int = 10) -> list[NewsEvent]:
        return list(
            self.db.scalars(
                select(NewsEvent)
                .where(NewsEvent.ticker_id == ticker_id)
                .order_by(desc(NewsEvent.published_at))
                .limit(limit)
            )
        )

    def create_report(self, report_type: str, generated_at: datetime, json_path: str, html_path: str, summary: dict) -> Report:
        report = Report(
            report_type=report_type,
            generated_at=generated_at,
            json_path=json_path,
            html_path=html_path,
            summary=summary,
        )
        self.db.add(report)
        self.db.flush()
        return report

    def list_reports(self, limit: int = 20) -> list[Report]:
        return list(self.db.scalars(select(Report).order_by(desc(Report.generated_at)).limit(limit)))

    def latest_report(self) -> Report | None:
        return self.db.scalar(select(Report).order_by(desc(Report.generated_at)).limit(1))

    def create_job_run(self, job_name: str, started_at: datetime, status: str, message: str | None = None) -> JobRun:
        run = JobRun(job_name=job_name, started_at=started_at, status=status, message=message)
        self.db.add(run)
        self.db.flush()
        return run

    def complete_job_run(self, run: JobRun, status: str, message: str | None = None) -> None:
        run.completed_at = datetime.now(tz=run.started_at.tzinfo)
        run.status = status
        run.message = message

    def create_backtest_run(self, ticker_id: int | None, strategy_name: str, started_at: datetime) -> BacktestRun:
        run = BacktestRun(
            ticker_id=ticker_id,
            strategy_name=strategy_name,
            started_at=started_at,
            completed_at=started_at,
            status="completed",
        )
        self.db.add(run)
        self.db.flush()
        return run

    def create_backtest_result(self, run_id: int, values: dict[str, Any]) -> BacktestResult:
        result = BacktestResult(run_id=run_id, **values)
        self.db.add(result)
        self.db.flush()
        return result

    def list_backtest_results(self, limit: int = 20) -> list[tuple[BacktestRun, BacktestResult, Ticker | None]]:
        stmt = (
            select(BacktestRun, BacktestResult, Ticker)
            .join(BacktestResult, BacktestResult.run_id == BacktestRun.id)
            .outerjoin(Ticker, Ticker.id == BacktestRun.ticker_id)
            .order_by(desc(BacktestRun.started_at))
            .limit(limit)
        )
        return list(self.db.execute(stmt).all())

    def set_setting(self, key: str, value: dict[str, Any]) -> None:
        existing = self.db.get(AppSetting, key)
        if existing:
            existing.value = value
            return
        self.db.add(AppSetting(key=key, value=value))
