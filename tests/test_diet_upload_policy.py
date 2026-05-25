import base64
import json
from datetime import date
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_db
from app.db import models  # noqa: F401
from app.db.base import Base
from app.domains.diet.schemas import DietImageUploadPolicyRequest
from app.domains.diet.service import DietService
from app.domains.profile.models import User
from app.main import app


class DietAnalysisLLMClient:
    def __init__(self) -> None:
        self.messages = []
        self.bound_options = {}

    def bind(self, **kwargs):
        self.bound_options = kwargs
        return self

    def invoke(self, messages):
        self.messages = messages
        user_content = messages[-1].content
        assert user_content[0] == {
            "type": "image_url",
            "image_url": {"url": "https://example.com/lunch.png"},
        }
        assert "今日最大摄入：1200 kcal" in user_content[1]["text"]
        assert "本次餐前今日已估算摄入：500 kcal" in user_content[1]["text"]
        return SimpleNamespace(
            content=json.dumps(
                {
                    "recognized_items": [
                        {
                            "name": "鸡胸肉沙拉",
                            "category": "高蛋白轻食",
                            "estimated_grams": 280,
                            "estimated_kcal": 420,
                            "confidence": 0.82,
                        }
                    ],
                    "total_calories_kcal": 420,
                    "total_weight_g": 280,
                    "advice": "本餐后还剩约 280 kcal，下一顿建议选择低油蔬菜和少量蛋白。",
                },
                ensure_ascii=False,
            )
        )


def test_diet_upload_policy_uses_daily_oss_prefix(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.domains.diet.service.settings",
        SimpleNamespace(
            aliyun_access_key_id="test-access-key-id",
            aliyun_access_key_secret="test-access-key-secret",
            aliyun_oss_bucket="health-agent",
            aliyun_oss_endpoint="oss-cn-beijing.aliyuncs.com",
            aliyun_oss_diet_prefix="miniapp",
            aliyun_oss_upload_policy_expires_seconds=600,
            aliyun_oss_upload_max_bytes=10 * 1024 * 1024,
        ),
    )

    result = DietService().build_image_upload_policy(
        DietImageUploadPolicyRequest(
            user_id=1,
            filename="meal.png",
            content_type="image/png",
            meal_date=date(2026, 5, 18),
        )
    )

    assert result.upload_url == "https://health-agent.oss-cn-beijing.aliyuncs.com"
    assert result.object_key.startswith("miniapp/userdata/1/diet/2026-05-18/")
    assert result.object_key.endswith(".png")
    assert result.image_url == f"{result.upload_url}/{result.object_key}"
    assert result.form_data["key"] == result.object_key
    assert result.form_data["OSSAccessKeyId"] == "test-access-key-id"
    assert result.form_data["Signature"]
    assert result.form_data["success_action_status"] == "201"
    assert result.form_data["Content-Type"] == "image/png"

    policy = json.loads(base64.b64decode(result.form_data["policy"]).decode("utf-8"))
    assert ["starts-with", "$key", "miniapp/userdata/1/diet/2026-05-18/"] in policy["conditions"]
    assert ["starts-with", "$Content-Type", "image/"] in policy["conditions"]
    assert ["content-length-range", 1, 10 * 1024 * 1024] in policy["conditions"]


def test_create_diet_log_api_persists_uploaded_image_url() -> None:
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

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).post(
            "/api/v1/diet/logs",
            json={
                "user_id": user_id,
                "meal_date": "2026-05-18",
                "meal_type": "早餐",
                "image_url": "https://health-agent.oss-cn-beijing.aliyuncs.com/miniapp/userdata/1/diet/2026-05-18/meal.png",
            },
        )
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == user_id
    assert body["meal_date"] == "2026-05-18"
    assert body["meal_type"] == "早餐"
    assert body["status"] == "pending_review"
    assert body["image_url"].endswith("/miniapp/userdata/1/diet/2026-05-18/meal.png")


def test_list_diet_logs_api_filters_by_user_and_meal_date() -> None:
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
        other_user = User(name="Other User", gender="unknown")
        db.add_all([user, other_user])
        db.commit()
        db.refresh(user)
        db.refresh(other_user)
        user_id = user.id
        other_user_id = other_user.id
    finally:
        db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    client = TestClient(app)
    app.dependency_overrides[get_db] = override_get_db
    try:
        client.post(
            "/api/v1/diet/logs",
            json={
                "user_id": user_id,
                "meal_date": "2026-05-18",
                "meal_type": "早餐",
                "image_url": "https://example.com/breakfast.png",
            },
        )
        client.post(
            "/api/v1/diet/logs",
            json={
                "user_id": user_id,
                "meal_date": "2026-05-17",
                "meal_type": "晚餐",
                "image_url": "https://example.com/dinner.png",
            },
        )
        client.post(
            "/api/v1/diet/logs",
            json={
                "user_id": other_user_id,
                "meal_date": "2026-05-18",
                "meal_type": "中餐",
                "image_url": "https://example.com/other-lunch.png",
            },
        )

        response = client.get(
            f"/api/v1/diet/users/{user_id}/logs",
            params={"meal_date": "2026-05-18"},
        )
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["meal_type"] == "早餐"
    assert body[0]["image_url"] == "https://example.com/breakfast.png"


def test_analyze_diet_log_api_saves_llm_nutrition_result(monkeypatch) -> None:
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

    client = DietAnalysisLLMClient()
    monkeypatch.setattr("app.domains.diet.service.get_chat_model", lambda: client)

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    test_client = TestClient(app)
    app.dependency_overrides[get_db] = override_get_db
    try:
        test_client.post(
            "/api/v1/diet/logs",
            json={
                "user_id": user_id,
                "meal_date": "2026-05-18",
                "meal_type": "早餐",
                "image_url": "https://example.com/breakfast.png",
                "total_calories_kcal": 500,
            },
        )
        response = test_client.post(
            "/api/v1/diet/logs/analyze",
            json={
                "user_id": user_id,
                "meal_date": "2026-05-18",
                "meal_type": "中餐",
                "image_url": "https://example.com/lunch.png",
                "daily_calorie_limit_kcal": 1200,
            },
        )
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "estimated"
    assert body["meal_type"] == "中餐"
    assert body["total_calories_kcal"] == 420
    assert body["total_weight_g"] == 280
    assert body["recognized_items"][0]["name"] == "鸡胸肉沙拉"
    assert "下一顿建议" in body["advice"]
