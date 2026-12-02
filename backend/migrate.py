"""Database schema creation and initial seed runner."""

from __future__ import annotations

from database import Base, SessionLocal, engine
from seed import seed_initial_data


def run_migrations() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)


if __name__ == "__main__":
    run_migrations()
    print("Database migrations and initial seed completed.")
