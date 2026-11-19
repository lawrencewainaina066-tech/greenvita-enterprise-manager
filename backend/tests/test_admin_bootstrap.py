import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import get_db as auth_get_db
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models import entities  # noqa: F401


@pytest.fixture()
def bootstrap_client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(settings, "bootstrap_admin_token", "test-bootstrap-token-with-at-least-32-chars")
    monkeypatch.setattr(settings, "bootstrap_admin_email", "admin@example.com")
    monkeypatch.setattr(settings, "bootstrap_admin_name", "Test Administrator")
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_bootstrap_rejects_missing_or_wrong_token(bootstrap_client):
    response = bootstrap_client.post(
        "/api/v1/auth/bootstrap",
        data={"username": "admin@example.com", "password": "Long-Strong-Password-42"},
    )
    assert response.status_code == 403


def test_bootstrap_rejects_unconfigured_email(bootstrap_client):
    response = bootstrap_client.post(
        "/api/v1/auth/bootstrap",
        data={"username": "other@example.com", "password": "Long-Strong-Password-42"},
        headers={"X-Bootstrap-Token": "test-bootstrap-token-with-at-least-32-chars"},
    )
    assert response.status_code == 403


def test_bootstrap_creates_one_admin_then_closes(bootstrap_client):
    headers = {"X-Bootstrap-Token": "test-bootstrap-token-with-at-least-32-chars"}
    data = {"username": "admin@example.com", "password": "Long-Strong-Password-42"}
    created = bootstrap_client.post("/api/v1/auth/bootstrap", data=data, headers=headers)
    assert created.status_code == 201
    assert created.json()["role"] == "admin"
    assert "hashed_password" not in created.json()

    repeated = bootstrap_client.post("/api/v1/auth/bootstrap", data=data, headers=headers)
    assert repeated.status_code == 409
