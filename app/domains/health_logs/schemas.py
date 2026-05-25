from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class HealthLogCreate(BaseModel):
    user_id: int | None = None
    log_date: date
    mood: str | None = None
    energy_level: int | None = Field(default=None, ge=1, le=10)
    sleep_hours: float | None = None
    weight_kg: float
    blood_pressure_systolic: int | None = None
    blood_pressure_diastolic: int | None = None
    fasting_glucose_mmol_l: float | None = None
    symptoms: str | None = None
    notes: str | None = None


class HealthLogRead(HealthLogCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    record_date: date | None = None
    body_fat_percent: float | None = None
    created_at: datetime
