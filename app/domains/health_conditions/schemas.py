from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class HealthConditionCreate(BaseModel):
    user_id: int
    name: str
    severity: str | None = None
    status: str = "active"
    diagnosed_at: date | None = None
    notes: str | None = None
    source: str = "self_reported"
    is_active: bool = True


class HealthConditionRead(HealthConditionCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime

