from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.workout.models import ExercisePlan
from app.domains.workout.schemas import ExercisePlanCreate


class ExercisePlanRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, data: ExercisePlanCreate, plan_date: date) -> ExercisePlan:
        plan = ExercisePlan(
            user_id=data.user_id,
            plan_date=plan_date,
            title=data.exercise_name.strip(),
            items=[
                {
                    "exercise_name": data.exercise_name.strip(),
                    "description": (data.description or "").strip(),
                    "plan_time": data.plan_time.strip(),
                }
            ],
            disease_constraints=[],
            agent_advice=None,
            status="active",
            source="manual",
        )
        self.db.add(plan)
        self.db.commit()
        self.db.refresh(plan)
        return plan

    def get(self, plan_id: int) -> ExercisePlan | None:
        return self.db.get(ExercisePlan, plan_id)

    def list_by_user_and_date(
        self,
        user_id: int,
        plan_date: date,
        limit: int = 50,
    ) -> list[ExercisePlan]:
        stmt = (
            select(ExercisePlan)
            .where(
                ExercisePlan.user_id == user_id,
                ExercisePlan.plan_date == plan_date,
            )
            .order_by(ExercisePlan.created_at.asc(), ExercisePlan.id.asc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt))

    def set_completion(self, plan: ExercisePlan, completed: bool) -> ExercisePlan:
        plan.status = "completed" if completed else "active"
        self.db.commit()
        self.db.refresh(plan)
        return plan

    def delete(self, plan: ExercisePlan) -> None:
        self.db.delete(plan)
        self.db.commit()
