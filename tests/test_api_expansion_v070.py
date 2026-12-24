# SPDX-License-Identifier: MIT
"""Contratos da API local para os módulos adicionados na expansão v0.7.0."""

from __future__ import annotations

import base64

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from api.app import create_app  # noqa: E402


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def _party(client, name="Cliente API", kind="customer"):
    r = client.post("/parties", json={"name": name, "kind": kind})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _product(client, sku="API-P1", **kw):
    body = {"sku": sku, "name": "Produto API", "price_cents": 1000, "cost_cents": 400, "stock_milli": 10000}
    body.update(kw)
    return client.app.state.services["catalog"].create_product(**body)


def test_sales_purchase_conversion_endpoints(client):
    client_ = _party(client, "Cliente Vendas")
    prod = _product(client)
    r = client.post(
        "/sales",
        json={
            "kind": "quote",
            "party_id": client_,
            "items": [{"product_id": prod, "qty_milli": 2000}],
            "discount_cents": 100,
        },
    )
    assert r.status_code == 201, r.text
    quote = r.json()
    assert quote["kind"] == "quote" and quote["total_cents"] == 1900
    r = client.post(f"/sales/{quote['id']}/convert", json={"target_kind": "order"})
    assert r.status_code == 201, r.text
    order = r.json()
    assert order["kind"] == "order" and order["total_cents"] == 1900
    r = client.post(f"/sales/{order['id']}/convert", json={"target_kind": "sale"})
    assert r.status_code == 201
    sale_id = r.json()["id"]
    r = client.post(f"/sales/{sale_id}/confirm", json={"due_date": "2026-03-01"})
    assert r.status_code == 200 and r.json()["entry_id"]
    assert client.get("/sales", params={"kind": "sale"}).json()[0]["id"] == sale_id
    assert client.get("/products").json()[0]["stock_milli"] == 8000
    # dupla conversão e entrada inválida são 422
    assert client.post(f"/sales/{quote['id']}/convert", json={"target_kind": "order"}).status_code == 422
    assert client.post(f"/sales/{sale_id}/convert", json={"target_kind": "quote"}).status_code == 422

    r = client.post(
        "/purchases",
        json={
            "supplier_party_id": _party(client, "Fornecedor API", "supplier"),
            "items": [{"product_id": prod, "qty_milli": 3000, "unit_cost_cents": 500}],
            "notes": "Reposição",
        },
    )
    assert r.status_code == 201, r.text
    pur = r.json()
    r = client.post(f"/purchases/{pur['id']}/confirm", json={"due_date": "2026-03-10"})
    assert r.status_code == 200 and r.json()["entry_id"]
    assert client.get("/products").json()[0]["stock_milli"] == 11000
    assert client.get("/purchases").json()[0]["status"] == "confirmed"


def test_opportunities_history_and_goals_endpoints(client):
    party = _party(client, "Lead API", "lead")
    r = client.post(
        "/opportunities",
        json={"title": "Implantação", "party_id": party, "value_cents": 50000, "probability": 40},
    )
    assert r.status_code == 201, r.text
    oid = r.json()["id"]
    assert client.post(f"/opportunities/{oid}/move", json={"stage": "proposal"}).status_code == 200
    assert client.post(f"/opportunities/{oid}/move", json={"stage": "won"}).status_code == 200
    assert client.post(f"/opportunities/{oid}/move", json={"stage": "invalida"}).status_code == 422
    hist = client.get(f"/opportunities/{oid}/history").json()
    assert [h["to_stage"] for h in hist] == ["qualification", "proposal", "won"]
    opps = client.get("/opportunities").json()
    assert opps[0]["id"] == oid

    r = client.post("/goals", json={"period": "2026-02", "target_cents": 100000})
    assert r.status_code == 201 and r.json()["target_cents"] == 100000
    r = client.post("/goals", json={"period": "2026-02", "target_cents": 120000})
    assert r.status_code == 201 and len(client.get("/goals", params={"period": "2026-02"}).json()) == 1
    progress = client.get("/goals/progress", params={"period": "2026-02"}).json()
    assert progress["target_cents"] == 120000 and progress["pct"] == 0.0
    assert client.post("/goals", json={"period": "2026/02", "target_cents": 1}).status_code == 422


