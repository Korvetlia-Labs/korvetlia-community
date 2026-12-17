# SPDX-License-Identifier: MIT
"""Testes da revisão completa: correções funcionais, segurança e empacotamento."""

from __future__ import annotations

import pytest

from core.repositories.database import Database
from core.services import LibraryService
from core.services.finance_service import add_months


def test_add_months_clamps_day_to_month_end():
    assert add_months("2026-01-31", 1) == "2026-02-28"
    assert add_months("2026-01-31", 2) == "2026-03-31"
    assert add_months("2026-12-15", 1) == "2027-01-15"
    with pytest.raises(ValueError):
        add_months("31/01/2026", 1)


def test_installments_get_monthly_due_dates(env):
    ids = env.finance.create_installments("receivable", 9000, 3, "2026-01-31")
    dues = [env.finance.get_entry(i)["due_date"] for i in ids]
    assert dues == ["2026-01-31", "2026-02-28", "2026-03-31"]


def test_recurring_due_dates_advance_by_interval(env):
    ids = env.finance.create_recurring("payable", 1000, 3, "2026-01-31", interval_months=2)
    dues = [env.finance.get_entry(i)["due_date"] for i in ids]
    assert dues == ["2026-01-31", "2026-03-31", "2026-05-31"]


def test_cancel_confirmed_sale_restores_stock_and_cancels_receivable(env):
    pid = env.catalog.create_product("SKU-CAN", "Produto cancelável", price_cents=5000, stock_milli=5000)
    sid = env.sales.create_sale("sale", None, [{"product_id": pid, "qty_milli": 2000}])
    entry_id = env.sales.confirm_sale(sid)
    assert env.catalog.get_product(pid)["stock_milli"] == 3000
    assert env.finance.get_entry(entry_id)["status"] == "pending"
    env.sales.cancel_sale(sid)
    assert env.catalog.get_product(pid)["stock_milli"] == 5000
    assert env.finance.get_entry(entry_id)["status"] == "cancelled"
    # idempotente: não devolve estoque duas vezes
    env.sales.cancel_sale(sid)
    assert env.catalog.get_product(pid)["stock_milli"] == 5000


def test_cancel_sale_with_receipts_is_refused(env):
    pid = env.catalog.create_product("SKU-CAN2", "Produto", price_cents=1000, stock_milli=3000)
    sid = env.sales.create_sale("sale", None, [{"product_id": pid, "qty_milli": 1000}])
    entry_id = env.sales.confirm_sale(sid)
    env.finance.settle(entry_id, env.account, 500)
    with pytest.raises(ValueError):
        env.sales.cancel_sale(sid)
    assert env.catalog.get_product(pid)["stock_milli"] == 2000  # nada foi alterado


def test_update_party_rejects_invalid_kind_and_empty_name(env):
    pid = env.crm.create_party("Cliente Válido")
    with pytest.raises(ValueError):
        env.crm.update_party(pid, kind="invalido")
    with pytest.raises(ValueError):
        env.crm.update_party(pid, name="   ")
    env.crm.update_party(pid, kind="supplier", name="  Renomeado  ")
    p = env.crm.get_party(pid)
    assert p["kind"] == "supplier" and p["name"] == "Renomeado"


def test_create_product_validates_required_and_stock(env):
    with pytest.raises(ValueError):
        env.catalog.create_product("", "Sem SKU")
    with pytest.raises(ValueError):
        env.catalog.create_product("SKU-NEG", "Negativo", stock_milli=-1)


def test_library_resolves_data_dir_override(tmp_path, monkeypatch):
    root = tmp_path / "dados"
    (root / "libraries" / "kits").mkdir(parents=True)
    (root / "libraries" / "kits" / "catalog.json").write_text(
        '[{"id": "kit-teste", "name": "Kit de teste", "category": "Teste", "tags": []}]', encoding="utf-8"
    )
    (root / "libraries" / "kits" / "kit-teste.md").write_text("# Kit de teste", encoding="utf-8")
    monkeypatch.setenv("KORVETLIA_DATA_DIR", str(root))
    db = Database(":memory:")
    lib = LibraryService(db)
    assert [i["id"] for i in lib.list_items("kits")] == ["kit-teste"]
    assert lib.get_content("kits", "kit-teste") == "# Kit de teste"


def test_import_guards_reject_oversized_file(tmp_path, monkeypatch):
    import core.services.import_export_service as ies

    monkeypatch.setattr(ies, "MAX_IMPORT_BYTES", 10)
    path = tmp_path / "grande.csv"
    path.write_text("name\n" + "x" * 100, encoding="utf-8")
    db = Database(":memory:")
    svc = ies.ImportExportService(db)
    with pytest.raises(ValueError):
        svc.preview_import("parties", path)


def test_import_guards_reject_zip_bomb(tmp_path, monkeypatch):
    import zipfile

    import core.services.import_export_service as ies

    path = tmp_path / "bomba.xlsx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", "0" * 100000)
    monkeypatch.setattr(ies, "MAX_UNCOMPRESSED_BYTES", 1000)
    db = Database(":memory:")
    svc = ies.ImportExportService(db)
    with pytest.raises(ValueError):
        svc.preview_import("parties", path)


def test_api_token_is_required_when_configured(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from api.app import create_app

    app = create_app(str(tmp_path / "api.db"))
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    monkeypatch.setenv("KORVETLIA_API_TOKEN", "s3gredo")
    assert client.get("/parties").status_code == 401
    assert client.get("/parties", headers={"x-korvetlia-token": "errado"}).status_code == 401
    assert client.get("/parties", headers={"x-korvetlia-token": "s3gredo"}).status_code == 200


def test_csv_export_neutralizes_formula_injection(env, tmp_path):
    env.crm.create_party("=HYPERLINK(\"http://mal\")", kind="customer")
    dest = tmp_path / "parties.csv"
    env.import_export.export_csv("parties", dest)
    line = [row for row in dest.read_text(encoding="utf-8-sig").splitlines() if "HYPERLINK" in row][0]
    assert "'=HYPERLINK" in line


def test_backup_zip_rejects_manifest_tampering(env, tmp_path):
    import zipfile

    good = env.import_export.export_backup_zip(tmp_path / "backup.zip")
    tampered = tmp_path / "tampered.zip"
    with zipfile.ZipFile(good) as src, zipfile.ZipFile(tampered, "w") as dst:
        for name in src.namelist():
            data = src.read(name)
            if name == "korvetlia-backup.sqlite3":
                data = data + b"x"
            dst.writestr(name, data)
    with pytest.raises(ValueError):
        env.import_export.restore_backup_zip(tampered)


def test_wheel_data_path_fallback_order(tmp_path, monkeypatch):
    from core.paths import data_path

    override = tmp_path / "override"
    (override / "schema" / "migrations").mkdir(parents=True)
    (override / "schema" / "migrations" / "001_x.sql").write_text("-- x", encoding="utf-8")
    monkeypatch.setenv("KORVETLIA_DATA_DIR", str(override))
    assert data_path("schema", "migrations", "001_x.sql") == override / "schema" / "migrations" / "001_x.sql"
    assert data_path("nao", "existe") is None


def test_console_entry_point_exists():
    """O script `korvetlia-community` aponta para app.main:main; não pode desaparecer."""
    from app.main import main

    assert callable(main)
