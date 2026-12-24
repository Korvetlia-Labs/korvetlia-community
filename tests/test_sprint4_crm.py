# SPDX-License-Identifier: MIT
"""Sprint 4 — CRM comercial: pipeline configurável, propostas, tabelas de preço e relatórios."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from core.domain.security import AuthorizationError
from core.repositories.database import SCHEMA_VERSION, Database
from core.services import AuthService, OrganizationService, PriceTableService, ProposalService

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "schema" / "migrations"


def test_migration_009_preserves_data_and_seeds_stages(tmp_path, monkeypatch):
    import core.repositories.database as dbmod

    old = tmp_path / "migrations-v8"
    old.mkdir()
    for n in range(1, 9):
        src = next(MIGRATIONS.glob(f"{n:03d}_*.sql"))
        shutil.copy(src, old / src.name)
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", old)
    db = Database(tmp_path / "v8.db")
    db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p-old','customer','Cliente Antigo')")
    db.conn.execute(
        "INSERT INTO opportunities(id, party_id, title, stage, value_cents, probability, status) "
        "VALUES('opp-old','p-old','Oportunidade Antiga','proposal',5000,40,'open')"
    )
    db.conn.execute("INSERT INTO opportunity_history(id, opportunity_id, from_stage, to_stage) VALUES('h-old','opp-old','','proposal')")
    db.conn.execute("INSERT INTO activities(id, party_id, kind, title) VALUES('a-old','p-old','call','Ligar')")
    db.conn.execute(
        "INSERT INTO sales(id, number, kind, party_id, status, total_cents) VALUES('s-old','SAL-0001','sale','p-old','draft',1000)"
    )
    db.conn.execute("INSERT INTO contracts(id, number, party_id, title) VALUES('c-old','CTR-0001','p-old','Contrato Antigo')")
    db.conn.commit()
    assert db.schema_version() == 8
    db.close()

    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", MIGRATIONS)
    db = Database(tmp_path / "v8.db")
    try:
        assert db.schema_version() == SCHEMA_VERSION >= 9
        assert db.integrity_check() == "ok"
        assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []
        stages = db.conn.execute("SELECT code FROM pipeline_stages WHERE company_id='default' ORDER BY position").fetchall()
        assert [s[0] for s in stages] == ["qualification", "proposal", "negotiation", "won", "lost"]
        opp = db.conn.execute("SELECT * FROM opportunities WHERE id='opp-old'").fetchone()
        assert opp["title"] == "Oportunidade Antiga" and opp["stage"] == "proposal" and opp["owner_name"] == ""
        assert db.conn.execute("SELECT reason FROM opportunity_history WHERE id='h-old'").fetchone()[0] == ""
        act = db.conn.execute("SELECT * FROM activities WHERE id='a-old'").fetchone()
        assert act["priority"] == "medium" and act["remind_at"] == ""
        assert db.conn.execute("SELECT opportunity_id FROM sales WHERE id='s-old'").fetchone()[0] is None
        assert db.conn.execute("SELECT sale_id FROM contracts WHERE id='c-old'").fetchone()[0] is None
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"pipeline_stages", "price_tables", "price_table_items", "proposals", "proposal_items", "proposal_versions"} <= tables
    finally:
        db.close()


def test_configurable_pipeline_stages_and_opportunity_flow(env):
    auth = AuthService(env.db)
    auth.bootstrap_admin("admin", "Administrador", "SenhaForte123")
    token = auth.login("admin", "SenhaForte123")["token"]
    with auth.session_scope(token):
        stages = env.crm.list_stages()
        assert [s["code"] for s in stages] == ["qualification", "proposal", "negotiation", "won", "lost"]
        assert stages[0]["probability"] == 20 and stages[3]["is_won"] == 1 and stages[4]["is_lost"] == 1
        prosp = env.crm.create_stage("Prospecção", probability=10)
        assert env.crm.list_stages()[-1]["code"] == "prospeccao"
        with pytest.raises(ValueError):
            env.crm.create_stage("Prospecção", probability=10)
        with pytest.raises(ValueError):
            env.crm.create_stage("Inválida", probability=150)
        with pytest.raises(ValueError):
            env.crm.create_stage("Dupla", is_won=True, is_lost=True)
        env.crm.update_stage(prosp, name="Prospecção Ativa", probability=15)
        assert next(s for s in env.crm.list_stages() if s["id"] == prosp)["probability"] == 15
        uid = auth.create_user("vendedor", "Vendedor", "SenhaVendedor1", role_id="role-operator")
        party = env.crm.create_party("Lead Comercial", kind="lead")
        opp = env.crm.create_opportunity(
            "Negócio Custom", party_id=party, value_cents=20000, stage="prospeccao", probability=15, owner_user_id=uid
        )
        row = env.crm.list_opportunities()[0]
        assert row["stage"] == "prospeccao" and row["owner_user_id"] == uid and row["owner_username"] == "vendedor"
        assert env.crm.list_opportunities(owner_user_id=uid)[0]["id"] == opp
        with pytest.raises(ValueError):
            env.crm.create_opportunity("Etapa inexistente", stage="nao-existe")
        env.crm.assign_opportunity(opp, owner_name="Equipe Sul")
        assert env.crm.list_opportunities()[0]["owner_name"] == "Equipe Sul"
        with pytest.raises(ValueError):
            env.crm.assign_opportunity(opp, owner_user_id="inexistente")
        env.crm.move_opportunity(opp, "proposal")
        env.crm.lose_opportunity(opp, "Preço acima do mercado")
        lost = env.crm.list_opportunities(status="lost")[0]
        assert lost["lost_reason"] == "Preço acima do mercado" and lost["status"] == "lost"
        hist = env.crm.opportunity_history(opp)
        assert [h["to_stage"] for h in hist] == ["prospeccao", "proposal", "lost"]
        assert hist[-1]["reason"] == "Preço acima do mercado"
        # etapa inativa não pode ser usada
        env.crm.update_stage(prosp, active=0)
        with pytest.raises(ValueError):
            env.crm.move_opportunity(opp, "prospeccao")
        with pytest.raises(ValueError):
            env.crm.delete_stage("stage-default-proposal")  # usada por oportunidades
        # lead convertido em cliente
        env.crm.convert_lead(party)
        assert env.crm.get_party(party)["kind"] == "customer"
        with pytest.raises(ValueError):
            env.crm.convert_lead(party)
        # relatórios
        conv = env.crm.conversion_report()
        assert conv["won_count"] == 0 and conv["lost_count"] == 1 and conv["open_count"] == 0
        assert conv["lost_reasons"][0]["reason"] == "Preço acima do mercado"
        assert conv["win_rate_pct"] == 0.0
        assert env.crm.forecast_by_month() == []
        assert env.crm.owner_performance()


def test_activities_reminders_and_relationship_timeline(env):
    party = env.crm.create_party("Cliente Relacionamento")
    prod = env.catalog.create_product("REL-1", "Produto Relacionamento", price_cents=1000, cost_cents=500, stock_milli=10000)
    a1 = env.crm.log_activity(
        "Follow-up proposta",
        party_id=party,
        kind="follow_up",
        due_date="2026-03-05",
        assigned_user_id=None,
        priority="high",
        remind_at="2026-03-04",
    )
    env.crm.log_activity("Reunião futura", party_id=party, kind="meeting", due_date="2026-03-20")
    env.crm.log_activity("Ligação atrasada", party_id=party, kind="call", due_date="2026-02-01")
    upcoming = env.crm.upcoming_activities("2026-03-01", days=7)
    assert [a["id"] for a in upcoming] == [a1]
    assert upcoming[0]["priority"] == "high" and upcoming[0]["remind_at"] == "2026-03-04"
    with pytest.raises(ValueError):
        env.crm.log_activity("Prioridade ruim", party_id=party, priority="invalida")
    env.crm.complete_activity(a1)
    assert env.crm.list_activities(party_id=party, only_open=True)[0]["title"] != "Follow-up proposta"
    assert env.db.conn.execute("SELECT completed_at FROM activities WHERE id=?", (a1,)).fetchone()[0]
    opp = env.crm.create_opportunity("Oportunidade Timeline", party_id=party, value_cents=5000)
    sale = env.sales.create_sale("sale", party, [{"product_id": prod, "qty_milli": 1000}])
    contract = env.contracts.create_contract("Contrato Timeline", party_id=party, sale_id=sale)
    assert env.contracts.get_contract(contract)["sale_id"] == sale
    project = env.projects.create_project("Projeto Timeline", party_id=party)
    doc = env.documents.add_document("party", party, "Doc Timeline", "t.txt", b"x")
    entry = env.finance.create_entry("receivable", 1000, party_id=party, competence_date="2026-03-01")
    timeline = env.crm.relationship_timeline(party)
    types = {item["type"] for item in timeline}
    assert {"activity", "opportunity", "sale", "contract", "project", "document", "financial_entry"} <= types
    assert all(item["date"] for item in timeline)
    assert len(timeline) >= 7
    assert opp and project and doc and entry
    with pytest.raises(ValueError):
        env.crm.relationship_timeline("inexistente")


def test_price_tables_resolve_and_apply_to_sales(env):
    tables = PriceTableService(env.db)
    prod = env.catalog.create_product("PT-1", "Produto Tabela", price_cents=10000, cost_cents=5000, stock_milli=10000)
    prod2 = env.catalog.create_product("PT-2", "Produto Sem Item", price_cents=5000, cost_cents=2000, stock_milli=10000)
    t = tables.create_table("Tabela Varejo", description="Loja", default_discount_pct_x100=500)
    with pytest.raises(ValueError):
        tables.create_table("Tabela Varejo")
    with pytest.raises(ValueError):
        tables.create_table("Desconto ruim", default_discount_pct_x100=20000)
    tables.set_item(t, prod, price_cents=9000, discount_pct_x100=1000)
    with pytest.raises(ValueError):
        tables.set_item(t, prod, price_cents=-1)
    with pytest.raises(ValueError):
        tables.set_item(t, "inexistente", price_cents=100)
    resolved = tables.resolve_price(prod, price_table_id=t, qty_milli=2000)
    assert resolved["unit_price_cents"] == 9000 and resolved["discount_pct_x100"] == 1000
    # 2 * 9000 = 18000; desconto 10% = 1800; total 16200
    assert resolved["line_total_cents"] == 16200
    resolved2 = tables.resolve_price(prod2, price_table_id=t, qty_milli=1000)
    assert resolved2["unit_price_cents"] == 5000 and resolved2["discount_pct_x100"] == 500
    assert resolved2["line_total_cents"] == 4750
    assert tables.get_table(t)["items"][0]["product_id"] == prod
    with pytest.raises(ValueError):
        tables.resolve_price(prod, price_table_id="inexistente")
    party = env.crm.create_party("Cliente Tabela")
    sale = env.sales.create_sale(
        "sale", party, [{"product_id": prod, "qty_milli": 2000}, {"product_id": prod2, "qty_milli": 1000}], price_table_id=t
    )
    s = env.sales.get_sale(sale)
    assert s["price_table_id"] == t and s["total_cents"] == 16200 + 4750
    assert s["items"][0]["unit_price_cents"] == 9000 and s["items"][0]["discount_cents"] == 1800
    assert s["items"][1]["discount_cents"] == 250
    # sem tabela continua usando preço do produto
    sale2 = env.sales.create_sale("sale", party, [{"product_id": prod, "qty_milli": 1000}])
    assert env.sales.get_sale(sale2)["total_cents"] == 10000
    tables.update_table(t, name="Tabela Varejo 2", active=1)
    tables.remove_item(t, prod)
    assert tables.get_table(t)["items"] == []
    assert tables.list_tables()[0]["name"] == "Tabela Varejo 2"


def test_proposals_versions_validity_conversion_and_pdf(env, tmp_path):
    proposals = ProposalService(env.db, env.sales, PriceTableService(env.db))
    party = env.crm.create_party("Cliente Proposta")
    seller = env.crm.create_party("Vendedor Proposta", kind="partner")
    prod = env.catalog.create_product("PROP-1", "Serviço Proposta", price_cents=10000, cost_cents=2000, stock_milli=10000)
    opp = env.crm.create_opportunity("Oportunidade Proposta", party_id=party, value_cents=20000, stage="proposal")
    pid = proposals.create_proposal(
        "Proposta Comercial 1",
        party,
        [{"product_id": prod, "qty_milli": 2000, "unit_price_cents": 10000}],
        opportunity_id=opp,
        valid_until="2026-12-31",
        discount_cents=1000,
        seller_party_id=seller,
        commission_pct_x100=500,
        notes="Condições iniciais",
    )
    prop = proposals.get_proposal(pid)
    assert prop["number"].startswith("PROP-") and prop["version"] == 1 and prop["status"] == "draft"
    assert prop["total_cents"] == 19000 and prop["items"][0]["line_total_cents"] == 20000
    assert len(prop["versions"]) == 1 and prop["versions"][0]["version"] == 1
    with pytest.raises(ValueError):
        proposals.create_proposal("Sem itens", party, [])
    with pytest.raises(ValueError):
        proposals.create_proposal(
            "Desconto inválido", party, [{"product_id": prod, "qty_milli": 1000, "unit_price_cents": 1000}], discount_cents=2000
        )
    # revisão cria versão 2 preservando snapshot anterior
    proposals.revise_proposal(
        pid,
        items=[{"product_id": prod, "qty_milli": 3000, "unit_price_cents": 10000, "discount_cents": 500}],
        discount_cents=1500,
        notes="Revisão com desconto",
    )
    prop = proposals.get_proposal(pid)
    assert prop["version"] == 2 and prop["total_cents"] == 30000 - 500 - 1500
    assert [v["version"] for v in prop["versions"]] == [1, 2]
    assert "Condições iniciais" in prop["versions"][0]["snapshot_json"]
    with pytest.raises(ValueError):
        proposals.accept_proposal(pid)  # ainda não enviada
    proposals.send_proposal(pid)
    assert proposals.get_proposal(pid)["status"] == "sent"
    with pytest.raises(ValueError):
        proposals.send_proposal(pid)
    pdf = proposals.export_proposal_pdf(pid, tmp_path)
    assert pdf.exists() and pdf.read_bytes().startswith(b"%PDF") and pdf.stat().st_size > 200
    sale_id = proposals.accept_proposal(pid)
    assert sale_id
    prop = proposals.get_proposal(pid)
    assert prop["status"] == "accepted" and prop["sale_id"] == sale_id
    sale = env.sales.get_sale(sale_id)
    assert sale["opportunity_id"] == opp and sale["total_cents"] == 28000
    assert sale["seller_party_id"] == seller and sale["commission_pct_x100"] == 500
    assert env.crm.list_opportunities(status="won")[0]["id"] == opp
    with pytest.raises(ValueError):
        proposals.accept_proposal(pid)
    # rejeição e expiração
    pid2 = proposals.create_proposal(
        "Proposta 2", party, [{"product_id": prod, "qty_milli": 1000, "unit_price_cents": 5000}], valid_until="2027-01-01"
    )
    proposals.send_proposal(pid2)
    assert proposals.expire_proposals(today="2027-02-01") == 1
    assert proposals.get_proposal(pid2)["status"] == "expired"
    with pytest.raises(ValueError):
        proposals.accept_proposal(pid2)
    pid3 = proposals.create_proposal("Proposta 3", party, [{"product_id": prod, "qty_milli": 1000, "unit_price_cents": 5000}])
    proposals.reject_proposal(pid3, reason="Cliente desistiu")
    assert proposals.get_proposal(pid3)["status"] == "rejected"
    assert proposals.list_proposals(status="rejected")[0]["id"] == pid3


def test_proposals_price_table_permissions_and_isolation(env):
    auth = AuthService(env.db)
    auth.bootstrap_admin("admin", "Administrador", "SenhaForte123")
    token = auth.login("admin", "SenhaForte123")["token"]
    proposals = ProposalService(env.db, env.sales, PriceTableService(env.db))
    tables = PriceTableService(env.db)
    with auth.session_scope(token):
        org = OrganizationService(env.db)
        comp_b = org.create_company("Empresa B")
        party_a = env.crm.create_party("Cliente A")
        prod_a = env.catalog.create_product("ISO-P1", "Produto A", price_cents=1000, stock_milli=1000)
        table_a = tables.create_table("Tabela A")
        tables.set_item(table_a, prod_a, price_cents=900)
        prop_a = proposals.create_proposal("Proposta A", party_a, [{"product_id": prod_a, "qty_milli": 1000}], price_table_id=table_a)
        assert proposals.get_proposal(prop_a)["total_cents"] == 900
        auth.create_user("leitor4", "Leitor", "SenhaLeitor1", role_id="role-viewer")
        auth.switch_company(token, comp_b)
    with auth.session_scope(token):
        assert proposals.list_proposals() == [] and tables.list_tables() == []
        assert proposals.get_proposal(prop_a) is None and tables.get_table(table_a) is None
        with pytest.raises(ValueError):
            proposals.create_proposal("Cruzada", party_a, [{"product_id": prod_a, "qty_milli": 1000}])
        auth.switch_company(token, "default")
    login = auth.login("leitor4", "SenhaLeitor1")
    with auth.session_scope(login["token"]):
        assert proposals.list_proposals() and tables.list_tables()
        with pytest.raises(AuthorizationError):
            proposals.create_proposal("Proibida", party_a, [{"product_id": prod_a, "qty_milli": 1000}])
        with pytest.raises(AuthorizationError):
            tables.create_table("Proibida")
