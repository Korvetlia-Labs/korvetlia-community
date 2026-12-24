# SPDX-License-Identifier: MIT
"""Integração de interface (Kivy headless com SDL dummy) × serviços × persistência."""

from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

# Estes testes instanciam widgets reais: precisam de um provider de janela real
# (X11/Xvfb ou SDL). Removemos o provider "mock" do CI e usamos SDL dummy quando não há display.
os.environ.pop("KIVY_WINDOW", None)
os.environ.pop("KIVY_GL_BACKEND", None)
if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("KIVY_NO_CONSOLELOG", "1")
os.environ.setdefault("KIVY_NO_ARGS", "1")

pytest.importorskip("kivy")


def _fake_app(env, tmp_path):
    return SimpleNamespace(
        services=env.services if hasattr(env, "services") else _services(env),
        db=env.db,
        default_export_dir=tmp_path,
        _login_notice="",
    )


def _services(env):
    return SimpleNamespace(
        crm=env.crm,
        catalog=env.catalog,
        finance=env.finance,
        sales=env.sales,
        dashboard=env.dashboard,
        library=env.library,
        import_export=env.import_export,
        contracts=env.contracts,
        projects=env.projects,
        documents=env.documents,
        purchases=env.purchases,
        price_tables=env.price_tables,
        proposals=env.proposals,
        auth=env.auth,
        organization=env.organization,
        audit=env.audit,
    )


def test_warehouses_screen_creates_and_transfers_end_to_end(env, tmp_path):
    from app.supply_screens import WarehousesScreen

    app = _fake_app(env, tmp_path)
    prod = env.catalog.create_product("UI-WH", "Produto UI Depósito", cost_cents=1000, stock_milli=4000)
    screen = WarehousesScreen(app)
    assert screen._wh_by_label and screen._prod_by_label
    screen.wh_name.text = "Loja UI"
    screen.wh_code.text = "LUI"
    screen.wh_address.text = "Rua UI"
    screen._create()
    assert "criado" in screen.msg.text.lower()
    assert any("Loja UI" in label for label in screen._wh_by_label)
    default_label = next(label for label in screen._wh_by_label if "Depósito Principal" in label)
    loja_label = next(label for label in screen._wh_by_label if "Loja UI" in label)
    prod_label = next(label for label in screen._prod_by_label if "UI-WH" in label)
    screen.prod_spin.text = prod_label
    screen.from_spin.text = default_label
    screen.to_spin.text = loja_label
    screen.qty_inp.text = "1,5"
    screen.notes_inp.text = "UI"
    screen._transfer()
    assert "transferência realizada" in screen.msg.text.lower()
    alloc = {r["warehouse_name"]: r["qty_milli"] for r in env.catalog.warehouse_stock(prod)}
    assert alloc == {"Depósito Principal": 2500, "Loja UI": 1500}
    assert env.catalog.get_product(prod)["stock_milli"] == 4000
    assert "Loja UI" in screen.transfers_label.text


