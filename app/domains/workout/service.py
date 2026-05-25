from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.domains.profile.models import User
from app.domains.workout.models import ExercisePlan
from app.domains.workout.repository import ExercisePlanRepository
from app.domains.workout.schemas import (
    ExercisePlanCompletionUpdate,
    ExercisePlanCreate,
    ExercisePlanRead,
)


class ExercisePlanService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ExercisePlanRepository(db)

    def create_plan(self, data: ExercisePlanCreate) -> ExercisePlanRead:
        self._require_user(data.user_id)
        plan_date = data.plan_date or date.today()
        return self._to_read(self.repo.create(data, plan_date))

    def list_plans(
        self,
        user_id: int,
        plan_date: date | None = None,
        limit: int = 50,
    ) -> list[ExercisePlanRead]:
        self._require_user(user_id)
        rows = self.repo.list_by_user_and_date(
            user_id=user_id,
            plan_date=plan_date or date.today(),
            limit=limit,
        )
        return [self._to_read(row) for row in rows]

    def update_completion(self, data: ExercisePlanCompletionUpdate) -> list[ExercisePlanRead]:
        updated: list[ExercisePlanRead] = []
        for item in data.plan:
            plan_id = _coerce_plan_id(item.id)
            if plan_id is None:
                continue

            plan = self.repo.get(plan_id)
            if not plan:
                continue
            if data.user_id is not None and plan.user_id != data.user_id:
                continue
            if data.plan_date is not None and plan.plan_date != data.plan_date:
                continue

            updated.append(self._to_read(self.repo.set_completion(plan, item.completed)))
        return updated

    def delete_plan(self, plan_id: int, user_id: int | None = None) -> None:
        plan = self.repo.get(plan_id)
        if not plan:
            raise AppError("Exercise plan not found", status_code=404)
        if user_id is not None and plan.user_id != user_id:
            raise AppError("Exercise plan not found", status_code=404)
        self.repo.delete(plan)

    def _require_user(self, user_id: int) -> None:
        stmt = select(User.id).where(User.id == user_id)
        if not self.db.scalar(stmt):
            raise AppError("User not found", status_code=404)

    def _to_read(self, plan: ExercisePlan) -> ExercisePlanRead:
        item = _first_plan_item(plan.items)
        detail = str(item.get("description") or item.get("detail") or "").strip()
        duration = str(item.get("plan_time") or item.get("duration") or item.get("time") or "").strip()
        return ExercisePlanRead(
            id=plan.id,
            user_id=plan.user_id,
            plan_date=plan.plan_date,
            title=plan.title,
            detail=detail,
            duration=duration,
            completed=plan.status == "completed",
            status=plan.status,
            source=plan.source,
            created_at=plan.created_at,
            updated_at=plan.updated_at,
        )


def _first_plan_item(items: list[dict] | None) -> dict:
    if not items:
        return {}
    first = items[0]
    return first if isinstance(first, dict) else {}


def _coerce_plan_id(value: int | str) -> int | None:
    try:
        plan_id = int(value)
    except (TypeError, ValueError):
        return None
    return plan_id if plan_id > 0 else None
