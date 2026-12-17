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


def test_projects_tasks_inventory_library_and_late_charges(client):
    r = client.post("/projects", json={"name": "Projeto API", "budget_cents": 1000})
    assert r.status_code == 201 and r.json()["name"] == "Projeto API"
    pid = r.json()["id"]
    assert client.post(f"/projects/{pid}/tasks", json={"title": "Tarefa API"}).status_code == 201
    assert client.post("/projects/inexistente/tasks", json={"title": "x"}).status_code == 422

    # inventário usa um produto criado pelo serviço (a API não expõe POST /products)
    catalog = client.app.state.services["catalog"]
    prod_id = catalog.create_product("API-1", "Produto API", stock_milli=1000)
    r = client.post("/stock/inventory", json={"counts_milli": {prod_id: 5000}})
    assert r.status_code == 200 and r.json()[0]["counted_milli"] == 5000
    assert client.get("/products").json()[0]["stock_milli"] == 5000

    # biblioteca
    assert len(client.get("/library/kits").json()) == 12
    assert client.get("/library/xyz").status_code == 404

    # encargos por atraso
    e = client.post(
        "/finance/entries",
        json={"direction": "receivable", "amount_cents": 10000, "due_date": "2026-01-01", "description": "Atrasada"},
    ).json()
    r = client.post(f"/finance/entries/{e['id']}/late-charges", json={"today": "2026-02-01", "monthly_rate_pct": 1, "fine_pct": 2})
    assert r.status_code == 201 and r.json()["charge_entry_id"]
    # idempotente por dia: segunda chamada não cria outro encargo
    r2 = client.post(f"/finance/entries/{e['id']}/late-charges", json={"today": "2026-02-01", "monthly_rate_pct": 1, "fine_pct": 2})
    assert r2.status_code == 201 and r2.json()["charge_entry_id"] is None

    assert client.get("/finance/accounts").json()
    assert client.get("/finance/projection").status_code == 200


def test_api_serializes_concurrent_writes(tmp_path):
    """Requisições concorrentes na mesma conexão SQLite não intercalam transações."""
    import asyncio

    try:  # Starlette atual usa httpx2 quando presente
        import httpx2 as httpx
    except ImportError:
        import httpx

    from api.app import create_app

    app = create_app(str(tmp_path / "api.db"))

    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            parties = [client.post("/parties", json={"name": f"Concorrente {i}"}) for i in range(10)]
            entries = [
                client.post("/finance/entries", json={"direction": "receivable", "amount_cents": 100 + i})
                for i in range(10)
            ]
            return await asyncio.gather(*parties, *entries)

    responses = asyncio.run(go())
    assert all(r.status_code == 201 for r in responses), [r.text for r in responses if r.status_code != 201]
    numbers = [r.json()["number"] for r in responses if "number" in r.json()]
    assert len(numbers) == len(set(numbers)) == 10  # numeração sem duplicatas