def test_stock_lots_and_documents_endpoints(client):
    prod = _product(client, sku="LOTE-API", stock_milli=0)
    r = client.post(
        "/stock/lots",
        json={"product_id": prod, "lot_code": "L-API", "qty_milli": 4000, "expires_on": "2026-01-15", "location": "C1"},
    )
    assert r.status_code == 201, r.text
    lot_id = r.json()["id"]
    lots = client.get("/stock/lots", params={"product_id": prod}).json()
    assert len(lots) == 1 and lots[0]["qty_milli"] == 4000
    exp = client.get("/stock/expiring", params={"today": "2026-01-01", "days": 30}).json()
    assert [x["lot_code"] for x in exp] == ["L-API"]
    assert client.post(f"/stock/lots/{lot_id}/consume", json={"qty_milli": 1000}).status_code == 200
    assert client.post(f"/stock/lots/{lot_id}/consume", json={"qty_milli": 99999}).status_code == 422
    assert client.get("/stock/lots", params={"product_id": prod}).json()[0]["qty_milli"] == 3000

    party = _party(client, "Cliente Docs")
    raw = b"conteudo do contrato"
    r = client.post(
        "/documents",
        json={
            "entity_type": "party",
            "entity_id": party,
            "title": "Contrato",
            "filename": "../contrato.txt",
            "content_base64": base64.b64encode(raw).decode(),
        },
    )
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    assert r.json()["filename"] == "contrato.txt"
    listed = client.get("/documents", params={"entity_type": "party", "entity_id": party}).json()
    assert len(listed) == 1 and "content" not in listed[0]
    full = client.get(f"/documents/{doc_id}", params={"include_content": "true"}).json()
    assert base64.b64decode(full["content_base64"]) == raw
    assert client.get("/documents/inexistente").status_code == 404
    assert client.delete(f"/documents/{doc_id}").status_code == 200
    assert client.get("/documents").json() == []
    bad = client.post(
        "/documents",
        json={"entity_type": "party", "entity_id": party, "title": "X", "filename": "x.txt", "content_base64": "***"},
    )
    assert bad.status_code == 422


def test_finance_closing_and_income_statement_endpoints(client):
    r = client.post(
        "/finance/entries",
        json={"direction": "receivable", "amount_cents": 10000, "competence_date": "2026-01-10", "due_date": "2026-01-20"},
    )
    assert r.status_code == 201, r.text
    client.post(
        "/finance/entries",
        json={"direction": "payable", "amount_cents": 4000, "competence_date": "2026-01-12", "due_date": "2026-01-25"},
    )
    r = client.get("/finance/income-statement", params={"start_date": "2026-01-01", "end_date": "2026-01-31"})
    assert r.status_code == 200 and r.json()["result_cents"] == 6000 and r.json()["margin_pct"] == 60.0
    assert client.get("/finance/income-statement", params={"start_date": "x", "end_date": "y"}).status_code == 422

    r = client.post("/finance/closings", json={"period": "2026-01", "notes": "Fechado"})
    assert r.status_code == 201 and r.json()["period"] == "2026-01"
    assert client.post("/finance/closings", json={"period": "2026-01"}).status_code == 422
    assert client.get("/finance/closings").json()[0]["period"] == "2026-01"
    blocked = client.post("/finance/entries", json={"direction": "payable", "amount_cents": 100, "competence_date": "2026-01-15"})
    assert blocked.status_code == 422
    r = client.post("/finance/closings/2026-01/reopen", json={"reason": "Ajuste"})
    assert r.status_code == 200 and client.get("/finance/closings").json() == []
    assert client.post("/finance/closings/2026-01/reopen", json={}).status_code == 422


def test_project_task_priority_and_update_endpoints(client):
    pid = client.post("/projects", json={"name": "Projeto Tarefa API"}).json()["id"]
    r = client.post(f"/projects/{pid}/tasks", json={"title": "Fase", "priority": "high"})
    assert r.status_code == 201, r.text
    parent = r.json()["id"]
    r = client.post(
        f"/projects/{pid}/tasks",
        json={"title": "Subtarefa", "priority": "urgent", "parent_task_id": parent, "due_date": "2026-01-05"},
    )
    assert r.status_code == 201, r.text
    child = r.json()["id"]
    r = client.put(f"/projects/{pid}/tasks/{child}", json={"priority": "low", "title": "Subtarefa 2"})
    assert r.status_code == 200 and r.json()["priority"] == "low" and r.json()["title"] == "Subtarefa 2"
    assert client.put(f"/projects/{pid}/tasks/{child}", json={"priority": "x"}).status_code == 422
    r = client.post(f"/projects/{pid}/tasks/{child}/complete", json={"done": True})
    assert r.status_code == 200 and r.json()["done"] == 1 and r.json()["completed_at"]
    r = client.post(f"/projects/{pid}/tasks/{child}/complete", json={"done": False})
    assert r.json()["done"] == 0 and r.json()["completed_at"] == ""
    assert client.delete(f"/projects/{pid}/tasks/{child}").status_code == 200
    assert client.delete(f"/projects/{pid}/tasks/{child}").status_code == 404
