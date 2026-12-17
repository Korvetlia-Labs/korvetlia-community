# SPDX-License-Identifier: MIT
"""Testes das correções da auditoria pré-release (Fase 2 da auditoria final)."""

import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_party_kind_invalid_is_value_error(env):
    with pytest.raises(ValueError, match="tipo de parte inválido"):
        env.crm.create_party("X", kind="banana")


def test_import_preview_flags_invalid_kind_and_number(env, tmp_path):
    src = tmp_path / "products.csv"
    src.write_text("sku,name,kind,price_cents\nS1,Prod,kind_ruim,abc\n", encoding="utf-8")
    report = env.import_export.preview_import("products", src)
    assert report["valid"] == 0 and len(report["errors"]) == 1
    with pytest.raises(ValueError):
        env.import_export.apply_import("products", src)
    assert env.catalog.list_products() == []


def test_activities_lifecycle(env):
    party = env.crm.create_party("Cliente Atividades")
    a1 = env.crm.log_activity("Ligar amanhã", party_id=party, kind="follow_up", due_date="2026-01-05")
    env.crm.log_activity("Nota interna", party_id=party, kind="note")
    assert len(env.crm.list_activities(party_id=party)) == 2
    assert [a["id"] for a in env.crm.overdue_activities("2026-01-10")] == [a1]
    env.crm.complete_activity(a1)
    assert env.crm.overdue_activities("2026-01-10") == []
    with pytest.raises(ValueError):
        env.crm.log_activity("X", kind="banana")


def test_contracts_lifecycle_and_expiring(env):
    party = env.crm.create_party("Empresa Contrato")
    cid = env.contracts.create_contract(
        "Contrato anual", party_id=party, amount_cents=1200000, start_date="2026-01-01", end_date="2026-01-20"
    )
    contract = env.contracts.get_contract(cid)
    assert contract["number"].startswith("CTR-") and contract["party_name"] == "Empresa Contrato"
    assert [c["id"] for c in env.contracts.expiring_between("2026-01-01", 30)] == [cid]
    assert env.contracts.expiring_between("2026-01-21", 30) == []
    env.contracts.update_status(cid, "ended")
    assert env.contracts.expiring_between("2026-01-01", 30) == []
    with pytest.raises(ValueError):
        env.contracts.create_contract("Ruim", start_date="2026-02-01", end_date="2026-01-01")
    with pytest.raises(ValueError):
        env.contracts.update_status(cid, "banana")


def test_payment_methods_seeded_with_pix(env):
    names = [m["name"] for m in env.finance.list_payment_methods()]
    assert "Pix" in names and "Boleto" in names
    env.finance.create_payment_method("Vale-presente")
    assert "Vale-presente" in [m["name"] for m in env.finance.list_payment_methods()]


def test_recurring_monthly_dates_clamp_day(env):
    ids = env.finance.create_recurring("receivable", 5000, 3, "2026-01-31", description="Aluguel")
    dues = [env.finance.get_entry(i)["due_date"] for i in ids]
    assert dues == ["2026-01-31", "2026-02-28", "2026-03-31"]
    amounts = [env.finance.get_entry(i)["amount_cents"] for i in ids]
    assert sum(amounts) == 15000


def test_reconciliation_flags_movements(env):
    e = env.finance.create_entry("receivable", 10000)
    m = env.finance.settle(e, env.account, 10000)
    assert [x["id"] for x in env.finance.unreconciled_movements()] == [m]
    env.finance.reconcile_movement(m)
    assert env.finance.unreconciled_movements() == []
    with pytest.raises(ValueError):
        env.finance.reconcile_movement("inexistente")


def test_late_charges_math(env):
    e = env.finance.create_entry("receivable", 10000, due_date="2026-01-01")
    charges = env.finance.late_charges(e, "2026-01-11", monthly_rate_pct=1, fine_pct=2)
    assert charges == {"days_overdue": 10, "fine_cents": 200, "interest_cents": 33, "total_cents": 10233}
    env.finance.settle(e, env.account, 4000, occurred_date="2026-01-05")
    charges2 = env.finance.late_charges(e, "2026-01-11", monthly_rate_pct=1, fine_pct=2)
    assert charges2["fine_cents"] == 120 and charges2["interest_cents"] == 20
    assert charges2["total_cents"] == 6140


def test_migration_v1_to_current_preserves_data(tmp_path):
    from core.repositories.database import Database
    from core.services import CrmService

    db_path = tmp_path / "v1.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript((ROOT / "schema" / "migrations" / "001_initial.sql").read_text(encoding="utf-8"))
    conn.execute("INSERT INTO parties(id,kind,name) VALUES('p1','customer','Antigo')")
    conn.commit()
    conn.close()

    db = Database(db_path)
    from core.repositories.database import SCHEMA_VERSION

    assert db.schema_version() == SCHEMA_VERSION
    assert CrmService(db).get_party("p1")["name"] == "Antigo"
    tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"activities", "contracts", "payment_methods", "projects", "project_tasks"} <= tables
    cols = {r[1] for r in db.conn.execute("PRAGMA table_info(cash_movements)")}
    assert "reconciled" in cols
    db.close()
