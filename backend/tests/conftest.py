"""Shared pytest fixtures for ApexGrid backend tests."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TEST_DIR = Path(tempfile.mkdtemp(prefix="apexgrid_tests_"))
os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-apexgrid-suite"
os.environ["DATABASE_URL"] = f"sqlite:///{(_TEST_DIR / 'test.db').as_posix()}"
os.environ["CACHE_DIR"] = str(_TEST_DIR / "cache")
os.environ["ENABLE_FASTF1"] = "false"
os.environ["GEMINI_API_KEY"] = "test-gemini-key"
os.environ["AI_USER_RATE_LIMIT_PER_MIN"] = "100"
os.environ["AI_IP_RATE_LIMIT_PER_MIN"] = "200"

from ai.gemini_client import error_budget
from cache import reset_cache_for_tests
from config import get_settings
from database import Base, SessionLocal, engine
from main import app
from rate_limit import rate_limiter
from seed import seed_initial_data


@pytest.fixture(autouse=True)
def reset_state():
    get_settings.cache_clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)
    rate_limiter.reset()
    error_budget.reset()
    reset_cache_for_tests()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def register_and_get_headers(client: TestClient, username: str = "testdriver", email: str = "driver@test.dev") -> dict[str, str]:
    resp = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "StrongPassword123!",
            "favorite_driver": "ANT",
            "favorite_team": "Mercedes",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
