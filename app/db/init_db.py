from app.db.base import Base
from app.db import models  # noqa: F401
from app.db.session import engine
from sqlalchemy import text


LEGACY_AND_CURRENT_TABLES = [
    "feedback_records",
    "plans",
    "routine_logs",
    "workout_logs",
    "exercise_records",
    "exercise_plans",
    "diet_logs",
    "health_logs",
    "health_conditions",
    "weight_records",
    "memory_messages",
    "long_term_memories",
    "users",
]


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


def drop_tables() -> None:
    with engine.begin() as conn:
        if engine.dialect.name == "mysql":
            conn.execute(text("SET FOREIGN_KEY_CHECKS=0"))

        for table_name in LEGACY_AND_CURRENT_TABLES:
            conn.execute(text(f"DROP TABLE IF EXISTS {table_name}"))

        if engine.dialect.name == "mysql":
            conn.execute(text("SET FOREIGN_KEY_CHECKS=1"))
