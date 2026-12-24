# SPDX-License-Identifier: MIT
"""Fechamento de pendências dos Sprints 2/3: senha obrigatória, unicidade por empresa e integração."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from core.domain.security import AuthorizationError
from core.repositories.database import SCHEMA_VERSION, Database
from core.services import AuthService, OrganizationService

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "schema" / "migrations"


def test_migration_008_company_scoped_uniqueness_preserves_data(tmp_path, monkeypatch):
    import core.repositories.database as dbmod

    old = tmp_path / "migrations-v7"
    old.mkdir()
    for n in range(1, 8):
        src = next(MIGRATIONS.glob(f"{n:03d}_*.sql"))
        shutil.copy(src, old / src.name)
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", old)
    db = Database(tmp_path / "v7.db")
    db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p-old','customer','Cliente')")
    db.conn.execute("INSERT INTO categories(id, kind, name) VALUES('cat-old','product','Insumos')")
    db.conn.execute(
        "INSERT INTO products(id, sku, name, category_id, stock_milli, cost_cents) "
        "VALUES('prod-old','SKU-OLD','Produto Antigo','cat-old',3000,500)"
    )
    db.conn.execute("INSERT INTO stock_movements(id, product_id, kind, qty_milli) VALUES('mov-old','prod-old','in',3000)")
    db.conn.execute("INSERT INTO financial_accounts(id, name, kind, opening_balance_cents) VALUES('acc-old','Banco Antigo','bank',1000)")
    db.conn.commit()
    assert db.schema_version() == 7
    db.close()

    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", MIGRATIONS)
    db = Database(tmp_path / "v7.db")
    try:
        assert db.schema_version() == SCHEMA_VERSION >= 8
        assert db.integrity_check() == "ok"
        assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.conn.execute("SELECT sku FROM products WHERE id='prod-old'").fetchone()[0] == "SKU-OLD"
        assert db.conn.execute("SELECT name FROM categories WHERE id='cat-old'").fetchone()[0] == "Insumos"
        assert db.conn.execute("SELECT name FROM financial_accounts WHERE id='acc-old'").fetchone()[0] == "Banco Antigo"
        assert db.conn.execute("SELECT product_id FROM stock_movements WHERE id='mov-old'").fetchone()[0] == "prod-old"
        # índices/constraints por empresa existem
        sql = db.conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='products'").fetchone()[0]
        assert "UNIQUE(company_id, sku)" in sql
        sql_cat = db.conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='categories'").fetchone()[0]
        assert "UNIQUE(company_id, kind, name)" in sql_cat
        sql_acc = db.conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='financial_accounts'").fetchone()[0]
        assert "UNIQUE(company_id, name)" in sql_acc
    finally:
        db.close()


def test_same_sku_account_category_allowed_across_companies(env):
    auth = AuthService(env.db)
    auth.bootstrap_admin("admin", "Administrador", "SenhaForte123")
    token = auth.login("admin", "SenhaForte123")["token"]
    with auth.session_scope(token):
        org = OrganizationService(env.db)
        comp_b = org.create_company("Empresa B")
        cat_a = env.crm.create_category("product", "Insumos")
        prod_a = env.catalog.create_product("SKU-IGUAL", "Produto A", cost_cents=100, stock_milli=1000)
        acc_a = env.finance.create_account("Conta Principal", kind="bank", opening_balance_cents=500)
        with pytest.raises(ValueError):
            env.catalog.create_product("SKU-IGUAL", "Duplicado")
        with pytest.raises(ValueError):
            env.crm.create_category("product", "Insumos")
        with pytest.raises(ValueError):
            env.finance.create_account("Conta Principal")
        auth.switch_company(token, comp_b)
    with auth.session_scope(token):
        cat_b = env.crm.create_category("product", "Insumos")
        prod_b = env.catalog.create_product("SKU-IGUAL", "Produto B", cost_cents=200, stock_milli=2000)
        acc_b = env.finance.create_account("Conta Principal", kind="bank", opening_balance_cents=900)
        assert cat_b and prod_b and acc_b
        assert env.catalog.list_products()[0]["name"] == "Produto B"
        assert env.finance.list_accounts()[0]["name"] == "Conta Principal"
        auth.switch_company(token, "default")
    with auth.session_scope(token):
        assert env.catalog.get_product(prod_a)["name"] == "Produto A"
        assert env.catalog.get_product(prod_b) is None
        assert env.finance.account_balance(acc_a) == 500
        assert env.crm.list_categories(kind="product")[0]["id"] == cat_a
        assert env.crm.list_categories(kind="product")[0]["id"] == cat_a


def test_must_change_password_blocks_services_until_changed(env):
    auth = AuthService(env.db)
    auth.bootstrap_admin("admin", "Administrador", "SenhaForte123")
    admin_token = auth.login("admin", "SenhaForte123")["token"]
    with auth.session_scope(admin_token):
        uid = auth.create_user("primeiro", "Primeiro Acesso", "SenhaInicial1", role_id="role-operator", must_change_password=True)
    login = auth.login("primeiro", "SenhaInicial1")
    assert login["user"]["must_change_password"] == 1
    with auth.session_scope(login["token"]):
        with pytest.raises(AuthorizationError, match="troca de senha"):
            env.crm.list_parties()
        with pytest.raises(AuthorizationError, match="troca de senha"):
            env.catalog.list_products()
        # troca da própria senha é permitida e revoga sessões
        auth.change_password(uid, "SenhaInicial1", "SenhaNova123")
    with pytest.raises(Exception):
        auth.authenticate(login["token"])
    relogin = auth.login("primeiro", "SenhaNova123")
    assert relogin["user"]["must_change_password"] == 0
    with auth.session_scope(relogin["token"]):
        assert env.crm.list_parties() == []


def test_must_change_password_api_guard(client):
    client.post("/auth/bootstrap", json={"username": "admin", "name": "Admin", "password": "SenhaForte123"})
    token = client.post("/auth/login", json={"username": "admin", "password": "SenhaForte123"}).json()["token"]
    admin = {"Authorization": f"Bearer {token}"}
    r = client.post(
        "/admin/users",
        json={
            "username": "novato",
            "name": "Novato",
            "password": "SenhaInicial1",
            "role_id": "role-operator",
            "must_change_password": True,
        },
        headers=admin,
    )
    assert r.status_code == 201
    login = client.post("/auth/login", json={"username": "novato", "password": "SenhaInicial1"}).json()
    headers = {"Authorization": f"Bearer {login['token']}"}
    assert login["user"]["must_change_password"] == 1
    assert client.get("/auth/me", headers=headers).status_code == 200
    r = client.get("/parties", headers=headers)
    assert r.status_code == 403 and "troca de senha" in r.json()["detail"]
    assert client.get("/dashboard/summary", headers=headers).status_code == 403
    r = client.post(
        "/auth/change-password",
        json={"current_password": "SenhaInicial1", "new_password": "SenhaNova123"},
        headers=headers,
    )
    assert r.status_code == 200
    assert client.get("/auth/me", headers=headers).status_code == 401
    new_login = client.post("/auth/login", json={"username": "novato", "password": "SenhaNova123"})
    assert new_login.status_code == 200 and new_login.json()["user"]["must_change_password"] == 0
    new_headers = {"Authorization": f"Bearer {new_login.json()['token']}"}
    assert client.get("/parties", headers=new_headers).status_code == 200


@pytest.fixture()
def client():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.app import create_app

    return TestClient(create_app(":memory:"))


def test_admin_and_purchasing_flows_are_audited_and_isolated(client):
    client.post("/auth/bootstrap", json={"username": "admin", "name": "Admin", "password": "SenhaForte123"})
    token = client.post("/auth/login", json={"username": "admin", "password": "SenhaForte123"}).json()["token"]
    admin = {"Authorization": f"Bearer {token}"}
    sup = client.post("/parties", json={"name": "Fornecedor Aud", "kind": "supplier"}, headers=admin).json()["id"]
    prod = client.post(
        "/products",
        json={"sku": "AUD-1", "name": "Produto Auditado", "cost_cents": 100, "stock_milli": 0},
        headers=admin,
    ).json()["id"]
    req = client.post(
        "/purchases/requests",
        json={"items": [{"product_id": prod, "qty_milli": 2000, "estimated_unit_cost_cents": 100}]},
        headers=admin,
    ).json()["id"]
    client.post(f"/purchases/requests/{req}/submit", headers=admin)
    client.post(f"/purchases/requests/{req}/approve", headers=admin)
    q = client.post(
        f"/purchases/requests/{req}/quotes",
        json={"supplier_party_id": sup, "items": [{"product_id": prod, "qty_milli": 2000, "unit_cost_cents": 120}]},
        headers=admin,
    ).json()["id"]
    purchase_id = client.post(f"/purchases/quotes/{q}/select", headers=admin).json()["purchase_id"]
    actions = [e["action"] for e in client.get("/admin/audit", headers=admin).json()]
    assert {"create", "submitted", "approved", "select"} <= set(actions)
    entries = client.get("/admin/audit", params={"entity": "purchase_quote"}, headers=admin).json()
    assert entries and entries[0]["actor_username"] == "admin" and entries[0]["entry_hash"]
    verify = client.get("/admin/audit/verify", headers=admin).json()
    assert verify["ok"] is True
    # empresa B não vê requisição/cotação/pedido
    comp_b = client.post("/admin/companies", json={"name": "Empresa B"}, headers=admin).json()["id"]
    client.post("/auth/switch-company", json={"company_id": comp_b}, headers=admin)
    assert client.get("/purchases/requests", headers=admin).json() == []
    assert client.get(f"/purchases/requests/{req}", headers=admin).status_code == 404
    assert client.get(f"/purchases/{purchase_id}/progress", headers=admin).status_code == 404
    assert client.get("/parties", headers=admin).json() == []
