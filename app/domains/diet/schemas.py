from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class DietImageUploadPolicyRequest(BaseModel):
    user_id: int | None = None
    filename: str | None = None
    content_type: str | None = None
    meal_date: date | None = None


class DietImageUploadPolicyResponse(BaseModel):
    upload_url: str
    image_url: str
    object_key: str
    form_data: dict[str, str]
    expires_at: datetime


class DietLogCreate(BaseModel):
    user_id: int | None = None
    meal_date: date
    meal_type: str = Field(default="meal", min_length=1, max_length=32)
    image_url: str = Field(max_length=512)
    recognized_items: list[dict] | None = None
    total_calories_kcal: float | None = None
    total_weight_g: float | None = None
    advice: str | None = None
    notes: str | None = None


class DietLogAnalyzeRequest(BaseModel):
    user_id: int | None = None
    meal_date: date
    meal_type: str = Field(min_length=1, max_length=32)
    image_url: str = Field(max_length=512)
    daily_calorie_limit_kcal: float | None = Field(default=None, gt=0, le=10000)


class DietLogRead(DietLogCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    image_url: str | None = None
    status: str = Field(default="pending_review")
    created_at: datetime
    updated_at: datetime
