# SPDX-License-Identifier: MIT
"""Catálogo (produtos/serviços) e estoque — movimentos auditáveis."""

from __future__ import annotations

from core.repositories.database import Database, new_id


class CatalogService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def create_product(
        self,
        sku: str,
        name: str,
        kind: str = "product",
        price_cents: int = 0,
        cost_cents: int = 0,
        unit: str = "un",
        **kw,
    ) -> str:
        if kind not in ("product", "service"):
            raise ValueError("kind deve ser product ou service")
        if price_cents < 0 or cost_cents < 0:
            raise ValueError("preço/custo não podem ser negativos")
        if not sku.strip() or not name.strip():
            raise ValueError("SKU e nome são obrigatórios")
        stock = 0 if kind == "service" else int(kw.get("stock_milli", 0))
        if stock < 0:
            raise ValueError("estoque inicial não pode ser negativo")
        min_stock = int(kw.get("min_stock_milli", 0))
        if min_stock < 0:
            raise ValueError("estoque mínimo não pode ser negativo")
        pid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO products(id,sku,name,kind,category_id,unit,price_cents,cost_cents,
                   stock_milli,min_stock_milli,description) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    pid,
                    sku.strip(),
                    name.strip(),
                    kind,
                    kw.get("category_id"),
                    unit,
                    price_cents,
                    cost_cents,
                    stock,
                    min_stock,
                    kw.get("description", ""),
                ),
            )
            self.db.audit("product", pid, "create", {"sku": sku})
        return pid

    def get_product(self, pid: str):
        r = self.conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        return dict(r) if r else None

    def get_by_sku(self, sku: str):
        r = self.conn.execute("SELECT * FROM products WHERE sku=?", (sku,)).fetchone()
        return dict(r) if r else None

    def list_products(self, kind: str | None = None, search: str = "", only_active: bool = True):
        sql = "SELECT * FROM products WHERE 1=1"
        args = []
        if only_active:
            sql += " AND active=1"
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        if search:
            sql += " AND (name LIKE ? OR sku LIKE ?)"
            args += [f"%{search}%"] * 2
        sql += " ORDER BY name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def update_product(self, pid: str, **kw) -> None:
        allowed = {
            "name",
            "sku",
            "kind",
            "unit",
            "price_cents",
            "cost_cents",
            "category_id",
            "min_stock_milli",
            "description",
            "active",
        }
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        current = self.get_product(pid)
        if not current:
            raise ValueError("produto não encontrado")
        if "kind" in kw:
            if kw["kind"] not in ("product", "service"):
                raise ValueError("kind deve ser product ou service")
            if kw["kind"] == "service" and current["kind"] != "service" and current["stock_milli"] != 0:
                raise ValueError("zere o estoque antes de converter produto em serviço")
        for key in ("price_cents", "cost_cents", "min_stock_milli"):
            if key in kw and int(kw[key]) < 0:
                raise ValueError(f"{key} não pode ser negativo")
        for key in ("name", "sku"):
            if key in kw:
                kw[key] = str(kw[key]).strip()
                if not kw[key]:
                    raise ValueError(f"{key} é obrigatório")
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(
                f"UPDATE products SET {sets} WHERE id=?",  # nosec B608
                (*kw.values(), pid),
            )

    def adjust_stock(
        self,
        product_id: str,
        kind: str,
        qty_milli: int,
        unit_cost_cents: int = 0,
        ref_type: str = "",
        ref_id: str = "",
        notes: str = "",
        commit: bool = True,
    ) -> str:
        """kind: in|out|adjust. 'adjust' define o saldo exato (qty_milli = novo saldo).

        commit=False para compor uma transação do chamador (venda/compra/inventário):
        o commit interno não pode confirmar parte de uma operação maior.
        """
        prod = self.get_product(product_id)
        if not prod:
            raise ValueError("produto não encontrado")
        if prod["kind"] == "service":
            raise ValueError("serviços não possuem estoque")
        if kind not in ("in", "out", "adjust"):
            raise ValueError("kind deve ser in, out ou adjust")
        mid = new_id()

        def _apply():
            if kind == "adjust":
                delta = qty_milli - prod["stock_milli"]
                new_stock = qty_milli
                if new_stock < 0:
                    raise ValueError("estoque não pode ser negativo")
            elif kind == "in":
                if qty_milli <= 0:
                    raise ValueError("quantidade deve ser > 0")
                delta, new_stock = qty_milli, prod["stock_milli"] + qty_milli
            else:
                if qty_milli <= 0:
                    raise ValueError("quantidade deve ser > 0")
                delta, new_stock = -qty_milli, prod["stock_milli"] - qty_milli
                if new_stock < 0:
                    raise ValueError("estoque insuficiente")
            self.conn.execute(
                "INSERT INTO stock_movements(id,product_id,kind,qty_milli,unit_cost_cents,ref_type,ref_id,notes) VALUES(?,?,?,?,?,?,?,?)",
                (mid, product_id, kind, delta, unit_cost_cents, ref_type, ref_id, notes),
            )
            self.conn.execute("UPDATE products SET stock_milli=? WHERE id=?", (new_stock, product_id))
            self.db.audit("product", product_id, "stock_" + kind, {"qty_milli": delta})

        if commit:
            with self.conn:
                _apply()
        else:
            _apply()
        return mid

    def movements(self, product_id: str):
        return [
            dict(r) for r in self.conn.execute("SELECT * FROM stock_movements WHERE product_id=? ORDER BY created_at, rowid", (product_id,))
        ]

    def low_stock(self):
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM products WHERE kind='product' AND active=1 "
                "AND min_stock_milli > 0 AND stock_milli <= min_stock_milli ORDER BY name"
            )
        ]

    # -- inventário guiado ---------------------------------------------------------
    def inventory_count(self, counts_milli: dict[str, int], reason: str = "Inventário") -> list[dict]:
        """Aplica a contagem física (saldo exato) aos produtos informados, numa transação.

        Retorna as diferenças {sku, name, expected_milli, counted_milli, diff_milli}.
        Produtos não informados não são alterados; serviço é rejeitado pela validação de adjust.
        """
        # pré-valida tudo antes de mutar (a transação externa não deve meio-aplicar)
        for pid, counted in counts_milli.items():
            prod = self.get_product(pid)
            if not prod:
                raise ValueError(f"produto não encontrado: {pid}")
            if prod["kind"] == "service":
                raise ValueError(f"serviço não possui estoque: {prod['sku']}")
            if int(counted) < 0:
                raise ValueError("contagem não pode ser negativa")
        diffs = []
        with self.conn:
            for pid, counted in counts_milli.items():
                prod = self.get_product(pid)
                expected = prod["stock_milli"]
                if counted != expected:
                    self.adjust_stock(pid, "adjust", int(counted), notes=reason, commit=False)
                diffs.append(
                    {
                        "sku": prod["sku"],
                        "name": prod["name"],
                        "expected_milli": expected,
                        "counted_milli": int(counted),
                        "diff_milli": int(counted) - expected,
                    }
                )
            self.db.audit("product", "inventory", "count", {"items": len(diffs), "reason": reason})
        return diffs
