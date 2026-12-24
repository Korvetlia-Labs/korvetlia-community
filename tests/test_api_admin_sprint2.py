# SPDX-License-Identifier: MIT
"""API local — Sprint 2: autenticação, RBAC, administração, auditoria e isolamento."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from api.app import create_app  # noqa: E402


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def _bootstrap_and_login(client, username="admin", password="SenhaForte123"):
    r = client.post("/auth/bootstrap", json={"username": username, "name": "Administrador", "password": password})
    assert r.status_code == 201, r.text
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    data = r.json()
    return data["token"], {"Authorization": f"Bearer {data['token']}"}


def test_bootstrap_login_me_logout_and_protection(client):
    # modo compatibilidade: sem usuários, endpoints de negócio continuam abertos
    assert client.get("/parties").status_code == 200
    token, headers = _bootstrap_and_login(client)
    # bootstrap repetido é rejeitado
    r = client.post("/auth/bootstrap", json={"username": "outro", "name": "Outro", "password": "SenhaForte123"})
    assert r.status_code == 422
    # sem token -> 401
    assert client.get("/parties").status_code == 401
    assert client.get("/dashboard/summary").status_code == 401
    # login inválido -> 401
    r = client.post("/auth/login", json={"username": "admin", "password": "errada"})
    assert r.status_code == 401
    # com token -> 200
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["username"] == "admin"
    assert me.json()["role_name"] == "Administrador" and "permissions" in me.json()
    # health permanece público
    assert client.get("/health").status_code == 200
    assert client.get("/parties", headers=headers).status_code == 200
    # logout invalida o token
    assert client.post("/auth/logout", headers=headers).status_code == 200
    assert client.get("/auth/me", headers=headers).status_code == 401
    # login cria nova sessão
    r = client.post("/auth/login", json={"username": "admin", "password": "SenhaForte123"})
    assert r.status_code == 200 and r.json()["token"] != token


def test_admin_structure_endpoints_and_company_switch(client):
    _token, headers = _bootstrap_and_login(client)
    r = client.post("/admin/companies", json={"name": "Empresa API B", "document": "123"}, headers=headers)
    assert r.status_code == 201, r.text
    comp_b = r.json()["id"]
    assert any(c["id"] == comp_b for c in client.get("/admin/companies", headers=headers).json())
    assert client.post("/admin/companies", json={"name": "  "}, headers=headers).status_code == 422
    r = client.post(f"/admin/companies/{comp_b}/branches", json={"name": "Filial B", "code": "FB"}, headers=headers)
    assert r.status_code == 201, r.text
    branch_b = r.json()["id"]
    r = client.post(f"/admin/companies/{comp_b}/departments", json={"name": "Vendas B", "branch_id": branch_b}, headers=headers)
    assert r.status_code == 201, r.text
    r = client.post(f"/admin/companies/{comp_b}/units", json={"name": "Time B", "kind": "team"}, headers=headers)
    assert r.status_code == 201, r.text
    assert client.get(f"/admin/companies/{comp_b}/branches", headers=headers).json()[0]["name"] == "Filial B"
    assert client.get(f"/admin/companies/{comp_b}/departments", headers=headers).json()[0]["name"] == "Vendas B"
    assert client.get(f"/admin/companies/{comp_b}/units", headers=headers).json()[0]["name"] == "Time B"
    r = client.put(f"/admin/companies/{comp_b}/settings/fuso", json={"value": "America/Sao_Paulo"}, headers=headers)
    assert r.status_code == 200
    assert client.get(f"/admin/companies/{comp_b}/settings", headers=headers).json() == [{"key": "fuso", "value": "America/Sao_Paulo"}]
    # criar dados na empresa default, trocar para B e verificar isolamento pela API
    assert client.post("/parties", json={"name": "Cliente Default"}, headers=headers).status_code == 201
    r = client.post("/auth/switch-company", json={"company_id": comp_b}, headers=headers)
    assert r.status_code == 200 and r.json()["company_id"] == comp_b
    assert client.get("/parties", headers=headers).json() == []
    assert client.post("/parties", json={"name": "Cliente B"}, headers=headers).status_code == 201
    assert [p["name"] for p in client.get("/parties", headers=headers).json()] == ["Cliente B"]
    r = client.post("/auth/switch-company", json={"company_id": "default"}, headers=headers)
    assert r.status_code == 200
    assert [p["name"] for p in client.get("/parties", headers=headers).json()] == ["Cliente Default"]
    assert client.post("/auth/switch-company", json={"company_id": "inexistente"}, headers=headers).status_code == 422


def test_users_roles_permissions_and_403(client):
    _token, headers = _bootstrap_and_login(client)
    r = client.post("/admin/roles", json={"name": "Somente CRM", "description": "x", "permissions": ["crm:read"]}, headers=headers)
    assert r.status_code == 201, r.text
    role_id = r.json()["id"]
    assert client.post("/admin/roles", json={"name": "Ruim", "permissions": ["crm:voar"]}, headers=headers).status_code == 422
    roles = client.get("/admin/roles", headers=headers).json()
    assert any(x["id"] == role_id for x in roles)
    assert "crm:read" in client.get(f"/admin/roles/{role_id}/permissions", headers=headers).json()["permissions"]
    r = client.put(f"/admin/roles/{role_id}/permissions", json={"permissions": ["crm:read"]}, headers=headers)
    assert r.status_code == 200
    assert "crm:read" in client.get("/admin/permissions", headers=headers).json()
    r = client.post(
        "/admin/users",
        json={"username": "leitor", "name": "Leitor", "password": "SenhaLeitor1", "role_id": role_id},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    assert all("password_hash" not in u for u in client.get("/admin/users", headers=headers).json())
    assert (
        client.post(
            "/admin/users",
            json={"username": "leitor", "name": "Dup", "password": "SenhaLeitor1", "role_id": role_id},
            headers=headers,
        ).status_code
        == 422
    )
    # login do usuário restrito
    r = client.post("/auth/login", json={"username": "leitor", "password": "SenhaLeitor1"})
    assert r.status_code == 200
    leitor_headers = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/parties", headers=leitor_headers).status_code == 200
    assert client.post("/parties", json={"name": "Proibido"}, headers=leitor_headers).status_code == 403
    assert client.get("/finance/entries", headers=leitor_headers).status_code == 403
    assert client.get("/admin/users", headers=leitor_headers).status_code == 403
    assert client.get("/dashboard/summary", headers=leitor_headers).status_code == 403
    assert client.post("/auth/switch-company", json={"company_id": "default"}, headers=leitor_headers).status_code == 403
    # admin altera permissões do papel -> acesso ao financeiro passa a funcionar
    assert (
        client.put(f"/admin/roles/{role_id}/permissions", json={"permissions": ["crm:read", "finance:read"]}, headers=headers).status_code
        == 200
    )
    assert client.get("/finance/entries", headers=leitor_headers).status_code == 200
    # desativar usuário derruba sessão
    assert client.post(f"/admin/users/{uid}/deactivate", headers=headers).status_code == 200
    assert client.get("/auth/me", headers=leitor_headers).status_code == 401
    assert client.post(f"/admin/users/{uid}/activate", headers=headers).status_code == 200
    # reset administrativo de senha
    assert client.post(f"/admin/users/{uid}/reset-password", json={"new_password": "NovaSenhaLeitor2"}, headers=headers).status_code == 200
    assert client.post("/auth/login", json={"username": "leitor", "password": "SenhaLeitor1"}).status_code == 401
    response = client.post("/auth/login", json={"username": "leitor", "password": "NovaSenhaLeitor2"})
    assert response.status_code == 200 and response.json()["user"]["must_change_password"] == 1
    # sessões listadas/revogadas pelo admin
    new_headers = {"Authorization": f"Bearer {response.json()['token']}"}
    sessions = client.get("/admin/sessions", headers=headers).json()
    assert any(s["user_id"] == uid and s["active"] == 1 for s in sessions)
    assert client.post(f"/admin/users/{uid}/revoke-sessions", headers=headers).status_code == 200
    assert client.get("/auth/me", headers=new_headers).status_code == 401


def test_audit_endpoint_verify_and_filters(client):
    _token, headers = _bootstrap_and_login(client)
    party = client.post("/parties", json={"name": "Cliente Auditoria API"}, headers=headers).json()["id"]
    entries = client.get("/admin/audit", params={"entity": "party", "entity_id": party}, headers=headers).json()
    assert len(entries) == 1 and entries[0]["actor_username"] == "admin" and entries[0]["entry_hash"]
    result = client.get("/admin/audit/verify", headers=headers).json()
    assert result["ok"] is True and result["entries"] >= 2
    assert client.get("/admin/audit", params={"search": "Cliente Auditoria API"}).status_code == 401
    # usuário sem audit:read recebe 403
    client.post(
        "/admin/users",
        json={"username": "sem_audit", "name": "Sem Auditoria", "password": "SenhaSemAudit1", "role_id": "role-viewer"},
        headers=headers,
    )
    login = client.post("/auth/login", json={"username": "sem_audit", "password": "SenhaSemAudit1"})
    viewer_headers = {"Authorization": f"Bearer {login.json()['token']}"}
    assert client.get("/admin/audit", headers=viewer_headers).status_code == 403
    assert client.get("/admin/users", headers=viewer_headers).status_code == 403
