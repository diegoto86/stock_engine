from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.schemas import DataQualityRead
from app.services.data_quality.service import DataQualityService

router = APIRouter()


@router.get("/{ticker}", response_model=DataQualityRead)
def get_data_quality(ticker: str, db: Session = Depends(db_session)) -> DataQualityRead:
    return DataQualityRead(**DataQualityService(db).evaluate_symbol(ticker))
