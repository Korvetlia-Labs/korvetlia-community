# SPDX-License-Identifier: MIT
"""Sprint 2 — fundação administrativa: empresas, usuários, permissões, auditoria e isolamento."""

from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.domain.security import (
    ALL_PERMISSIONS,
    AuthenticationError,
    AuthorizationError,
    hash_password,
    verify_password,
)
from core.repositories.database import SCHEMA_VERSION, Database
from core.services import AuditService, AuthService, OrganizationService

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "schema" / "migrations"


def _admin_session(auth: AuthService, username="admin", password="SenhaForte123"):
    auth.bootstrap_admin(username, "Administrador", password)
    login = auth.login(username, password)
    return login["token"], login


def test_migration_006_preserves_schema5_data(tmp_path, monkeypatch):
    """Banco v5 (com dados de documentos/metas/fechamento) migra para o esquema atual sem perdas."""
    import core.repositories.database as dbmod

    old = tmp_path / "migrations-v5"
    old.mkdir()
    for n in range(1, 6):
        src = next(MIGRATIONS.glob(f"{n:03d}_*.sql"))
        shutil.copy(src, old / src.name)
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", old)
    db = Database(tmp_path / "v5.db")
    db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p-old','customer','Cliente v5')")
    db.conn.execute("INSERT INTO sales_goals(id, period, seller_party_id, target_cents) VALUES('g-old','2026-01','',5000)")
    db.conn.execute("INSERT INTO financial_closings(period, notes) VALUES('2025-12','antigo')")
    db.conn.execute(
        "INSERT INTO documents(id, entity_type, entity_id, title, filename, sha256, size_bytes, content) "
        "VALUES('d-old','other','','Doc v5','d.txt','abc',3,X'616263')"
    )
    db.conn.commit()
    assert db.schema_version() == 5
    db.close()

    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", MIGRATIONS)
    db = Database(tmp_path / "v5.db")
    try:
        assert db.schema_version() == SCHEMA_VERSION >= 6
        assert db.integrity_check() == "ok"
        assert db.conn.execute("SELECT name FROM companies WHERE id='default'").fetchone()[0] == "Minha Empresa"
        assert db.conn.execute("SELECT company_id FROM parties WHERE id='p-old'").fetchone()[0] == "default"
        assert db.conn.execute("SELECT name FROM parties WHERE id='p-old'").fetchone()[0] == "Cliente v5"
        goal = db.conn.execute("SELECT * FROM sales_goals WHERE id='g-old'").fetchone()
        assert goal["company_id"] == "default" and goal["target_cents"] == 5000
        closing = db.conn.execute("SELECT * FROM financial_closings WHERE period='2025-12'").fetchone()
        assert closing["company_id"] == "default" and closing["notes"] == "antigo"
        doc = db.conn.execute("SELECT * FROM documents WHERE id='d-old'").fetchone()
        assert doc["company_id"] == "default" and bytes(doc["content"]) == b"abc"
        # RBAC semeado, sem usuários (modo compatibilidade)
        roles = {r["id"]: r["name"] for r in db.conn.execute("SELECT * FROM roles")}
        assert roles == {
            "role-admin": "Administrador",
            "role-manager": "Gestor",
            "role-operator": "Operador",
            "role-viewer": "Leitura",
        }
        assert db.conn.execute("SELECT 1 FROM role_permissions WHERE role_id='role-admin' AND permission='*'").fetchone()
        assert db.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        # trilha de auditoria preparada e protegida
        cols = {r[1] for r in db.conn.execute("PRAGMA table_info(audit_log)")}
        assert {"actor_user_id", "actor_username", "company_id", "entry_hash"} <= cols
        triggers = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        assert {"trg_audit_no_update", "trg_audit_no_delete"} <= triggers
    finally:
        db.close()


def test_password_hashing_and_strength():
    stored = hash_password("SenhaForte123")
    assert stored.startswith("pbkdf2_sha256$")
    assert "SenhaForte123" not in stored
    assert verify_password("SenhaForte123", stored) is True
    assert verify_password("outra", stored) is False
    assert hash_password("SenhaForte123") != stored  # salt aleatório
    assert verify_password("x", "formato-invalido") is False
    assert verify_password("x", "") is False
    assert verify_password("", stored) is False


