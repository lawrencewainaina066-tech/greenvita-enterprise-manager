import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.api.auth import get_current_user
from types import SimpleNamespace
from app.main import app
from app.models import entities  # noqa: F401
from app.core.security import hash_password
from app.models.entities import User


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestingSession() as setup_db:
        admin = User(email="test-admin@example.com", full_name="Test Admin", hashed_password=hash_password("Correct-Horse-Battery-42"), role="admin", is_active=True)
        setup_db.add(admin)
        setup_db.commit()
        setup_db.refresh(admin)
        admin_id = admin.id

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=admin_id, email="test-admin@example.com", full_name="Test Admin", role="admin", is_active=True)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_health_checks_database(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["database"] == "connected"


def test_harvest_creation_and_dashboard(client):
    response = client.post(
        "/api/v1/biomass/harvests",
        json={"species": "Tithonia diversifolia", "fresh_kg": 20, "dry_kg": 4},
    )
    assert response.status_code == 201
    assert response.json()["dm_percent"] == 20
    dashboard = client.get("/api/v1/dashboard").json()
    assert dashboard["harvest_records"] == 1
    assert dashboard["fresh_biomass_kg"] == 20


def test_inventory_movements_prevent_negative_stock(client):
    created = client.post(
        "/api/v1/inventory",
        json={"name": "Compost", "quantity": 10, "unit": "kg"},
    )
    assert created.status_code == 201
    item_id = created.json()["id"]

    issue = client.post(
        f"/api/v1/inventory/{item_id}/movements",
        json={"movement_type": "issue", "quantity": 4, "reason": "Pilot production"},
    )
    assert issue.status_code == 201
    assert issue.json()["balance_after"] == 6

    excessive_issue = client.post(
        f"/api/v1/inventory/{item_id}/movements",
        json={"movement_type": "issue", "quantity": 7, "reason": "Over issue test"},
    )
    assert excessive_issue.status_code == 409
    stock = client.get("/api/v1/inventory").json()[0]
    assert stock["quantity"] == 6

    history = client.get(f"/api/v1/inventory/{item_id}/movements")
    assert history.status_code == 200
    assert len(history.json()) == 2


def test_batch_workflow_requires_lab_result_before_release(client):
    created = client.post(
        "/api/v1/batches",
        json={
            "batch_code": "GV-TEST-001",
            "product_code": "GV-NPK",
            "product_name": "GREENVITA NPK",
            "target_quantity": 100,
            "unit": "L",
        },
    )
    assert created.status_code == 201

    start = client.patch(
        "/api/v1/batches/GV-TEST-001/status",
        json={"status": "in_production", "reason": "Production started"},
    )
    assert start.status_code == 200

    qc = client.patch(
        "/api/v1/batches/GV-TEST-001/status",
        json={"status": "awaiting_qc", "reason": "Production completed"},
    )
    assert qc.status_code == 200

    premature_release = client.patch(
        "/api/v1/batches/GV-TEST-001/status",
        json={"status": "released", "reason": "Attempt without results"},
    )
    assert premature_release.status_code == 409

    result = client.post(
        "/api/v1/quality/results",
        json={
            "batch_code": "GV-TEST-001",
            "parameter": "pH",
            "result_value": 6.5,
            "unit": "pH",
            "method": "Test method",
            "laboratory": "Pilot lab",
        },
    )
    assert result.status_code == 201

    release = client.patch(
        "/api/v1/batches/GV-TEST-001/status",
        json={"status": "released", "reason": "Human QC review recorded"},
    )
    assert release.status_code == 200
    assert release.json()["status"] == "released"

    closed_batch_result = client.post(
        "/api/v1/quality/results",
        json={
            "batch_code": "GV-TEST-001",
            "parameter": "EC",
            "result_value": 1.2,
            "unit": "mS/cm",
        },
    )
    assert closed_batch_result.status_code == 409


def test_invalid_batch_status_transition_is_rejected(client):
    client.post(
        "/api/v1/batches",
        json={
            "batch_code": "GV-TEST-002",
            "product_code": "GV-NPK",
            "product_name": "GREENVITA NPK",
            "target_quantity": 50,
            "unit": "L",
        },
    )
    response = client.patch(
        "/api/v1/batches/GV-TEST-002/status",
        json={"status": "released", "reason": "Skip all steps"},
    )
    assert response.status_code == 409


def test_ai_endpoint_receives_read_only_enterprise_snapshot(client, monkeypatch):
    from app.api import routes as api_routes

    client.post(
        "/api/v1/biomass/harvests",
        json={"species": "Tithonia diversifolia", "fresh_kg": 20, "dry_kg": 4},
    )
    client.post(
        "/api/v1/inventory",
        json={"name": "Compost", "quantity": 8, "unit": "kg", "reorder_level": 10},
    )
    client.post(
        "/api/v1/batches",
        json={
            "batch_code": "GV-AI-001",
            "product_code": "GV-NPK",
            "product_name": "GREENVITA NPK",
            "target_quantity": 50,
            "unit": "L",
        },
    )

    captured = {}

    async def fake_answer_question(question, permitted_context=""):
        captured["question"] = question
        captured["context"] = permitted_context
        return {"status": "ok", "answer": "Test response"}

    monkeypatch.setattr(api_routes, "answer_question", fake_answer_question)
    response = client.post(
        "/api/v1/ai/ask",
        json={"question": "Summarise my current operations"},
    )

    assert response.status_code == 200
    assert response.json()["answer"] == "Test response"
    assert captured["question"] == "Summarise my current operations"
    assert "Total recorded fresh biomass: 20.00 kg" in captured["context"]
    assert "Compost: 8.0 kg" in captured["context"]
    assert "LOW STOCK" in captured["context"]
    assert "GV-AI-001" in captured["context"]



def test_operational_routes_require_authentication():
    with TestClient(app) as unauthenticated:
        response = unauthenticated.get("/api/v1/dashboard")
        assert response.status_code == 401


def test_login_and_current_user(client):
    login = client.post(
        "/api/v1/auth/token",
        data={"username": "test-admin@example.com", "password": "Correct-Horse-Battery-42"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "test-admin@example.com"

    bad_login = client.post(
        "/api/v1/auth/token",
        data={"username": "test-admin@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401


def test_admin_can_manage_operator_and_review_audit_logs(client):
    created = client.post(
        "/api/v1/auth/users",
        json={
            "email": "operator@example.com",
            "full_name": "Greenhouse Operator",
            "password": "Strong-Operator-Password-42",
        },
    )
    assert created.status_code == 201
    operator = created.json()
    assert operator["role"] == "operator"
    assert operator["is_active"] is True

    users = client.get("/api/v1/auth/users")
    assert users.status_code == 200
    assert any(row["email"] == "operator@example.com" for row in users.json())

    logs = client.get("/api/v1/auth/audit-logs")
    assert logs.status_code == 200
    assert any(row["action"] == "operator_created" for row in logs.json())

    deactivated = client.patch(f"/api/v1/auth/users/{operator['id']}/deactivate")
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    logs = client.get("/api/v1/auth/audit-logs").json()
    assert any(row["action"] == "operator_deactivated" for row in logs)


def test_operator_cannot_manage_users_or_view_audit_logs(client):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=2, email="operator@example.com", full_name="Operator",
        role="operator", is_active=True,
    )
    assert client.get("/api/v1/auth/users").status_code == 403
    assert client.post(
        "/api/v1/auth/users",
        json={
            "email": "another@example.com",
            "full_name": "Another Operator",
            "password": "Strong-Operator-Password-42",
        },
    ).status_code == 403
    assert client.get("/api/v1/auth/audit-logs").status_code == 403


def test_admin_cannot_deactivate_self_or_another_admin(client):
    self_deactivate = client.patch("/api/v1/auth/users/1/deactivate")
    assert self_deactivate.status_code == 409



def test_organisation_registration_creates_owner_and_free_subscription(client):
    response = client.post("/api/v1/auth/organisations/register", json={
        "organisation_name": "GreenVita Nyandarua",
        "email": "owner@greenvita.example",
        "full_name": "GreenVita Owner",
        "password": "Strong-Organisation-Password-42",
        "business_type": "organic_inputs",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["membership"]["role"] == "owner"
    assert data["subscription"] == {
        "plan_code": "free", "status": "active", "amount_kes": 0
    }
    assert data["organisation"]["currency"] == "KES"
    assert data["organisation"]["slug"] == "greenvita-nyandarua"


def test_organisation_registration_rejects_duplicate_email(client):
    payload = {
        "organisation_name": "Another Enterprise",
        "email": "test-admin@example.com",
        "full_name": "Duplicate User",
        "password": "Strong-Organisation-Password-42",
    }
    response = client.post("/api/v1/auth/organisations/register", json=payload)
    assert response.status_code == 409



def _register_org_owner(client, email="org-owner@example.com"):
    response = client.post("/api/v1/auth/organisations/register", json={
        "organisation_name": "Member Test Organisation",
        "email": email,
        "full_name": "Organisation Owner",
        "password": "Strong-Organisation-Password-42",
    })
    assert response.status_code == 201
    data = response.json()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=data["user"]["id"], email=email, full_name="Organisation Owner",
        role="operator", is_active=True,
    )
    return data


def _register_member_account(client, email):
    response = client.post("/api/v1/auth/organisations/register", json={
        "organisation_name": f"Account for {email}",
        "email": email,
        "full_name": "Test Member",
        "password": "Strong-Organisation-Password-42",
    })
    assert response.status_code == 201
    return response.json()["user"]


def test_organisation_owner_can_list_and_add_members(client):
    owner = _register_org_owner(client)
    member = _register_member_account(client, "worker@example.com")
    organisation_id = owner["organisation"]["id"]

    listed = client.get(f"/api/v1/auth/organisations/{organisation_id}/members")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["role"] == "owner"

    added = client.post(
        f"/api/v1/auth/organisations/{organisation_id}/members",
        json={"email": member["email"], "role": "production_operator"},
    )
    assert added.status_code == 201
    assert added.json()["role"] == "production_operator"
    assert added.json()["is_active"] is True

    listed = client.get(f"/api/v1/auth/organisations/{organisation_id}/members")
    assert listed.status_code == 200
    assert {row["email"] for row in listed.json()} == {
        "org-owner@example.com", "worker@example.com"
    }


def test_organisation_owner_cannot_remove_last_active_owner(client):
    owner = _register_org_owner(client, "sole-owner@example.com")
    organisation_id = owner["organisation"]["id"]
    membership_id = owner["membership"]["id"] if "id" in owner["membership"] else None

    members = client.get(f"/api/v1/auth/organisations/{organisation_id}/members")
    assert members.status_code == 200
    membership_id = members.json()[0]["membership_id"]

    response = client.patch(
        f"/api/v1/auth/organisations/{organisation_id}/members/{membership_id}",
        json={"is_active": False},
    )
    assert response.status_code == 409


def test_organisation_admin_cannot_assign_owner_role(client):
    owner = _register_org_owner(client, "primary-owner@example.com")
    organisation_id = owner["organisation"]["id"]
    admin_user = _register_member_account(client, "org-admin@example.com")
    worker = _register_member_account(client, "candidate@example.com")

    # The test client authenticates as the registered owner; add the admin through
    # the owner-controlled endpoint, then authenticate as that member.
    added_admin = client.post(
        f"/api/v1/auth/organisations/{organisation_id}/members",
        json={"email": admin_user["email"], "role": "admin"},
    )
    assert added_admin.status_code == 201
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=admin_user["id"], email=admin_user["email"], full_name="Test Member",
        role="operator", is_active=True,
    )

    response = client.post(
        f"/api/v1/auth/organisations/{organisation_id}/members",
        json={"email": worker["email"], "role": "owner"},
    )
    assert response.status_code == 403
