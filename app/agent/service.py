from sqlalchemy.orm import Session

from app.agent.graph import build_health_agent_graph
from app.domains.chat.schemas import ChatRequest, ChatResponse
from app.memory.db_store import DatabaseMemoryStore


def _format_user_message_for_memory(message: str, image_urls: list[str]) -> str:
    cleaned_urls = [url.strip() for url in image_urls if url.strip()]
    if not cleaned_urls:
        return message

    image_text = "\n".join(f"图片URL：{url}" for url in cleaned_urls)
    return f"{message}\n{image_text}" if message.strip() else image_text


class HealthAgentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def chat(self, payload: ChatRequest) -> ChatResponse:
        graph = build_health_agent_graph(self.db)
        state = graph.invoke(
            {
                "user_id": payload.user_id,
                "session_id": payload.session_id,
                "message": payload.message,
                "image_urls": payload.image_urls,
            }
        )
        DatabaseMemoryStore(self.db).append_turn(
            payload.user_id,
            _format_user_message_for_memory(payload.message, payload.image_urls),
            state["answer"],
            payload.session_id,
        )
        return ChatResponse(
            user_id=payload.user_id,
            session_id=payload.session_id,
            answer=state["answer"],
            applied_constraints=state.get("constraints", {}).get("matched_conditions", []),
            retrieved_knowledge=state.get("knowledge", []),
        )
