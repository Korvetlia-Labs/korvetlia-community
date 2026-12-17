# SPDX-License-Identifier: MIT
"""Bibliotecas Community de templates e kits operacionais (conteúdo original)."""

from __future__ import annotations

import json
from pathlib import Path

from core.paths import data_path
from core.repositories.database import Database


class LibraryService:
    KINDS = ("templates", "kits")

    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn
        self._cache: dict[str, list[dict]] = {}

    def _embedded(self):
        from core.embedded_data import LIBRARY_CATALOGS, LIBRARY_CONTENTS

        return LIBRARY_CATALOGS, LIBRARY_CONTENTS

    def _load(self, kind: str) -> list[dict]:
        if kind not in self.KINDS:
            raise ValueError(f"tipo de biblioteca inválido: {kind}")
        if kind not in self._cache:
            lib_root = data_path("libraries")
            cat = lib_root / kind / "catalog.json" if lib_root else None
            if cat is not None and cat.exists():
                self._cache[kind] = json.loads(cat.read_text(encoding="utf-8"))
            else:  # pacote instalado sem libraries/: usa catálogo embutido
                self._cache[kind] = self._embedded()[0].get(kind, [])
        return self._cache[kind]

    def list_items(self, kind: str, category: str | None = None, search: str = "", favorites_only: bool = False) -> list[dict]:
        favs = self.favorite_ids(kind)
        items = []
        for it in self._load(kind):
            if category and it.get("category") != category:
                continue
            hay = " ".join([it.get("name", ""), it.get("description", ""), " ".join(it.get("tags", []))]).lower()
            if search and search.lower() not in hay:
                continue
            if favorites_only and it["id"] not in favs:
                continue
            items.append({**it, "favorite": it["id"] in favs})
        return sorted(items, key=lambda x: x["name"])

    def categories(self, kind: str) -> list[str]:
        return sorted({it.get("category", "") for it in self._load(kind)} - {""})

    def get_item(self, kind: str, item_id: str) -> dict | None:
        for it in self._load(kind):
            if it["id"] == item_id:
                return {**it, "favorite": item_id in self.favorite_ids(kind)}
        return None

    def get_content(self, kind: str, item_id: str) -> str:
        """Conteúdo utilizável (Markdown) do template/kit; nunca executa nada."""
        it = self.get_item(kind, item_id)
        if not it:
            raise ValueError("item não encontrado na biblioteca")
        fname = it.get("file", f"{item_id}.md")
        lib_root = data_path("libraries")
        path = lib_root / kind / fname if lib_root else None
        if path is not None and path.exists():
            return path.read_text(encoding="utf-8")
        _, contents = self._embedded()
        if item_id in contents.get(kind, {}):
            return contents[kind][item_id]
        raise FileNotFoundError(path)

    def export_item(self, kind: str, item_id: str, dest_dir: str | Path) -> Path:
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        it = self.get_item(kind, item_id)
        if not it:
            raise ValueError("item não encontrado")
        out = dest_dir / Path(it.get("file", f"{item_id}.md")).name
        out.write_text(self.get_content(kind, item_id), encoding="utf-8")
        return out

    # -- favoritos (persistidos) ---------------------------------------------
    def favorite_ids(self, kind: str) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT item_id FROM library_favorites WHERE kind=?", (kind,))}

    def toggle_favorite(self, kind: str, item_id: str) -> bool:
        if not self.get_item(kind, item_id):
            raise ValueError("item não encontrado")
        with self.conn:
            if item_id in self.favorite_ids(kind):
                self.conn.execute("DELETE FROM library_favorites WHERE kind=? AND item_id=?", (kind, item_id))
                return False
            self.conn.execute("INSERT INTO library_favorites(kind,item_id) VALUES(?,?)", (kind, item_id))
            return True
