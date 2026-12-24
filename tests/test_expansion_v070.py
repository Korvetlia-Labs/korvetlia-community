# SPDX-License-Identifier: MIT
"""Sprint de expansão v0.7.0: pipeline, lotes, documentos, metas, DRE, fechamento e tarefas."""

from __future__ import annotations

import hashlib
import stat

import pytest

from core.repositories.database import SCHEMA_VERSION, Database
from core.services import DocumentService


# -- esquema ---------------------------------------------------------------
def test_schema_v5_tables_exist(env):
    assert SCHEMA_VERSION >= 5
    assert env.db.schema_version() == SCHEMA_VERSION
    tables = {r[0] for r in env.db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"opportunity_history", "stock_lots", "documents", "sales_goals", "financial_closings"} <= tables
    cols = {r[1] for r in env.db.conn.execute("PRAGMA table_info(project_tasks)")}
    assert {"priority", "parent_task_id", "completed_at", "notes"} <= cols
    cols = {r[1] for r in env.db.conn.execute("PRAGMA table_info(products)")}
    assert {"max_stock_milli", "location", "barcode"} <= cols
    cols = {r[1] for r in env.db.conn.execute("PRAGMA table_info(sales)")}
    assert "converted_to_id" in cols
    # índices de desempenho aditivos
    indexes = {r[0] for r in env.db.conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {"idx_sale_items_sale", "idx_fin_competence", "idx_documents_entity", "idx_tasks_parent"} <= indexes
    assert env.db.integrity_check() == "ok"


def test_fresh_file_database_reaches_current_schema(tmp_path):
    db = Database(tmp_path / "new.db")
    try:
        assert db.schema_version() == SCHEMA_VERSION >= 5
        db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p1','customer','Cliente')")
        db.conn.commit()
        db.conn.execute("DELETE FROM parties WHERE id='p1'")
        db.conn.commit()
    finally:
        db.close()


# -- CRM: histórico e previsão ponderada ----------------------------------
def test_opportunity_stage_history_is_recorded(env):
    party = env.crm.create_party("Lead Histórico", kind="lead")
    oid = env.crm.create_opportunity("Projeto X", party_id=party, value_cents=10000, probability=20)
    env.crm.move_opportunity(oid, "proposal")
    env.crm.move_opportunity(oid, "negotiation")
    env.crm.move_opportunity(oid, "won")
    history = env.crm.opportunity_history(oid)
    assert [h["from_stage"] for h in history] == ["", "qualification", "proposal", "negotiation"]
    assert [h["to_stage"] for h in history] == ["qualification", "proposal", "negotiation", "won"]
    assert all(h["opportunity_id"] == oid for h in history)
    # mover para a mesma etapa não duplica histórico
    env.crm.move_opportunity(oid, "won")
    assert len(env.crm.opportunity_history(oid)) == 4
    with pytest.raises(ValueError):
        env.crm.move_opportunity("nao-existe", "proposal")
    with pytest.raises(ValueError):
        env.crm.opportunity_history("")
    assert env.crm.opportunity_history("nao-existe") == []


def test_pipeline_weighted_forecast(env):
    env.crm.create_opportunity("A", value_cents=10000, probability=50)
    env.crm.create_opportunity("B", value_cents=20000, probability=30, stage="proposal")
    won = env.crm.create_opportunity("C", value_cents=5000, probability=100, stage="won")
    assert won
    summary = env.crm.pipeline_summary()
    assert summary["open_value_cents"] == 30000
    assert summary["weighted_expected_cents"] == 11000  # 5000 + 6000
    assert summary["won_value_cents"] == 5000
    assert summary["won_count"] == 1


# -- Estoque: lotes, validade, localização e limites ------------------------
def test_product_extra_fields_and_overstock(env):
    pid = env.catalog.create_product(
        "LOT-1",
        "Produto com lote",
        price_cents=5000,
        cost_cents=3000,
        stock_milli=2000,
        max_stock_milli=5000,
        location="A1",
        barcode="789000000001",
    )
    prod = env.catalog.get_product(pid)
    assert prod["max_stock_milli"] == 5000 and prod["location"] == "A1" and prod["barcode"] == "789000000001"
    assert env.catalog.get_by_barcode("789000000001")["id"] == pid
    assert env.catalog.overstock() == []
    env.catalog.adjust_stock(pid, "in", 4000)
    assert [p["id"] for p in env.catalog.overstock()] == [pid]
    env.catalog.update_product(pid, max_stock_milli=10000, location="B2")
    assert env.catalog.get_product(pid)["max_stock_milli"] == 10000
    with pytest.raises(ValueError):
        env.catalog.update_product(pid, max_stock_milli=-1)
    with pytest.raises(ValueError):
        env.catalog.create_product("LOT-NEG", "Neg", max_stock_milli=-5)


def test_stock_lots_receive_consume_and_expiry(env):
    pid = env.catalog.create_product("LOT-2", "Item Lote", cost_cents=1000, stock_milli=0)
    lot_id = env.catalog.receive_lot(pid, "L-001", 3000, expires_on="2026-01-10", location="A1", unit_cost_cents=1200)
    assert env.catalog.get_product(pid)["stock_milli"] == 3000
    lots = env.catalog.list_lots(pid)
    assert len(lots) == 1 and lots[0]["lot_code"] == "L-001" and lots[0]["qty_milli"] == 3000
    # mesmo lote/código/validade/local soma ao existente
    env.catalog.receive_lot(pid, "L-001", 1000, expires_on="2026-01-10", location="A1")
    assert env.catalog.list_lots(pid)[0]["qty_milli"] == 4000
    assert env.catalog.get_product(pid)["stock_milli"] == 4000
    # segundo lote com validade distinta
    env.catalog.receive_lot(pid, "L-002", 2000, expires_on="2026-03-01", location="A2")
    assert len(env.catalog.list_lots(pid, only_available=True)) == 2
    expiring = env.catalog.expiring_lots("2026-01-01", within_days=30)
    assert [x["lot_code"] for x in expiring] == ["L-001"]
    assert expiring[0]["product_name"] == "Item Lote" and expiring[0]["sku"] == "LOT-2"
    env.catalog.consume_lot(lot_id, 1500, notes="Uso interno")
    assert env.catalog.list_lots(pid)[0]["qty_milli"] == 2500
    assert env.catalog.get_product(pid)["stock_milli"] == 4500  # 6000 total - 1500 consumidos
    with pytest.raises(ValueError):
        env.catalog.consume_lot(lot_id, 99999)
    with pytest.raises(ValueError):
        env.catalog.receive_lot(pid, "L-X", 1000, expires_on="10/01/2026")
    with pytest.raises(ValueError):
        env.catalog.receive_lot(pid, "L-Y", 0)
    svc = env.catalog.create_product("LOT-SVC", "Serviço", kind="service")
    with pytest.raises(ValueError):
        env.catalog.receive_lot(svc, "L-Z", 1000)


def test_stock_valuation(env):
    env.catalog.create_product("VAL-1", "A", cost_cents=2500, stock_milli=2000)  # 5000
    env.catalog.create_product("VAL-2", "B", cost_cents=333, stock_milli=1000)  # 333
    assert env.catalog.stock_valuation_cents() == 5333


# -- Documentos ------------------------------------------------------------
def test_documents_crud_export_and_security(env, tmp_path):
    docs = DocumentService(env.db)
    party = env.crm.create_party("Cliente Documentos")
    content = b"%PDF-1.4 conteudo de teste"
    doc_id = docs.add_document(
        "party",
        party,
        "Contrato assinado",
        "../../etc/passwd.pdf",
        content,
        mime="application/pdf",
        notes="via teste",
    )
    listed = docs.list_documents(entity_type="party", entity_id=party)
    assert len(listed) == 1 and listed[0]["title"] == "Contrato assinado"
    assert "content" not in listed[0]
    assert listed[0]["size_bytes"] == len(content)
    assert listed[0]["sha256"] == hashlib.sha256(content).hexdigest()
    full = docs.get_document(doc_id, include_content=True)
    assert bytes(full["content"]) == content
    assert docs.get_document("nao-existe") is None
    paths = [docs.export_document(doc_id, tmp_path), docs.export_document(doc_id, tmp_path)]
    assert len(set(paths)) == 2 and all(p.exists() for p in paths)
    for p in paths:
        assert p.parent == tmp_path and p.read_bytes() == content
        if stat and hasattr(stat, "S_IMODE"):
            assert stat.S_IMODE(p.stat().st_mode) == 0o600
    with pytest.raises(ValueError):
        docs.add_document("party", party, "", "vazio.txt", content)
    with pytest.raises(ValueError):
        docs.add_document("party", party, "Sem conteúdo", "x.txt", b"")
    with pytest.raises(ValueError):
        docs.add_document("entidade-invalida", party, "X", "x.txt", content)
    with pytest.raises(ValueError):
        docs.add_document("party", "party-inexistente", "X", "x.txt", content)
    with pytest.raises(ValueError):
        docs.add_document("other", "", "Grande", "big.bin", b"x" * (DocumentService.MAX_DOCUMENT_BYTES + 1))
    docs.delete_document(doc_id)
    assert docs.list_documents() == []
    with pytest.raises(ValueError):
        docs.delete_document(doc_id)


def test_document_from_file(env, tmp_path):
    docs = DocumentService(env.db)
    src = tmp_path / "contrato.txt"
    src.write_text("cláusulas", encoding="utf-8")
    doc_id = docs.add_document_from_file("other", "", src)
    doc = docs.get_document(doc_id, include_content=True)
    assert doc["filename"] == "contrato.txt" and doc["title"] == "contrato"
    assert bytes(doc["content"]) == "cláusulas".encode()
    with pytest.raises(ValueError):
        docs.add_document_from_file("other", "", tmp_path / "ausente.txt")
    assert env.db.conn.execute("SELECT COUNT(*) FROM audit_log WHERE entity='document'").fetchone()[0] >= 1


# -- Metas de vendas -------------------------------------------------------
def test_sales_goal_progress(env):
    client = env.crm.create_party("Cliente Meta")
    seller = env.crm.create_party("Vendedor Meta", kind="partner")
    prod = env.catalog.create_product("META-1", "Produto Meta", price_cents=10000, stock_milli=100000)
    goal = env.sales.set_goal("2026-02", 30000)
    assert goal
    # venda rascunho não conta
    s1 = env.sales.create_sale("sale", client, [{"product_id": prod, "qty_milli": 1000}], competence_date="2026-02-01")
    assert env.sales.goal_progress("2026-02")["achieved_cents"] == 0
    env.sales.confirm_sale(s1)
    # venda de outro mês não conta
    s2 = env.sales.create_sale("sale", client, [{"product_id": prod, "qty_milli": 1000}], competence_date="2026-03-01")
    env.sales.confirm_sale(s2)
    prog = env.sales.goal_progress("2026-02")
    assert prog["target_cents"] == 30000 and prog["achieved_cents"] == 10000
    assert prog["pct"] == 33.33 and prog["remaining_cents"] == 20000
    # meta por vendedor é independente
    env.sales.set_goal("2026-02", 20000, seller_party_id=seller)
    s3 = env.sales.create_sale(
        "sale", client, [{"product_id": prod, "qty_milli": 2000}], competence_date="2026-02-10", seller_party_id=seller
    )
    env.sales.confirm_sale(s3, due_date="2026-03-10")
    assert env.sales.goal_progress("2026-02", seller_party_id=seller)["achieved_cents"] == 20000
    assert env.sales.goal_progress("2026-02")["achieved_cents"] == 30000
    # upsert atualiza a meta
    env.sales.set_goal("2026-02", 40000)
    assert env.sales.goal_progress("2026-02")["target_cents"] == 40000
    assert len(env.sales.list_goals("2026-02")) == 2
    no_goal = env.sales.goal_progress("2027-01")
    assert no_goal["target_cents"] == 0 and no_goal["pct"] == 0.0
    with pytest.raises(ValueError):
        env.sales.set_goal("2026/02", 1000)
    with pytest.raises(ValueError):
        env.sales.set_goal("2026-02", -1)


# -- Conversão de orçamento ------------------------------------------------
def test_quote_conversion_to_order_and_sale(env):
    client = env.crm.create_party("Cliente Conversão")
    prod = env.catalog.create_product("CONV-1", "Produto Conversão", price_cents=2500, stock_milli=10000)
    quote = env.sales.create_sale(
        "quote",
        client,
        [{"product_id": prod, "qty_milli": 2000, "discount_cents": 100}],
        discount_cents=500,
        notes="Validade 7 dias",
    )
    order = env.sales.convert_sale(quote, "order")
    assert order and order != quote
    conv = env.sales.get_sale(order)
    orig = env.sales.get_sale(quote)
    assert conv["kind"] == "order" and conv["party_id"] == client
    assert conv["total_cents"] == orig["total_cents"]
    assert conv["items"][0]["qty_milli"] == 2000 and conv["items"][0]["unit_price_cents"] == 2500
    assert conv["items"][0]["discount_cents"] == 100
    assert "ORC-" in conv["notes"] or "convertido" in conv["notes"].lower()
    assert env.sales.get_sale(quote)["converted_to_id"] == order
    with pytest.raises(ValueError):
        env.sales.convert_sale(quote, "order")
    sale = env.sales.convert_sale(order, "sale")
    assert env.sales.get_sale(sale)["kind"] == "sale"
    assert env.sales.confirm_sale(sale)
    assert env.catalog.get_product(prod)["stock_milli"] == 8000
    cancelled = env.sales.create_sale("quote", client, [{"product_id": prod, "qty_milli": 1000}])
    env.sales.cancel_sale(cancelled)
    with pytest.raises(ValueError):
        env.sales.convert_sale(cancelled, "order")
    with pytest.raises(ValueError):
        env.sales.convert_sale(sale, "quote")
    fresh_quote = env.sales.create_sale("quote", client, [{"product_id": prod, "qty_milli": 1000}])
    with pytest.raises(ValueError):
        env.sales.convert_sale(fresh_quote, "invalido")


# -- Fechamento financeiro e DRE -------------------------------------------
def test_financial_closing_blocks_mutations(env):
    e = env.finance.create_entry("receivable", 10000, competence_date="2026-01-10", due_date="2026-01-20")
    m = env.finance.settle(e, env.account, 5000, occurred_date="2026-01-15")
    e_zero = env.finance.create_entry("payable", 1000, competence_date="2026-01-12")
    env.finance.close_period("2026-01", notes="Fechamento teste")
    assert env.finance.list_closings()[0]["period"] == "2026-01"
    with pytest.raises(ValueError):
        env.finance.create_entry("payable", 1000, competence_date="2026-01-31")
    with pytest.raises(ValueError):
        env.finance.settle(e, env.account, 1000, occurred_date="2026-01-25")
    with pytest.raises(ValueError):
        env.finance.reverse_movement(m, occurred_date="2026-01-26")
    other = env.finance.create_account("Conta Fechamento")
    with pytest.raises(ValueError):
        env.finance.transfer(env.account, other, 1000, occurred_date="2026-01-10")
    with pytest.raises(ValueError):
        env.finance.cancel_entry(e_zero)
    with pytest.raises(ValueError):
        env.finance.close_period("2026-01")
    with pytest.raises(ValueError):
        env.finance.close_period("2026/01")
    # mutações em período aberto continuam funcionando
    e2 = env.finance.create_entry("payable", 2000, competence_date="2026-02-01", due_date="2026-02-10")
    env.finance.settle(e2, env.account, 2000, occurred_date="2026-02-10")
    env.finance.reopen_period("2026-01", reason="Reabertura autorizada")
    assert env.finance.list_closings() == []
    env.finance.cancel_entry(e_zero, "após reabertura")
    assert env.finance.get_entry(e_zero)["status"] == "cancelled"
    env.finance.reverse_movement(m, occurred_date="2026-01-27")
    env.finance.cancel_entry(e, "após reabertura")
    assert env.finance.get_entry(e)["status"] == "cancelled"
    with pytest.raises(ValueError):
        env.finance.reopen_period("2026-01")


def test_financial_closing_isolation_rule_is_precise(env):
    """Fechamento bloqueia competência/caixa do mês; outro mês aberto não é afetado."""
    env.finance.close_period("2026-01")
    # entrada com competência em fevereiro e vencimento em janeiro é permitida
    e = env.finance.create_entry("payable", 1000, competence_date="2026-02-01", due_date="2026-01-15")
    assert e
    # baixa com caixa em fevereiro permitida
    env.finance.settle(e, env.account, 1000, occurred_date="2026-02-05")
    with pytest.raises(ValueError):
        env.finance.create_entry("payable", 1000, competence_date="2026-01-15")
    # recorrência que cruza mês fechado falha inteira (transação)
    before = len(env.finance.list_entries())
    with pytest.raises(ValueError):
        env.finance.create_recurring("payable", 1000, 2, "2026-02-10", description="Rec", competence_date="2026-01-15")
    assert len(env.finance.list_entries()) == before


def test_income_statement_management_dre(env):
    env.finance.create_entry("receivable", 50000, description="Serviço", competence_date="2026-01-05")
    env.finance.create_entry("receivable", 20000, description="Venda", competence_date="2026-01-20")
    env.finance.create_entry("payable", 30000, description="Fornecedor", competence_date="2026-01-15")
    env.finance.create_entry("receivable", 9999, description="Fora", competence_date="2026-02-01")
    cancelled = env.finance.create_entry("payable", 7000, description="Cancelada", competence_date="2026-01-10")
    env.finance.cancel_entry(cancelled)
    dre = env.finance.income_statement("2026-01-01", "2026-01-31")
    assert dre["revenue_cents"] == 70000 and dre["expense_cents"] == 30000
    assert dre["result_cents"] == 40000
    assert dre["margin_pct"] == 57.14
    assert {c["category"] for c in dre["revenue_by_category"]} == {"Sem categoria"}
    assert sum(c["amount_cents"] for c in dre["expense_by_category"]) == 30000
    empty = env.finance.income_statement("2027-01-01", "2027-01-31")
    assert empty["revenue_cents"] == 0 and empty["result_cents"] == 0 and empty["margin_pct"] == 0.0
    with pytest.raises(ValueError):
        env.finance.income_statement("2026-02-01", "2026-01-01")
    with pytest.raises(ValueError):
        env.finance.income_statement("2026-01-01", "data-ruim")


# -- Projetos e tarefas ----------------------------------------------------
def test_project_tasks_priority_subtasks_and_overdue(env):
    party = env.crm.create_party("Cliente Tarefas")
    pid = env.projects.create_project("Projeto Tarefas", party_id=party)
    parent = env.projects.add_task(pid, "Fase 1", due_date="2026-01-10", priority="high")
    child = env.projects.add_task(pid, "Subtarefa", due_date="2026-01-05", priority="urgent", parent_task_id=parent, notes="detalhe")
    task = env.projects.get_task(child)
    assert task["priority"] == "urgent" and task["parent_task_id"] == parent and task["notes"] == "detalhe"
    env.projects.update_task(child, title="Subtarefa revisada", priority="low", due_date="2026-01-06")
    task = env.projects.get_task(child)
    assert task["title"] == "Subtarefa revisada" and task["priority"] == "low" and task["due_date"] == "2026-01-06"
    assert [t["id"] for t in env.projects.overdue_tasks("2026-01-07")] == [child]
    env.projects.complete_task(child)
    task = env.projects.get_task(child)
    assert task["done"] == 1 and task["completed_at"]
    env.projects.complete_task(child, done=False)
    task = env.projects.get_task(child)
    assert task["done"] == 0 and task["completed_at"] == ""
    with pytest.raises(ValueError):
        env.projects.add_task(pid, "Outra", priority="invalida")
    other = env.projects.create_project("Outro")
    other_task = env.projects.add_task(other, "Tarefa de outro")
    with pytest.raises(ValueError):
        env.projects.add_task(pid, "Cruzar projeto", parent_task_id=other_task)
    with pytest.raises(ValueError):
        env.projects.update_task(child, priority="x")
    with pytest.raises(ValueError):
        env.projects.update_task(child, title="   ")
    env.projects.delete_task(parent)
    assert env.projects.get_task(parent) is None
    assert env.projects.get_task(child) is None  # cascata da subtarefa
    with pytest.raises(ValueError):
        env.projects.delete_task(parent)


# -- Dashboard -------------------------------------------------------------
def test_dashboard_expanded_metrics(env):
    pid = env.catalog.create_product("DASH-1", "Item Dash", cost_cents=2000, stock_milli=5000)
    party = env.crm.create_party("Cliente Dash")
    env.projects.create_project("Projeto Dash", party_id=party)
    env.crm.log_activity("Ligar", party_id=party, due_date="2020-01-01")
    summary = env.dashboard.summary(today="2026-01-15")
    assert summary["stock_value_cents"] == 10000
    assert summary["active_projects_count"] == 1
    assert summary["overdue_activities_count"] == 1
    assert summary["products_count"] >= 1 and pid


def test_new_export_datasets(env):
    from core.exports import available_datasets, build_dataset

    env.documents.add_document("other", "", "Documento Export", "doc.txt", b"conteudo")
    pid = env.catalog.create_product("EXP-LOT", "Lote Export", stock_milli=0)
    env.catalog.receive_lot(pid, "L-EXP", 2000, expires_on="2026-06-01")
    env.sales.set_goal("2026-02", 50000)
    names = available_datasets()
    for name in ("documents", "stock_lots", "sales_goals"):
        assert name in names
        ds = build_dataset(name, env)
        assert ds.title and ds.columns and len(ds.rows) == 1, name
        if name == "documents":
            assert "content" not in ds.columns
            assert "sha256" in ds.columns


def test_new_navigation_and_design_tokens():
    from app.theme import CURRENT, SEMANTIC, SPACE, THEMES, TYPE, set_current_theme
    from core.i18n import ENUM_LABELS, t

    assert t("nav.reports") == "Relatórios" and t("nav.documents") == "Documentos"
    assert set(ENUM_LABELS["task_priority"]) == {"low", "medium", "high", "urgent"}
    assert set(ENUM_LABELS["document_entity"]) >= {"party", "other"}
    assert SPACE["md"] == 12 and TYPE["title"] == 19
    for theme_name in ("light", "dark"):
        assert set(SEMANTIC[theme_name]) <= set(THEMES[theme_name])
    set_current_theme("dark")
    try:
        assert CURRENT["success_bg"] == SEMANTIC["dark"]["success_bg"]
    finally:
        set_current_theme("light")
