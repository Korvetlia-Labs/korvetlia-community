# SPDX-License-Identifier: MIT
"""Auditoria de integridade v0.6.0: migrações, recuperação de falhas, ida e volta e extremos."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "schema" / "migrations"


def _table_rows(conn, table):
    return [tuple(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")]


def _snapshot(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    data = {t: _table_rows(conn, t) for t in tables}
    conn.close()
    return data


@pytest.mark.parametrize("up_to", [1, 2, 3, 4, 5, 6])
def test_migrations_from_every_older_schema_preserve_data(tmp_path, monkeypatch, up_to):
    """Bancos das v0.1.0–v0.4.0 (esquemas 1..3) abrem na versão atual sem perder dados."""
    import core.repositories.database as dbmod

    old = tmp_path / "old-migrations"
    old.mkdir()
    for n in range(1, up_to + 1):
        src = next(MIGRATIONS.glob(f"{n:03d}_*.sql"))
        shutil.copy(src, old / src.name)
    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", old)
    db_path = tmp_path / f"v{up_to}.db"
    db = dbmod.Database(db_path)
    assert db.schema_version() == up_to
    db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p1','customer','Cliente Antigo')")
    db.conn.execute("INSERT INTO products(id, sku, name) VALUES('pr1','SKU-OLD','Produto Antigo')")
    if up_to >= 2:
        db.conn.execute("INSERT INTO activities(id, title) VALUES('a1','Atividade Antiga')")
    if up_to >= 3:
        db.conn.execute("INSERT INTO projects(id, number, name) VALUES('pj1','PRJ-0001','Projeto Antigo')")
    db.conn.commit()
    db.close()

    monkeypatch.setattr(dbmod, "MIGRATIONS_DIR", MIGRATIONS)
    db = dbmod.Database(db_path)
    assert db.schema_version() == dbmod.SCHEMA_VERSION
    assert db.conn.execute("SELECT name FROM parties WHERE id='p1'").fetchone()[0] == "Cliente Antigo"
    assert db.conn.execute("SELECT name FROM products WHERE id='pr1'").fetchone()[0] == "Produto Antigo"
    if up_to >= 2:
        assert db.conn.execute("SELECT title FROM activities WHERE id='a1'").fetchone()[0] == "Atividade Antiga"
    if up_to >= 3:
        assert db.conn.execute("SELECT name FROM projects WHERE id='pj1'").fetchone()[0] == "Projeto Antigo"
    assert db.integrity_check() == "ok"
    db.close()


def test_recovery_after_abrupt_process_kill(tmp_path):
    """Processo morto com SIGKILL: dados confirmados sobrevivem, não confirmados somem e o banco segue íntegro."""
    if not sys.platform.startswith("linux"):
        pytest.skip("SIGKILL disponível em POSIX")
    db_path = tmp_path / "crash.db"
    code = f"""
