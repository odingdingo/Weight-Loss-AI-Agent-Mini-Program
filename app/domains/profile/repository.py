from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.profile.models import User
from app.domains.profile.schemas import UserCreate, UserUpdate


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, data: UserCreate) -> User:
        user = User(**data.model_dump())
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def get(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def get_by_phone_number(self, phone_number: str) -> User | None:
        return self.db.scalar(select(User).where(User.phone_number == phone_number))

    def get_by_external_id(self, external_id: str) -> User | None:
        return self.db.scalar(select(User).where(User.external_id == external_id))

    def update(self, user: User, data: UserUpdate) -> User:
        for key, value in data.model_dump(
            exclude_unset=True,
            exclude={"medical_conditions_text"},
        ).items():
            setattr(user, key, value)
        self.db.commit()
        self.db.refresh(user)
        return user

    def list(self, limit: int = 50) -> list[User]:
        return list(self.db.scalars(select(User).order_by(User.id.desc()).limit(limit)))
