import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import entities  # noqa: F401


@pytest.fixture()
def client():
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


def test_sales_customer_order_and_dispatch_workflow(client):
    customer = client.post("/api/v1/sales/customers", json={"name": "Demo Farm", "phone": "0700000000", "location": "Nyandarua"})
    assert customer.status_code == 201
    customer_id = customer.json()["id"]
    order = client.post("/api/v1/sales/orders", json={
        "order_number": "GV-SO-TEST-01", "customer_id": customer_id,
        "product_code": "GV-NPK", "product_name": "GREENVITA NPK",
        "quantity": 10, "unit": "L", "unit_price": 250,
    })
    assert order.status_code == 201
    assert order.json()["total_value"] == 2500
    confirmed = client.patch("/api/v1/sales/orders/GV-SO-TEST-01/status", json={"status": "confirmed"})
    assert confirmed.status_code == 200
    missing_ref = client.patch("/api/v1/sales/orders/GV-SO-TEST-01/status", json={"status": "dispatched"})
    assert missing_ref.status_code == 422
    dispatched = client.patch("/api/v1/sales/orders/GV-SO-TEST-01/status", json={"status": "dispatched", "dispatch_reference": "DEL-001"})
    assert dispatched.status_code == 200
    assert client.get("/api/v1/sales/orders").json()[0]["customer_name"] == "Demo Farm"


def test_finance_entries_and_reports_are_separate_from_sales_pipeline(client):
    income = client.post("/api/v1/finance/entries", json={"entry_type": "income", "category": "Sales receipt", "description": "Demo payment received", "amount": 1500})
    expense = client.post("/api/v1/finance/entries", json={"entry_type": "expense", "category": "Transport", "description": "Delivery fuel", "amount": 300})
    assert income.status_code == 201
    assert expense.status_code == 201
    summary = client.get("/api/v1/finance/summary").json()
    assert summary["income_kes"] == 1500
    assert summary["expenses_kes"] == 300
    assert summary["net_kes"] == 1200
    report = client.get("/api/v1/reports/summary").json()
    assert report["finance"]["net_kes"] == 1200
    assert "not bank-reconciled" in summary["note"]


def test_crop_trial_and_observation_workflow(client):
    trial = client.post("/api/v1/research/trials", json={
        "trial_code": "MAIZE-TRIAL-01", "title": "Maize pilot",
        "crop": "Maize", "site": "Nyandarua",
        "treatment": "Experimental input", "control": "Untreated control",
        "start_date": "2026-12-04",
    })
    assert trial.status_code == 201
    trial_id = trial.json()["id"]
    observation = client.post(f"/api/v1/research/trials/{trial_id}/observations", json={
        "observed_on": "2026-12-10", "plot_code": "PLOT-A",
        "metric": "Plant height", "value": 42.5, "unit": "cm",
    })
    assert observation.status_code == 201
    rows = client.get(f"/api/v1/research/trials/{trial_id}/observations")
    assert rows.status_code == 200
    assert rows.json()[0]["value"] == 42.5


def test_admin_workspace_settings_round_trip(client):
    saved = client.put("/api/v1/admin/settings", json={
        "organisation_name": "GREENVITA Nyandarua",
        "contact_email": "demo@example.test",
        "phone": "0700000000",
        "location": "Kipipiri, Nyandarua",
    })
    assert saved.status_code == 200
    assert saved.json()["organisation_name"] == "GREENVITA Nyandarua"
    assert saved.json()["environment"] == "development"
    assert "not yet enabled" in saved.json()["security_notice"]
