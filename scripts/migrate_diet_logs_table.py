from sqlalchemy import inspect, text

from app.db.session import engine


def main() -> None:
    with engine.begin() as conn:
        inspector = inspect(conn)
        table_names = inspector.get_table_names()
        if "diet_logs" not in table_names:
            print("diet_logs table does not exist; run scripts/create_tables.py first.")
            return

        columns = {column["name"] for column in inspector.get_columns("diet_logs")}
        dialect = engine.dialect.name

        if dialect != "mysql":
            print(f"Skipping migration for unsupported dialect: {dialect}")
            return

        add_column(conn, columns, "meal_date", "DATE NULL")
        add_column(conn, columns, "image_url", "VARCHAR(512) NULL")
        add_column(conn, columns, "recognized_items", "JSON NULL")
        add_column(conn, columns, "total_calories_kcal", "FLOAT NULL")
        add_column(conn, columns, "total_weight_g", "FLOAT NULL")
        add_column(conn, columns, "advice", "TEXT NULL")
        add_column(
            conn,
            columns,
            "status",
            "VARCHAR(32) NOT NULL DEFAULT 'pending_review'",
        )
        add_column(
            conn,
            columns,
            "updated_at",
            "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
        )

        refreshed_columns = {column["name"] for column in inspect(conn).get_columns("diet_logs")}
        if {"meal_date", "log_date"}.issubset(refreshed_columns):
            conn.execute(text("UPDATE diet_logs SET meal_date = log_date WHERE meal_date IS NULL"))
        if "log_date" in refreshed_columns:
            conn.execute(text("ALTER TABLE diet_logs MODIFY COLUMN log_date DATE NULL"))
        if "foods" in refreshed_columns:
            conn.execute(text("ALTER TABLE diet_logs MODIFY COLUMN foods TEXT NULL"))

        print("diet_logs table migration completed.")


def add_column(conn, columns: set[str], name: str, definition: str) -> None:
    if name in columns:
        return
    conn.execute(text(f"ALTER TABLE diet_logs ADD COLUMN {name} {definition}"))
    columns.add(name)


if __name__ == "__main__":
    main()
