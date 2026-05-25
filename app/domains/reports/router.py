from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.domains.reports.schemas import WeeklyReportRead
from app.domains.reports.service import ReportService

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/users/{user_id}/weekly", response_model=WeeklyReportRead)
def get_weekly_report(user_id: int, db: Session = Depends(get_db)):
    return ReportService(db).build_weekly_report(user_id)

