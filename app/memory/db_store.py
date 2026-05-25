import json
from collections.abc import Sequence

from langchain_core.chat_history import BaseChatMessageHistory, get_buffer_string
from langchain_core.messages import AIMessage, BaseMessage, ChatMessage, HumanMessage, SystemMessage
from sqlalchemy.orm import Session

from app.memory.base import BaseMemoryStore, MemorySnapshot
from app.memory.models import LongTermMemory, MemoryMessage

SHORT_TERM_LIMIT = 10
LONG_TERM_LIST_LIMIT = 8
LONG_TERM_TEXT_LIMIT = 240

GOAL_TOKENS = ("goal", "want", "plan", "hope", "target", "目标", "想", "希望", "计划", "打算")
PREFERENCE_TOKENS = ("prefer", "like", "dislike", "habit", "喜欢", "不喜欢", "偏好", "习惯")
HEALTH_NOTE_TOKENS = (
    "allergy",
    "pain",
    "doctor",
    "blood pressure",
    "diabetes",
    "过敏",
    "疼",
    "痛",
    "医生",
    "高血压",
    "糖尿病",
    "胃",
    "膝",
)


class SQLAlchemyChatMessageHistory(BaseChatMessageHistory):
    """LangChain chat history backed by the existing memory_messages table."""

    def __init__(
        self,
        db: Session,
        user_id: int,
        session_id: str | None = None,
        limit: int | None = None,
        commit_on_add: bool = True,
    ) -> None:
        self.db = db
        self.user_id = user_id
        self.session_id = session_id
        self.limit = limit
        self.commit_on_add = commit_on_add

    @property
    def messages(self) -> list[BaseMessage]:
        query = self._query().order_by(MemoryMessage.id.desc())
        if self.limit is not None:
            query = query.limit(self.limit)
        rows = list(reversed(query.all()))
        return [_row_to_message(row) for row in rows]

    def add_messages(self, messages: Sequence[BaseMessage]) -> None:
        self.db.add_all(
            [
                MemoryMessage(
                    user_id=self.user_id,
                    session_id=self.session_id,
                    role=_message_role(message),
                    content=_message_content_to_text(message.content),
                )
                for message in messages
            ]
        )
        if self.commit_on_add:
            self.db.commit()

    def clear(self) -> None:
        self._query().delete(synchronize_session=False)
        self.db.commit()

    def _query(self):
        query = self.db.query(MemoryMessage).filter(MemoryMessage.user_id == self.user_id)
        if self.session_id is None:
            return query.filter(MemoryMessage.session_id.is_(None))
        return query.filter(MemoryMessage.session_id == self.session_id)


class DatabaseMemoryStore(BaseMemoryStore):
    """Persistent LangChain short-term history and summarized long-term memory."""

    def __init__(
        self,
        db: Session,
        short_term_limit: int = SHORT_TERM_LIMIT,
        use_llm_long_term: bool = True,
    ) -> None:
        self.db = db
        self.short_term_limit = short_term_limit
        self.use_llm_long_term = use_llm_long_term

    def chat_history(self, user_id: int, session_id: str | None = None) -> SQLAlchemyChatMessageHistory:
        return SQLAlchemyChatMessageHistory(
            self.db,
            user_id=user_id,
            session_id=session_id,
            limit=self.short_term_limit,
        )

    def load(self, user_id: int, session_id: str | None = None) -> MemorySnapshot:
        messages = self.chat_history(user_id, session_id).messages
        long_term = self._get_long_term(user_id)
        return MemorySnapshot(
            short_term=[_format_message(message) for message in messages],
            short_term_messages=messages,
            short_term_buffer=get_buffer_string(messages),
            long_term_summary=long_term.summary if long_term else None,
            preferences=(long_term.preferences or {}) if long_term else {},
        )

    def append(
        self,
        user_id: int,
        content: str,
        session_id: str | None = None,
        role: str = "note",
    ) -> None:
        message = _role_content_to_message(role, content)
        SQLAlchemyChatMessageHistory(self.db, user_id, session_id).add_messages([message])

    def append_turn(
        self,
        user_id: int,
        user_message: str,
        assistant_message: str,
        session_id: str | None = None,
    ) -> None:
        SQLAlchemyChatMessageHistory(
            self.db,
            user_id,
            session_id,
            commit_on_add=False,
        ).add_messages(
            [
                HumanMessage(content=user_message),
                AIMessage(content=assistant_message),
            ]
        )
        self._refresh_long_term(user_id, user_message, assistant_message)
        self.db.commit()

    def _get_long_term(self, user_id: int) -> LongTermMemory | None:
        return self.db.query(LongTermMemory).filter(LongTermMemory.user_id == user_id).one_or_none()

    def _refresh_long_term(self, user_id: int, user_message: str, assistant_message: str) -> None:
        long_term = self._get_long_term(user_id)
        if long_term is None:
            long_term = LongTermMemory(user_id=user_id, preferences={}, message_count=0)
            self.db.add(long_term)

        current = long_term.preferences or {}
        memory = None
        if self.use_llm_long_term:
            memory = _llm_updated_memory(current, long_term.summary, user_message, assistant_message)
        if memory is None:
            memory = _heuristic_updated_memory(current, user_message, assistant_message)

        long_term.preferences = _normalized_memory_lists(memory)
        long_term.summary = memory.get("summary") or _build_summary(long_term.preferences)
        long_term.message_count = (long_term.message_count or 0) + 2


