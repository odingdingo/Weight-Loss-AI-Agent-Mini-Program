from sqlalchemy import inspect, text

from app.db.session import engine


def main() -> None:
    with engine.begin() as conn:
        inspector = inspect(conn)
        table_names = inspector.get_table_names()
        if "users" not in table_names:
            print("users table does not exist; run scripts/create_tables.py first.")
            return

        columns = {column["name"] for column in inspector.get_columns("users")}
        dialect = engine.dialect.name

        if dialect != "mysql":
            print(f"Skipping migration for unsupported dialect: {dialect}")
            return

        add_column(conn, columns, "age", "INT NULL")
        add_column(conn, columns, "target_weight_kg", "FLOAT NULL")
        add_column(conn, columns, "medical_conditions", "JSON NULL")
        add_column(conn, columns, "phone_number", "VARCHAR(32) NULL")
        add_column(conn, columns, "avatar_url", "VARCHAR(512) NULL")
        add_unique_index(conn, "users", "ix_users_phone_number", "phone_number")

        print("users table migration completed.")


def add_column(conn, columns: set[str], name: str, definition: str) -> None:
    if name in columns:
        return
    conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {definition}"))
    columns.add(name)


def add_unique_index(conn, table_name: str, index_name: str, column_name: str) -> None:
    inspector = inspect(conn)
    indexes = {index["name"] for index in inspector.get_indexes(table_name)}
    if index_name in indexes:
        return
    conn.execute(text(f"CREATE UNIQUE INDEX {index_name} ON {table_name} ({column_name})"))


if __name__ == "__main__":
    main()
