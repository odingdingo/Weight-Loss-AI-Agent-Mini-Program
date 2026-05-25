from datetime import date, datetime

from pydantic import BaseModel, Field


class ExercisePlanCreate(BaseModel):
    user_id: int | None = None
    plan_date: date | None = None
    exercise_name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    plan_time: str = Field(min_length=1, max_length=32)


class ExercisePlanRead(BaseModel):
    id: int
    user_id: int
    plan_date: date
    title: str
    detail: str
    duration: str
    completed: bool
    status: str
    source: str
    created_at: datetime
    updated_at: datetime


class ExercisePlanListResponse(BaseModel):
    plan: list[ExercisePlanRead]


class ExercisePlanCompletionItem(BaseModel):
    id: int | str
    completed: bool


class ExercisePlanCompletionUpdate(BaseModel):
    user_id: int | None = None
    plan_date: date | None = None
    plan: list[ExercisePlanCompletionItem]
