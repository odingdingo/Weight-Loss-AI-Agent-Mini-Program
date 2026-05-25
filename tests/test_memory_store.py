from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.domains.profile.models import User
from app.memory.db_store import DatabaseMemoryStore


def _session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    db.add(User(external_id="memory-test-user", name="Memory User"))
    db.commit()
    return db


def test_database_memory_store_persists_short_term_by_session() -> None:
    db = _session()
    try:
        store = DatabaseMemoryStore(db, short_term_limit=4, use_llm_long_term=False)

        store.append_turn(1, "first session message", "first answer", session_id="s1")
        store.append_turn(1, "second session message", "second answer", session_id="s2")

        snapshot = store.load(1, session_id="s1")

        assert snapshot.short_term == ["user: first session message", "assistant: first answer"]
        assert isinstance(snapshot.short_term_messages[0], HumanMessage)
        assert isinstance(snapshot.short_term_messages[1], AIMessage)
        assert "Human: first session message" in snapshot.short_term_buffer
    finally:
        db.close()


def test_database_memory_store_updates_long_term_memory() -> None:
    db = _session()
    try:
        store = DatabaseMemoryStore(db, use_llm_long_term=False)

        store.append_turn(
            1,
            "我喜欢快走，目标是改善睡眠，但是膝盖有时会痛",
            "建议选择低冲击运动。",
        )

        snapshot = store.load(1)

        assert "快走" in snapshot.long_term_summary
        assert "改善睡眠" in snapshot.preferences["goals"][0]
        assert "膝盖" in snapshot.preferences["health_notes"][0]
        assert snapshot.short_term[-2:] == [
            "user: 我喜欢快走，目标是改善睡眠，但是膝盖有时会痛",
            "assistant: 建议选择低冲击运动。",
        ]
    finally:
        db.close()


def test_database_memory_store_can_update_long_term_with_langchain_model(monkeypatch) -> None:
    db = _session()
    try:
        class FakeChatModel:
            def bind(self, **kwargs):
                return self

            def invoke(self, messages):
                return SimpleNamespace(
                    content=(
                        '{"summary":"用户喜欢快走，目标是改善睡眠，膝盖偶尔疼。",'
                        '"preferences":["喜欢快走"],'
                        '"goals":["改善睡眠"],'
                        '"health_notes":["膝盖偶尔疼"],'
                        '"recent_user_notes":["喜欢快走，想改善睡眠"],'
                        '"recent_turns":["user=喜欢快走; assistant=低冲击运动"]}'
                    )
                )

        monkeypatch.setattr("app.llm.factory.get_chat_model", lambda: FakeChatModel())
        store = DatabaseMemoryStore(db)

        store.append_turn(
            1,
            "我喜欢快走，目标是改善睡眠，但是膝盖有时会痛",
            "建议选择低冲击运动。",
        )

        snapshot = store.load(1)

        assert snapshot.long_term_summary == "用户喜欢快走，目标是改善睡眠，膝盖偶尔疼。"
        assert snapshot.preferences["preferences"] == ["喜欢快走"]
        assert snapshot.preferences["goals"] == ["改善睡眠"]
        assert snapshot.preferences["health_notes"] == ["膝盖偶尔疼"]
    finally:
        db.close()