def test_bootstrap_login_sessions_and_context(env):
    auth = AuthService(env.db)
    assert auth.has_users() is False
    with pytest.raises(ValueError):
        auth.bootstrap_admin("admin", "Administrador", "curta")
    with pytest.raises(ValueError):
        auth.bootstrap_admin("ab", "Administrador", "SenhaForte123")
    with pytest.raises(ValueError):
        auth.bootstrap_admin("admin", "", "SenhaForte123")
    uid = auth.bootstrap_admin("admin", "Administrador", "SenhaForte123")
    assert uid and auth.has_users() is True
    row = env.db.conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    assert row["password_hash"].startswith("pbkdf2_sha256$") and "SenhaForte123" not in row["password_hash"]
    assert row["role_id"] == "role-admin" and row["active"] == 1 and row["must_change_password"] == 0
    with pytest.raises(ValueError):
        auth.bootstrap_admin("outro", "Outro", "SenhaForte123")
    with pytest.raises(AuthenticationError):
        auth.login("admin", "errada")
    with pytest.raises(AuthenticationError):
        auth.login("inexistente", "SenhaForte123")
    login = auth.login("ADMIN", "SenhaForte123")  # usuário é case-insensitive no login
    token = login["token"]
    assert token and len(token) >= 32
    session_row = env.db.conn.execute(
        "SELECT * FROM user_sessions WHERE token_hash=?", (__import__("hashlib").sha256(token.encode()).hexdigest(),)
    ).fetchone()
    assert session_row is not None and token not in str(dict(session_row))
    user = auth.authenticate(token)
    assert user["username"] == "admin" and user["role_name"] == "Administrador" and "password_hash" not in user
    with auth.session_scope(token):
        from core.domain.security import current_actor

        assert current_actor.get()["username"] == "admin"
        assert env.db.company_id() == "default"
    with auth.session_scope(token):
        assert auth.list_sessions() and auth.list_sessions()[0]["active"] == 1
    auth.logout(token)
    with pytest.raises(AuthenticationError):
        auth.authenticate(token)
    assert auth.login("admin", "SenhaForte123")["user"]["last_login_at"]


def test_lockout_expiry_and_admin_reset(env):
    now = [datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)]
    auth = AuthService(env.db, clock=lambda: now[0])
    token, _ = _admin_session(auth)
    with auth.session_scope(token):
        auth.create_user("operador", "Operador", "SenhaOperador1", role_id="role-operator")
    for _ in range(AuthService.MAX_FAILED_ATTEMPTS):
        with pytest.raises(AuthenticationError):
            auth.login("operador", "errada")
    with pytest.raises(AuthenticationError, match="bloqueada"):
        auth.login("operador", "SenhaOperador1")
    row = env.db.conn.execute("SELECT failed_attempts, locked_until FROM users WHERE username='operador'").fetchone()
    assert row["failed_attempts"] == AuthService.MAX_FAILED_ATTEMPTS and row["locked_until"]
    now[0] += timedelta(minutes=AuthService.LOCK_MINUTES + 1)
    login = auth.login("operador", "SenhaOperador1")
    assert login["token"]
    assert (
        env.db.conn.execute("SELECT failed_attempts, locked_until FROM users WHERE username='operador'").fetchone()["failed_attempts"] == 0
    )
    # reset administrativo: desbloqueia, troca senha e revoga sessões existentes
    with auth.session_scope(token):
        op_id = env.db.conn.execute("SELECT id FROM users WHERE username='operador'").fetchone()[0]
        auth.reset_password(op_id, "NovaSenhaOperador2")
    with pytest.raises(AuthenticationError):
        auth.authenticate(login["token"])
    with pytest.raises(AuthenticationError):
        auth.login("operador", "SenhaOperador1")
    new_login = auth.login("operador", "NovaSenhaOperador2")
    assert new_login["user"]["must_change_password"] == 1
    # troca da própria senha
    with auth.session_scope(new_login["token"]):
        auth.change_password(op_id, "NovaSenhaOperador2", "OutraSenhaForte3")
    with pytest.raises(AuthenticationError):
        auth.authenticate(new_login["token"])
    assert auth.login("operador", "OutraSenhaForte3")["token"]


