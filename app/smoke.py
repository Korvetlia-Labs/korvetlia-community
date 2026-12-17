# SPDX-License-Identifier: MIT
"""Modo smoke sem interface: valida bundle, módulos, SQLite e recursos.

Executado por ``app.main`` antes de qualquer import do Kivy (runners macOS
headless não conseguem criar contexto OpenGL). Não substitui o teste da
interface em máquina real.
"""

from __future__ import annotations


def run_smoke() -> int:
    from core.paths import data_path, default_db_path
    from core.repositories.database import SCHEMA_VERSION, Database

    db = Database(default_db_path())
    app_name = db.get_setting("app", "korvetlia-community")
    version = db.schema_version()
    integrity = db.integrity_check()
    db.close()
    icon = data_path("assets", "brand", "optimized", "icon-512.png")
    print(f"CHECK OK app={app_name} schema={version} integrity={integrity} icon={bool(icon)}")
    return 0 if version == SCHEMA_VERSION and integrity == "ok" else 1
