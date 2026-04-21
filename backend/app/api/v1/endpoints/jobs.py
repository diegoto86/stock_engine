from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.schemas import JobResponse
from app.services.jobs.service import AnalysisJobService

router = APIRouter()


@router.post("/run-daily", status_code=status.HTTP_202_ACCEPTED, response_model=JobResponse)
def run_daily_job(limit: int | None = None, db: Session = Depends(db_session)) -> dict:
    return AnalysisJobService(db).run_daily(limit=limit)


@router.post("/run-weekly", status_code=status.HTTP_202_ACCEPTED, response_model=JobResponse)
def run_weekly_job(limit: int | None = None, db: Session = Depends(db_session)) -> dict:
    return AnalysisJobService(db).run_weekly(limit=limit)


@router.post("/run-quarterly", status_code=status.HTTP_202_ACCEPTED, response_model=JobResponse)
def run_quarterly_job(limit: int | None = None, db: Session = Depends(db_session)) -> dict:
    return AnalysisJobService(db).run_quarterly(limit=limit)
