from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_db
from app.db import models  # noqa: F401
from app.db.base import Base
from app.domains.profile.models import User
from app.main import app


def test_exercise_plan_create_list_complete_and_delete() -> None:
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

    client = TestClient(app)
    app.dependency_overrides[get_db] = override_get_db
    try:
        create_response = client.post(
            "/api/v1/exercise/plan",
            json={
                "user_id": user_id,
                "plan_date": "2026-05-18",
                "exercise_name": "快走",
                "description": "小区外环中低强度",
                "plan_time": "19:30",
            },
        )
        assert create_response.status_code == 200
        created = create_response.json()
        plan_id = created["id"]
        assert created["title"] == "快走"
        assert created["detail"] == "小区外环中低强度"
        assert created["duration"] == "19:30"
        assert created["completed"] is False

        list_response = client.get(
            "/api/v1/exercise/plan",
            params={"user_id": user_id, "plan_date": "2026-05-18"},
        )
        assert list_response.status_code == 200
        assert [item["id"] for item in list_response.json()["plan"]] == [plan_id]

        completion_response = client.post(
            "/api/v1/exercise/plan/completion",
            json={
                "user_id": user_id,
                "plan_date": "2026-05-18",
                "plan": [{"id": str(plan_id), "completed": True}],
            },
        )
        assert completion_response.status_code == 200
        assert completion_response.json()[0]["completed"] is True

        delete_response = client.delete(
            f"/api/v1/exercise/plan/{plan_id}",
            params={"user_id": user_id},
        )
        assert delete_response.status_code == 204

        empty_response = client.get(
            "/api/v1/exercise/plan",
            params={"user_id": user_id, "plan_date": "2026-05-18"},
        )
        assert empty_response.status_code == 200
        assert empty_response.json()["plan"] == []
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
