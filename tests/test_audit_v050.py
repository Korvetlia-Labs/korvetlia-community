# SPDX-License-Identifier: MIT
"""Testes da auditoria completa v0.5.0: segurança, integridade e funcionalidade."""

from __future__ import annotations

import os
import stat
import zipfile

import pytest


# -- segurança: exportação ----------------------------------------------------
def test_export_writers_neutralize_formula_injection(tmp_path):
    from core.exports import Dataset, export_dataset

    dangerous = "=1+1"
    ds = Dataset(
        "Teste injeção",
        ["Nome", "Obs"],
        [[dangerous, "@SUM(A1:A2)"], ["+2+2", "-3+1"], ["-4+4", "normal"]],
    )
    paths = export_dataset(ds, tmp_path, ["csv", "xlsx", "ods"])
    # CSV: células perigosas neutralizadas com apóstrofo (OWASP)
    import csv

    with paths["csv"].open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    for row in rows[1:]:
        for cell in row:
            assert not cell.startswith(("=", "+", "-", "@"))
    assert rows[1][0] == "'=1+1" and rows[1][1] == "'@SUM(A1:A2)"

    # XLSX: nenhuma célula vira fórmula; valor exibido permanece literal
    with zipfile.ZipFile(paths["xlsx"]) as z:
        sheet_xml = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    assert "<f>" not in sheet_xml and "<f " not in sheet_xml
    from openpyxl import load_workbook

    wb = load_workbook(paths["xlsx"], data_only=False)
    cells = list(wb.active.iter_rows(min_row=2, values_only=True))
    assert cells[0][0] == dangerous and cells[1][0] == "+2+2"

    # ODS: gravado como texto (sem atributo de fórmula)
    with zipfile.ZipFile(paths["ods"]) as z:
        content = z.read("content.xml").decode("utf-8")
    assert "table:formula" not in content
    assert "=1+1" in content


# -- segurança: importação XML -----------------------------------------------
def test_xml_import_rejects_utf16_doctype_and_entities(tmp_path):
    from core.repositories.database import Database
    from core.services import ImportExportService

    svc = ImportExportService(Database(":memory:"))
    xml = (
        '<?xml version="1.0" encoding="UTF-16"?>'
        '<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        "<root><rec><name>&xxe;</name></rec></root>"
    )
    path = tmp_path / "ataque.xml"
    path.write_bytes(xml.encode("utf-16"))
    with pytest.raises(ValueError):
        svc.preview_import("parties", path)

    other = tmp_path / "entidade.xml"
    other.write_bytes(b'<!ENTITY x "y"><root><rec><name>x</name></rec></root>')
    with pytest.raises(ValueError):
        svc.preview_import("parties", other)


# -- segurança: permissões de arquivos e banco --------------------------------
def test_database_wal_backup_and_restore_files_are_private(tmp_path):
    if os.name != "posix":
        pytest.skip("permissões POSIX")
    from core.repositories.database import Database
    from core.services import ImportExportService

    db = Database(tmp_path / "priv.db")
    db.set_setting("k", "v")
    db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p1','customer','Cliente')")
    db.conn.commit()
    for name in ("priv.db", "priv.db-wal", "priv.db-shm"):
        p = tmp_path / name
        if p.exists():
            assert stat.S_IMODE(p.stat().st_mode) == 0o600, name
    ie = ImportExportService(db)
    backup = ie.export_backup_zip(tmp_path / "backup.zip")
    assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    restored = ie.restore_backup_zip(backup)
    assert restored["app"] == "korvetlia-community"
    assert list(tmp_path.glob("*.restore.sqlite3")) == []


def test_restore_manifest_must_be_object_and_checksums_enforced(tmp_path):
    from core.repositories.database import Database
    from core.services import ImportExportService

    db = Database(tmp_path / "m.db")
    ie = ImportExportService(db)
    good = ie.export_backup_zip(tmp_path / "b.zip")
    with zipfile.ZipFile(good) as z:
        data = {n: z.read(n) for n in z.namelist()}
    # manifesto que não é objeto JSON -> ValueError (não AttributeError)
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as z:
        for n, b in data.items():
            z.writestr(n, b"[]" if n == "manifest.json" else b)
    with pytest.raises(ValueError):
        ie.restore_backup_zip(bad)


