from datetime import date, timedelta
from typing import Literal

from sqlalchemy.orm import Session

from app.domains.health_logs.repository import HealthLogRepository
from app.domains.health_logs.schemas import HealthLogCreate

WeightPeriod = Literal["week", "month", "year"]


class HealthLogService:
    def __init__(self, db: Session) -> None:
        self.repo = HealthLogRepository(db)

    def create_log(self, data: HealthLogCreate):
        return self.repo.create(data)

    def list_user_logs(
        self,
        user_id: int,
        limit: int = 30,
        period: WeightPeriod | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ):
        resolved_start, resolved_end = self._resolve_date_range(period, start_date, end_date)
        return self.repo.list_by_user(
            user_id,
            limit=limit,
            start_date=resolved_start,
            end_date=resolved_end,
        )

    def list_user_weight_records(
        self,
        user_id: int,
        period: WeightPeriod = "week",
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 500,
    ):
        resolved_start, resolved_end = self._resolve_date_range(period, start_date, end_date)
        return self.repo.list_by_user(
            user_id,
            limit=limit,
            start_date=resolved_start,
            end_date=resolved_end,
            ascending=True,
        )

    def _resolve_date_range(
        self,
        period: WeightPeriod | None,
        start_date: date | None,
        end_date: date | None,
    ) -> tuple[date | None, date | None]:
        if start_date:
            return start_date, end_date

        if not period:
            return None, end_date

        range_end = end_date or date.today()
        days_by_period = {
            "week": 6,
            "month": 29,
            "year": 364,
        }
        return range_end - timedelta(days=days_by_period[period]), range_end