def test_purchase_advanced_screen_full_flow(env, tmp_path):
    from app.supply_screens import PurchaseAdvancedScreen

    app = _fake_app(env, tmp_path)
    env.crm.create_party("Fornecedor UI", kind="supplier")
    prod = env.catalog.create_product("UI-PR", "Insumo UI", price_cents=3000, cost_cents=1000, stock_milli=0)
    screen = PurchaseAdvancedScreen(app)
    assert screen._prod_by_label and screen._supplier_by_label
    screen.req_prod.text = next(label for label in screen._prod_by_label if "UI-PR" in label)
    screen.req_qty.text = "2"
    screen.req_cost.text = "10,00"
    screen._create_request()
    assert "requisição criada" in screen.msg.text.lower()
    assert screen._req_by_label
    req_label = next(iter(screen._req_by_label))
    req_id = screen._req_by_label[req_label]
    screen._select_request(env.purchases.get_request(req_id), req_label)
    screen._request_action("submit_request")
    screen._request_action("approve_request")
    assert env.purchases.get_request(req_id)["status"] == "approved"
    screen.supplier_spin.text = next(label for label in screen._supplier_by_label if "Fornecedor UI" in label)
    screen.quote_prod.text = next(label for label in screen._prod_by_label if "UI-PR" in label)
    screen.quote_qty.text = "2"
    screen.quote_cost.text = "12,00"
    screen.quote_valid.text = "2026-12-31"
    screen.quote_days.text = "3"
    screen._create_quote()
    assert "cotação criada" in screen.msg.text.lower()
    assert screen._quote_by_label
    quote_label = next(iter(screen._quote_by_label))
    quote_id = screen._quote_by_label[quote_label]
    screen._select_quote_row(env.purchases.get_quote(quote_id), quote_label)
    assert "★" in screen.compare_label.text
    screen._select_quote()
    assert "pedido de compra criado" in screen.msg.text.lower()
    assert screen.selected_purchase
    purchase_id = screen.selected_purchase
    assert env.sales.get_purchase(purchase_id)["status"] == "draft"
    screen._select_purchase(purchase_id, "compra UI")
    assert "pendente" in screen.progress_label.text.lower()
    item_label = next(iter(screen._item_by_label))
    screen.item_spin.text = item_label
    screen.recv_qty.text = "1"
    screen.recv_date.text = "2026-02-01"
    screen._receive()
    assert "parcial" in screen.msg.text.lower()
    assert env.catalog.get_product(prod)["stock_milli"] == 1000
    assert env.sales.get_purchase(purchase_id)["status"] == "draft"
    # segundo recebimento conclui
    screen._select_purchase(purchase_id, "compra UI")
    screen.item_spin.text = next(iter(screen._item_by_label))
    screen.recv_qty.text = "1"
    screen._receive()
    assert "concluída" in screen.msg.text.lower()
    assert env.catalog.get_product(prod)["stock_milli"] == 2000
    assert env.sales.get_purchase(purchase_id)["status"] == "confirmed"
    entries = env.finance.list_entries()
    assert len(entries) == 1 and entries[0]["direction"] == "payable" and entries[0]["amount_cents"] == 2400
    assert "GR-" in screen.receipts_label.text


def test_change_password_screen_validates_and_calls_app(env, tmp_path):
    from app.admin_screens import ChangePasswordScreen

    calls = []

    class FakeApp:
        _login_notice = ""

        def change_required_password(self, current, new):
            calls.append((current, new))

    screen = ChangePasswordScreen(FakeApp())
    screen.current_inp.text = "Atual123"
    screen.new_inp.text = "NovaSenha123"
    screen.confirm_inp.text = "Diferente123"
    screen._submit()
    assert "não coincide" in screen.msg.text.lower() and calls == []
    screen.confirm_inp.text = "NovaSenha123"
    screen._submit()
    assert calls == [("Atual123", "NovaSenha123")]


def test_login_screen_shows_notice_and_calls_app(env, tmp_path):
    from app.admin_screens import LoginScreen

    calls = []

    class FakeApp:
        _login_notice = "Senha alterada com sucesso."

        def login_with_credentials(self, username, password):
            calls.append((username, password))

    screen = LoginScreen(FakeApp())
    assert "Senha alterada" in screen.msg.text
    screen.user_inp.text = "admin"
    screen.pass_inp.text = "SenhaForte123"
    screen._login()
    assert calls == [("admin", "SenhaForte123")]


