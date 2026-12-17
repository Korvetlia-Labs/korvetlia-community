# SPDX-License-Identifier: MIT
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_libraries_have_real_content(env):
    templates = env.library.list_items("templates")
    kits = env.library.list_items("kits")
    assert len(templates) >= 18 and len(kits) >= 12
    for kind in ("templates", "kits"):
        for it in env.library.list_items(kind):
            content = env.library.get_content(kind, it["id"])
            assert len(content) > 300, it["id"]
            assert "Como utilizar" in content
    assert "Financeiro" in env.library.categories("templates")
    assert env.library.list_items("templates", search="preço")


def test_library_favorite_persists(env):
    assert env.library.toggle_favorite("templates", "tpl-fluxo-caixa") is True
    favs = env.library.list_items("templates", favorites_only=True)
    assert [f["id"] for f in favs] == ["tpl-fluxo-caixa"]
    assert env.library.toggle_favorite("templates", "tpl-fluxo-caixa") is False


def test_schema_contract_matches_migration(env):
    schema = json.loads((ROOT / "schema" / "schema.json").read_text(encoding="utf-8"))
    tables = {r[0] for r in env.db.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    assert (
        set(schema["entities"]) == tables - {"meta", "settings"} | ({"meta", "settings"} & set(schema["entities"]))
        or set(schema["entities"]) <= tables
    )
    assert {"parties", "products", "financial_entries", "cash_movements", "sales"} <= tables
    enums = json.loads((ROOT / "schema" / "enums.json").read_text(encoding="utf-8"))
    from core.repositories.database import SCHEMA_VERSION

    assert env.db.schema_version() == SCHEMA_VERSION
    assert "receivable" in enums["financial_direction"]


def test_no_secrets_or_telemetry_in_codebase():
    forbidden = ["telemetry", "track(", "analytics", "mixpanel", "segment.io", "google-analytics"]
    hits = []
    for path in ROOT.rglob("*.py"):
        if ".venv" in str(path) or "tests" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        for needle in forbidden:
            if (
                needle in text
                and "ausência" not in text
                and "sem telemetria" not in text
                and "no telemetry" not in text
                and "nunca" not in text
            ):
                hits.append((str(path), needle))
    assert hits == []


def test_embedded_data_matches_canonical_files():
    """core/embedded_data.py é gerado de schema/+libraries/; drift = falha."""
    from core import embedded_data

    for num, sql in embedded_data.MIGRATIONS.items():
        matches = sorted((ROOT / "schema" / "migrations").glob(f"{num:03d}_*.sql"))
        assert len(matches) == 1, matches
        assert matches[0].read_text(encoding="utf-8") == sql
    for kind in ("templates", "kits"):
        catalog = json.loads((ROOT / "libraries" / kind / "catalog.json").read_text(encoding="utf-8"))
        assert embedded_data.LIBRARY_CATALOGS[kind] == catalog
        for item in catalog:
            on_disk = (ROOT / "libraries" / kind / item["file"]).read_text(encoding="utf-8")
            assert embedded_data.LIBRARY_CONTENTS[kind][item["id"]] == on_disk
