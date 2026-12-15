# SPDX-License-Identifier: MIT
import pytest


def test_partial_settlement_updates_balance_and_status(env):
    e = env.finance.create_entry("receivable", 10000, description="Venda", due_date="2026-01-10")
    m = env.finance.settle(e, env.account, 4000)
    entry = env.finance.get_entry(e)
    assert entry["paid_cents"] == 4000 and entry["status"] == "partial"
    assert env.finance.account_balance(env.account) == 4000
    env.finance.settle(e, env.account, 6000)
    entry = env.finance.get_entry(e)
    assert entry["status"] == "paid"
    assert env.finance.account_balance(env.account) == 10000
    assert m


def test_over_settlement_is_rejected(env):
    e = env.finance.create_entry("payable", 1000)
    with pytest.raises(ValueError):
        env.finance.settle(e, env.account, 1001)


def test_transfer_is_not_revenue_or_expense(env):
    other = env.finance.create_account("Banco X")
    e = env.finance.create_entry("receivable", 5000)
    env.finance.settle(e, env.account, 5000)
    before_total = env.finance.total_balance()
    env.finance.transfer(env.account, other, 2000)
    assert env.finance.total_balance() == before_total  # neutro
    assert env.finance.account_balance(env.account) == 3000
    assert env.finance.account_balance(other) == 2000
    # transferências não aparecem como receita/despesa do período
    dash = env.dashboard.cashflow_by_month(1, today="2026-12-15")
    m = [x for x in dash if x["received_cents"]][0]
    assert m["received_cents"] == 5000 and m["paid_cents"] == 0


def test_reversal_preserves_history(env):
    e = env.finance.create_entry("receivable", 8000)
    m = env.finance.settle(e, env.account, 8000, occurred_date="2026-01-05")
    rev = env.finance.reverse_movement(m, occurred_date="2026-01-06", reason="depósito devolvido")
    entry = env.finance.get_entry(e)
    assert entry["paid_cents"] == 0 and entry["status"] == "pending"
    assert env.finance.account_balance(env.account) == 0
    kinds = [x["kind"] for x in env.finance.cash_movements()]
    assert kinds.count("receipt") == 1 and kinds.count("reversal_receipt") == 1
    with pytest.raises(ValueError):
        env.finance.reverse_movement(m)  # já estornado
    assert rev


def test_cancel_requires_no_payments_and_preserves_record(env):
    e = env.finance.create_entry("payable", 3000)
    env.finance.settle(e, env.account, 1000)
    with pytest.raises(ValueError):
        env.finance.cancel_entry(e)
    e2 = env.finance.create_entry("payable", 3000)
    env.finance.cancel_entry(e2, "duplicado")
    assert env.finance.get_entry(e2)["status"] == "cancelled"
    # cancelado não conta como aberto
    assert all(x["id"] != e2 for x in env.finance.list_entries(status="pending"))


def test_installments_sum_to_total(env):
    ids = env.finance.create_installments("receivable", 10000, 3, "2026-02-01", description="Serviço")
    amounts = [env.finance.get_entry(i)["amount_cents"] for i in ids]
    assert amounts == [3334, 3333, 3333] and sum(amounts) == 10000


def test_cashflow_projection_uses_due_dates(env):
    r = env.finance.create_entry("receivable", 7000, due_date="2026-02-10")
    env.finance.create_entry("payable", 2000, due_date="2026-02-10")
    env.finance.settle(r, env.account, 7000, occurred_date="2026-01-01")
    proj = env.finance.cashflow_projection()
    feb = [p for p in proj if p["date"] == "2026-02-10"][0]
    assert feb["receivables_cents"] == 0 and feb["payables_cents"] == 2000
    assert feb["projected_balance_cents"] == 7000 - 2000


def test_overdue_detection(env):
    env.finance.create_entry("receivable", 1000, due_date="2026-01-01")
    env.finance.create_entry("receivable", 1000, due_date="2999-01-01")
    assert len(env.finance.overdue("2026-06-01")) == 1
