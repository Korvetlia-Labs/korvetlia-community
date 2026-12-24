# SPDX-License-Identifier: MIT
"""Campos personalizados por empresa e entidade (definições + valores validados)."""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation

from core.domain.dates import validate_date_opt
from core.domain.security import requires
from core.repositories.database import Database, new_id

ENTITY_TABLES = {
    "party": "parties",
    "product": "products",
    "opportunity": "opportunities",
    "sale": "sales",
    "purchase": "purchases",
    "project": "projects",
    "contract": "contracts",
    "document": "documents",
    "ticket": "support_tickets",
}
FIELD_TYPES = ("text", "number", "date", "boolean", "select")


def _slug_key(text: str) -> str:
    clean = re.sub(r"[^a-z0-9_]+", "_", str(text or "").strip().lower()).strip("_")
    return clean[:60]


class CustomFieldService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def _entity_exists(self, entity_type: str, entity_id: str) -> bool:
        table = ENTITY_TABLES.get(entity_type)
        if not table or not entity_id:
            return False
        return (
            self.conn.execute(f"SELECT 1 FROM {table} WHERE id=? AND company_id=?", (entity_id, self._cid())).fetchone()  # nosec B608 - tabela da whitelist ENTITY_TABLES
            is not None
        )

    @requires("customfields:write")
    def create_definition(
        self,
        entity_type: str,
        key: str,
        name: str,
        field_type: str = "text",
        options: list[str] | None = None,
        required: bool = False,
        position: int = 0,
    ) -> str:
        if entity_type not in ENTITY_TABLES:
            raise ValueError(f"entidade inválida: {entity_type}")
        if field_type not in FIELD_TYPES:
            raise ValueError(f"tipo de campo inválido: {field_type}")
        clean_key = _slug_key(key or name)
        if not clean_key:
            raise ValueError("chave do campo é obrigatória")
        clean_name = str(name or "").strip()
        if not clean_name:
            raise ValueError("nome do campo é obrigatório")
        clean_options: list[str] = []
        if field_type == "select":
            clean_options = [str(o).strip() for o in (options or []) if str(o).strip()]
            if not clean_options:
                raise ValueError("campo select exige opções")
        if self.conn.execute(
            "SELECT 1 FROM custom_field_definitions WHERE company_id=? AND entity_type=? AND key=?",
            (self._cid(), entity_type, clean_key),
        ).fetchone():
            raise ValueError("já existe campo com esta chave para a entidade")
        if self.conn.execute(
            "SELECT 1 FROM custom_field_definitions WHERE company_id=? AND entity_type=? AND name=?",
            (self._cid(), entity_type, clean_name),
        ).fetchone():
            raise ValueError("já existe campo com este nome para a entidade")
        fid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO custom_field_definitions(id, company_id, entity_type, key, name, field_type,
                   options_json, required, active, position) VALUES(?,?,?,?,?,?,?,?,1,?)""",
                (
                    fid,
                    self._cid(),
                    entity_type,
                    clean_key,
                    clean_name,
                    field_type,
                    json.dumps(clean_options, ensure_ascii=False),
                    1 if required else 0,
                    int(position),
                ),
            )
            self.db.audit("custom_field", fid, "create", {"entity_type": entity_type, "key": clean_key})
        return fid

    def _public_def(self, row, include_options: bool = True) -> dict:
        data = dict(row)
        raw = data.pop("options_json", "[]")
        if include_options:
            try:
                data["options"] = json.loads(raw or "[]")
            except ValueError:
                data["options"] = []
        return data

    @requires("customfields:read")
    def list_definitions(self, entity_type: str | None = None, include_inactive: bool = False):
        sql = "SELECT * FROM custom_field_definitions WHERE company_id=?"
        args: list = [self._cid()]
        if entity_type:
            if entity_type not in ENTITY_TABLES:
                raise ValueError(f"entidade inválida: {entity_type}")
            sql += " AND entity_type=?"
            args.append(entity_type)
        if not include_inactive:
            sql += " AND active=1"
        sql += " ORDER BY entity_type, position, name"
        return [self._public_def(r) for r in self.conn.execute(sql, args)]

    @requires("customfields:read")
    def get_definition(self, field_id: str):
        row = self.conn.execute("SELECT * FROM custom_field_definitions WHERE id=? AND company_id=?", (field_id, self._cid())).fetchone()
        return self._public_def(row) if row else None

    @requires("customfields:write")
    def update_definition(self, field_id: str, **kw) -> None:
        allowed = {"name", "options", "required", "active", "position"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        row = self.conn.execute("SELECT * FROM custom_field_definitions WHERE id=? AND company_id=?", (field_id, self._cid())).fetchone()
        if not row:
            raise ValueError("campo não encontrado")
        data: dict[str, object] = {}
        if "name" in kw:
            data["name"] = str(kw["name"]).strip()
            if not data["name"]:
                raise ValueError("nome do campo é obrigatório")
            if self.conn.execute(
                "SELECT 1 FROM custom_field_definitions WHERE company_id=? AND entity_type=? AND name=? AND id!=?",
                (self._cid(), row["entity_type"], data["name"], field_id),
            ).fetchone():
                raise ValueError("já existe campo com este nome para a entidade")
        if "options" in kw:
            options = [str(o).strip() for o in (kw["options"] or []) if str(o).strip()]
            if row["field_type"] == "select" and not options:
                raise ValueError("campo select exige opções")
            data["options_json"] = json.dumps(options, ensure_ascii=False)
        if "required" in kw:
            data["required"] = 1 if kw["required"] else 0
        if "active" in kw:
            data["active"] = 1 if kw["active"] else 0
        if "position" in kw:
            data["position"] = int(kw["position"])
        sets = ", ".join(f"{k}=?" for k in data) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(
                f"UPDATE custom_field_definitions SET {sets} WHERE id=? AND company_id=?",  # nosec B608
                (*data.values(), field_id, self._cid()),
            )
            self.db.audit("custom_field", field_id, "update", {"fields": list(data)})

    @requires("customfields:write")
    def delete_definition(self, field_id: str) -> None:
        row = self.conn.execute("SELECT * FROM custom_field_definitions WHERE id=? AND company_id=?", (field_id, self._cid())).fetchone()
        if not row:
            raise ValueError("campo não encontrado")
        with self.conn:
            used = self.conn.execute("SELECT COUNT(*) FROM custom_field_values WHERE field_id=?", (field_id,)).fetchone()[0]
            if used:
                raise ValueError("campo possui valores; desative-o em vez de excluir")
            self.conn.execute("DELETE FROM custom_field_definitions WHERE id=? AND company_id=?", (field_id, self._cid()))
            self.db.audit("custom_field", field_id, "delete", {"key": row["key"]})

    def _normalize_value(self, definition, raw) -> str:
        ftype = definition["field_type"]
        if raw is None:
            return ""
        if ftype == "boolean":
            text = str(raw).strip().lower()
            if text in ("1", "true", "sim", "yes", "on"):
                return "1"
            if text in ("0", "false", "nao", "não", "no", "off", ""):
                return "0"
            raise ValueError(f"valor booleano inválido para {definition['key']}: {raw}")
        text = str(raw).strip()
        if ftype == "number":
            if text == "":
                return ""
            try:
                Decimal(text.replace(",", "."))
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(f"valor numérico inválido para {definition['key']}: {raw}") from exc
            return text
        if ftype == "date":
            return validate_date_opt(text, definition["key"])
        if ftype == "select":
            options = json.loads(definition["options_json"] or "[]")
            if text and text not in options:
                raise ValueError(f"valor fora das opções de {definition['key']}")
            return text
        if len(text) > 2000:
            raise ValueError("valor de texto excede 2000 caracteres")
        return text

    @requires("customfields:write")
    def set_values(self, entity_type: str, entity_id: str, values: dict) -> dict:
        if entity_type not in ENTITY_TABLES:
            raise ValueError(f"entidade inválida: {entity_type}")
        if not self._entity_exists(entity_type, entity_id):
            raise ValueError("registro não encontrado")
        defs = {
            r["key"]: r
            for r in self.conn.execute(
                "SELECT * FROM custom_field_definitions WHERE company_id=? AND entity_type=? AND active=1",
                (self._cid(), entity_type),
            )
        }
        existing = {
            r["key"]: r["value"]
            for r in self.conn.execute(
                """SELECT d.key, v.value FROM custom_field_values v
                   JOIN custom_field_definitions d ON d.id=v.field_id
                   WHERE v.company_id=? AND v.entity_type=? AND v.entity_id=?""",
                (self._cid(), entity_type, entity_id),
            )
        }
        merged = dict(existing)
        for key in values:
            if key not in defs:
                raise ValueError(f"campo desconhecido ou inativo: {key}")
        with self.conn:
            for key, raw in values.items():
                definition = defs[key]
                if raw is None or str(raw).strip() == "":
                    merged.pop(key, None)
                    self.conn.execute(
                        """DELETE FROM custom_field_values WHERE company_id=? AND entity_type=?
                           AND entity_id=? AND field_id=?""",
                        (self._cid(), entity_type, entity_id, definition["id"]),
                    )
                    continue
                normalized = self._normalize_value(definition, raw)
                merged[key] = normalized
                cur = self.conn.execute(
                    "UPDATE custom_field_values SET value=?, updated_at=CURRENT_TIMESTAMP WHERE field_id=? AND entity_id=?",
                    (normalized, definition["id"], entity_id),
                )
                if cur.rowcount == 0:
                    self.conn.execute(
                        """INSERT INTO custom_field_values(id, company_id, field_id, entity_type, entity_id, value)
                           VALUES(?,?,?,?,?,?)""",
                        (new_id(), self._cid(), definition["id"], entity_type, entity_id, normalized),
                    )
            missing = [d["key"] for d in defs.values() if d["required"] and merged.get(d["key"], "") == ""]
            if missing:
                raise ValueError(f"campos obrigatórios ausentes: {', '.join(sorted(missing))}")
            self.db.audit("custom_field_value", f"{entity_type}:{entity_id}", "set", {"fields": list(values)})
        return {k: merged[k] for k in sorted(merged)}

    @requires("customfields:read")
    def get_values(self, entity_type: str, entity_id: str) -> dict:
        if entity_type not in ENTITY_TABLES:
            raise ValueError(f"entidade inválida: {entity_type}")
        if not self._entity_exists(entity_type, entity_id):
            raise ValueError("registro não encontrado")
        rows = self.conn.execute(
            """SELECT d.key, v.value FROM custom_field_values v
               JOIN custom_field_definitions d ON d.id=v.field_id
               WHERE v.company_id=? AND v.entity_type=? AND v.entity_id=? ORDER BY d.key""",
            (self._cid(), entity_type, entity_id),
        ).fetchall()
        return {r["key"]: r["value"] for r in rows}
