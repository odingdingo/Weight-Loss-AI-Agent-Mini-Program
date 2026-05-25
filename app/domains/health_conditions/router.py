from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.domains.health_conditions.schemas import HealthConditionCreate, HealthConditionRead
from app.domains.health_conditions.service import HealthConditionService

router = APIRouter(prefix="/health-conditions", tags=["health_conditions"])


@router.post("", response_model=HealthConditionRead)
def create_condition(payload: HealthConditionCreate, db: Session = Depends(get_db)):
    return HealthConditionService(db).create_condition(payload)


@router.get("/users/{user_id}", response_model=list[HealthConditionRead])
def list_user_conditions(user_id: int, active_only: bool = True, db: Session = Depends(get_db)):
    return HealthConditionService(db).list_user_conditions(user_id, active_only)

