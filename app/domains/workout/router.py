from datetime import date

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.deps import get_db, get_optional_current_user, resolve_user_id
from app.domains.profile.models import User
from app.domains.workout.schemas import (
    ExercisePlanCompletionUpdate,
    ExercisePlanCreate,
    ExercisePlanListResponse,
    ExercisePlanRead,
)
from app.domains.workout.service import ExercisePlanService

router = APIRouter(prefix="/exercise", tags=["exercise"])


@router.get("/plan", response_model=ExercisePlanListResponse)
def list_exercise_plans(
    user_id: int | None = None,
    plan_date: date | None = None,
    limit: int = 50,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    resolved_user_id = resolve_user_id(current_user, user_id)
    return {
        "plan": ExercisePlanService(db).list_plans(
            user_id=resolved_user_id,
            plan_date=plan_date,
            limit=limit,
        )
    }


@router.post("/plan", response_model=ExercisePlanRead)
def create_exercise_plan(
    payload: ExercisePlanCreate,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    payload = payload.model_copy(
        update={"user_id": resolve_user_id(current_user, payload.user_id)}
    )
    return ExercisePlanService(db).create_plan(payload)


@router.post("/plan/completion", response_model=list[ExercisePlanRead])
def update_exercise_plan_completion(
    payload: ExercisePlanCompletionUpdate,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    payload = payload.model_copy(
        update={"user_id": resolve_user_id(current_user, payload.user_id)}
    )
    return ExercisePlanService(db).update_completion(payload)


@router.delete("/plan/{plan_id}", status_code=204)
def delete_exercise_plan(
    plan_id: int,
    user_id: int | None = None,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    ExercisePlanService(db).delete_plan(
        plan_id,
        user_id=resolve_user_id(current_user, user_id),
    )
    return Response(status_code=204)
