# SPDX-License-Identifier: MIT
"""Sprint 3 — compras avançadas (requisição/cotação/aprovação/recebimento parcial) e múltiplos depósitos."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from core.domain.security import AuthorizationError
from core.repositories.database import SCHEMA_VERSION, Database
from core.services import AuthService, OrganizationService, PurchaseService

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "schema" / "migrations"


def _admin(auth: AuthService):
    auth.bootstrap_admin("admin", "Administrador", "SenhaForte123")
    login = auth.login("admin", "SenhaForte123")
    return login["token"]


def test_migration_007_seeds_warehouse_and_backfills_stock(tmp_path, monkeypatch):
    import core.repositories.database as dbmod

    old = tmp_path / "migrations-v6"
    old.mkdir()
    for n in range(1, 7):
        src = next(MIGRATIONS.glob(f"{n:03d}_*.sql"))
        shutil.copy(src, old / src.name)
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", old)
    db = Database(tmp_path / "v6.db")
    db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('sup','supplier','Fornecedor Antigo')")
    db.conn.execute(
        "INSERT INTO products(id, sku, name, stock_milli, cost_cents, company_id) "
        "VALUES('p-old','OLD-1','Produto Antigo', 4000, 500, 'default')"
    )
    db.conn.commit()
    assert db.schema_version() == 6
    db.close()

    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", MIGRATIONS)
    db = Database(tmp_path / "v6.db")
    try:
        assert db.schema_version() == SCHEMA_VERSION >= 7
        assert db.integrity_check() == "ok"
        wh = db.conn.execute("SELECT * FROM warehouses WHERE id='wh-default'").fetchone()
        assert wh["company_id"] == "default" and wh["name"] == "Depósito Principal"
        ws = db.conn.execute("SELECT * FROM warehouse_stock WHERE product_id='p-old'").fetchone()
        assert ws["warehouse_id"] == "wh-default" and ws["qty_milli"] == 4000
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {
            "warehouses",
            "warehouse_stock",
            "stock_transfers",
            "purchase_requests",
            "purchase_request_items",
            "purchase_quotes",
            "purchase_quote_items",
            "goods_receipts",
            "goods_receipt_items",
        } <= tables
    finally:
        db.close()


def test_warehouses_crud_permissions_and_isolation(env):
    auth = AuthService(env.db)
    token = _admin(auth)
    with auth.session_scope(token):
        warehouses = env.catalog.list_warehouses()
        assert [w["name"] for w in warehouses] == ["Depósito Principal"]
        default_id = warehouses[0]["id"]
        loja = env.catalog.create_warehouse("Loja Centro", code="LOJA", address="Rua A")
        assert env.catalog.get_warehouse(loja)["name"] == "Loja Centro"
        with pytest.raises(ValueError):
            env.catalog.create_warehouse("Loja Centro")
        with pytest.raises(ValueError):
            env.catalog.create_warehouse("Outra", code="LOJA")
        env.catalog.update_warehouse(loja, name="Loja Centro 2", active=1)
        assert env.catalog.get_warehouse(loja)["name"] == "Loja Centro 2"
        prod = env.catalog.create_product("WH-1", "Produto Depósito", cost_cents=1000, stock_milli=5000)
        alloc = env.catalog.warehouse_stock(prod)
        assert len(alloc) == 1 and alloc[0]["warehouse_id"] == default_id and alloc[0]["qty_milli"] == 5000
        assert default_id
        # empresa B isolada e com depósito padrão criado junto com a empresa
        comp_b = env.organization.create_company("Empresa B")
        auth.switch_company(token, comp_b)
    with auth.session_scope(token):
        assert env.catalog.list_warehouses() and env.catalog.list_warehouses()[0]["name"] == "Depósito Principal"
        assert env.catalog.get_warehouse(loja) is None
        assert env.catalog.warehouse_stock(prod) == []
        with pytest.raises(ValueError):
            env.catalog.transfer_stock(prod, default_id, default_id, 100)
        auth.switch_company(token, "default")
    # usuário leitura não cria depósito nem transfere
    with auth.session_scope(token):
        auth.create_user("leitor", "Leitor", "SenhaLeitor1", role_id="role-viewer")
        prod2 = env.catalog.create_product("WH-2", "Produto 2", cost_cents=500, stock_milli=2000)
    leitor = auth.login("leitor", "SenhaLeitor1")
    with auth.session_scope(leitor["token"]):
        assert env.catalog.list_warehouses()
        with pytest.raises(AuthorizationError):
            env.catalog.create_warehouse("Proibido")
        with pytest.raises(AuthorizationError):
            env.catalog.transfer_stock(prod2, env.catalog.list_warehouses()[0]["id"], loja, 100)


def test_transfer_between_warehouses_is_neutral_and_tracked(env):
    warehouses = env.catalog.list_warehouses()
    default_id = warehouses[0]["id"]
    loja = env.catalog.create_warehouse("Loja", code="L1")
    prod = env.catalog.create_product("TR-1", "Produto Transferência", cost_cents=1000, stock_milli=3000)
    env.catalog.adjust_stock(prod, "in", 2000)  # entra no depósito padrão
    assert env.catalog.get_product(prod)["stock_milli"] == 5000
    tid = env.catalog.transfer_stock(prod, default_id, loja, 1500, notes="Remessa loja")
    assert tid
    assert env.catalog.get_product(prod)["stock_milli"] == 5000  # total neutro
    alloc = {r["warehouse_id"]: r["qty_milli"] for r in env.catalog.warehouse_stock(prod)}
    assert alloc == {default_id: 3500, loja: 1500}
    assert env.catalog.get_product(prod)["cost_cents"] == 1000
    transfers = env.catalog.list_transfers(prod)
    assert len(transfers) == 1 and transfers[0]["qty_milli"] == 1500
    assert transfers[0]["from_warehouse_name"] == "Depósito Principal" and transfers[0]["to_warehouse_name"] == "Loja"
    with pytest.raises(ValueError):
        env.catalog.transfer_stock(prod, default_id, default_id, 100)
    with pytest.raises(ValueError):
        env.catalog.transfer_stock(prod, loja, default_id, 999999)
    with pytest.raises(ValueError):
        env.catalog.transfer_stock(prod, default_id, loja, 0)
    # saída consome primeiro do depósito padrão e depois dos demais, sem negativo
    env.catalog.adjust_stock(prod, "out", 4000)
    alloc = {r["warehouse_id"]: r["qty_milli"] for r in env.catalog.warehouse_stock(prod)}
    assert alloc == {loja: 1000}
    assert env.catalog.get_product(prod)["stock_milli"] == 1000
    with pytest.raises(ValueError):
        env.catalog.adjust_stock(prod, "out", 1001)


def test_weighted_average_cost_on_purchase_entry(env):
    sup = env.crm.create_party("Fornecedor Custo", kind="supplier")
    prod = env.catalog.create_product("AVG-1", "Produto Custo Médio", cost_cents=1000, stock_milli=2000)
    pid = env.sales.create_purchase(sup, [{"product_id": prod, "qty_milli": 3000, "unit_cost_cents": 1500}])
    env.sales.confirm_purchase(pid)
    curr = env.catalog.get_product(prod)
    assert curr["stock_milli"] == 5000
    assert curr["cost_cents"] == 1300  # (2000*1000 + 3000*1500) / 5000
    # nova compra ao mesmo custo médio não altera
    pid2 = env.sales.create_purchase(sup, [{"product_id": prod, "qty_milli": 1000, "unit_cost_cents": 1300}])
    env.sales.confirm_purchase(pid2)
    assert env.catalog.get_product(prod)["cost_cents"] == 1300


def test_purchase_request_quote_comparison_and_selection(env):
    purchases = PurchaseService(env.db, env.catalog, finance=env.finance)
    sup_a = env.crm.create_party("Fornecedor A", kind="supplier")
    sup_b = env.crm.create_party("Fornecedor B", kind="supplier")
    prod = env.catalog.create_product("PR-1", "Matéria-prima", cost_cents=100, stock_milli=0)
    req = purchases.create_request(
        [{"product_id": prod, "qty_milli": 10000, "estimated_unit_cost_cents": 500}],
        requester="Compras",
        notes="Reposição",
    )
    r = purchases.get_request(req)
    assert r["number"].startswith("PRQ-") and r["status"] == "draft" and r["items"][0]["qty_milli"] == 10000
    with pytest.raises(ValueError):
        purchases.create_quote(req, sup_a, [{"product_id": prod, "qty_milli": 10000, "unit_cost_cents": 400}])
    purchases.submit_request(req)
    assert purchases.get_request(req)["status"] == "submitted"
    q_a = purchases.create_quote(
        req,
        sup_a,
        [{"product_id": prod, "qty_milli": 10000, "unit_cost_cents": 450}],
        valid_until="2026-12-31",
        delivery_days=5,
    )
    q_b = purchases.create_quote(
        req,
        sup_b,
        [{"product_id": prod, "qty_milli": 10000, "unit_cost_cents": 420}],
        valid_until="2026-11-30",
        delivery_days=10,
    )
    assert purchases.get_quote(q_a)["total_cents"] == 4500 and purchases.get_quote(q_b)["total_cents"] == 4200
    comparison = purchases.compare_quotes(req, today="2026-12-01")
    assert [c["quote_id"] for c in comparison] == [q_b, q_a]
    assert comparison[0]["is_best"] is True and comparison[0]["rank"] == 1 and comparison[1]["is_best"] is False
    assert comparison[1]["expired"] is False and comparison[0]["expired"] is True
    assert comparison[0]["supplier_name"] == "Fornecedor B"
    purchases.approve_request(req)
    assert purchases.get_request(req)["status"] == "approved"
    with pytest.raises(ValueError):
        purchases.approve_request(req)  # já aprovada
    order_id = purchases.select_quote(q_b)
    assert order_id
    quote_b = purchases.get_quote(q_b)
    assert quote_b["status"] == "selected" and quote_b["purchase_id"] == order_id
    assert purchases.get_quote(q_a)["status"] == "rejected"
    order = env.sales.get_purchase(order_id)
    assert order["supplier_party_id"] == sup_b and order["total_cents"] == 4200 and order["status"] == "draft"
    assert order["items"][0]["qty_milli"] == 10000 and order["items"][0]["unit_cost_cents"] == 420
    with pytest.raises(ValueError):
        purchases.select_quote(q_b)  # já selecionada/convertida
    with pytest.raises(ValueError):
        purchases.select_quote(q_a)  # rejeitada
    assert purchases.list_requests() and purchases.list_quotes(req)
    assert env.audit.list_entries(entity="purchase_request")


def test_purchase_request_rejection_and_invalid_flows(env):
    purchases = PurchaseService(env.db, env.catalog, finance=env.finance)
    sup = env.crm.create_party("Fornecedor X", kind="supplier")
    with pytest.raises(ValueError):
        purchases.create_request([])
    req = purchases.create_request([{"description": "Sem produto", "qty_milli": 1000, "estimated_unit_cost_cents": 100}])
    with pytest.raises(ValueError):
        purchases.select_quote("inexistente")
    purchases.submit_request(req)
    purchases.reject_request(req, reason="Sem verba")
    assert purchases.get_request(req)["status"] == "rejected"
    with pytest.raises(ValueError):
        purchases.create_quote(req, sup, [{"description": "X", "qty_milli": 1000, "unit_cost_cents": 100}])
    with pytest.raises(ValueError):
        purchases.submit_request(req)  # rejeitada não volta a submetida


def test_partial_purchase_receiving_completes_stock_warehouse_and_payable(env):
    purchases = PurchaseService(env.db, env.catalog, finance=env.finance)
    sup = env.crm.create_party("Fornecedor Recebimento", kind="supplier")
    prod = env.catalog.create_product("REC-1", "Produto Recebimento", price_cents=2000, cost_cents=1000, stock_milli=0)
    other = env.catalog.create_product("REC-2", "Segundo Produto", cost_cents=2000, stock_milli=0)
    purchase_id = env.sales.create_purchase(
        sup,
        [
            {"product_id": prod, "qty_milli": 6000, "unit_cost_cents": 1200},
            {"product_id": other, "qty_milli": 4000, "unit_cost_cents": 2500},
        ],
    )
    pur = env.sales.get_purchase(purchase_id)
    item1, item2 = pur["items"][0]["id"], pur["items"][1]["id"]
    prog = purchases.receipt_progress(purchase_id)
    assert prog["status"] == "pending" and prog["all_received"] is False
    assert [i["pending_milli"] for i in prog["items"]] == [6000, 4000]
    r1 = purchases.receive_purchase(
        purchase_id,
        [{"purchase_item_id": item1, "qty_milli": 2000}, {"purchase_item_id": item2, "qty_milli": 4000}],
        received_date="2026-02-01",
        notes="Primeira entrega",
    )
    assert r1["number"].startswith("GR-") and r1["complete"] is False and r1["entry_id"] is None
    assert env.catalog.get_product(prod)["stock_milli"] == 2000
    assert env.catalog.get_product(other)["stock_milli"] == 4000
    assert env.sales.get_purchase(purchase_id)["status"] == "draft"
    assert env.finance.list_entries() == []  # pagável só na conclusão
    ws = {r["product_id"]: r["qty_milli"] for r in env.catalog.warehouse_stock()}
    assert ws[prod] == 2000 and ws[other] == 4000
    prog = purchases.receipt_progress(purchase_id)
    assert prog["status"] == "partial" and prog["all_received"] is False
    assert prog["items"][0]["received_milli"] == 2000 and prog["items"][0]["pending_milli"] == 4000
    # não pode exceder quantidade pedida
    with pytest.raises(ValueError):
        purchases.receive_purchase(purchase_id, [{"purchase_item_id": item1, "qty_milli": 5000}])
    with pytest.raises(ValueError):
        env.sales.cancel_purchase(purchase_id)  # compra com recebimento parcial
    with pytest.raises(ValueError):
        env.sales.confirm_purchase(purchase_id)  # recebimento parcial exige fluxo de recebimento
    # segunda entrega completa -> confirma compra, gera pagável único
    r2 = purchases.receive_purchase(purchase_id, [{"purchase_item_id": item1, "qty_milli": 4000}], received_date="2026-02-10")
    assert r2["complete"] is True and r2["entry_id"]
    assert env.catalog.get_product(prod)["stock_milli"] == 6000
    assert env.sales.get_purchase(purchase_id)["status"] == "confirmed"
    entry = env.finance.get_entry(r2["entry_id"])
    assert entry["direction"] == "payable" and entry["amount_cents"] == pur["total_cents"] == 6000 * 1200 // 1000 + 4000 * 2500 // 1000
    # custo médio ponderado do produto 1: (0*1000 + 2000*1200 + 4000*1200)/6000 = 1200
    assert env.catalog.get_product(prod)["cost_cents"] == 1200
    prog = purchases.receipt_progress(purchase_id)
    assert prog["status"] == "complete" and prog["all_received"] is True
    receipts = purchases.list_receipts(purchase_id)
    assert len(receipts) == 2 and receipts[0]["items"]
    with pytest.raises(ValueError):
        purchases.receive_purchase(purchase_id, [{"purchase_item_id": item1, "qty_milli": 1}])
    assert env.sales.confirm_purchase(purchase_id) is None  # idempotente após conclusão
    # venda baixa estoque normalmente após recebimento
    sale = env.sales.create_sale("sale", None, [{"product_id": prod, "qty_milli": 1000}])
    assert env.sales.confirm_sale(sale)


def test_purchasing_isolation_and_permissions(env):
    auth = AuthService(env.db)
    token = _admin(auth)
    purchases = PurchaseService(env.db, env.catalog, finance=env.finance)
    with auth.session_scope(token):
        org = OrganizationService(env.db)
        comp_b = org.create_company("Empresa B")
        sup_a = env.crm.create_party("Fornecedor A", kind="supplier")
        prod_a = env.catalog.create_product("ISO-1", "Produto A", cost_cents=100, stock_milli=0)
        req_a = purchases.create_request([{"product_id": prod_a, "qty_milli": 1000, "estimated_unit_cost_cents": 100}])
        purchases.submit_request(req_a)
        quote_a = purchases.create_quote(req_a, sup_a, [{"product_id": prod_a, "qty_milli": 1000, "unit_cost_cents": 100}])
        auth.create_user("leitor3", "Leitor", "SenhaLeitor1", role_id="role-viewer")
        auth.switch_company(token, comp_b)
    with auth.session_scope(token):
        assert purchases.list_requests() == [] and purchases.list_quotes() == []
        assert purchases.get_request(req_a) is None and purchases.get_quote(quote_a) is None
        with pytest.raises(ValueError):
            purchases.compare_quotes(req_a)
        assert purchases.receipt_progress("inexistente") is None
        auth.switch_company(token, "default")
    login = auth.login("leitor3", "SenhaLeitor1")
    with auth.session_scope(login["token"]):
        assert purchases.list_requests()  # leitura permitida
        with pytest.raises(AuthorizationError):
            purchases.create_request([{"description": "X", "qty_milli": 1000, "estimated_unit_cost_cents": 100}])
        with pytest.raises(AuthorizationError):
            purchases.receive_purchase("x", [])
