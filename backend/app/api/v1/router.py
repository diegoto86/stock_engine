from fastapi import APIRouter

from app.api.v1.endpoints import (
    backtests,
    data_quality,
    fundamentals,
    health,
    jobs,
    market_data,
    news,
    opportunities,
    outcomes,
    reports,
    settings,
    stocks,
    universe,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(opportunities.router, prefix="/opportunities", tags=["opportunities"])
api_router.include_router(outcomes.router, prefix="/outcomes", tags=["outcomes"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(backtests.router, prefix="/backtests", tags=["backtests"])
api_router.include_router(data_quality.router, prefix="/data-quality", tags=["data-quality"])
api_router.include_router(settings.router, prefix="/settings", tags=["settings"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["jobs"])
api_router.include_router(stocks.router, prefix="/stocks", tags=["stocks"])
api_router.include_router(universe.router, prefix="/universe", tags=["universe"])
api_router.include_router(market_data.router, prefix="/market-data", tags=["market-data"])
api_router.include_router(fundamentals.router, prefix="/fundamentals", tags=["fundamentals"])
api_router.include_router(news.router, prefix="/news", tags=["news"])
