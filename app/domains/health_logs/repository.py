from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.health_logs.models import WeightRecord
from app.domains.health_logs.schemas import HealthLogCreate


class HealthLogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, data: HealthLogCreate) -> WeightRecord:
        payload = data.model_dump()
        existing = self.get_by_date(payload["user_id"], payload["log_date"])
        if existing:
            existing.weight_kg = payload["weight_kg"]
            existing.notes = payload.get("notes")
            self.db.commit()
            self.db.refresh(existing)
            return existing

        record = WeightRecord(
            user_id=payload["user_id"],
            record_date=payload["log_date"],
            weight_kg=payload["weight_kg"],
            notes=payload.get("notes"),
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_by_date(self, user_id: int, record_date) -> WeightRecord | None:
        stmt = select(WeightRecord).where(
            WeightRecord.user_id == user_id,
            WeightRecord.record_date == record_date,
        )
        return self.db.scalar(stmt)

    def list_by_user(
        self,
        user_id: int,
        limit: int = 30,
        start_date=None,
        end_date=None,
        ascending: bool = False,
    ) -> list[WeightRecord]:
        order = WeightRecord.record_date.asc() if ascending else WeightRecord.record_date.desc()
        stmt = (
            select(WeightRecord)
            .where(WeightRecord.user_id == user_id)
            .order_by(order, WeightRecord.id.asc() if ascending else WeightRecord.id.desc())
            .limit(limit)
        )
        if start_date:
            stmt = stmt.where(WeightRecord.record_date >= start_date)
        if end_date:
            stmt = stmt.where(WeightRecord.record_date <= end_date)
        return list(self.db.scalars(stmt))
