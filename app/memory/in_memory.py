from collections import defaultdict

from langchain_core.chat_history import InMemoryChatMessageHistory, get_buffer_string
from langchain_core.messages import AIMessage, BaseMessage, ChatMessage, HumanMessage, SystemMessage

from app.memory.base import BaseMemoryStore, MemorySnapshot


class InMemoryStore(BaseMemoryStore):
    def __init__(self) -> None:
        self._histories: dict[str, InMemoryChatMessageHistory] = defaultdict(
            InMemoryChatMessageHistory
        )

    def _key(self, user_id: int, session_id: str | None) -> str:
        return f"{user_id}:{session_id or 'default'}"

    def chat_history(self, user_id: int, session_id: str | None = None) -> InMemoryChatMessageHistory:
        return self._histories[self._key(user_id, session_id)]

    def load(self, user_id: int, session_id: str | None = None) -> MemorySnapshot:
        messages = self.chat_history(user_id, session_id).messages[-10:]
        return MemorySnapshot(
            short_term=[_format_message(message) for message in messages],
            short_term_messages=messages,
            short_term_buffer=get_buffer_string(messages),
        )

    def append(
        self,
        user_id: int,
        content: str,
        session_id: str | None = None,
        role: str = "note",
    ) -> None:
        self.chat_history(user_id, session_id).add_message(_role_content_to_message(role, content))


def _role_content_to_message(role: str, content: str) -> BaseMessage:
    if role in {"user", "human"}:
        return HumanMessage(content=content)
    if role in {"assistant", "ai"}:
        return AIMessage(content=content)
    if role == "system":
        return SystemMessage(content=content)
    return ChatMessage(role=role, content=content)


def _format_message(message: BaseMessage) -> str:
    role = "user" if isinstance(message, HumanMessage) else "assistant" if isinstance(message, AIMessage) else message.type
    return f"{role}: {message.content}"