def test_roles_permissions_and_service_authorization(env):
    auth = AuthService(env.db)
    token, _ = _admin_session(auth)
    with auth.session_scope(token):
        org = OrganizationService(env.db)
        comp = org.create_company("Empresa B", document="123")
        role_id = auth.create_role("Auditor CRM", "Somente leitura CRM", ["crm:read", "reports:read"])
        with pytest.raises(ValueError):
            auth.create_role("Ruim", "x", ["crm:voar"])
        with pytest.raises(ValueError):
            auth.create_role("Auditor CRM", "duplicado", ["crm:read"])
        auth.create_user("auditor", "Auditor", "SenhaAuditor1", role_id=role_id, email="a@example.com", company_id=comp)
        with pytest.raises(ValueError):
            auth.create_user("auditor", "Duplicado", "SenhaAuditor1", role_id=role_id)
        with pytest.raises(ValueError):
            auth.create_user("x" * 50, "Nome", "SenhaAuditor1", role_id=role_id)
        roles = {r["name"]: r for r in auth.list_roles()}
        assert "Auditor CRM" in roles and roles["Administrador"]["permissions"] == ["*"]
        assert "finance:close" in ALL_PERMISSIONS and "admin:users" in ALL_PERMISSIONS
        perms = auth.get_role_permissions(role_id)
        assert set(perms) == {"crm:read", "reports:read"}
        # permissão efetiva muda após atualização do papel
        auth.set_role_permissions(role_id, ["crm:read", "crm:write"])
        assert set(auth.get_role_permissions(role_id)) == {"crm:read", "crm:write"}
        # último administrador não pode ser desativado
        admin_id = env.db.conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()[0]
        with pytest.raises(ValueError):
            auth.set_user_active(admin_id, False)
    audit_login = auth.login("auditor", "SenhaAuditor1")
    audit_token = audit_login["token"]
    with auth.session_scope(audit_token):
        assert env.db.company_id() == comp
        env.crm.create_party("Cliente do Auditor")  # crm:write concedido
        with pytest.raises(AuthorizationError):
            env.finance.create_entry("receivable", 1000)
        with pytest.raises(AuthorizationError):
            env.sales.create_sale("sale", None, [])
        with pytest.raises(AuthorizationError):
            org.create_company("Sem Permissão")
        with pytest.raises(AuthorizationError):
            AuditService(env.db).list_entries()
        with pytest.raises(AuthorizationError):
            auth.switch_company(audit_token, "default")  # não-admin não troca de empresa
    # modo bootstrap (sem usuários) continua liberado
    fresh = Database(":memory:")
    try:
        from core.services import CrmService

        CrmService(fresh).create_party("Sem usuários")
        assert CrmService(fresh).list_parties()[0]["name"] == "Sem usuários"
    finally:
        fresh.close()


def test_inactive_user_and_permission_revocation(env):
    now = [datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)]
    auth = AuthService(env.db, clock=lambda: now[0])
    token, _ = _admin_session(auth)
    with auth.session_scope(token):
        uid = auth.create_user("temp", "Temporário", "SenhaTemporaria1", role_id="role-operator")
        login = auth.login("temp", "SenhaTemporaria1")
    with auth.session_scope(login["token"]):
        assert env.crm.list_parties() == []
    # sessão expira
    now[0] += timedelta(hours=AuthService.SESSION_HOURS + 1)
    with pytest.raises(AuthenticationError):
        auth.authenticate(login["token"])
    login2 = auth.login("temp", "SenhaTemporaria1")
    admin_login2 = auth.login("admin", "SenhaForte123")
    with auth.session_scope(admin_login2["token"]):
        auth.set_user_active(uid, False)
    with pytest.raises(AuthenticationError):
        auth.authenticate(login2["token"])
    with pytest.raises(AuthenticationError):
        auth.login("temp", "SenhaTemporaria1")
    # reativação restaura acesso
    admin_login3 = auth.login("admin", "SenhaForte123")
    with auth.session_scope(admin_login3["token"]):
        auth.set_user_active(uid, True)
    assert auth.login("temp", "SenhaTemporaria1")["token"]


