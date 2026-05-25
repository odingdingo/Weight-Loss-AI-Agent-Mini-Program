from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from langchain_core.messages import BaseMessage


@dataclass
class MemorySnapshot:
    short_term: list[str] = field(default_factory=list)
    short_term_messages: list[BaseMessage] = field(default_factory=list)
    short_term_buffer: str = ""
    long_term_summary: str | None = None
    preferences: dict = field(default_factory=dict)


class BaseMemoryStore(ABC):
    @abstractmethod
    def load(self, user_id: int, session_id: str | None = None) -> MemorySnapshot:
        raise NotImplementedError

    @abstractmethod
    def append(
        self,
        user_id: int,
        content: str,
        session_id: str | None = None,
        role: str = "note",
    ) -> None:
        raise NotImplementedError

    def append_turn(
        self,
        user_id: int,
        user_message: str,
        assistant_message: str,
        session_id: str | None = None,
    ) -> None:
        self.append(user_id, user_message, session_id, role="user")
        self.append(user_id, assistant_message, session_id, role="assistant")
