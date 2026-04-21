from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.repositories import MarketRepository
from app.schemas import OpportunityRead, RefreshRequest
from app.services.scoring.service import ScoringService
from app.services.trade_plan.service import TradePlanService

router = APIRouter()


@router.get("", response_model=list[OpportunityRead])
def list_opportunities(limit: int = 50, db: Session = Depends(db_session)) -> list[OpportunityRead]:
    repo = MarketRepository(db)
    trade_plans = TradePlanService()
    return [
        OpportunityRead(
            ticker=ticker,
            score=score,
            trade_plan=trade_plans.build_plan(
                score,
                repo.latest_technical(ticker.id),
                repo.get_daily_bars(ticker.id, limit=126),
            ),
        )
        for ticker, score in repo.list_latest_scores(limit=limit)
    ]


@router.get("/latest", response_model=list[OpportunityRead])
def latest_opportunities(limit: int = 20, db: Session = Depends(db_session)) -> list[OpportunityRead]:
    repo = MarketRepository(db)
    trade_plans = TradePlanService()
    return [
        OpportunityRead(
            ticker=ticker,
            score=score,
            trade_plan=trade_plans.build_plan(
                score,
                repo.latest_technical(ticker.id),
                repo.get_daily_bars(ticker.id, limit=126),
            ),
        )
        for ticker, score in repo.list_latest_scores(limit=limit)
    ]


@router.post("/score")
def score_opportunities(payload: RefreshRequest, db: Session = Depends(db_session)) -> dict:
    return ScoringService(db).score_all(payload.symbols, limit=payload.limit)
