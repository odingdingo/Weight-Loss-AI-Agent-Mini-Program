from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agent.service import HealthAgentService
from app.core.deps import get_db, get_optional_current_user, resolve_user_id
from app.domains.chat.schemas import ChatRequest, ChatResponse
from app.domains.profile.models import User

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    payload = payload.model_copy(
        update={"user_id": resolve_user_id(current_user, payload.user_id)}
    )
    return HealthAgentService(db).chat(payload)