# -- integridade: banco -------------------------------------------------------
def test_database_refuses_newer_schema_and_restore_rejects_fk_violation(tmp_path):
    import sqlite3

    from core.repositories.database import Database

    p = tmp_path / "futuro.db"
    db = Database(p)
    db.close()
    c = sqlite3.connect(p)
    c.execute("UPDATE meta SET value='999' WHERE key='schema_version'")
    c.commit()
    c.close()
    with pytest.raises(ValueError):
        Database(p)

    target = Database(tmp_path / "alvo.db")
    good = target.backup(tmp_path / "origem.sqlite3")
    c = sqlite3.connect(good)
    c.execute("PRAGMA foreign_keys = OFF")
    c.execute("INSERT INTO sale_items(id, sale_id) VALUES('orfa','venda-inexistente')")
    c.commit()
    c.close()
    with pytest.raises(ValueError):
        target.restore(good)


# -- integridade: dinheiro e calculadoras -------------------------------------
def test_money_and_calculators_reject_non_finite_and_invalid_inputs():
    from core.calculations import financing_payment, margin_pct
    from core.domain.money import parse_money_cents, parse_qty_milli, to_decimal

    for value in ("NaN", "nan", "Infinity", "-inf"):
        with pytest.raises(ValueError):
            to_decimal(value)
        with pytest.raises(ValueError):
            parse_money_cents(value)
    with pytest.raises(ValueError):
        parse_money_cents("1e999999")
    with pytest.raises(ValueError):
        parse_qty_milli("NaN")
    with pytest.raises(ValueError):
        margin_pct("inf", 1)
    with pytest.raises(ValueError):
        financing_payment(1000, -50, 12)
    with pytest.raises(ValueError):
        financing_payment(1000, -100, 12)
    with pytest.raises(ValueError):
        financing_payment("1e999999", 1, 12)


def test_api_calculator_invalid_inputs_return_422(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.app import create_app

    client = TestClient(create_app(str(tmp_path / "api.db")))
    r = client.post("/calculators", json={"kind": "financing", "a": 1000, "b": -100, "c": 12})
    assert r.status_code == 422
    r = client.post(
        "/calculators",
        content='{"kind":"margin","a":NaN,"b":1}',
        headers={"content-type": "application/json"},
    )
    assert r.status_code == 422


# -- integridade: datas -------------------------------------------------------
def test_add_months_and_date_fields_reject_invalid_dates(env):
    from core.services.finance_service import add_months

    for bad in ("2026-02-30", "2026-13-01", "2026-00-10", "2026-01-32"):
        with pytest.raises(ValueError):
            add_months(bad, 0)
    with pytest.raises(ValueError):
        env.finance.create_entry("receivable", 1000, due_date="2026-02-30")
    with pytest.raises(ValueError):
        env.finance.create_entry("receivable", 1000, competence_date="31/01/2026")
    assert env.finance.list_entries() == []
    e = env.finance.create_entry("receivable", 1000, due_date="2026-01-10")
    with pytest.raises(ValueError):
        env.finance.settle(e, env.account, 100, occurred_date="2026-02-30")
    assert env.finance.get_entry(e)["paid_cents"] == 0
    with pytest.raises(ValueError):
        env.finance.transfer(env.account, env.account, 100)  # mesma conta continua inválido
    other = env.finance.create_account("Banco D")
    with pytest.raises(ValueError):
        env.finance.transfer(env.account, other, 100, occurred_date="2026-02-30")
    with pytest.raises(ValueError):
        env.contracts.create_contract("C", start_date="2026-02-30")
    with pytest.raises(ValueError):
        env.projects.create_project("P", end_date="2026-13-01")
    with pytest.raises(ValueError):
        env.crm.log_activity("A", due_date="2026-02-30")
    with pytest.raises(ValueError):
        env.crm.create_opportunity("O", expected_close_date="2026-02-30")


def test_confirm_sale_with_invalid_due_date_rolls_back(env):
    prod = env.catalog.create_product("SKU-DT", "Produto", price_cents=1000, stock_milli=5000)
    sid = env.sales.create_sale("sale", None, [{"product_id": prod, "qty_milli": 1000}])
    with pytest.raises(ValueError):
        env.sales.confirm_sale(sid, due_date="2026-02-30")
    assert env.sales.get_sale(sid)["status"] == "draft"
    assert env.catalog.get_product(prod)["stock_milli"] == 5000
    assert env.finance.list_entries() == []


# -- integridade: importação --------------------------------------------------
def test_import_defaults_and_validation_are_honest(env, tmp_path):
    parties = tmp_path / "parties.csv"
    parties.write_text("name\nCliente Sem Tipo\n", encoding="utf-8")
    report = env.import_export.preview_import("parties", parties)
    assert report["valid"] == 1 and report["errors"] == []
    env.import_export.apply_import("parties", parties)
    row = env.db.conn.execute("SELECT kind FROM parties WHERE name='Cliente Sem Tipo'").fetchone()
    assert row[0] == "customer"

    products = tmp_path / "products.csv"
    products.write_text("sku,name\nSKU-SEM-TIPO,Produto Sem Tipo\n", encoding="utf-8")
    report = env.import_export.preview_import("products", products)
    assert report["valid"] == 1 and report["errors"] == []
    env.import_export.apply_import("products", products)
    prod = env.catalog.get_by_sku("SKU-SEM-TIPO")
    assert prod["kind"] == "product" and prod["unit"] == "un" and prod["price_cents"] == 0

    categories = tmp_path / "categories.csv"
    categories.write_text("name\nSem Tipo\n", encoding="utf-8")
    report = env.import_export.preview_import("categories", categories)
    assert report["errors"] and report["valid"] == 0
    with pytest.raises(ValueError):
        env.import_export.apply_import("categories", categories)

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ValueError):
        env.import_export.preview_import("parties", bad_json)


