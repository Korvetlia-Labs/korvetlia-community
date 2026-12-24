# SPDX-License-Identifier: MIT
"""v0.8.0 — campos personalizados, atendimento, automações/notificações, agenda e orçamento."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from core.repositories.database import SCHEMA_VERSION, Database

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "schema" / "migrations"


def test_migration_011_from_v10_preserves_data(tmp_path, monkeypatch):
    import core.repositories.database as dbmod

    old = tmp_path / "migrations-v10"
    old.mkdir()
    for n in range(1, 11):
        src = next(MIGRATIONS.glob(f"{n:03d}_*.sql"))
        shutil.copy(src, old / src.name)
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", old)
    db = Database(tmp_path / "v10.db")
    db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p-old','customer','Cliente v10')")
    db.conn.commit()
    assert db.schema_version() == 10
    db.close()
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", MIGRATIONS)
    db = Database(tmp_path / "v10.db")
    try:
        assert db.schema_version() == SCHEMA_VERSION >= 11
        assert db.integrity_check() == "ok"
        assert db.conn.execute("SELECT name FROM parties WHERE id='p-old'").fetchone()[0] == "Cliente v10"
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {
            "custom_field_definitions",
            "custom_field_values",
            "support_tickets",
            "ticket_interactions",
            "automation_rules",
            "automation_runs",
            "notifications",
            "financial_budgets",
        } <= tables
        assert db.conn.execute("SELECT 1 FROM role_permissions WHERE role_id='role-operator' AND permission='support:write'").fetchone()
    finally:
        db.close()


def test_custom_fields_end_to_end(env):
    party = env.crm.create_party("Cliente Campos")
    seg = env.custom_fields.create_definition("party", "segmento", "Segmento", "select", options=["VIP", "Comum"])
    env.custom_fields.create_definition("party", "limite", "Limite de crédito", "number", required=True)
    assert {d["key"] for d in env.custom_fields.list_definitions("party")} == {"segmento", "limite"}
    with pytest.raises(ValueError):
        env.custom_fields.create_definition("party", "segmento", "Outro nome")
    with pytest.raises(ValueError):
        env.custom_fields.set_values("party", party, {"segmento": "VIP"})  # obrigatório ausente
    with pytest.raises(ValueError):
        env.custom_fields.set_values("party", party, {"limite": "abc"})
    with pytest.raises(ValueError):
        env.custom_fields.set_values("party", party, {"limite": "100", "segmento": "Inexistente"})
    with pytest.raises(ValueError):
        env.custom_fields.set_values("party", party, {"limite": "100", "nao_existe": "x"})
    values = env.custom_fields.set_values("party", party, {"limite": "1500.50", "segmento": "VIP"})
    assert values == {"limite": "1500.50", "segmento": "VIP"}
    assert env.custom_fields.get_values("party", party) == {"limite": "1500.50", "segmento": "VIP"}
    env.custom_fields.update_definition(seg, required=True)
    with pytest.raises(ValueError):
        env.custom_fields.set_values("party", party, {"segmento": ""})  # required
    env.custom_fields.set_values("party", party, {"segmento": "Comum"})
    with pytest.raises(ValueError):
        env.custom_fields.delete_definition(seg)  # possui valores
    unused = env.custom_fields.create_definition("party", "observacao", "Observação")
    env.custom_fields.delete_definition(unused)
    assert env.custom_fields.get_definition(unused) is None


def test_support_tickets_lifecycle_metrics_and_audit(env):
    party = env.crm.create_party("Cliente Suporte")
    t = env.support.create_ticket(
        "Sistema lento", party_id=party, description="Aberto pelo cliente", priority="high", due_date="2026-12-20"
    )
    row = env.support.get_ticket(t)
    assert row["number"].startswith("SUP-") and row["status"] == "open" and row["priority"] == "high"
    env.support.add_interaction(t, "Em análise", kind="reply")
    env.support.assign_ticket(t, None)
    env.support.change_status(t, "resolved", "Corrigido")
    row = env.support.get_ticket(t)
    assert row["status"] == "resolved" and row["resolved_at"]
    env.support.change_status(t, "closed")
    row = env.support.get_ticket(t)
    assert row["status"] == "closed" and row["closed_at"]
    env.support.rate_ticket(t, 5)
    metrics = env.support.ticket_metrics(today="2026-12-24")
    assert metrics["total"] == 1 and metrics["avg_satisfaction"] == 5.0 and metrics["overdue"] == 0
    with pytest.raises(ValueError):
        env.support.create_ticket("", priority="high")
    with pytest.raises(ValueError):
        env.support.rate_ticket(t, 6)
    assert env.audit.list_entries(entity="support_ticket")


def test_automation_notifications_calendar_and_dedupe(env):
    party = env.crm.create_party("Cliente Automação")
    env.finance.create_entry("payable", 1000, party_id=party, due_date="2026-12-01", competence_date="2026-12-01", description="Vencida")
    prod = env.catalog.create_product("AUTO-1", "Produto Baixo", stock_milli=100, min_stock_milli=1000)
    env.crm.log_activity("Visita", party_id=party, due_date="2026-12-26", priority="high")
    env.contracts.create_contract("Contrato Próximo", party_id=party, start_date="2026-01-01", end_date="2026-12-30")
    env.support.create_ticket("Chamado Agenda", party_id=party, due_date="2026-12-27")
    r1 = env.automation.create_rule("Títulos vencidos", "overdue_financial_entries", "notify", {"min_days_overdue": 1})
    r2 = env.automation.create_rule("Estoque baixo", "low_stock", "notify")
    r3 = env.automation.create_rule("Tarefa de atividade", "upcoming_activities", "create_activity", {"days_ahead": 7})
    with pytest.raises(ValueError):
        env.automation.create_rule("Inválida", "evento-x")
    with pytest.raises(ValueError):
        env.automation.create_rule("Títulos vencidos", "low_stock")
    result = env.automation.evaluate_all(today="2026-12-24")
    assert result["rules"] == 3 and result["created"] == 3 and result["failed"] == 0
    notes = env.automation.list_notifications()
    assert len(notes) == 2 and {n["entity_type"] for n in notes} == {"financial_entry", "product"}
    assert env.automation.evaluate_all(today="2026-12-24")["created"] == 0  # dedupe
    assert env.automation.mark_all_notifications_read() == 2
    assert env.automation.list_notifications(unread_only=True) == []
    assert env.automation.list_runs(r1)
    agenda = env.automation.agenda("2026-12-01", "2026-12-31")
    assert {"activity", "financial_entry", "contract", "ticket"} <= {x["type"] for x in agenda}
    env.automation.delete_rule(r1)
    assert env.automation.get_rule(r1) is None
    assert r2 and r3 and prod


def test_financial_budget_vs_actual(env):
    cc = env.finance.create_cost_center("Comercial")
    cat = env.crm.create_category("financial", "Marketing")
    env.finance.set_budget("2026-12", 50000, cost_center_id=cc, category_id=cat, notes="Planejado")
    e = env.finance.create_entry("payable", 30000, category_id=cat, cost_center_id=cc, competence_date="2026-12-10")
    env.finance.set_entry_allocations(e, [{"cost_center_id": cc, "amount_cents": 30000}])
    report = env.finance.budget_vs_actual("2026-12")
    assert report["total_budget_cents"] == 50000 and report["total_actual_cents"] == 30000
    item = report["items"][0]
    assert item["actual_cents"] == 30000 and item["variance_cents"] == 20000 and item["variance_pct"] == 40.0
    assert env.finance.list_budgets("2026-12")[0]["cost_center_name"] == "Comercial"
    env.finance.set_budget("2026-12", 60000, cost_center_id=cc, category_id=cat)
    assert env.finance.budget_vs_actual("2026-12")["total_budget_cents"] == 60000
    with pytest.raises(ValueError):
        env.finance.set_budget("2026/12", 100)
    assert e


def test_brand_logo_asset_and_ui_usage():
    from app.ui import brand_logo_path

    path = brand_logo_path()
    assert path is not None and path.exists() and path.name == "logo-com-tipografia.png"
    main_src = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    admin_src = (ROOT / "app" / "admin_screens.py").read_text(encoding="utf-8")
    assert "BrandLogo" in main_src and "BrandLogo" in admin_src


def test_api_v080_endpoints_and_business_errors():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.app import create_app

    client = TestClient(create_app(":memory:"))
    assert client.get("/health").json()["schema_version"] >= 11
    party = client.post("/parties", json={"name": "Cliente API v080"}).json()["id"]

    r = client.post(
        "/custom-fields/definitions",
        json={"entity_type": "party", "key": "segmento", "name": "Segmento", "field_type": "select", "options": ["A", "B"]},
    )
    assert r.status_code == 201, r.text
    fid = r.json()["id"]
    r = client.put(f"/custom-fields/values/party/{party}", json={"values": {"segmento": "A"}})
    assert r.status_code == 200 and r.json() == {"segmento": "A"}
    assert client.put(f"/custom-fields/values/party/{party}", json={"values": {"segmento": "Z"}}).status_code == 422
    assert client.get("/custom-fields/definitions", params={"entity_type": "party"}).json()[0]["key"] == "segmento"
    assert client.patch(f"/custom-fields/definitions/{fid}", json={"required": True}).json()["required"] == 1
    assert client.delete(f"/custom-fields/definitions/{fid}").status_code == 422  # possui valores
    assert client.delete("/custom-fields/definitions/nao-existe").status_code == 422

    r = client.post("/support/tickets", json={"subject": "Falha API", "party_id": party, "priority": "high"})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    assert client.post(f"/support/tickets/{tid}/interactions", json={"message": "Testando"}).status_code == 201
    assert client.post(f"/support/tickets/{tid}/status", json={"status": "resolved"}).json()["status"] == "resolved"
    assert client.post(f"/support/tickets/{tid}/rate", json={"score": 4}).json()["satisfaction"] == 4
    assert client.post("/support/tickets/inexistente/status", json={"status": "closed"}).status_code == 422
    assert client.get("/support/tickets/inexistente").status_code == 404
    assert client.get("/support/metrics").json()["total"] == 1

    r = client.post("/automation/rules", json={"name": "Regra API", "trigger_event": "low_stock"})
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert client.post("/automation/evaluate", json={"today": "2026-12-24"}).json()["rules"] == 1
    assert client.get("/automation/runs", params={"rule_id": rid}).json()[0]["status"] in {"success", "skipped"}
    assert client.get("/agenda", params={"start_date": "2026-12-01", "end_date": "2026-12-31"}).status_code == 200
    assert client.get("/notifications").status_code == 200
    assert client.post("/notifications/read-all").json()["updated"] >= 0
    assert client.delete(f"/automation/rules/{rid}").status_code == 204

    r = client.put("/finance/budgets", json={"period": "2026-12", "amount_cents": 10000})
    assert r.status_code == 200, r.text
    bid = r.json()["id"]
    assert client.get("/finance/budgets/vs-actual", params={"period": "2026-12"}).json()["total_budget_cents"] == 10000
    assert client.delete(f"/finance/budgets/{bid}").status_code == 204
    assert client.get("/finance/budgets", params={"period": "2026-12"}).json() == []