import os, signal
from core.repositories.database import Database
db = Database({str(db_path)!r})
db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p1','customer','Antes do commit')")
db.conn.commit()
db.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p2','customer','Não commitado')")
os.kill(os.getpid(), signal.SIGKILL)
"""
    proc = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode != 0
    from core.repositories.database import Database

    db = Database(db_path)
    assert db.integrity_check() == "ok"
    names = {r[0] for r in db.conn.execute("SELECT name FROM parties")}
    assert "Antes do commit" in names
    assert "Não commitado" not in names
    db.close()


def test_backup_restore_returns_exactly_the_same_database(env, tmp_path):
    env.crm.create_party("Cliente A", kind="customer", document="1")
    prod = env.catalog.create_product("SKU-RT", "Produto", price_cents=1000, stock_milli=5000)
    sid = env.sales.create_sale("sale", None, [{"product_id": prod, "qty_milli": 1000}])
    env.sales.confirm_sale(sid)
    entry = env.finance.create_entry("payable", 5000, description="Conta")
    env.finance.settle(entry, env.account, 2000)
    env.library.use_item("templates", "tpl-fluxo-caixa")
    backup = env.import_export.export_backup_zip(tmp_path / "b.zip")
    before = _snapshot(env.db.path)

    env.crm.create_party("Cliente B")
    env.catalog.adjust_stock(prod, "adjust", 0)
    env.finance.create_entry("receivable", 999)
    env.library.delete_user_template(env.library.list_user_templates()[0]["id"])
    env.import_export.restore_backup_zip(backup)
    after = _snapshot(env.db.path)
    assert after == before
    assert env.db.integrity_check() == "ok"


def test_restore_older_backup_migrates_forward(env, tmp_path):
    """Backup de esquema anterior restaura e migra para o atual preservando os dados."""
    import core.repositories.database as dbmod

    old = tmp_path / "mig3"
    old.mkdir()
    for n in range(1, 4):
        src = next(MIGRATIONS.glob(f"{n:03d}_*.sql"))
        shutil.copy(src, old / src.name)
    original = dbmod.MIGRATIONS_DIR
    dbmod.MIGRATIONS_DIR = old
    try:
        from core.repositories.database import SCHEMA_VERSION, Database
        from core.services import ImportExportService

        db_old = Database(tmp_path / "old.db")
        db_old.conn.execute("INSERT INTO parties(id, kind, name) VALUES('p-old','customer','Cliente v0.3')")
        db_old.conn.commit()
        ie_old = ImportExportService(db_old)
        backup = ie_old.export_backup_zip(tmp_path / "v3.zip")
        db_old.close()
    finally:
        dbmod.MIGRATIONS_DIR = original
    manifest = env.import_export.restore_backup_zip(backup)
    assert manifest["schema_version"] == 3
    assert env.db.schema_version() == SCHEMA_VERSION
    assert env.db.schema_version() >= 4
    assert env.crm.get_party("p-old")["name"] == "Cliente v0.3"


def test_json_envelope_roundtrip_preserves_rows(env, tmp_path):
    from core.exports import build_dataset, export_dataset

    env.library.use_item("templates", "tpl-fluxo-caixa", name="Cópia A")
    env.library.use_item("kits", "kit-oficina", name="Cópia B")
    ds = build_dataset("user_templates", env)
    path = export_dataset(ds, tmp_path, "json")["json"]
    envelope = json.loads(path.read_text(encoding="utf-8"))
    assert envelope["columns"] == ds.columns
    # reimportação pelo importador de templates do usuário? o envelope é válido para _parse
    rows = [dict(zip(envelope["columns"], r)) for r in envelope["rows"]]
    assert {r["name"] for r in rows} == {"Cópia A", "Cópia B"}
    assert all(r["content"].startswith("#") for r in rows)


def test_extreme_values_are_handled(env, tmp_path):
    from core.domain.money import parse_money_cents, parse_qty_milli

    with pytest.raises(ValueError):
        parse_money_cents("9" * 60)
    with pytest.raises(ValueError):
        parse_qty_milli("9" * 60)
    with pytest.raises(ValueError):
        env.finance.create_entry("receivable", 0)
    with pytest.raises(ValueError):
        env.finance.create_entry("receivable", -1)
    with pytest.raises(ValueError):
        env.finance.create_account("Conta", opening_balance_cents=None)
    with pytest.raises(ValueError):
        env.catalog.create_product("SKU-E", "Produto", price_cents=10, stock_milli=-5)
    with pytest.raises(ValueError):
        env.sales.create_sale("sale", None, [])
    with pytest.raises(ValueError):
        env.sales.create_sale("sale", None, [{"product_id": None, "qty_milli": 0, "unit_price_cents": 100}])
    # string vazia em campos opcionais não quebra
    eid = env.finance.create_entry("receivable", 100, due_date="", competence_date="", description="")
    assert env.finance.get_entry(eid)["status"] == "pending"
