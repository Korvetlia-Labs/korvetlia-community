# SPDX-License-Identifier: MIT
import pytest


def test_confirm_sale_moves_stock_and_creates_single_receivable(env):
    party = env.crm.create_party("Cliente A", document="11.222.333/0001-44")
    prod = env.catalog.create_product("SKU-1", "Produto A", price_cents=10000, cost_cents=6000, stock_milli=5000)
    sid = env.sales.create_sale("sale", party, [{"product_id": prod, "qty_milli": 2000}])
    entry = env.sales.confirm_sale(sid, due_date="2026-02-01")
    assert entry
    assert env.catalog.get_product(prod)["stock_milli"] == 3000
    rec = env.finance.get_entry(entry)
    assert rec["direction"] == "receivable" and rec["amount_cents"] == 20000 and rec["sale_id"] == sid
    # idempotente: reconfirmar não baixa estoque de novo nem duplica recebível
    assert env.sales.confirm_sale(sid) is None
    assert env.catalog.get_product(prod)["stock_milli"] == 3000
    n = env.db.conn.execute("SELECT COUNT(*) FROM financial_entries WHERE sale_id=?", (sid,)).fetchone()[0]
    assert n == 1


def test_confirm_sale_with_insufficient_stock_changes_nothing(env):
    prod = env.catalog.create_product("SKU-2", "Produto B", price_cents=1000, cost_cents=500, stock_milli=1000)
    sid = env.sales.create_sale("sale", None, [{"product_id": prod, "qty_milli": 5000}])
    with pytest.raises(ValueError):
        env.sales.confirm_sale(sid)
    assert env.catalog.get_product(prod)["stock_milli"] == 1000
    assert env.sales.get_sale(sid)["status"] == "draft"


def test_service_sale_does_not_touch_stock(env):
    svc = env.catalog.create_product("SV-1", "Consultoria", kind="service", price_cents=50000)
    sid = env.sales.create_sale("service_order", None, [{"product_id": svc, "qty_milli": 2000}])
    env.sales.confirm_sale(sid)
    assert env.sales.get_sale(sid)["status"] == "confirmed"
    assert env.catalog.get_product(svc)["stock_milli"] == 0


def test_purchase_increases_stock_and_creates_payable(env):
    sup = env.crm.create_party("Fornecedor X", kind="supplier")
    prod = env.catalog.create_product("SKU-3", "Insumo", price_cents=2000, cost_cents=1000, stock_milli=0)
    pid = env.sales.create_purchase(sup, [{"product_id": prod, "qty_milli": 10000, "unit_cost_cents": 1000}])
    entry = env.sales.confirm_purchase(pid, due_date="2026-03-01")
    assert env.catalog.get_product(prod)["stock_milli"] == 10000
    assert env.finance.get_entry(entry)["direction"] == "payable"
    assert env.sales.confirm_purchase(pid) is None


def test_stock_adjust_cannot_go_negative_and_service_has_no_stock(env):
    prod = env.catalog.create_product("SKU-4", "Produto C", price_cents=100, stock_milli=1000)
    with pytest.raises(ValueError):
        env.catalog.adjust_stock(prod, "out", 2000)
    svc = env.catalog.create_product("SV-2", "Serviço", kind="service", price_cents=100)
    with pytest.raises(ValueError):
        env.catalog.adjust_stock(svc, "in", 1000)


def test_crm_pipeline_and_contacts(env):
    party = env.crm.create_party("Empresa Y", kind="company")
    env.crm.add_contact(party, "Maria", role="Financeiro")
    assert env.crm.list_contacts(party)[0]["name"] == "Maria"
    o1 = env.crm.create_opportunity("Contrato", party_id=party, value_cents=1200000, stage="proposal", probability=60)
    env.crm.create_opportunity("Perdido", party_id=party, value_cents=10000, stage="lost")
    env.crm.move_opportunity(o1, "won")
    summary = env.crm.pipeline_summary()
    assert summary["by_stage"] == {}  # nenhum aberto
    assert summary["win_rate_pct"] == 50.0  # 1 ganha / (1 ganha + 1 perdida), por contagem
    assert env.crm.list_parties(search="Empresa Y")[0]["id"] == party


def test_dashboard_reflects_real_data(env):
    party = env.crm.create_party("Cliente Dash")
    prod = env.catalog.create_product("SKU-D", "Prod Dash", price_cents=5000, cost_cents=2000, stock_milli=10000)
    sid = env.sales.create_sale("sale", party, [{"product_id": prod, "qty_milli": 2000}])
    entry = env.sales.confirm_sale(sid, due_date="2026-01-10")
    env.finance.settle(entry, env.account, 10000, occurred_date="2026-01-05")
    s = env.dashboard.summary(today="2026-01-20")
    assert s["sales_confirmed_cents"] == 10000
    assert s["received_this_month_cents"] == 10000
    assert s["receivables_open_cents"] == 0  # 10000 de 10000? total=10000, pago 10000
    assert env.dashboard.sales_by_party()[0]["party"] == "Cliente Dash"
