from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_db
from app.db import models  # noqa: F401
from app.db.base import Base
from app.main import app


def test_wechat_phone_login_creates_then_reuses_user() -> None:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        first_response = client.post(
            "/api/v1/auth/wechat/phone-login",
            json={"phone_number": "138 0013 8000", "nickname": "Demo"},
        )
        second_response = client.post(
            "/api/v1/auth/wechat/phone-login",
            json={"phone_number": "13800138000", "nickname": "Changed"},
        )
        me_response = client.get(
            "/api/v1/profiles/me",
            headers={"Authorization": f"Bearer {first_response.json()['access_token']}"},
        )
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_body["is_new_user"] is True
    assert second_body["is_new_user"] is False
    assert first_body["user"]["id"] == second_body["user"]["id"]
    assert first_body["user"]["phone_number"] == "13800138000"
    assert first_body["access_token"]
    assert first_body["token_type"] == "bearer"

    assert me_response.status_code == 200
    assert me_response.json()["id"] == first_body["user"]["id"]


def test_wechat_openid_login_creates_then_reuses_user(monkeypatch) -> None:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    monkeypatch.setattr(
        "app.domains.auth.wechat.WechatClient.get_openid",
        lambda _self, login_code: f"openid-{login_code}",
    )

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        first_response = client.post(
            "/api/v1/auth/wechat/login",
            json={"login_code": "demo-code"},
        )
        second_response = client.post(
            "/api/v1/auth/wechat/login",
            json={"login_code": "demo-code"},
        )
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_body["is_new_user"] is True
    assert second_body["is_new_user"] is False
    assert first_body["user"]["id"] == second_body["user"]["id"]
    assert first_body["user"]["external_id"] == "wechat:openid-demo-code"
    assert first_body["access_token"]
