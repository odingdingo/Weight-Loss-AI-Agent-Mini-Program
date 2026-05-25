import argparse

from app.db.init_db import create_tables, drop_tables


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create database tables.")
    parser.add_argument(
        "--drop-first",
        action="store_true",
        help="Drop legacy/current project tables before creating the simplified schema.",
    )
    args = parser.parse_args()

    if args.drop_first:
        drop_tables()
        print("Existing project tables dropped.")

    create_tables()
    print("Database tables created.")
