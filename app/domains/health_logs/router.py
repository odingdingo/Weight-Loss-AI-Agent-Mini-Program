from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db, get_optional_current_user, resolve_user_id
from app.domains.profile.models import User
from app.domains.health_logs.schemas import HealthLogCreate, HealthLogRead
from app.domains.health_logs.service import HealthLogService

router = APIRouter(prefix="/health-logs", tags=["health_logs"])


@router.post("", response_model=HealthLogRead)
def create_log(
    payload: HealthLogCreate,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    payload = payload.model_copy(
        update={"user_id": resolve_user_id(current_user, payload.user_id)}
    )
    return HealthLogService(db).create_log(payload)


@router.get("/me/weights", response_model=list[HealthLogRead])
def list_my_weight_records(
    period: Literal["week", "month", "year"] = "week",
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 500,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return HealthLogService(db).list_user_weight_records(
        user_id=current_user.id,
        period=period,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get("/me", response_model=list[HealthLogRead])
def list_my_logs(
    limit: int = 30,
    period: Literal["week", "month", "year"] | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return HealthLogService(db).list_user_logs(
        user_id=current_user.id,
        limit=limit,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/users/{user_id}/weights", response_model=list[HealthLogRead])
def list_user_weight_records(
    user_id: int,
    period: Literal["week", "month", "year"] = "week",
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 500,
    db: Session = Depends(get_db),
):
    return HealthLogService(db).list_user_weight_records(
        user_id=user_id,
        period=period,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get("/users/{user_id}", response_model=list[HealthLogRead])
def list_user_logs(
    user_id: int,
    limit: int = 30,
    period: Literal["week", "month", "year"] | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
):
    return HealthLogService(db).list_user_logs(
        user_id=user_id,
        limit=limit,
        period=period,
        start_date=start_date,
        end_date=end_date,
    )
