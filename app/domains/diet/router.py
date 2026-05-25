from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db, get_optional_current_user, resolve_user_id
from app.domains.profile.models import User
from app.domains.diet.schemas import (
    DietImageUploadPolicyRequest,
    DietImageUploadPolicyResponse,
    DietLogAnalyzeRequest,
    DietLogCreate,
    DietLogRead,
)
from app.domains.diet.service import DietService

router = APIRouter(prefix="/diet", tags=["diet"])


@router.post("/upload-policy", response_model=DietImageUploadPolicyResponse)
def create_diet_image_upload_policy(
    payload: DietImageUploadPolicyRequest,
    current_user: User | None = Depends(get_optional_current_user),
):
    payload = payload.model_copy(
        update={"user_id": resolve_user_id(current_user, payload.user_id)}
    )
    return DietService().build_image_upload_policy(payload)


@router.post("/logs", response_model=DietLogRead)
def create_diet_log(
    payload: DietLogCreate,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    payload = payload.model_copy(
        update={"user_id": resolve_user_id(current_user, payload.user_id)}
    )
    return DietService(db).create_log(payload)


@router.post("/logs/analyze", response_model=DietLogRead)
def analyze_and_create_diet_log(
    payload: DietLogAnalyzeRequest,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    payload = payload.model_copy(
        update={"user_id": resolve_user_id(current_user, payload.user_id)}
    )
    return DietService(db).analyze_and_create_log(payload)


@router.get("/me/logs", response_model=list[DietLogRead])
def list_my_diet_logs(
    meal_date: date | None = None,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return DietService(db).list_logs(user_id=current_user.id, meal_date=meal_date, limit=limit)


@router.get("/users/{user_id}/logs", response_model=list[DietLogRead])
def list_diet_logs(
    user_id: int,
    meal_date: date | None = None,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    return DietService(db).list_logs(user_id=user_id, meal_date=meal_date, limit=limit)
