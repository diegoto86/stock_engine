from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.repositories import MarketRepository
from app.schemas import ReportRead
from app.services.reports.service import ReportService

router = APIRouter()


@router.get("", response_model=list[ReportRead])
def list_reports(limit: int = 20, db: Session = Depends(db_session)) -> list:
    return MarketRepository(db).list_reports(limit=limit)


@router.get("/latest", response_model=ReportRead)
def latest_report(db: Session = Depends(db_session)):
    report = MarketRepository(db).latest_report()
    if not report:
        raise HTTPException(status_code=404, detail="No reports generated yet")
    return report


@router.post("/generate")
def generate_report(report_type: str = "daily", send_email: bool = False, db: Session = Depends(db_session)) -> dict:
    return ReportService(db).generate(report_type=report_type, send_email=send_email)
