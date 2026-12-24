# SPDX-License-Identifier: MIT
"""Tabelas de preços e regras comerciais por empresa (preço e desconto por produto)."""

from __future__ import annotations

from core.domain.security import requires
from core.repositories.database import Database, new_id
from core.services.sales_service import _line_total


class PriceTableService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def _table_row(self, table_id: str):
        return self.conn.execute("SELECT * FROM price_tables WHERE id=? AND company_id=?", (table_id, self._cid())).fetchone()

    @requires("sales:write")
    def create_table(self, name: str, description: str = "", default_discount_pct_x100: int = 0) -> str:
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome da tabela de preços é obrigatório")
        pct = int(default_discount_pct_x100)
        if not 0 <= pct <= 10000:
            raise ValueError("desconto padrão deve estar entre 0 e 100%")
        if self.conn.execute("SELECT 1 FROM price_tables WHERE company_id=? AND name=?", (self._cid(), clean)).fetchone():
            raise ValueError("já existe tabela de preços com este nome")
        tid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO price_tables(id, company_id, name, description, default_discount_pct_x100, active)
                   VALUES(?,?,?,?,?,1)""",
                (tid, self._cid(), clean, str(description or "").strip(), pct),
            )
            self.db.audit("price_table", tid, "create", {"name": clean, "default_discount_pct_x100": pct})
        return tid

    @requires("sales:read")
    def list_tables(self, include_inactive: bool = False):
        sql = "SELECT * FROM price_tables WHERE company_id=?"
        args: list = [self._cid()]
        if not include_inactive:
            sql += " AND active=1"
        sql += " ORDER BY name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("sales:read")
    def get_table(self, table_id: str):
        row = self._table_row(table_id)
        if not row:
            return None
        data = dict(row)
        data["items"] = [
            dict(r) for r in self.conn.execute("SELECT * FROM price_table_items WHERE price_table_id=? ORDER BY rowid", (table_id,))
        ]
        return data

    @requires("sales:write")
    def update_table(self, table_id: str, **kw) -> None:
        allowed = {"name", "description", "default_discount_pct_x100", "active"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        row = self._table_row(table_id)
        if not row:
            raise ValueError("tabela de preços não encontrada")
        if "name" in kw:
            kw["name"] = str(kw["name"]).strip()
            if not kw["name"]:
                raise ValueError("nome da tabela de preços é obrigatório")
            if self.conn.execute(
                "SELECT 1 FROM price_tables WHERE company_id=? AND name=? AND id!=?", (self._cid(), kw["name"], table_id)
            ).fetchone():
                raise ValueError("já existe tabela de preços com este nome")
        if "description" in kw:
            kw["description"] = str(kw["description"] or "").strip()
        if "default_discount_pct_x100" in kw:
            kw["default_discount_pct_x100"] = int(kw["default_discount_pct_x100"])
            if not 0 <= kw["default_discount_pct_x100"] <= 10000:
                raise ValueError("desconto padrão deve estar entre 0 e 100%")
        if "active" in kw:
            kw["active"] = 1 if kw["active"] else 0
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(
                f"UPDATE price_tables SET {sets} WHERE id=? AND company_id=?",  # nosec B608
                (*kw.values(), table_id, self._cid()),
            )
            self.db.audit("price_table", table_id, "update", {"fields": list(kw)})

    @requires("sales:write")
    def set_item(self, table_id: str, product_id: str, price_cents: int, discount_pct_x100: int = 0) -> str:
        if not self._table_row(table_id):
            raise ValueError("tabela de preços não encontrada")
        if not self.conn.execute("SELECT 1 FROM products WHERE id=? AND company_id=?", (product_id, self._cid())).fetchone():
            raise ValueError("produto não encontrado")
        price = int(price_cents)
        pct = int(discount_pct_x100)
        if price < 0:
            raise ValueError("preço não pode ser negativo")
        if not 0 <= pct <= 10000:
            raise ValueError("desconto deve estar entre 0 e 100%")
        existing = self.conn.execute(
            "SELECT id FROM price_table_items WHERE price_table_id=? AND product_id=?", (table_id, product_id)
        ).fetchone()
        with self.conn:
            if existing:
                iid = existing["id"]
                self.conn.execute(
                    "UPDATE price_table_items SET price_cents=?, discount_pct_x100=? WHERE id=?",
                    (price, pct, iid),
                )
            else:
                iid = new_id()
                self.conn.execute(
                    """INSERT INTO price_table_items(id, price_table_id, product_id, price_cents, discount_pct_x100)
                       VALUES(?,?,?,?,?)""",
                    (iid, table_id, product_id, price, pct),
                )
            self.db.audit(
                "price_table_item",
                iid,
                "set",
                {"table_id": table_id, "product_id": product_id, "price_cents": price, "discount_pct_x100": pct},
            )
        return iid

    @requires("sales:write")
    def remove_item(self, table_id: str, product_id: str) -> None:
        if not self._table_row(table_id):
            raise ValueError("tabela de preços não encontrada")
        with self.conn:
            self.conn.execute("DELETE FROM price_table_items WHERE price_table_id=? AND product_id=?", (table_id, product_id))
            self.db.audit("price_table_item", f"{table_id}:{product_id}", "remove", {})

    @requires("sales:read")
    def resolve_price(self, product_id: str, price_table_id: str | None = None, qty_milli: int = 1000) -> dict:
        prod = self.conn.execute("SELECT * FROM products WHERE id=? AND company_id=?", (product_id, self._cid())).fetchone()
        if not prod:
            raise ValueError("produto não encontrado")
        qty = int(qty_milli)
        if qty <= 0:
            raise ValueError("quantidade deve ser > 0")
        unit = int(prod["price_cents"])
        pct = 0
        source = "product"
        if price_table_id:
            table = self._table_row(price_table_id)
            if not table or not table["active"]:
                raise ValueError("tabela de preços não encontrada ou inativa")
            item = self.conn.execute(
                "SELECT * FROM price_table_items WHERE price_table_id=? AND product_id=?", (price_table_id, product_id)
            ).fetchone()
            if item:
                unit = int(item["price_cents"])
                pct = int(item["discount_pct_x100"]) or int(table["default_discount_pct_x100"])
                source = "table_item"
            else:
                pct = int(table["default_discount_pct_x100"])
                source = "table_default"
        gross = _line_total(qty, unit, 0)
        discount = (gross * pct + 5000) // 10000
        return {
            "product_id": product_id,
            "price_table_id": price_table_id or "",
            "unit_price_cents": unit,
            "discount_pct_x100": pct,
            "gross_cents": gross,
            "discount_cents": discount,
            "line_total_cents": gross - discount,
            "source": source,
        }
