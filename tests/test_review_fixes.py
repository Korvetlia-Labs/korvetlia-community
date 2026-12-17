# SPDX-License-Identifier: MIT
"""Testes da revisão completa: correções funcionais, segurança e empacotamento."""

from __future__ import annotations

from pathlib import Path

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
    """O script `korvetlia-community` aponta para app.main:main; não pode desaparecer.

    Verificado por AST (sem importar Kivy): a suíte de testes não deve exigir display.
    """
    import ast
    import tomllib

    root = Path(__file__).resolve().parents[1]
    tree = ast.parse((root / "app" / "main.py").read_text(encoding="utf-8"))
    assert any(isinstance(node, ast.FunctionDef) and node.name == "main" for node in tree.body)
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["scripts"]["korvetlia-community"] == "app.main:main"


def test_money_parsing_is_pt_br_first():
    from core.domain.money import parse_money_cents, parse_qty_milli

    assert parse_money_cents("1.234") == 123400  # ponto = milhar em pt-BR
    assert parse_money_cents("1.234,56") == 123456
    assert parse_money_cents("1234.56") == 123456  # decimal explícito de 2 casas
    assert parse_money_cents("0.500") == 50  # zero à esquerda: decimal
    assert parse_qty_milli("1.500") == 1_500_000  # 1.500 unidades
    assert parse_qty_milli("1,5") == 1500


def test_update_product_validates_like_create(env):
    pid = env.catalog.create_product("SKU-V", "Válido", price_cents=100)
    with pytest.raises(ValueError):
        env.catalog.update_product(pid, price_cents=-1)
    with pytest.raises(ValueError):
        env.catalog.update_product(pid, name="   ")
    env.catalog.update_product(pid, price_cents=250, name=" Renomeado ")
    p = env.catalog.get_product(pid)
    assert p["price_cents"] == 250 and p["name"] == "Renomeado"


def test_dashboard_net_of_reversals(env):
    e = env.finance.create_entry("receivable", 10000)
    mid = env.finance.settle(e, env.account, 10000)
    assert env.dashboard.summary()["received_this_month_cents"] == 10000
    env.finance.reverse_movement(mid)
    assert env.dashboard.summary()["received_this_month_cents"] == 0


def test_failed_migration_restores_previous_schema(tmp_path, monkeypatch):
    import core.repositories.database as dbmod

    mig = tmp_path / "migrations"
    mig.mkdir()
    (mig / "001_ok.sql").write_text(
        "CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);"
        "INSERT INTO meta VALUES('schema_version','1');"
        "CREATE TABLE t(x);",
        encoding="utf-8",
    )
    (mig / "002_bad.sql").write_text("CREATE TABLE u(y); INSERT INTO inexistente VALUES(1);", encoding="utf-8")
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", mig)
    with pytest.raises(Exception):
        Database(tmp_path / "x.db")
    import sqlite3

    conn = sqlite3.connect(tmp_path / "x.db")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert "t" in tables and "u" not in tables  # migração falha foi desfeita por completo


def test_ofx_import_is_idempotent(env, tmp_path):
    ofx = tmp_path / "extrato.ofx"
    ofx.write_text(
        "<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>"
        "<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20260105<TRNAMT>100.00<MEMO>Venda</STMTTRN>"
        "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260106<TRNAMT>-25.50<MEMO>Taxa</STMTTRN>"
        "</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>",
        encoding="utf-8",
    )
    first = env.import_export.apply_ofx(ofx, env.account)
    second = env.import_export.apply_ofx(ofx, env.account)
    assert first["inserted"] == 2
    assert second["inserted"] == 0 and second["skipped_duplicates"] == 2
    assert len(env.finance.cash_movements(env.account)) == 2


