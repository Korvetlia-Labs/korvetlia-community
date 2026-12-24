# SPDX-License-Identifier: MIT
"""API local — Sprint 3: depósitos, transferências, requisições, cotações e recebimento parcial."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from api.app import create_app  # noqa: E402


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def test_warehouse_transfer_and_permission_endpoints(client):
    catalog = client.app.state.services["catalog"]
    prod = catalog.create_product("API-W1", "Produto API Depósito", price_cents=2000, cost_cents=1000, stock_milli=5000)
    whs = client.get("/stock/warehouses").json()
    assert len(whs) == 1 and whs[0]["name"] == "Depósito Principal"
    r = client.post("/stock/warehouses", json={"name": "Loja API", "code": "LA"})
    assert r.status_code == 201, r.text
    loja = r.json()["id"]
    assert client.post("/stock/warehouses", json={"name": "Loja API", "code": "LA"}).status_code == 422
    r = client.post(
        "/stock/transfers",
        json={
            "product_id": prod,
            "from_warehouse_id": whs[0]["id"],
            "to_warehouse_id": loja,
            "qty_milli": 2000,
            "notes": "API",
        },
    )
    assert r.status_code == 201, r.text
    stock = client.get("/stock/warehouse-stock", params={"product_id": prod}).json()
    assert {s["warehouse_name"]: s["qty_milli"] for s in stock} == {"Depósito Principal": 3000, "Loja API": 2000}
    assert client.get("/products").json()[0]["stock_milli"] == 5000
    assert client.get("/stock/transfers", params={"product_id": prod}).json()[0]["qty_milli"] == 2000
    assert (
        client.post(
            "/stock/transfers",
            json={"product_id": prod, "from_warehouse_id": loja, "to_warehouse_id": loja, "qty_milli": 1},
        ).status_code
        == 422
    )
    # com usuários, leitor recebe 403 ao transferir
    client.post("/auth/bootstrap", json={"username": "admin", "name": "Admin", "password": "SenhaForte123"})
    token = client.post("/auth/login", json={"username": "admin", "password": "SenhaForte123"}).json()["token"]
    admin = {"Authorization": f"Bearer {token}"}
    client.post(
        "/admin/users",
        json={"username": "leitor", "name": "Leitor", "password": "SenhaLeitor1", "role_id": "role-viewer"},
        headers=admin,
    )
    leitor = client.post("/auth/login", json={"username": "leitor", "password": "SenhaLeitor1"}).json()["token"]
    lh = {"Authorization": f"Bearer {leitor}"}
    assert client.get("/stock/warehouses", headers=lh).status_code == 200
    assert client.post("/stock/warehouses", json={"name": "Proibido"}, headers=lh).status_code == 403
    assert (
        client.post(
            "/stock/transfers",
            json={"product_id": prod, "from_warehouse_id": whs[0]["id"], "to_warehouse_id": loja, "qty_milli": 1},
            headers=lh,
        ).status_code
        == 403
    )


def test_purchase_request_quote_select_and_receive_api(client):
    sup_a = client.post("/parties", json={"name": "Fornecedor A", "kind": "supplier"}).json()["id"]
    sup_b = client.post("/parties", json={"name": "Fornecedor B", "kind": "supplier"}).json()["id"]
    catalog = client.app.state.services["catalog"]
    prod = catalog.create_product("API-PR1", "Insumo API", price_cents=3000, cost_cents=1000, stock_milli=0)
    r = client.post(
        "/purchases/requests",
        json={
            "items": [{"product_id": prod, "qty_milli": 5000, "estimated_unit_cost_cents": 900}],
            "requester": "Estoque",
        },
    )
    assert r.status_code == 201, r.text
    req = r.json()["id"]
    assert r.json()["number"].startswith("PRQ-") and r.json()["status"] == "draft"
    assert client.post(f"/purchases/requests/{req}/submit").json()["status"] == "submitted"
    assert client.post(f"/purchases/requests/{req}/approve").json()["status"] == "approved"
    q1 = client.post(
        f"/purchases/requests/{req}/quotes",
        json={"supplier_party_id": sup_a, "items": [{"product_id": prod, "qty_milli": 5000, "unit_cost_cents": 950}]},
    ).json()["id"]
    q2 = client.post(
        f"/purchases/requests/{req}/quotes",
        json={
            "supplier_party_id": sup_b,
            "items": [{"product_id": prod, "qty_milli": 5000, "unit_cost_cents": 900}],
            "valid_until": "2026-12-31",
            "delivery_days": 7,
        },
    ).json()["id"]
    comp = client.get(f"/purchases/requests/{req}/quotes/compare", params={"today": "2026-12-01"}).json()
    assert [c["quote_id"] for c in comp] == [q2, q1] and comp[0]["is_best"] is True
    r = client.post(f"/purchases/quotes/{q2}/select")
    assert r.status_code == 200 and r.json()["purchase_id"]
    purchase_id = r.json()["purchase_id"]
    assert client.post(f"/purchases/quotes/{q2}/select").status_code == 422
    progress = client.get(f"/purchases/{purchase_id}/progress").json()
    assert progress["status"] == "pending" and len(progress["items"]) == 1
    item_id = progress["items"][0]["purchase_item_id"]
    r = client.post(f"/purchases/{purchase_id}/receive", json={"items": [{"purchase_item_id": item_id, "qty_milli": 2000}]})
    assert r.status_code == 201, r.text
    assert r.json()["complete"] is False and r.json()["progress"]["status"] == "partial"
    assert client.get("/products").json()[0]["stock_milli"] == 2000
    assert client.get("/finance/entries").json() == []
    r = client.post(f"/purchases/{purchase_id}/receive", json={"items": [{"purchase_item_id": item_id, "qty_milli": 3000}]})
    assert r.status_code == 201, r.text
    assert r.json()["complete"] is True and r.json()["entry_id"]
    assert client.get("/products").json()[0]["stock_milli"] == 5000
    assert len(client.get(f"/purchases/{purchase_id}/receipts").json()) == 2
    assert client.get("/purchases").json()[0]["status"] == "confirmed"
    entries = client.get("/finance/entries").json()
    assert len(entries) == 1 and entries[0]["direction"] == "payable" and entries[0]["amount_cents"] == 4500
    assert (
        client.post(f"/purchases/{purchase_id}/receive", json={"items": [{"purchase_item_id": item_id, "qty_milli": 1}]}).status_code == 422
    )