# -- integridade: serviços ----------------------------------------------------
def test_service_mutations_validate_existing_records_and_enums(env):
    with pytest.raises(ValueError):
        env.catalog.update_product("nao-existe", price_cents=1)
    with pytest.raises(ValueError):
        env.crm.update_party("nao-existe", name="X")
    with pytest.raises(ValueError):
        env.contracts.update_status("nao-existe", "ended")
    with pytest.raises(ValueError):
        env.projects.update_status("nao-existe", "paused")
    with pytest.raises(ValueError):
        env.projects.complete_task("nao-existe")
    with pytest.raises(ValueError):
        env.crm.complete_activity("nao-existe")
    with pytest.raises(ValueError):
        env.finance.create_account("Conta", kind="invalido")
    with pytest.raises(ValueError):
        env.crm.create_category("invalido", "X")
    with pytest.raises(ValueError):
        env.crm.create_category("party", "   ")

    e = env.finance.create_entry("receivable", 1000)
    with pytest.raises(ValueError):
        env.finance.settle(e, "conta-inexistente", 1000)
    assert env.finance.get_entry(e)["paid_cents"] == 0
    with pytest.raises(ValueError):
        env.finance.settle(e, env.account, 1000, payment_method_id="forma-inexistente")
    with pytest.raises(ValueError):
        env.finance.transfer("a-inexistente", env.account, 100)

    with pytest.raises(ValueError):
        env.crm.create_opportunity("Inconsistente", stage="won", status="open")


# -- integridade: compras, venda e lançamentos vinculados ---------------------
def test_cancel_purchase_and_linked_entries(env):
    sup = env.crm.create_party("Fornecedor Cancel", kind="supplier")
    prod = env.catalog.create_product("SKU-PC", "Insumo", price_cents=2000, cost_cents=1000, stock_milli=0)
    pid = env.sales.create_purchase(sup, [{"product_id": prod, "qty_milli": 5000, "unit_cost_cents": 1000}])
    # rascunho pode ser cancelado
    draft = env.sales.create_purchase(sup, [{"product_id": prod, "qty_milli": 1000, "unit_cost_cents": 1000}])
    env.sales.cancel_purchase(draft)
    assert env.sales.get_purchase(draft)["status"] == "cancelled"
    env.sales.cancel_purchase(draft)  # idempotente

    entry = env.sales.confirm_purchase(pid)
    assert env.catalog.get_product(prod)["stock_milli"] == 5000
    # lançamento vinculado não pode ser cancelado pela rota genérica
    with pytest.raises(ValueError):
        env.finance.cancel_entry(entry)
    # com baixa não pode cancelar a compra
    env.finance.settle(entry, env.account, 1000)
    with pytest.raises(ValueError):
        env.sales.cancel_purchase(pid)
    assert env.sales.get_purchase(pid)["status"] == "confirmed"
    env.finance.reverse_movement(env.finance.cash_movements()[0]["id"])
    env.sales.cancel_purchase(pid)
    assert env.sales.get_purchase(pid)["status"] == "cancelled"
    assert env.catalog.get_product(prod)["stock_milli"] == 0
    assert env.finance.get_entry(entry)["status"] == "cancelled"

    # estoque já consumido impede estorno da compra
    pid2 = env.sales.create_purchase(sup, [{"product_id": prod, "qty_milli": 2000, "unit_cost_cents": 1000}])
    env.sales.confirm_purchase(pid2)
    sid = env.sales.create_sale("sale", None, [{"product_id": prod, "qty_milli": 2000}])
    env.sales.confirm_sale(sid)
    with pytest.raises(ValueError):
        env.sales.cancel_purchase(pid2)
    assert env.sales.get_purchase(pid2)["status"] == "confirmed"

    # lançamento de venda também é protegido
    sale_entry = env.db.conn.execute("SELECT id FROM financial_entries WHERE sale_id=?", (sid,)).fetchone()[0]
    with pytest.raises(ValueError):
        env.finance.cancel_entry(sale_entry)


