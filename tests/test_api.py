# SPDX-License-Identifier: MIT
import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from api.app import create_app  # noqa: E402


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def test_health_and_dashboard(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert client.get("/dashboard/summary").status_code == 200


def test_party_and_entry_roundtrip(client):
    r = client.post("/parties", json={"name": "Via API", "kind": "customer"})
    assert r.status_code == 201
    pid = r.json()["id"]
    r = client.post(
        "/finance/entries",
        json={"direction": "receivable", "amount_cents": 5000, "party_id": pid, "due_date": "2026-02-01"},
    )
    assert r.status_code == 201 and r.json()["amount_cents"] == 5000
    assert client.get("/parties", params={"search": "Via API"}).json()[0]["id"] == pid


def test_calculator_endpoint(client):
    r = client.post("/calculators", json={"kind": "margin", "a": 100, "b": 60})
    assert r.json()["result"] == "40.0000"
    r = client.post("/calculators", json={"kind": "unknown", "a": 1})
    assert r.status_code == 422


def test_party_invalid_kind_is_422(client):
    r = client.post("/parties", json={"name": "X", "kind": "banana"})
    assert r.status_code == 422


def test_activities_contracts_and_recurring_endpoints(client):
    r = client.post("/activities", json={"title": "Visita", "kind": "meeting", "due_date": "2026-02-01"})
    assert r.status_code == 201
    assert client.get("/activities").json()[0]["title"] == "Visita"
    r = client.post("/contracts", json={"title": "Contrato API", "amount_cents": 5000, "end_date": "2026-12-31"})
    assert r.status_code == 201 and r.json()["number"].startswith("CTR-")
    assert client.get("/finance/payment-methods").json()
    r = client.post("/finance/recurring", json={"direction": "payable", "amount_cents": 3000, "n": 2, "first_due_date": "2026-03-15"})
    assert r.status_code == 201 and len(r.json()["ids"]) == 2


def test_openapi_document_is_served(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    for expected in ("/health", "/parties", "/finance/entries", "/activities", "/contracts", "/calculators"):
        assert expected in paths
