# SPDX-License-Identifier: MIT
"""Auditoria de segurança v0.6.0: injeção, traversal, zip slip, XSS de Markdown e segredos."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_sql_injection_payloads_are_stored_as_data(env):
    payload = "Robert'); DROP TABLE parties;--"
    env.crm.create_party(payload, kind="customer", document="' OR '1'='1")
    env.catalog.create_product("SKU-' OR 1=1 --", "Produto'); DROP TABLE products;--", price_cents=100)
    env.finance.create_entry("receivable", 500, description="x'); DELETE FROM financial_entries;--")
    env.library.use_item("templates", "tpl-fluxo-caixa", name="'); DELETE FROM user_templates;--")

    # buscas com metacaracteres SQL não alteram dados nem tabelas
    for search in ("' OR 1=1 --", "'; DROP TABLE parties;--", "%", "_", "' UNION SELECT 1 --"):
        env.crm.list_parties(search=search)
        env.catalog.list_products(search=search)
        env.finance.list_entries(search=search)
        env.library.list_user_templates(search=search)
        env.library.list_items("templates", search=search)
    tables = {r[0] for r in env.db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"parties", "products", "financial_entries", "user_templates"} <= tables
    assert env.db.conn.execute("SELECT COUNT(*) FROM parties").fetchone()[0] == 1
    assert env.crm.list_parties()[0]["name"] == payload


def test_importing_malicious_csv_names_stays_data(env, tmp_path):
    import csv

    src = tmp_path / "mal.csv"
    with src.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["name", "kind"])
        writer.writerow(["=cmd|' /C calc'!A0", "customer"])
        writer.writerow(["', DROP TABLE parties; --", "customer"])
    env.import_export.apply_import("parties", src)
    assert env.db.conn.execute("SELECT COUNT(*) FROM parties").fetchone()[0] == 2
    assert env.db.integrity_check() == "ok"


def test_markdown_preview_does_not_execute_html_or_kivy_markup():
    from app.markdown_doc import parse_markdown

    text = "<script>alert(1)</script>\n\n<img src=x onerror=alert(1)>\n\n[b]negrito kivy[/b] e [color=ff0000]cor[/color]\n"
    blocks = parse_markdown(text)
    assert [b["kind"] for b in blocks] == ["paragraph", "paragraph", "paragraph"]
    joined = " ".join(b["text"] for b in blocks)
    assert "<script>" in joined and "[b]" in joined  # exibido como texto, nunca interpretado
    # a renderização não habilita markup do Kivy nem avalia HTML (verificação estática,
    # sem importar Kivy em teste de unidade headless)
    import ast

    root = Path(__file__).resolve().parents[1]
    for rel in ("app/markdown_view.py", "app/ui.py"):
        tree = ast.parse((root / rel).read_text(encoding="utf-8"))
        calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}
        ]
        assert calls == [], rel
        markup_true = [
            kw
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            for kw in node.keywords
            if kw.arg == "markup" and getattr(kw.value, "value", False) is True
        ]
        assert markup_true == [], rel


def test_zip_slip_entry_never_escapes(tmp_path, env):
    backup = env.import_export.export_backup_zip(tmp_path / "ok.zip")
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(backup) as src, zipfile.ZipFile(evil, "w") as dst:
        for name in src.namelist():
            dst.writestr(name, src.read(name))
        dst.writestr("../../escape.txt", "malicioso")
        dst.writestr("/abs/path.txt", "malicioso")
    env.import_export.restore_backup_zip(evil)  # nomes extras são ignorados
    assert not (tmp_path.parent / "escape.txt").exists()
    assert not Path("/abs/path.txt").exists()
    assert list(tmp_path.glob("*.restore.sqlite3")) == []


def test_export_filename_traversal_is_sanitized(env, tmp_path):
    uid = env.library.use_item("templates", "tpl-fluxo-caixa", name="../../etc/passwd")
    out = env.library.export_user_template(uid, tmp_path / "dest")
    assert out.parent == tmp_path / "dest"
    assert ".." not in out.name and "/" not in out.name
    uid2 = env.library.use_item("templates", "tpl-fluxo-caixa", name="..\\..\\windows\\system32\\evil")
    out2 = env.library.export_user_template(uid2, tmp_path / "dest")
    assert out2.parent == tmp_path / "dest"


def test_api_library_and_search_are_injection_safe(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.app import create_app

    client = TestClient(create_app(str(tmp_path / "api.db")))
    r = client.get("/library/templates", params={"search": "' OR 1=1 --"})
    assert r.status_code == 200 and r.json() == []
    r = client.get("/parties", params={"search": "' UNION SELECT * FROM parties --"})
    assert r.status_code == 200 and r.json() == []
    assert client.get("/health").json()["integrity"] == "ok"


def test_no_private_material_is_versioned():
    forbidden_suffixes = (".jks", ".keystore", ".p12", ".mobileprovision", ".cer", ".key")
    tracked = [
        p
        for p in ROOT.rglob("*")
        if p.is_file()
        and not any(part in {".git", ".venv", "build", "dist", "__pycache__", ".pytest_cache", ".ruff_cache"} for part in p.parts)
    ]
    for path in tracked:
        assert path.suffix.lower() not in forbidden_suffixes, path
        if path.suffix in (".pem", ".env"):
            pytest.fail(f"material sensível versionado: {path}")
    for path in [p for p in tracked if p.suffix in (".py", ".md", ".yml", ".yaml", ".toml", ".spec", ".sh", ".json")]:
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "BEGIN RSA " + "PRIVATE KEY" not in text and "BEGIN OPENSSH " + "PRIVATE KEY" not in text, path


def test_backup_with_tampered_database_is_rejected(env, tmp_path):
    backup = env.import_export.export_backup_zip(tmp_path / "b.zip")
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(backup) as src, zipfile.ZipFile(bad, "w") as dst:
        for name in src.namelist():
            data = src.read(name)
            if name == "korvetlia-backup.sqlite3":
                data = data[:-10] + b"0" * 10
            dst.writestr(name, data)
    with pytest.raises(ValueError):
        env.import_export.restore_backup_zip(bad)


def test_json_backup_data_is_not_deserialized_unsafely(env):
    """Nenhum uso de pickle/marshal/eval em dados de arquivos importados."""
    offenders = []
    for path in (ROOT / "core").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for needle in ("pickle.load", "marshal.load", "eval(", "exec(", "yaml.load("):
            if needle in text and path.name not in {"calculators.py"}:
                offenders.append((str(path.relative_to(ROOT)), needle))
    assert offenders == []


def test_database_rejects_world_writable_permissions_after_creation(tmp_path):
    import os
    import stat

    if os.name != "posix":
        pytest.skip("permissões POSIX")
    from core.repositories.database import Database

    path = tmp_path / "shared.db"
    path.touch(mode=0o666)
    os.chmod(path, 0o666)
    db = Database(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    db.close()
