from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_db
from app.db import models  # noqa: F401
from app.db.base import Base
from app.domains.profile.models import User
from app.main import app


def test_update_profile_user() -> None:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    db = TestingSessionLocal()
    try:
        user = User(name="Old Name", gender="unknown")
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id
    finally:
        db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).put(
            f"/api/v1/profiles/users/{user_id}",
            json={
                "name": "New Name",
                "gender": "female",
                "height_cm": 168,
                "weight_kg": 56,
                "target_weight_kg": 52.5,
                "medical_conditions": [
                    {
                        "name": "高血压",
                        "notes": "自报，需低盐和中低强度运动",
                        "severity": None,
                        "is_active": True,
                    }
                ],
                "lifestyle": "规律办公",
                "goals": "提升睡眠质量",
                "preferences": "喜欢快走",
            },
        )
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user_id
    assert body["name"] == "New Name"
    assert body["height_cm"] == 168
    assert body["target_weight_kg"] == 52.5
    assert body["medical_conditions"][0]["name"] == "高血压"
    assert body["medical_conditions"][0]["notes"] == "自报，需低盐和中低强度运动"
    assert body["goals"] == "提升睡眠质量"


def test_update_profile_extracts_medical_conditions_from_text(monkeypatch) -> None:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    db = TestingSessionLocal()
    try:
        user = User(name="Demo User", gender="unknown")
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id
    finally:
        db.close()

    class FakeChatModel:
        def bind(self, **kwargs):
            return self

        def invoke(self, messages):
            return SimpleNamespace(
                content=(
                    '{"conditions":[{"name":"高血压","notes":"自报，需低盐和中低强度运动",'
                    '"severity":"mild","is_active":true}]}'
                )
            )

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    monkeypatch.setattr(
        "app.domains.profile.condition_extractor.get_chat_model",
        lambda: FakeChatModel(),
    )
    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).put(
            f"/api/v1/profiles/users/{user_id}",
            json={
                "name": "Demo User",
                "medical_conditions_text": "我有轻度高血压，自报需低盐和中低强度运动",
            },
        )
        profile_response = TestClient(app).get(f"/api/v1/profiles/users/{user_id}")
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert response.status_code == 200
    body = response.json()
    assert body["medical_conditions"][0]["name"] == "高血压"
    assert body["medical_conditions"][0]["severity"] == "mild"

    profile = profile_response.json()
    assert profile["medical_conditions"][0]["name"] == "高血压"
    assert profile["medical_conditions"][0]["severity"] == "mild"
