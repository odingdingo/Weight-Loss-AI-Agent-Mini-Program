from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    external_id: str | None = None
    phone_number: str | None = None
    name: str
    avatar_url: str | None = None
    gender: str | None = None
    birth_date: date | None = None
    age: int | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    target_weight_kg: float | None = None
    medical_conditions: list[dict] | None = None
    lifestyle: str | None = None
    goals: str | None = None
    preferences: str | None = None


class UserUpdate(BaseModel):
    external_id: str | None = None
    phone_number: str | None = None
    name: str | None = None
    avatar_url: str | None = None
    gender: str | None = None
    birth_date: date | None = None
    age: int | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    target_weight_kg: float | None = None
    medical_conditions: list[dict] | None = None
    medical_conditions_text: str | None = None
    lifestyle: str | None = None
    goals: str | None = None
    preferences: str | None = None


class UserRead(UserCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class ProfileAvatarUploadPolicyRequest(BaseModel):
    filename: str | None = None
    content_type: str | None = None


class ProfileAvatarUploadPolicyResponse(BaseModel):
    upload_url: str
    avatar_url: str
    object_key: str
    form_data: dict[str, str]
    expires_at: datetime