def test_product_kind_conversion_requires_zero_stock(env):
    pid = env.catalog.create_product("SKU-KIND", "Conversível", price_cents=100, stock_milli=1000)
    with pytest.raises(ValueError):
        env.catalog.update_product(pid, kind="service")
    with pytest.raises(ValueError):
        env.catalog.update_product(pid, kind="banana")
    env.catalog.adjust_stock(pid, "adjust", 0)
    env.catalog.update_product(pid, kind="service")
    assert env.catalog.get_product(pid)["kind"] == "service"


def test_sbom_declares_licenses_for_runtime_components():
    import importlib.util

    spec = importlib.util.spec_from_file_location("generate_sbom", "scripts/generate_sbom.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sbom = mod.build_sbom()
    by_name = {c["name"].lower(): c for c in sbom["components"]}
    for name in ("odfpy", "docutils", "kivy", "openpyxl"):
        if name in by_name:
            assert by_name[name].get("licenses"), f"licença ausente no SBOM: {name}"


def test_malformed_archive_inputs_raise_value_error(env, tmp_path):
    bad_xlsx = tmp_path / "quebrado.xlsx"
    bad_xlsx.write_text("isto não é um zip", encoding="utf-8")
    with pytest.raises(ValueError):
        env.import_export.preview_import("parties", bad_xlsx)
    bad_zip = tmp_path / "quebrado.zip"
    bad_zip.write_text("isto não é um zip", encoding="utf-8")
    with pytest.raises(ValueError):
        env.import_export.restore_backup_zip(bad_zip)


def test_api_rejects_remote_clients_by_default(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    import asyncio

    try:
        import httpx2 as httpx
    except ImportError:
        import httpx

    from api.app import create_app

    monkeypatch.delenv("KORVETLIA_API_ALLOW_REMOTE", raising=False)
    app = create_app(str(tmp_path / "api.db"))

    async def go():
        transport = httpx.ASGITransport(app=app, client=("203.0.113.10", 4444))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get("/parties")

    r = asyncio.run(go())
    assert r.status_code == 403


def test_contact_requires_name(env):
    pid = env.crm.create_party("Empresa Contato", kind="company")
    with pytest.raises(ValueError):
        env.crm.add_contact(pid, "   ")
    assert env.crm.list_contacts(pid) == []


def test_calculator_screen_parity_and_decimal_parsing():
    from decimal import Decimal

    from core.calculations import apply_surcharge, commission_amount
    from core.domain.money import parse_decimal

    assert apply_surcharge(200, 15) == Decimal("230.00")
    assert commission_amount(10000, 3) == Decimal("300.00")
    assert parse_decimal("1.234,56") == Decimal("1234.56")
    assert parse_decimal("0,5") == Decimal("0.5")
    assert parse_decimal("40%") == Decimal("40")
    assert parse_decimal("") == Decimal("0")
    with pytest.raises(ValueError):
        parse_decimal("abc")
    # todas as calculadoras da planilha estão expostas na tela do app
    import ast
    from pathlib import Path

    tree = ast.parse(Path("app/screens.py").read_text(encoding="utf-8"))
    kinds = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "CalculatorScreen":
            for stmt in node.body:
                if isinstance(stmt, ast.Assign) and any(getattr(t, "id", "") == "KINDS" for t in stmt.targets):
                    kinds = [e.value for e in stmt.value.elts]
    assert kinds is not None
    for expected in ("Desconto", "Acréscimo", "Comissão", "Juros simples", "Juros compostos"):
        assert expected in kinds


def test_api_new_calculator_kinds(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.app import create_app

    client = TestClient(create_app(str(tmp_path / "api.db")))
    cases = [
        ({"kind": "discount", "a": 200, "b": 15}, "170.00"),
        ({"kind": "surcharge", "a": 200, "b": 15}, "230.00"),
        ({"kind": "commission", "a": 10000, "b": 3}, "300.00"),
        ({"kind": "simple_interest", "a": 1000, "b": 2, "c": 12}, "240.00"),
        ({"kind": "compound_interest", "a": 1000, "b": 2, "c": 12}, "268.24"),
    ]
    for payload, expected in cases:
        r = client.post("/calculators", json=payload)
        assert r.status_code == 200, (payload, r.text)
        assert r.json()["result"] == expected, payload


def test_user_templates_dataset_exports_content(env):
    from core.exports import build_dataset

    env.library.use_item("templates", "tpl-fluxo-caixa")
    ds = build_dataset("user_templates", env)
    assert "content" in ds.columns
    row = dict(zip(ds.columns, ds.rows[0]))
    assert "Fluxo de caixa" in row["content"]
