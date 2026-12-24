# SPDX-License-Identifier: MIT
"""Sprint 5 — financeiro avançado: baixas com ajustes, rateios, DRE por centro, fluxo e fechamento."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from core.domain.security import AuthorizationError
from core.repositories.database import SCHEMA_VERSION, Database
from core.services import AuthService, OrganizationService

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "schema" / "migrations"


def test_migration_010_preserves_data(tmp_path, monkeypatch):
    import core.repositories.database as dbmod

    old = tmp_path / "migrations-v9"
    old.mkdir()
    for n in range(1, 10):
        src = next(MIGRATIONS.glob(f"{n:03d}_*.sql"))
        shutil.copy(src, old / src.name)
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", old)
    db = Database(tmp_path / "v9.db")
    db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p-old','customer','Cliente Antigo')")
    db.conn.execute(
        "INSERT INTO financial_entries(id, number, direction, party_id, description, amount_cents, paid_cents, status) "
        "VALUES('e-old','REC-0001','receivable','p-old','Antigo',1000,400,'partial')"
    )
    db.conn.execute(
        "INSERT INTO cash_movements(id, financial_entry_id, account_id, kind, amount_cents) "
        "VALUES('m-old','e-old','acc-caixa','receipt',400)"
    )
    db.conn.commit()
    assert db.schema_version() == 9
    db.close()

    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", MIGRATIONS)
    db = Database(tmp_path / "v9.db")
    try:
        assert db.schema_version() == SCHEMA_VERSION >= 10
        assert db.integrity_check() == "ok"
        assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.conn.execute("SELECT principal_cents FROM cash_movements WHERE id='m-old'").fetchone()[0] == 0
        assert db.conn.execute("SELECT amount_cents FROM financial_entries WHERE id='e-old'").fetchone()[0] == 1000
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"settlement_adjustments", "entry_allocations"} <= tables
    finally:
        db.close()


def test_settlement_with_discount_interest_fine_and_reversal(env):
    e = env.finance.create_entry("receivable", 10000, description="Serviço", competence_date="2026-02-01")
    m = env.finance.settle(e, env.account, 9500, occurred_date="2026-02-05", discount_cents=500)
    entry = env.finance.get_entry(e)
    assert entry["status"] == "paid" and entry["paid_cents"] == 10000
    assert env.finance.account_balance(env.account) == 9500
    adj = env.db.conn.execute("SELECT * FROM settlement_adjustments WHERE movement_id=?", (m,)).fetchone()
    assert adj["discount_cents"] == 500 and adj["principal_cents"] == 10000 and adj["reversed"] == 0
    assert env.db.conn.execute("SELECT principal_cents FROM cash_movements WHERE id=?", (m,)).fetchone()[0] == 10000
    # estorno devolve o principal (não o caixa líquido) e marca o ajuste como estornado
    rev = env.finance.reverse_movement(m, occurred_date="2026-02-06")
    entry = env.finance.get_entry(e)
    assert entry["paid_cents"] == 0 and entry["status"] == "pending"
    assert env.finance.account_balance(env.account) == 0
    assert env.db.conn.execute("SELECT reversed FROM settlement_adjustments WHERE movement_id=?", (m,)).fetchone()[0] == 1
    assert env.db.conn.execute("SELECT principal_cents FROM cash_movements WHERE id=?", (rev,)).fetchone()[0] == 10000
    # nova baixa com juros e multa: cliente paga 10500 (10000 principal + 300 juros + 200 multa)
    m2 = env.finance.settle(e, env.account, 10500, occurred_date="2026-02-07", interest_cents=300, fine_cents=200)
    entry = env.finance.get_entry(e)
    assert entry["status"] == "paid" and entry["paid_cents"] == 10000
    assert env.finance.account_balance(env.account) == 10500
    adj2 = env.db.conn.execute("SELECT * FROM settlement_adjustments WHERE movement_id=?", (m2,)).fetchone()
    assert adj2["interest_cents"] == 300 and adj2["fine_cents"] == 200 and adj2["principal_cents"] == 10000
    # pagável com desconto: paga 4500 e quita 5000
    p = env.finance.create_entry("payable", 5000, competence_date="2026-02-01")
    env.finance.settle(p, env.account, 4500, occurred_date="2026-02-08", discount_cents=500)
    assert env.finance.get_entry(p)["status"] == "paid"
    assert env.finance.account_balance(env.account) == 10500 - 4500
    # validações
    e2 = env.finance.create_entry("receivable", 1000, competence_date="2026-02-01")
    with pytest.raises(ValueError):
        env.finance.settle(e2, env.account, 100, discount_cents=-1)
    with pytest.raises(ValueError):
        env.finance.settle(e2, env.account, 100, interest_cents=100)  # principal <= 0
    with pytest.raises(ValueError):
        env.finance.settle(e2, env.account, 900, discount_cents=500)  # principal 1400 > saldo 1000
    env.finance.settle(e2, env.account, 1000, fine_cents=100)  # principal aplicado 900
    assert env.finance.get_entry(e2)["status"] == "partial" and env.finance.get_entry(e2)["paid_cents"] == 900


def test_allocations_and_income_statement_by_cost_center(env):
    cc_a = env.finance.create_cost_center("Comercial")
    cc_b = env.finance.create_cost_center("Operações")
    r1 = env.finance.create_entry("receivable", 10000, competence_date="2026-03-01")
    p1 = env.finance.create_entry("payable", 4000, competence_date="2026-03-02")
    env.finance.create_entry("payable", 2000, cost_center_id=cc_a, competence_date="2026-03-03")
    env.finance.set_entry_allocations(r1, [{"cost_center_id": cc_a, "amount_cents": 6000}, {"cost_center_id": cc_b, "amount_cents": 4000}])
    env.finance.set_entry_allocations(p1, [{"cost_center_id": cc_a, "amount_cents": 1000}, {"cost_center_id": cc_b, "amount_cents": 3000}])
    allocs = env.finance.list_allocations(r1)
    assert {a["cost_center_id"]: a["amount_cents"] for a in allocs} == {cc_a: 6000, cc_b: 4000}
    assert allocs[0]["cost_center_name"] in ("Comercial", "Operações")
    with pytest.raises(ValueError):
        env.finance.set_entry_allocations(r1, [{"cost_center_id": cc_a, "amount_cents": 9999}])  # soma != total
    with pytest.raises(ValueError):
        env.finance.set_entry_allocations(
            r1, [{"cost_center_id": cc_a, "amount_cents": 10000}, {"cost_center_id": cc_a, "amount_cents": 0}]
        )
    with pytest.raises(ValueError):
        env.finance.set_entry_allocations(r1, [{"cost_center_id": "inexistente", "amount_cents": 10000}])
    with pytest.raises(ValueError):
        env.finance.set_entry_allocations(r1, [{"cost_center_id": cc_a, "amount_cents": 0}])
    assert env.finance.list_allocations("inexistente") == []
    dre = env.finance.income_statement_by_cost_center("2026-03-01", "2026-03-31")
    by_center = {c["cost_center_id"]: c for c in dre["centers"]}
    assert by_center[cc_a]["revenue_cents"] == 6000 and by_center[cc_a]["expense_cents"] == 3000
    assert by_center[cc_b]["revenue_cents"] == 4000 and by_center[cc_b]["expense_cents"] == 3000
    assert by_center[cc_a]["result_cents"] == 3000 and by_center[cc_b]["result_cents"] == 1000
    assert dre["total_revenue_cents"] == 10000 and dre["total_expense_cents"] == 6000 and dre["total_result_cents"] == 4000
    total = env.finance.income_statement("2026-03-01", "2026-03-31")
    assert total["revenue_cents"] == dre["total_revenue_cents"] and total["expense_cents"] == dre["total_expense_cents"]
    # substituir rateio remove os anteriores
    env.finance.set_entry_allocations(r1, [{"cost_center_id": cc_b, "amount_cents": 10000}])
    assert [a["cost_center_id"] for a in env.finance.list_allocations(r1)] == [cc_b]
    with pytest.raises(ValueError):
        env.finance.income_statement_by_cost_center("2026-03-31", "2026-03-01")


def test_cashflow_report_and_closing_checklist(env):
    acc2 = env.finance.create_account("Banco B", kind="bank", opening_balance_cents=500)
    r = env.finance.create_entry("receivable", 10000, competence_date="2026-01-05", due_date="2026-01-10")
    p = env.finance.create_entry("payable", 3000, competence_date="2026-01-06", due_date="2026-01-15")
    env.finance.settle(r, env.account, 10000, occurred_date="2026-01-10")
    env.finance.settle(p, env.account, 3000, occurred_date="2026-01-15")
    env.finance.transfer(env.account, acc2, 2000, occurred_date="2026-01-20")
    report = env.finance.cashflow_report("2026-01-01", "2026-01-31")
    assert report["opening_balance_cents"] == 500  # saldo inicial da conta Banco B
    assert report["receipts_cents"] == 10000 and report["payments_cents"] == 3000
    assert report["net_cents"] == 7000 and report["closing_balance_cents"] == 7500
    assert report["closing_balance_cents"] == env.finance.total_balance()
    by_acc = {a["account_id"]: a for a in report["by_account"]}
    assert by_acc[env.account]["closing_cents"] == 5000 and by_acc[acc2]["closing_cents"] == 2500
    assert "projection" in report
    report2 = env.finance.cashflow_report("2026-02-01", "2026-02-28")
    assert report2["opening_balance_cents"] == 7500 and report2["receipts_cents"] == 0 and report2["closing_balance_cents"] == 7500
    with pytest.raises(ValueError):
        env.finance.cashflow_report("2026-02-01", "2026-01-01")
    checklist = env.finance.closing_checklist("2026-01")
    assert checklist["closed"] is False and checklist["pending_receivables_count"] == 0
    r2 = env.finance.create_entry("receivable", 500, competence_date="2026-01-25", due_date="2026-01-30")
    checklist = env.finance.closing_checklist("2026-01")
    assert checklist["pending_receivables_count"] == 1 and checklist["pending_receivables_cents"] == 500
    env.finance.close_period("2026-01", notes="Fechamento")
    assert env.finance.closing_checklist("2026-01")["closed"] is True
    env.finance.reopen_period("2026-01", reason="Ajuste")
    assert env.finance.closing_checklist("2026-01")["closed"] is False
    assert r2


def test_finance_advanced_permissions_and_isolation(env):
    auth = AuthService(env.db)
    auth.bootstrap_admin("admin", "Administrador", "SenhaForte123")
    token = auth.login("admin", "SenhaForte123")["token"]
    with auth.session_scope(token):
        org = OrganizationService(env.db)
        comp_b = org.create_company("Empresa B")
        cc_a = env.finance.create_cost_center("Centro A")
        entry_a = env.finance.create_entry("receivable", 5000, competence_date="2026-04-01")
        env.finance.set_entry_allocations(entry_a, [{"cost_center_id": cc_a, "amount_cents": 5000}])
        m_a = env.finance.settle(entry_a, env.account, 5000, occurred_date="2026-04-05")
        auth.create_user("leitor5", "Leitor", "SenhaLeitor1", role_id="role-viewer")
        auth.switch_company(token, comp_b)
    with auth.session_scope(token):
        assert env.finance.list_entries() == []
        assert env.finance.get_entry(entry_a) is None
        assert env.finance.list_allocations(entry_a) == []
        assert env.finance.cashflow_report("2026-04-01", "2026-04-30")["receipts_cents"] == 0
        assert env.finance.income_statement_by_cost_center("2026-04-01", "2026-04-30")["centers"] == []
        with pytest.raises(ValueError):
            env.finance.set_entry_allocations(entry_a, [{"cost_center_id": cc_a, "amount_cents": 5000}])
        with pytest.raises(ValueError):
            env.finance.settle(entry_a, env.account, 100)
        auth.switch_company(token, "default")
    login = auth.login("leitor5", "SenhaLeitor1")
    with auth.session_scope(login["token"]):
        assert env.finance.get_entry(entry_a) is not None
        assert env.finance.cashflow_report("2026-04-01", "2026-04-30")["receipts_cents"] == 5000
        with pytest.raises(AuthorizationError):
            env.finance.settle(entry_a, env.account, 1)
        with pytest.raises(AuthorizationError):
            env.finance.set_entry_allocations(entry_a, [{"cost_center_id": cc_a, "amount_cents": 5000}])
        with pytest.raises(AuthorizationError):
            env.finance.close_period("2026-04")
    assert m_a