def test_sale_rejects_invalid_discount_and_uses_catalog_price(env):
    pid = env.catalog.create_product("SKU-D", "Desconto", price_cents=5000)
    with pytest.raises(ValueError):
        env.sales.create_sale("sale", None, [{"product_id": pid, "qty_milli": 1000}], discount_cents=-1)
    with pytest.raises(ValueError):
        env.sales.create_sale("sale", None, [{"product_id": pid, "qty_milli": 1000}], discount_cents=99999)
    sid = env.sales.create_sale("sale", None, [{"product_id": pid, "qty_milli": 1000, "unit_price_cents": None}])
    assert env.sales.get_sale(sid)["total_cents"] == 5000


def test_restore_rejects_manifest_size_mismatch(env, tmp_path):
    import json
    import zipfile

    good = env.import_export.export_backup_zip(tmp_path / "b.zip")
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(good) as src, zipfile.ZipFile(bad, "w") as dst:
        for name in src.namelist():
            data = src.read(name)
            if name == "manifest.json":
                m = json.loads(data)
                m["bytes"] = m["bytes"] + 1
                data = json.dumps(m).encode()
            dst.writestr(name, data)
    with pytest.raises(ValueError):
        env.import_export.restore_backup_zip(bad)


def test_sbom_generator_outputs_cyclonedx(tmp_path):
    import json
    import subprocess
    import sys

    out = tmp_path / "sbom.json"
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, str(root / "scripts" / "generate_sbom.py"), str(out)], check=True, cwd=root)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["bomFormat"] == "CycloneDX" and data["specVersion"] == "1.5"
    assert any(c["name"].lower() == "kivy" for c in data["components"])


def test_account_and_opportunity_validation(env):
    with pytest.raises(ValueError):
        env.finance.create_account("   ")
    with pytest.raises(ValueError):
        env.crm.create_opportunity("   ")
    with pytest.raises(ValueError):
        env.crm.create_opportunity("Oportunidade", value_cents=-1)
    with pytest.raises(ValueError):
        env.crm.move_opportunity("id-inexistente", "proposal")


def test_party_labels_are_always_unique():
    from core.domain.labels import unique_party_labels

    parties = [
        {"id": "id-1", "name": "ACME", "document": "123"},
        {"id": "id-2", "name": "ACME (123)", "document": ""},
        {"id": "id-3", "name": "ACME", "document": "123"},
    ]
    labels = unique_party_labels(parties)
    assert len(labels) == 3 and len(set(labels.values())) == 3
    assert set(labels.values()) == {"id-1", "id-2", "id-3"}


def test_stock_adjust_without_commit_rolls_back_with_caller(env):
    pid = env.catalog.create_product("SKU-TX", "Transação", stock_milli=1000)
    with pytest.raises(RuntimeError):
        with env.catalog.conn:
            env.catalog.adjust_stock(pid, "in", 500, commit=False)
            raise RuntimeError("falha posterior")
    assert env.catalog.get_product(pid)["stock_milli"] == 1000


def test_backup_size_checked_before_reading(env, tmp_path, monkeypatch):
    import core.services.import_export_service as ies

    good = env.import_export.export_backup_zip(tmp_path / "b.zip")
    import zipfile

    with zipfile.ZipFile(good) as z:
        info = z.getinfo("korvetlia-backup.sqlite3")
    compressed = good.stat().st_size
    limit = (compressed + info.file_size) // 2
    assert compressed < limit < info.file_size
    monkeypatch.setattr(ies, "MAX_BACKUP_BYTES", limit)
    with pytest.raises(ValueError):
        env.import_export.restore_backup_zip(good)


def test_api_maps_foreign_key_errors_to_422(tmp_path):
    from fastapi.testclient import TestClient

    from api.app import create_app

    client = TestClient(create_app(str(tmp_path / "api.db")))
    r = client.post("/finance/entries", json={"direction": "receivable", "amount_cents": 100, "party_id": "nao-existe"})
    assert r.status_code == 422


def test_database_and_backup_files_are_private(tmp_path):
    import os
    import stat

    if os.name != "posix":
        pytest.skip("permissões POSIX")
    from core.repositories.database import Database

    db = Database(tmp_path / "priv.db")
    assert stat.S_IMODE((tmp_path / "priv.db").stat().st_mode) == 0o600
    out = db.backup(tmp_path / "backup.sqlite3")
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
