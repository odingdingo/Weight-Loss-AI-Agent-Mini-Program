from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class WeightRecord(Base):
    __tablename__ = "weight_records"
    __table_args__ = (UniqueConstraint("user_id", "record_date", name="uq_weight_user_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    weight_kg: Mapped[float] = mapped_column(Float)
    body_fat_percent: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="weight_records")

    def __init__(self, **kwargs):
        if "log_date" in kwargs and "record_date" not in kwargs:
            kwargs["record_date"] = kwargs.pop("log_date")

        # Old health-log fields are ignored in the simplified weight schema.
        for legacy_key in (
            "mood",
            "energy_level",
            "sleep_hours",
            "blood_pressure_systolic",
            "blood_pressure_diastolic",
            "fasting_glucose_mmol_l",
            "symptoms",
        ):
            kwargs.pop(legacy_key, None)

        if "weight_kg" not in kwargs:
            kwargs["weight_kg"] = 0

        for key, value in kwargs.items():
            setattr(self, key, value)

    @property
    def log_date(self) -> date:
        return self.record_date

    @log_date.setter
    def log_date(self, value: date) -> None:
        self.record_date = value


# Backward-compatible name for old imports. New code should use WeightRecord.
HealthLog = WeightRecord
