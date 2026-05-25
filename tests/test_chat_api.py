from datetime import date
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_db
from app.db import models  # noqa: F401
from app.db.base import Base
from app.domains.health_conditions.models import HealthCondition
from app.domains.health_logs.models import HealthLog
from app.domains.profile.models import User
from app.main import app


class ContextAwareAgent:
    def invoke(self, payload):
        prompt = payload["messages"][0].content
        assert "Demo User" in prompt
        assert "高血压" in prompt
        assert "睡眠不足" in prompt
        return {
            "messages": [
                {
                    "role": "assistant",
                    "content": "今天建议选择低冲击快走 20 分钟，并注意低盐饮食。",
                }
            ]
        }


class MemoryChatModel:
    def bind(self, **kwargs):
        return self

    def invoke(self, messages):
        return SimpleNamespace(
            content=(
                '{"summary":"用户有高血压，偏好快走。",'
                '"preferences":["喜欢快走"],'
                '"goals":[],"health_notes":["高血压"],'
                '"recent_user_notes":["今天适合怎么运动"],'
                '"recent_turns":["user=运动; assistant=快走"]}'
            )
        )


def test_chat_api_returns_llm_answer_with_user_context(monkeypatch) -> None:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    db = TestingSessionLocal()
    try:
        user = User(
            name="Demo User",
            goals="稳定睡眠",
            preferences="喜欢快走",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        db.add_all(
            [
                HealthCondition(user_id=user.id, name="高血压", severity="mild"),
                HealthLog(
                    user_id=user.id,
                    log_date=date(2026, 5, 13),
                    sleep_hours=5.5,
                    notes="睡眠不足",
                ),
            ]
        )
        db.commit()
    finally:
        db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    monkeypatch.setattr(
        "app.agent.nodes._build_langchain_response_agent",
        lambda system_prompt: ContextAwareAgent(),
    )
    monkeypatch.setattr("app.llm.factory.get_chat_model", lambda: MemoryChatModel())
    monkeypatch.setattr("app.agent.nodes.RAGService.retrieve", lambda self, query, top_k=3: [])
    app.dependency_overrides[get_db] = override_get_db

    try:
        response = TestClient(app).post(
            "/api/v1/chat",
            json={
                "user_id": 1,
                "session_id": "api-test-session",
                "message": "我今天适合怎么运动？",
            },
        )
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == 1
    assert body["session_id"] == "api-test-session"
    assert "低冲击快走" in body["answer"]
    assert body["applied_constraints"] == ["hypertension"]