def test_commercial_screen_pipeline_price_table_and_proposal_flow(env, tmp_path):
    from app.commercial_screens import CommercialScreen

    app = _fake_app(env, tmp_path)
    party = env.crm.create_party("Cliente UI Comercial")
    env.catalog.create_product("UI-COM", "Serviço UI Comercial", price_cents=10000, cost_cents=2000, stock_milli=0)
    opp = env.crm.create_opportunity("Oportunidade UI", party_id=party, value_cents=20000, stage="proposal")
    screen = CommercialScreen(app)
    assert screen._party_by_label and screen._prod_by_label and screen._opp_by_label
    screen.stage_name.text = "Prospecção UI"
    screen.stage_prob.text = "10"
    screen._create_stage()
    assert "criada" in screen.msg.text.lower()
    assert "Prospecção UI" in screen.stages_label.text
    screen.table_name.text = "Tabela UI"
    screen.table_discount.text = "5"
    screen._create_table()
    assert "criada" in screen.msg.text.lower()
    table_label = next(label for label in screen._table_by_label if "Tabela UI" in label)
    screen.table_spin.text = table_label
    screen.pt_prod.text = next(label for label in screen._prod_by_label if "UI-COM" in label)
    screen.pt_price.text = "90,00"
    screen.pt_discount.text = "10"
    screen._set_table_item()
    assert "salvo" in screen.msg.text.lower()
    screen.prop_party.text = next(label for label in screen._party_by_label if "Cliente UI Comercial" in label)
    screen.prop_opp.text = next(label for label in screen._opp_by_label if "Oportunidade UI" in label)
    screen.prop_title.text = "Proposta UI"
    screen.prop_prod.text = next(label for label in screen._prod_by_label if "UI-COM" in label)
    screen.prop_qty.text = "2"
    screen.prop_valid.text = "2027-12-31"
    screen.prop_discount.text = "0"
    screen._create_proposal()
    assert "proposta criada" in screen.msg.text.lower()
    assert screen.selected_proposal
    prop = env.proposals.get_proposal(screen.selected_proposal)
    assert prop["total_cents"] == 16200 and prop["opportunity_id"] == opp
    screen._proposal_action("send_proposal")
    assert env.proposals.get_proposal(screen.selected_proposal)["status"] == "sent"
    screen._export_pdf()
    assert "pdf exportado" in screen.msg.text.lower()
    screen._accept_proposal()
    assert "convertida em venda" in screen.msg.text.lower()
    assert env.proposals.get_proposal(screen.selected_proposal)["status"] == "accepted"
    assert env.crm.list_opportunities(status="won")[0]["id"] == opp


def test_finance_advanced_screen_settle_allocate_reports_and_closing(env, tmp_path):
    from app.finance_advanced_screen import FinanceAdvancedScreen

    app = _fake_app(env, tmp_path)
    cc = env.finance.create_cost_center("Centro UI")
    entry = env.finance.create_entry("receivable", 10000, competence_date="2026-07-01", due_date="2026-07-10")
    screen = FinanceAdvancedScreen(app)
    assert screen._entry_by_label and screen._account_by_label and screen._cc_by_label
    screen.entry_spin.text = next(label for label in screen._entry_by_label if "REC-" in label)
    screen.account_spin.text = next(iter(screen._account_by_label))
    screen.amount_inp.text = "95,00"
    screen.discount_inp.text = "5,00"
    screen.date_inp.text = "2026-07-05"
    screen._settle()
    assert "baixa registrada" in screen.msg.text.lower()
    assert env.finance.get_entry(entry)["status"] == "paid"
    screen.alloc_entry_spin.text = next(label for label in screen._all_entry_by_label if "REC-" in label)
    screen.cc_spin.text = "Centro UI"
    screen.alloc_amount_inp.text = "100,00"
    screen._allocate()
    assert "rateio salvo" in screen.msg.text.lower()
    assert env.finance.list_allocations(entry)[0]["cost_center_id"] == cc
    screen.start_inp.text = "2026-07-01"
    screen.end_inp.text = "2026-07-31"
    screen._dre()
    assert "Centro UI" in screen.report_label.text and "resultado" in screen.report_label.text.lower()
    screen._cashflow()
    assert "Fluxo realizado" in screen.report_label.text and "fechamento" in screen.report_label.text.lower()
    screen.period_inp.text = "2026-07"
    screen._checklist()
    assert "aberto" in screen.closing_label.text.lower()
    screen._close(True)
    assert "fechado" in screen.closing_label.text.lower()
    screen._close(False)
    assert "aberto" in screen.closing_label.text.lower()
