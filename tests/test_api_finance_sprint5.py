# SPDX-License-Identifier: MIT
"""API local — Sprint 5: baixas com ajustes, rateios, DRE por centro, fluxo e fechamento."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from api.app import create_app  # noqa: E402


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def test_finance_advanced_endpoints(client):
    accounts = client.get("/finance/accounts").json()
    account = accounts[0]["id"]
    cc_a = client.post("/finance/cost-centers", json={"name": "Comercial API"}).json()["id"]
    cc_b = client.post("/finance/cost-centers", json={"name": "Operações API"}).json()["id"]
    entry = client.post(
        "/finance/entries",
        json={"direction": "receivable", "amount_cents": 10000, "competence_date": "2026-05-01", "due_date": "2026-05-10"},
    ).json()["id"]
    r = client.put(
        f"/finance/entries/{entry}/allocations",
        json={"allocations": [{"cost_center_id": cc_a, "amount_cents": 6000}, {"cost_center_id": cc_b, "amount_cents": 4000}]},
    )
    assert r.status_code == 200 and len(r.json()) == 2
    assert (
        client.put(f"/finance/entries/{entry}/allocations", json={"allocations": [{"cost_center_id": cc_a, "amount_cents": 1}]}).status_code
        == 422
    )
    r = client.post(
        f"/finance/entries/{entry}/settle",
        json={"account_id": account, "amount_cents": 9500, "occurred_date": "2026-05-05", "discount_cents": 500},
    )
    assert r.status_code == 200, r.text
    assert r.json()["entry"]["status"] == "paid" and r.json()["entry"]["paid_cents"] == 10000
    movement = r.json()["movement_id"]
    assert client.post(f"/finance/movements/{movement}/reverse", json={"occurred_date": "2026-05-06"}).status_code == 200
    assert client.get("/finance/entries", params={"direction": "receivable"}).json()[0]["status"] == "pending"
    r = client.post(
        f"/finance/entries/{entry}/settle",
        json={"account_id": account, "amount_cents": 10500, "occurred_date": "2026-05-07", "interest_cents": 300, "fine_cents": 200},
    )
    assert r.status_code == 200 and r.json()["entry"]["status"] == "paid"
    payable = client.post(
        "/finance/entries",
        json={"direction": "payable", "amount_cents": 4000, "competence_date": "2026-05-02", "due_date": "2026-05-20"},
    ).json()["id"]
    client.put(
        f"/finance/entries/{payable}/allocations",
        json={"allocations": [{"cost_center_id": cc_a, "amount_cents": 1000}, {"cost_center_id": cc_b, "amount_cents": 3000}]},
    )
    dre = client.get("/finance/income-statement/by-cost-center", params={"start_date": "2026-05-01", "end_date": "2026-05-31"}).json()
    by_center = {c["cost_center_id"]: c for c in dre["centers"]}
    assert by_center[cc_a]["revenue_cents"] == 6000 and by_center[cc_a]["expense_cents"] == 1000
    assert by_center[cc_b]["revenue_cents"] == 4000 and by_center[cc_b]["expense_cents"] == 3000
    assert dre["total_result_cents"] == 6000
    report = client.get("/finance/cashflow-report", params={"start_date": "2026-05-01", "end_date": "2026-05-31"}).json()
    assert report["receipts_cents"] == 10500 and report["closing_balance_cents"] == 10500
    checklist = client.get("/finance/closings/2026-05/checklist").json()
    assert checklist["closed"] is False and checklist["pending_payables_count"] == 1
    assert client.post("/finance/closings", json={"period": "2026-05"}).status_code == 201
    assert client.get("/finance/closings/2026-05/checklist").json()["closed"] is True
    r = client.post("/finance/transfers", json={"from_account": account, "to_account": account, "amount_cents": 100})
    assert r.status_code == 422


def test_finance_advanced_permissions_api(client):
    client.post("/auth/bootstrap", json={"username": "admin", "name": "Admin", "password": "SenhaForte123"})
    token = client.post("/auth/login", json={"username": "admin", "password": "SenhaForte123"}).json()["token"]
    admin = {"Authorization": f"Bearer {token}"}
    account = client.get("/finance/accounts", headers=admin).json()[0]["id"]
    entry = client.post(
        "/finance/entries",
        json={"direction": "receivable", "amount_cents": 1000, "competence_date": "2026-06-01"},
        headers=admin,
    ).json()["id"]
    client.post(
        "/admin/users",
        json={"username": "leitor6", "name": "Leitor", "password": "SenhaLeitor1", "role_id": "role-viewer"},
        headers=admin,
    )
    leitor = client.post("/auth/login", json={"username": "leitor6", "password": "SenhaLeitor1"}).json()["token"]
    lh = {"Authorization": f"Bearer {leitor}"}
    assert client.get("/finance/entries", headers=lh).status_code == 200
    assert client.post(f"/finance/entries/{entry}/settle", json={"account_id": account, "amount_cents": 100}, headers=lh).status_code == 403
    assert (
        client.put(
            f"/finance/entries/{entry}/allocations",
            json={"allocations": [{"cost_center_id": "x", "amount_cents": 1000}]},
            headers=lh,
        ).status_code
        == 403
    )
    assert (
        client.get("/finance/cashflow-report", params={"start_date": "2026-06-01", "end_date": "2026-06-30"}, headers=lh).status_code == 200
    )