def test_audit_actor_chain_and_immutability(env):
    auth = AuthService(env.db)
    token, _ = _admin_session(auth)
    with auth.session_scope(token):
        party = env.crm.create_party("Cliente Auditado")
    audit = AuditService(env.db)
    with auth.session_scope(token):
        entries = audit.list_entries(entity="party", entity_id=party)
        assert len(entries) == 1
        entry = entries[0]
        assert entry["actor_username"] == "admin" and entry["actor_user_id"]
        assert entry["company_id"] == "default" and entry["entry_hash"]
        assert entry["action"] == "create" and entry["created_at"]
        assert audit.list_entries(search="Cliente Auditado") == []  # busca é por entidade/ação/ator/detalhes
        assert len(audit.list_entries(search="admin")) >= 1
        assert len(audit.list_entries(action="create", actor="admin")) >= 1
        assert audit.list_entries(entity="party", limit=1)[0]["entity"] == "party"
        result = audit.verify_chain()
        assert result["ok"] is True and result["entries"] >= 3
    with pytest.raises(sqlite3.IntegrityError):
        env.db.conn.execute("UPDATE audit_log SET details='tampered' WHERE id=?", (entry["id"],))
    with pytest.raises(sqlite3.IntegrityError):
        env.db.conn.execute("DELETE FROM audit_log WHERE id=?", (entry["id"],))
    # simulação de adulteração (removendo trigger apenas no teste) é detectada pela cadeia
    env.db.conn.execute("DROP TRIGGER trg_audit_no_update")
    env.db.conn.execute("UPDATE audit_log SET details='{}' WHERE id=?", (entry["id"],))
    env.db.conn.commit()
    fresh_login = auth.login("admin", "SenhaForte123")
    with auth.session_scope(fresh_login["token"]):
        broken = audit.verify_chain()
    assert broken["ok"] is False and broken["broken_at"] == entry["id"]


def test_organization_structure_settings_and_cost_center(env):
    auth = AuthService(env.db)
    token, _ = _admin_session(auth)
    with auth.session_scope(token):
        org = OrganizationService(env.db)
        comp = org.create_company("Korvetlia Filial", legal_name="Korvetlia Filial LTDA", document="12.345.678/0001-00")
        with pytest.raises(ValueError):
            org.create_company("   ")
        branch = org.create_branch(comp, "Centro", code="CTR", city="São Paulo", state="SP")
        with pytest.raises(ValueError):
            org.create_branch("inexistente", "X")
        org.create_department(comp, "Comercial", branch_id=branch, manager="Ana")
        other_comp = org.create_company("Outra")
        other_branch = org.create_branch(other_comp, "Outra Filial")
        with pytest.raises(ValueError):
            org.create_department(comp, "Cruzado", branch_id=other_branch)
        unit = org.create_org_unit(comp, "Matriz", kind="unit", branch_id=branch)
        child = org.create_org_unit(comp, "Equipe Vendas", kind="team", branch_id=branch, parent_id=unit)
        with pytest.raises(ValueError):
            org.create_org_unit(other_comp, "Pai errado", parent_id=unit)
        with pytest.raises(ValueError):
            org.create_org_unit(comp, "Kind errado", kind="invalido")
        with pytest.raises(ValueError):
            org.create_branch(comp, "Duplicada", code="CTR")
        assert [b["name"] for b in org.list_branches(comp)] == ["Centro"]
        assert [d["name"] for d in org.list_departments(comp)] == ["Comercial"]
        units = org.list_org_units(comp)
        assert {u["name"] for u in units} == {"Matriz", "Equipe Vendas"}
        assert next(u for u in units if u["id"] == child)["parent_name"] == "Matriz"
        org.set_company_setting(comp, "timezone", "America/Sao_Paulo")
        assert org.get_company_setting(comp, "timezone") == "America/Sao_Paulo"
        assert org.get_company_setting(comp, "ausente", "padrão") == "padrão"
        assert {"key": "timezone", "value": "America/Sao_Paulo"} in org.list_company_settings(comp)
        org.update_company(comp, name="Korvetlia Filial 2", active=1)
        assert org.get_company(comp)["name"] == "Korvetlia Filial 2"
        assert org.list_companies(include_inactive=True)
        # centro de custo integrado à estrutura da empresa ativa (default)
        branch_d = org.create_branch("default", "Centro Default")
        dept_d = org.create_department("default", "Comercial Default", branch_id=branch_d)
        cc = env.finance.create_cost_center("Comercial SP", branch_id=branch_d, department_id=dept_d, description="Vendas")
        centers = env.finance.list_cost_centers()
        found = next(c for c in centers if c["id"] == cc)
        assert found["company_id"] == "default" and found["branch_id"] == branch_d and found["department_id"] == dept_d
        entry = env.finance.create_entry("payable", 5000, cost_center_id=cc, competence_date="2026-02-01")
        assert env.finance.get_entry(entry)["cost_center_id"] == cc
        with pytest.raises(ValueError):
            env.finance.create_cost_center("Cruzado", branch_id=other_branch)
        # empresa ativa pode ser trocada por admin e fica registrada na sessão
        auth.switch_company(token, comp)
        assert (
            env.db.conn.execute("SELECT company_id FROM user_sessions WHERE active=1 ORDER BY created_at DESC LIMIT 1").fetchone()[0]
            == comp
        )
        with pytest.raises(ValueError):
            auth.switch_company(token, "inexistente")


