from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.diet.models import DietLog
from app.domains.diet.schemas import DietLogCreate


class DietLogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, data: DietLogCreate, status: str = "pending_review") -> DietLog:
        log = DietLog(
            **data.model_dump(),
            status=status,
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def list_by_user_and_date(
        self,
        user_id: int,
        meal_date: date,
        limit: int = 50,
    ) -> list[DietLog]:
        stmt = (
            select(DietLog)
            .where(
                DietLog.user_id == user_id,
                DietLog.meal_date == meal_date,
            )
            .order_by(DietLog.created_at.asc(), DietLog.id.asc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt))
