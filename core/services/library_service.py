# SPDX-License-Identifier: MIT
"""Bibliotecas Community de templates e kits operacionais (conteúdo original)."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from core.paths import data_path
from core.repositories.database import Database, new_id


def fold_text(text: str) -> str:
    """Minúsculas sem acentos: busca "formacao" encontra "Formação"."""
    norm = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()


class LibraryService:
    KINDS = ("templates", "kits")

    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn
        self._cache: dict[str, list[dict]] = {}
        self._content_cache: dict[tuple[str, str], str] = {}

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
        term = fold_text(search.strip()) if search else ""
        items = []
        for it in self._load(kind):
            if category and it.get("category") != category:
                continue
            if term:
                try:
                    content = self.get_content(kind, it["id"])
                except Exception:  # item sem conteúdo legível não derruba a busca
                    content = ""
                hay = fold_text(" ".join([it.get("name", ""), it.get("description", ""), " ".join(it.get("tags", [])), content]))
                if term not in hay:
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
        key = (kind, item_id)
        if key in self._content_cache:
            return self._content_cache[key]
        fname = it.get("file", f"{item_id}.md")
        lib_root = data_path("libraries")
        path = lib_root / kind / fname if lib_root else None
        if path is not None and path.exists():
            content = path.read_text(encoding="utf-8")
        else:
            _, contents = self._embedded()
            if item_id not in contents.get(kind, {}):
                raise FileNotFoundError(path)
            content = contents[kind][item_id]
        self._content_cache[key] = content
        return content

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

    # -- cópias editáveis do usuário ("Meus templates") ------------------------
    def _create_user_template(self, source_kind, source_id, name, category, content) -> str:
        tid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO user_templates(id,source_kind,source_id,name,category,content) VALUES(?,?,?,?,?,?)",
                (tid, source_kind, source_id, name.strip(), category, content),
            )
            self.db.audit("user_template", tid, "create", {"source_kind": source_kind, "source_id": source_id})
        return tid

    def use_item(self, kind: str, item_id: str, name: str = "") -> str:
        """Cria uma cópia editável de um template/kit oficial do catálogo."""
        item = self.get_item(kind, item_id)
        if not item:
            raise ValueError("item não encontrado na biblioteca")
        content = self.get_content(kind, item_id)
        return self._create_user_template(
            kind, item_id, name or f"{item['name']} (cópia)", item.get("category", ""), content
        )

    def duplicate_user_template(self, uid: str, name: str = "") -> str:
        src = self.get_user_template(uid)
        if not src:
            raise ValueError("template do usuário não encontrado")
        return self._create_user_template(
            src["source_kind"], src["source_id"], name or f"{src['name']} (duplicado)", src["category"], src["content"]
        )

    def list_user_templates(self, search: str = "", category: str | None = None, source_kind: str | None = None) -> list[dict]:
        sql = "SELECT * FROM user_templates WHERE 1=1"
        args: list = []
        if source_kind:
            sql += " AND source_kind=?"
            args.append(source_kind)
        if category:
            sql += " AND category=?"
            args.append(category)
        sql += " ORDER BY updated_at DESC, name"
        rows = [dict(r) for r in self.conn.execute(sql, args)]
        if search:
            term = fold_text(search.strip())
            rows = [r for r in rows if term in fold_text(r["name"] + " " + r["content"])]
        return rows

    def get_user_template(self, uid: str) -> dict | None:
        r = self.conn.execute("SELECT * FROM user_templates WHERE id=?", (uid,)).fetchone()
        return dict(r) if r else None

    def update_user_template(self, uid: str, name: str | None = None, content: str | None = None, category: str | None = None) -> None:
        if not self.get_user_template(uid):
            raise ValueError("template do usuário não encontrado")
        fields = {k: v for k, v in {"name": name, "content": content, "category": category}.items() if v is not None}
        if not fields:
            return
        if "name" in fields and not str(fields["name"]).strip():
            raise ValueError("nome do template é obrigatório")
        if "content" in fields and not str(fields["content"]).strip():
            raise ValueError("conteúdo do template é obrigatório")
        sets = ", ".join(f"{k}=?" for k in fields)
        with self.conn:
            self.conn.execute(
                f"UPDATE user_templates SET {sets}, updated_at=CURRENT_TIMESTAMP WHERE id=?", (*fields.values(), uid)
            )
            self.db.audit("user_template", uid, "update", list(fields))

    def delete_user_template(self, uid: str) -> None:
        with self.conn:
            cur = self.conn.execute("DELETE FROM user_templates WHERE id=?", (uid,))
            if cur.rowcount == 0:
                raise ValueError("template do usuário não encontrado")
            self.db.audit("user_template", uid, "delete", {})

    def export_user_template(self, uid: str, dest_dir: str | Path) -> Path:
        item = self.get_user_template(uid)
        if not item:
            raise ValueError("template do usuário não encontrado")
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in item["name"].lower()).strip("-") or uid
        out = dest_dir / f"{slug}.md"
        out.write_text(item["content"], encoding="utf-8")
        return out