def test_tenant_isolation_across_services(env, tmp_path):
    auth = AuthService(env.db)
    token, _ = _admin_session(auth)
    with auth.session_scope(token):
        org = OrganizationService(env.db)
        comp_b = org.create_company("Empresa B")
        party_a = env.crm.create_party("Cliente A")
        prod_a = env.catalog.create_product("A-1", "Produto A", price_cents=1000, cost_cents=500, stock_milli=10000)
        sale_a = env.sales.create_sale("sale", party_a, [{"product_id": prod_a, "qty_milli": 1000}])
        pur_a = env.sales.create_purchase(party_a, [{"product_id": prod_a, "qty_milli": 1000, "unit_cost_cents": 100}])
        entry_a = env.finance.create_entry("receivable", 1000, party_id=party_a, competence_date="2026-02-01")
        account_a = env.finance.create_account("Conta A")
        contract_a = env.contracts.create_contract("Contrato A", party_id=party_a)
        proj_a = env.projects.create_project("Projeto A", party_id=party_a)
        doc_a = env.documents.add_document("party", party_a, "Doc A", "a.txt", b"a")
        env.sales.set_goal("2026-02", 10000)
        env.crm.create_opportunity("Opp A", party_id=party_a)
        env.crm.log_activity("Ativ A", party_id=party_a)
        auth.switch_company(token, comp_b)
    with auth.session_scope(token):
        assert env.db.company_id() == comp_b
        for listing in (
            env.crm.list_parties(),
            env.catalog.list_products(),
            env.sales.list_sales(),
            env.sales.list_purchases(),
            env.finance.list_entries(),
            env.finance.list_accounts(),
            env.contracts.list_contracts(),
            env.projects.list_projects(),
            env.documents.list_documents(),
            env.sales.list_goals(),
            env.crm.list_activities(),
            env.crm.list_opportunities(),
        ):
            assert listing == []
        assert env.crm.get_party(party_a) is None
        assert env.catalog.get_product(prod_a) is None
        assert env.sales.get_sale(sale_a) is None
        assert env.sales.get_purchase(pur_a) is None
        assert env.finance.get_entry(entry_a) is None
        assert env.contracts.get_contract(contract_a) is None
        assert env.projects.get_project(proj_a) is None
        assert env.documents.get_document(doc_a) is None
        with pytest.raises(ValueError):
            env.crm.update_party(party_a, name="Hack")
        with pytest.raises(ValueError):
            env.catalog.update_product(prod_a, name="Hack")
        with pytest.raises(ValueError):
            env.sales.confirm_sale(sale_a)
        with pytest.raises(ValueError):
            env.finance.settle(entry_a, account_a, 100)
        with pytest.raises(ValueError):
            env.finance.create_entry("receivable", 500, party_id=party_a, competence_date="2026-02-01")
        with pytest.raises(ValueError):
            env.sales.create_sale("sale", party_a, [{"product_id": prod_a, "qty_milli": 1000}])
        with pytest.raises(ValueError):
            env.contracts.create_contract("Cruzado", party_id=party_a)
        with pytest.raises(ValueError):
            env.projects.create_project("Cruzado", party_id=party_a)
        with pytest.raises(ValueError):
            env.documents.add_document("party", party_a, "X", "x.txt", b"x")
        with pytest.raises(ValueError):
            env.finance.cancel_entry(entry_a)
        # cria dados próprios da empresa B
        party_b = env.crm.create_party("Cliente B")
        prod_b = env.catalog.create_product("B-1", "Produto B", price_cents=2000, cost_cents=1000, stock_milli=5000)
        env.sales.create_sale("sale", party_b, [{"product_id": prod_b, "qty_milli": 1000}], competence_date="2026-02-01")
        env.finance.create_entry("receivable", 700, party_id=party_b, competence_date="2026-02-01")
        env.contracts.create_contract("Contrato B", party_id=party_b)
        env.projects.create_project("Projeto B", party_id=party_b)
        env.documents.add_document("party", party_b, "Doc B", "b.txt", b"b")
        env.sales.set_goal("2026-02", 20000)
        auth.switch_company(token, "default")
    with auth.session_scope(token):
        assert [p["name"] for p in env.crm.list_parties()] == ["Cliente A"]
        assert [p["sku"] for p in env.catalog.list_products()] == ["A-1"]
        assert [s["id"] for s in env.sales.list_sales()] == [sale_a]
        assert len(env.finance.list_entries()) == 1
        assert [c["title"] for c in env.contracts.list_contracts()] == ["Contrato A"]
        assert [p["name"] for p in env.projects.list_projects()] == ["Projeto A"]
        assert [d["title"] for d in env.documents.list_documents()] == ["Doc A"]
        assert env.sales.goal_progress("2026-02")["target_cents"] == 10000
        assert env.dashboard.summary()["parties_count"] == 1
    # usuário não-admin fica restrito à própria empresa
    with auth.session_scope(token):
        uid = auth.create_user("limitado", "Limitado", "SenhaLimitada1", role_id="role-manager", company_id="default")
        assert uid
    limited = auth.login("limitado", "SenhaLimitada1")
    with auth.session_scope(limited["token"]):
        with pytest.raises(AuthorizationError):
            auth.switch_company(limited["token"], comp_b)


