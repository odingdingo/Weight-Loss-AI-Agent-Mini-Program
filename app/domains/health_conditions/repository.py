from datetime import datetime
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.health_conditions.models import HealthCondition
from app.domains.health_conditions.schemas import HealthConditionCreate
from app.domains.profile.models import User


class HealthConditionRepository:
    """Compatibility repository backed by users.medical_conditions.

    The simplified schema stores self-reported diseases directly on the user profile.
    This adapter keeps the older condition API and Agent calls working.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, data: HealthConditionCreate):
        user = self.db.get(User, data.user_id)
        if not user:
            raise ValueError("User not found")

        conditions = list(user.medical_conditions or [])
        condition = self._to_condition_dict(data, len(conditions) + 1)
        conditions.append(condition)
        user.medical_conditions = conditions
        self.db.commit()
        self.db.refresh(user)
        return self._to_object(condition, data.user_id)

    def list_by_user(self, user_id: int, active_only: bool = True) -> list:
        user = self.db.get(User, user_id)
        if not user:
            return []

        conditions = []
        for index, item in enumerate(user.medical_conditions or [], start=1):
            condition = self._normalize_condition(item, index)
            if active_only and not condition.get("is_active", True):
                continue
            conditions.append(self._to_object(condition, user_id))

        if not conditions:
            conditions.extend(self._list_legacy_conditions(user_id, active_only))
        return conditions

    def _list_legacy_conditions(self, user_id: int, active_only: bool) -> list:
        try:
            stmt = select(HealthCondition).where(HealthCondition.user_id == user_id)
            if active_only:
                stmt = stmt.where(HealthCondition.is_active.is_(True))
            return list(self.db.scalars(stmt.order_by(HealthCondition.id.desc())))
        except Exception:
            return []

    def _to_condition_dict(self, data: HealthConditionCreate, index: int) -> dict:
        now = datetime.utcnow().isoformat()
        return {
            "id": index,
            "name": data.name,
            "severity": data.severity,
            "status": data.status,
            "diagnosed_at": data.diagnosed_at.isoformat() if data.diagnosed_at else None,
            "notes": data.notes,
            "source": data.source,
            "is_active": data.is_active,
            "created_at": now,
            "updated_at": now,
        }

    def _normalize_condition(self, item, index: int) -> dict:
        if isinstance(item, str):
            now = datetime.utcnow().isoformat()
            return {
                "id": index,
                "name": item,
                "severity": None,
                "status": "active",
                "diagnosed_at": None,
                "notes": None,
                "source": "self_reported",
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }

        condition = dict(item or {})
        condition.setdefault("id", index)
        condition.setdefault("severity", None)
        condition.setdefault("status", "active")
        condition.setdefault("diagnosed_at", None)
        condition.setdefault("notes", None)
        condition.setdefault("source", "self_reported")
        condition.setdefault("is_active", True)
        condition.setdefault("created_at", datetime.utcnow().isoformat())
        condition.setdefault("updated_at", condition["created_at"])
        return condition

    def _to_object(self, condition: dict, user_id: int):
        return SimpleNamespace(user_id=user_id, **condition)
