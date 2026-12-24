# SPDX-License-Identifier: MIT
"""API local — Sprint 4: pipeline configurável, propostas, tabelas de preço e relatórios."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from api.app import create_app  # noqa: E402


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def test_pipeline_stages_opportunity_assignment_lose_and_reports(client):
    stages = client.get("/crm/pipeline-stages").json()
    assert [s["code"] for s in stages] == ["qualification", "proposal", "negotiation", "won", "lost"]
    r = client.post("/crm/pipeline-stages", json={"name": "Prospecção API", "probability": 10})
    assert r.status_code == 201, r.text
    stage = r.json()
    assert stage["code"] == "prospeccao_api"
    assert client.post("/crm/pipeline-stages", json={"name": "Prospecção API"}).status_code == 422
    assert client.put(f"/crm/pipeline-stages/{stage['id']}", json={"probability": 15}).json()["probability"] == 15
    party = client.post("/parties", json={"name": "Lead API", "kind": "lead"}).json()["id"]
    opp = client.post(
        "/opportunities",
        json={
            "title": "Negócio API",
            "party_id": party,
            "value_cents": 30000,
            "stage": "prospeccao_api",
            "probability": 15,
            "expected_close_date": "2027-01-15",
        },
    ).json()["id"]
    r = client.post(f"/opportunities/{opp}/assign", json={"owner_name": "Equipe API"})
    assert r.status_code == 200 and r.json()["owner_name"] == "Equipe API"
    assert client.post(f"/opportunities/{opp}/lose", json={"reason": "Sem orçamento"}).json()["lost_reason"] == "Sem orçamento"
    assert client.post(f"/opportunities/{opp}/lose", json={"reason": ""}).status_code == 422
    conv = client.get("/crm/reports/conversion").json()
    assert conv["lost_count"] == 1 and conv["lost_reasons"][0]["reason"] == "Sem orçamento"
    assert client.get("/crm/reports/forecast").json() == []
    assert client.get("/crm/reports/owners").json()[0]["owner"] == "Equipe API"
    assert client.post(f"/parties/{party}/convert-lead").json()["kind"] == "customer"
    timeline = client.get(f"/crm/relationship/{party}").json()
    assert {t["type"] for t in timeline} >= {"opportunity"}
    assert client.get("/crm/activities/upcoming", params={"today": "2026-12-01"}).status_code == 200
    assert client.delete(f"/crm/pipeline-stages/{stage['id']}").status_code == 422  # em uso


def test_price_tables_proposals_and_conversion_api(client):
    party = client.post("/parties", json={"name": "Cliente Proposta API"}).json()["id"]
    prod = client.post(
        "/products",
        json={"sku": "API-PROP", "name": "Serviço API", "price_cents": 10000, "cost_cents": 2000, "stock_milli": 0},
    ).json()["id"]
    r = client.post("/price-tables", json={"name": "Tabela API", "default_discount_pct_x100": 500})
    assert r.status_code == 201, r.text
    table_id = r.json()["id"]
    assert client.put(f"/price-tables/{table_id}/items/{prod}", json={"price_cents": 9000, "discount_pct_x100": 1000}).status_code == 200
    resolved = client.get(f"/price-tables/{table_id}/resolve", params={"product_id": prod, "qty_milli": 2000}).json()
    assert resolved["line_total_cents"] == 16200
    opp = client.post(
        "/opportunities", json={"title": "Oportunidade API", "party_id": party, "value_cents": 20000, "stage": "proposal"}
    ).json()["id"]
    r = client.post(
        "/proposals",
        json={
            "title": "Proposta API",
            "party_id": party,
            "opportunity_id": opp,
            "items": [{"product_id": prod, "qty_milli": 2000}],
            "price_table_id": table_id,
            "valid_until": "2027-12-31",
            "discount_cents": 200,
        },
    )
    assert r.status_code == 201, r.text
    prop = r.json()
    assert prop["number"].startswith("PROP-") and prop["total_cents"] == 16000
    pid = prop["id"]
    r = client.post(f"/proposals/{pid}/revise", json={"notes": "Revisada", "discount_cents": 0})
    assert r.status_code == 200 and r.json()["version"] == 2 and r.json()["total_cents"] == 16200
    assert len(client.get(f"/proposals/{pid}/versions").json()) == 2
    assert client.post(f"/proposals/{pid}/send").json()["status"] == "sent"
    r = client.post(f"/proposals/{pid}/accept", json={"target_kind": "sale"})
    assert r.status_code == 200 and r.json()["sale_id"]
    sale = client.get("/sales").json()[0]
    assert sale["opportunity_id"] == opp and sale["total_cents"] == 16200
    assert client.get("/opportunities", params={"status": "won"}).json()[0]["id"] == opp
    assert client.post(f"/proposals/{pid}/accept", json={}).status_code == 422
    assert client.get("/proposals", params={"status": "accepted"}).json()[0]["id"] == pid
