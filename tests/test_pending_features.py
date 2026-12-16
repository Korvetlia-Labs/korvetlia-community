# SPDX-License-Identifier: MIT
"""Testes das funcionalidades implementadas na continuidade autônoma."""

import pytest

from core.i18n import LOCALES, t


def test_projects_and_tasks(env):
    party = env.crm.create_party("Cliente Projeto")
    pid = env.projects.create_project("Implantação", party_id=party, budget_cents=500000, start_date="2026-01-01", end_date="2026-06-30")
    proj = env.projects.get_project(pid)
    assert proj["number"].startswith("PRJ-") and proj["status"] == "active"
    assert proj["party_name"] == "Cliente Projeto"
    t1 = env.projects.add_task(pid, "Kickoff", due_date="2026-01-10")
    env.projects.add_task(pid, "Entrega final", due_date="2026-06-20")
    env.projects.complete_task(t1)
    assert env.projects.progress(pid) == {"total": 2, "done": 1, "pct": 50.0}
    env.projects.update_status(pid, "paused")
    assert env.projects.list_projects(status="paused")[0]["id"] == pid
    with pytest.raises(ValueError):
        env.projects.create_project("Ruim", start_date="2026-02-01", end_date="2026-01-01")


def test_sales_commission(env):
    seller = env.crm.create_party("Vendedor", kind="partner")
    client = env.crm.create_party("Cliente Comissão")
    prod = env.catalog.create_product("PC-1", "Produto Comissão", price_cents=10000, cost_cents=5000, stock_milli=10000)
    sid = env.sales.create_sale("sale", client, [{"product_id": prod, "qty_milli": 2000}], seller_party_id=seller, commission_pct_x100=300)
    assert env.sales.commission_cents_for_sale(sid) == 0  # ainda rascunho
    env.sales.confirm_sale(sid)
    assert env.sales.commission_cents_for_sale(sid) == 600  # 3% de R$ 200,00
    assert env.sales.commission_total_cents(seller) == 600
    assert env.sales.commission_total_cents() == 600


def test_inventory_count_guided(env):
    prod = env.catalog.create_product("INV-1", "Item", price_cents=1000, stock_milli=10000)
    other = env.catalog.create_product("INV-2", "Intocado", price_cents=1000, stock_milli=5000)
    diffs = env.catalog.inventory_count({prod: 9000}, reason="Contagem")
    assert diffs[0]["diff_milli"] == -1000
    assert env.catalog.get_product(prod)["stock_milli"] == 9000
    assert env.catalog.get_product(other)["stock_milli"] == 5000  # não informado: intacto
    svc = env.catalog.create_product("INV-S", "Serviço", kind="service", price_cents=100)
    with pytest.raises(ValueError):
        env.catalog.inventory_count({svc: 100})


def test_apply_late_charges_posts_once_per_day(env):
    e = env.finance.create_entry("receivable", 10000, due_date="2026-01-01")
    cid = env.finance.apply_late_charges(e, "2026-01-11", monthly_rate_pct=1, fine_pct=2)
    assert cid
    charge = env.finance.get_entry(cid)
    assert charge["amount_cents"] == 233  # multa 200 + juros 33
    assert charge["direction"] == "receivable"
    assert env.finance.apply_late_charges(e, "2026-01-11", monthly_rate_pct=1, fine_pct=2) is None
    assert env.finance.apply_late_charges(e, "2025-12-31", monthly_rate_pct=1, fine_pct=2) is None


def test_spreadsheet_import_xlsx_and_ods(env, tmp_path):
    from spreadsheet.generate import generate

    out = generate(tmp_path)
    for fmt in ("xlsx", "ods"):
        report = env.import_export.preview_import("products", out[fmt])
        assert report["valid"] == 1 and not report["errors"], (fmt, report)
    env2_party = env.import_export.apply_import("parties", out["ods"])
    assert env2_party["inserted"] == 1
    party = env.crm.list_parties(search="Exemplo")[0]
    assert party["kind"] == "customer" and party["city"] == "São Paulo" and party["state"] == "SP"


def test_ofx_import_moves_account_balance(env, tmp_path):
    ofx = tmp_path / "extrato.ofx"
    ofx.write_text(
        "OFXHEADER:100\n<OFX><BANKTRANLIST>"
        "<STMTTRN><TRNTYPE>CREDIT</TRNTYPE><DTPOSTED>20260105</DTPOSTED>"
        "<TRNAMT>1000.00</TRNAMT><NAME>Cliente</NAME></STMTTRN>"
        "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20260106</DTPOSTED>"
        "<TRNAMT>-250.00</TRNAMT><MEMO>Fornecedor</MEMO></STMTTRN>"
        "</BANKTRANLIST></OFX>",
        encoding="utf-8",
    )
    preview = env.import_export.preview_ofx(ofx)
    assert preview["total"] == 2 and preview["credits_cents"] == 100000
    assert env.import_export.apply_ofx(ofx, env.account)["inserted"] == 2
    assert env.finance.account_balance(env.account) == 75000


def test_xml_import_with_xxe_guard(env, tmp_path):
    xml = tmp_path / "parties.xml"
    xml.write_text(
        "<parties><party><name>Empresa XML</name><kind>customer</kind></party></parties>",
        encoding="utf-8",
    )
    assert env.import_export.apply_import("parties", xml)["inserted"] == 1
    bad = tmp_path / "bad.xml"
    bad.write_text('<!DOCTYPE x [<!ENTITY e "v">]><parties/>', encoding="utf-8")
    with pytest.raises(ValueError, match="DOCTYPE"):
        env.import_export.preview_import("parties", bad)


def test_i18n_parity_and_fallback():
    keys = None
    for locale in LOCALES:
        from core.i18n import STRINGS

        current = set(STRINGS[locale])
        keys = current if keys is None else keys & current
    assert keys, "nenhuma chave comum entre locales"
    assert t("nav.dashboard", "en-US") == "Dashboard"
    assert t("nav.dashboard", "es-419") == "Panel"
    assert t("inexistente", "en-US") == "inexistente"  # fallback: retorna a chave
