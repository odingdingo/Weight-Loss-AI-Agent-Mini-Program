from collections.abc import Generator

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.domains.profile.models import User


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_optional_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AppError("Invalid authorization header", status_code=401)

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError("Invalid or expired token", status_code=401) from exc

    user = db.get(User, user_id)
    if not user:
        raise AppError("User not found", status_code=401)
    return user


def get_current_user(current_user: User | None = Depends(get_optional_current_user)) -> User:
    if not current_user:
        raise AppError("Authentication required", status_code=401)
    return current_user


def resolve_user_id(current_user: User | None, user_id: int | None) -> int:
    if current_user:
        return current_user.id
    if user_id is None:
        raise AppError("Authentication required", status_code=401)
    return user_id
