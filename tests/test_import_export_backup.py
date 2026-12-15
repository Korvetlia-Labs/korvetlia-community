# SPDX-License-Identifier: MIT
import csv
import json
import zipfile

import pytest


def test_csv_export_neutralizes_formula_injection(env, tmp_path):
    env.crm.create_party("=2+5+cmd|' /C calc'!A0", kind="customer")
    env.crm.create_party("@SUM(A1:A10)", kind="customer")
    dest = env.import_export.export_csv("parties", tmp_path / "parties.csv")
    text = dest.read_text(encoding="utf-8-sig")
    assert "'=2+5" in text
    assert "'@SUM" in text
    rows = list(csv.DictReader(dest.open(encoding="utf-8-sig")))
    assert all(not r["name"].startswith(("=", "@")) for r in rows)


def test_import_preview_detects_duplicates_and_apply_skips(env, tmp_path):
    env.catalog.create_product("SKU-IMP", "Existente", price_cents=100)
    src = tmp_path / "products.csv"
    src.write_text(
        "sku,name,kind,price_cents\nSKU-IMP,Duplicado,product,200\nSKU-NEW,Novo,product,300\n",
        encoding="utf-8",
    )
    report = env.import_export.preview_import("products", src)
    assert report["valid"] == 1 and report["duplicates"][0]["value"] == "SKU-IMP"
    result = env.import_export.apply_import("products", src)
    assert result["inserted"] == 1
    assert env.catalog.get_by_sku("SKU-NEW") is not None


def test_import_with_missing_required_aborts_all(env, tmp_path):
    src = tmp_path / "bad.json"
    src.write_text(json.dumps([{"name": "Ok"}, {"name": ""}]), encoding="utf-8")
    # parties exige apenas name; 2º registro inválido -> preview com erro
    report = env.import_export.preview_import("parties", src)
    assert report["errors"] and report["valid"] == 1
    with pytest.raises(ValueError):
        env.import_export.apply_import("parties", src)
    assert env.crm.list_parties() == []


def test_backup_zip_roundtrip_and_tamper_detection(env, tmp_path):
    env.crm.create_party("Cliente Backup")
    backup = env.import_export.export_backup_zip(tmp_path / "backup.zip")
    with zipfile.ZipFile(backup) as z:
        manifest = json.loads(z.read("manifest.json"))
    assert manifest["sha256"]
    # banco novo restaura a partir do ZIP
    from core.repositories.database import Database
    from core.services import CrmService

    db2 = Database(str(tmp_path / "restored.db"))
    from core.services.import_export_service import ImportExportService

    ie2 = ImportExportService(db2)
    ie2.restore_backup_zip(backup)
    assert CrmService(db2).list_parties(search="Backup")
    # adulteração: reescreve o sqlite dentro do zip sem atualizar o manifesto
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(backup) as z:
        data = z.read("korvetlia-backup.sqlite3")
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("korvetlia-backup.sqlite3", data + b"tamper")
        z.writestr("manifest.json", json.dumps(manifest))
    with pytest.raises(ValueError):
        ie2.restore_backup_zip(bad)


def test_export_import_roundtrip_preserves_products(env, tmp_path):
    env.catalog.create_product("SKU-RT", "Roundtrip", price_cents=12345, cost_cents=6789, stock_milli=3000)
    dest = env.import_export.export_json("products", tmp_path / "p.json")
    from core.repositories.database import Database
    from core.services import CatalogService
    from core.services.import_export_service import ImportExportService

    db2 = Database(":memory:")
    ImportExportService(db2).apply_import("products", dest)
    prod = CatalogService(db2).get_by_sku("SKU-RT")
    assert prod["price_cents"] == 12345 and prod["cost_cents"] == 6789
