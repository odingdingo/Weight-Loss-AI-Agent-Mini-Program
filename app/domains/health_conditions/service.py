from sqlalchemy.orm import Session

from app.domains.health_conditions.repository import HealthConditionRepository
from app.domains.health_conditions.schemas import HealthConditionCreate


class HealthConditionService:
    def __init__(self, db: Session) -> None:
        self.repo = HealthConditionRepository(db)

    def create_condition(self, data: HealthConditionCreate):
        return self.repo.create(data)

    def list_user_conditions(self, user_id: int, active_only: bool = True):
        return self.repo.list_by_user(user_id, active_only)

