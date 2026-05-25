from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_db
from app.db import models  # noqa: F401
from app.db.base import Base
from app.domains.health_logs.models import WeightRecord
from app.domains.profile.models import User
from app.main import app


def test_list_user_weight_records_filters_by_date_range() -> None:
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
        db.add_all(
            [
                WeightRecord(user_id=user_id, record_date=date(2026, 4, 30), weight_kg=68.5),
                WeightRecord(user_id=user_id, record_date=date(2026, 5, 1), weight_kg=68.2),
                WeightRecord(user_id=user_id, record_date=date(2026, 5, 3), weight_kg=67.9),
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

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = TestClient(app).get(
            f"/api/v1/health-logs/users/{user_id}/weights",
            params={
                "start_date": "2026-05-01",
                "end_date": "2026-05-31",
            },
        )
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert response.status_code == 200
    body = response.json()
    assert [item["record_date"] for item in body] == ["2026-05-01", "2026-05-03"]
    assert [item["weight_kg"] for item in body] == [68.2, 67.9]