def _llm_updated_memory(
    current: dict,
    current_summary: str | None,
    user_message: str,
    assistant_message: str,
) -> dict | None:
    try:
        from app.llm.factory import get_chat_model

        response = get_chat_model().bind(temperature=0, timeout=30).invoke(
            [
                SystemMessage(
                    content=(
                        "你是健康管理 Agent 的长期记忆管理器。"
                        "只提取稳定、后续对个性化健康建议有用的信息，"
                        "例如目标、偏好、禁忌、基础健康注意事项和最近关键对话。"
                        "不要记录无意义寒暄，不要编造用户没有明确表达的信息。"
                        "只返回 JSON，不要 Markdown。格式："
                        '{"summary":"长期记忆摘要",'
                        '"preferences":["偏好"],"goals":["目标"],'
                        '"health_notes":["健康注意事项"],'
                        '"recent_user_notes":["用户近期关键信息"],'
                        '"recent_turns":["user=...; assistant=..."]}'
                    ),
                ),
                HumanMessage(
                    content=(
                        f"当前摘要：{current_summary or ''}\n"
                        f"当前结构化记忆：{json.dumps(current, ensure_ascii=False)}\n"
                        f"新用户消息：{user_message}\n"
                        f"新助手回复：{_strip_disclaimer(assistant_message)}"
                    ),
                ),
            ]
        )
        payload = _extract_json_object(_message_content_to_text(response.content))
        if not isinstance(payload, dict):
            return None
        merged = _merge_memory(current, payload)
        merged["summary"] = _compact_text(str(payload.get("summary") or ""), limit=500)
        return merged
    except Exception:
        return None


def _merge_memory(current: dict, update: dict) -> dict[str, list[str] | str]:
    memory: dict[str, list[str] | str] = _normalized_memory_lists(current)
    for key in ("preferences", "goals", "health_notes", "recent_user_notes", "recent_turns"):
        for item in update.get(key) or []:
            _append_unique(memory[key], _compact_text(str(item)))
    return memory


def _heuristic_updated_memory(
    current: dict,
    user_message: str,
    assistant_message: str,
) -> dict[str, list[str] | str]:
    memory = _normalized_memory_lists(current)
    user_note = _compact_text(user_message)
    assistant_note = _compact_text(_strip_disclaimer(assistant_message), limit=180)
    user_message_lower = user_message.lower()

    _append_unique(memory["recent_user_notes"], user_note)
    _append_unique(memory["recent_turns"], f"user={user_note}; assistant={assistant_note}", limit=5)

    if _contains_any(user_message_lower, GOAL_TOKENS):
        _append_unique(memory["goals"], user_note)
    if _contains_any(user_message_lower, PREFERENCE_TOKENS):
        _append_unique(memory["preferences"], user_note)
    if _contains_any(user_message_lower, HEALTH_NOTE_TOKENS):
        _append_unique(memory["health_notes"], user_note)

    return memory


def _normalized_memory_lists(current: dict) -> dict[str, list[str]]:
    return {
        "preferences": list(current.get("preferences") or []),
        "goals": list(current.get("goals") or []),
        "health_notes": list(current.get("health_notes") or []),
        "recent_user_notes": list(current.get("recent_user_notes") or []),
        "recent_turns": list(current.get("recent_turns") or []),
    }


def _build_summary(memory: dict[str, list[str]]) -> str:
    sections = []
    if memory.get("goals"):
        sections.append("goals: " + " | ".join(memory["goals"][-3:]))
    if memory.get("preferences"):
        sections.append("preferences: " + " | ".join(memory["preferences"][-3:]))
    if memory.get("health_notes"):
        sections.append("health_notes: " + " | ".join(memory["health_notes"][-3:]))
    if memory.get("recent_turns"):
        sections.append("recent_turns: " + " | ".join(memory["recent_turns"][-3:]))
    return "\n".join(sections)


def _row_to_message(row: MemoryMessage) -> BaseMessage:
    return _role_content_to_message(row.role, row.content)


def _role_content_to_message(role: str, content: str) -> BaseMessage:
    if role in {"user", "human"}:
        return HumanMessage(content=content)
    if role in {"assistant", "ai"}:
        return AIMessage(content=content)
    if role == "system":
        return SystemMessage(content=content)
    return ChatMessage(role=role, content=content)


def _message_role(message: BaseMessage) -> str:
    if isinstance(message, HumanMessage):
        return "user"
    if isinstance(message, AIMessage):
        return "assistant"
    if isinstance(message, SystemMessage):
        return "system"
    if isinstance(message, ChatMessage):
        return message.role
    return message.type


def _format_message(message: BaseMessage) -> str:
    return f"{_message_role(message)}: {_message_content_to_text(message.content)}"


def _message_content_to_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(part for part in parts if part)
    return str(content or "")


def _extract_json_object(text_value: str) -> dict:
    cleaned = text_value.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```json").removeprefix("```").strip()
        cleaned = cleaned.removesuffix("```").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end >= start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _contains_any(text: str, tokens: tuple[str, ...]) -> bool:
    return any(token in text for token in tokens)


def _append_unique(items: list[str], value: str, limit: int = LONG_TERM_LIST_LIMIT) -> None:
    if not value:
        return
    if value in items:
        items.remove(value)
    items.append(value)
    del items[:-limit]


def _compact_text(text: str, limit: int = LONG_TERM_TEXT_LIMIT) -> str:
    compacted = " ".join(text.split())
    if len(compacted) <= limit:
        return compacted
    return compacted[: limit - 3] + "..."


def _strip_disclaimer(text: str) -> str:
    paragraphs = text.split("\n\n", 1)
    if paragraphs and paragraphs[0].startswith("以下内容仅用于日常生活方式管理"):
        return paragraphs[1] if len(paragraphs) > 1 else ""
    return text