def test_admin_navigation_and_ui_strings():
    from core.i18n import ENUM_LABELS, t

    assert t("nav.admin") == "Administração"
    assert set(ENUM_LABELS["unit_kind"]) == {"unit", "department", "team", "division"}
    # a tela administrativa e o login fazem parte da navegação registrada
    from pathlib import Path as _Path

    main_src = (_Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(encoding="utf-8")
    assert "AdminScreen" in main_src and "LoginScreen" in main_src
    assert '"admin"' in main_src


def test_multi_company_cost_center_names_and_granular_permissions(env):
    auth = AuthService(env.db)
    token, _ = _admin_session(auth)
    with auth.session_scope(token):
        org = OrganizationService(env.db)
        comp_b = org.create_company("Empresa B")
        branch_b = org.create_branch(comp_b, "Filial B")
        cc_default = env.finance.create_cost_center("Comercial")
        assert cc_default
        auth.switch_company(token, comp_b)
    with auth.session_scope(token):
        branch_check = env.finance.create_cost_center("Comercial", branch_id=branch_b)
        assert branch_check
        assert [c["name"] for c in env.finance.list_cost_centers()] == ["Comercial"]
        auth.switch_company(token, "default")
    with auth.session_scope(token):
        assert [c["id"] for c in env.finance.list_cost_centers()] == [cc_default]
        # operador tem finance:write, mas não finance:close
        auth.create_user("operador", "Operador", "SenhaOperador1", role_id="role-operator")
        role_reports = auth.create_role("Relatórios", "Somente dashboards", ["reports:read"])
        auth.create_user("relator", "Relator", "SenhaRelator1", role_id=role_reports)
    op_login = auth.login("operador", "SenhaOperador1")
    with auth.session_scope(op_login["token"]):
        eid = env.finance.create_entry("receivable", 1000, competence_date="2026-03-01")
        assert eid
        with pytest.raises(AuthorizationError):
            env.finance.close_period("2026-03")
    rel_login = auth.login("relator", "SenhaRelator1")
    with auth.session_scope(rel_login["token"]):
        # reports:read é suficiente para o dashboard (sem exigir finance:read direto)
        summary = env.dashboard.summary(today="2026-03-15")
        assert "balance_cents" in summary
        assert env.dashboard.income_statement("2026-03-01", "2026-03-31")["revenue_cents"] == 1000
        with pytest.raises(AuthorizationError):
            env.finance.list_entries()
        with pytest.raises(AuthorizationError):
            env.crm.list_parties()
    with auth.session_scope(token):
        env.finance.close_period("2026-03")
        assert env.finance.is_period_closed("2026-03")
