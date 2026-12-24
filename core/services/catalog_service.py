# SPDX-License-Identifier: MIT
"""Catálogo (produtos/serviços) e estoque — movimentos auditáveis, lotes e isolamento por empresa."""

from __future__ import annotations

from datetime import date

from core.domain.dates import validate_date_opt
from core.domain.security import requires
from core.repositories.database import Database, new_id


def ensure_default_warehouse(conn, company_id: str) -> str:
    """Retorna o depósito principal ativo da empresa (cria se ainda não existir)."""
    row = conn.execute(
        """SELECT id FROM warehouses WHERE company_id=? AND active=1
           ORDER BY CASE WHEN code='PRINCIPAL' THEN 0 ELSE 1 END, created_at, rowid LIMIT 1""",
        (company_id,),
    ).fetchone()
    if row:
        return row["id"]
    wid = new_id()
    conn.execute(
        "INSERT INTO warehouses(id, company_id, name, code) VALUES(?,?,?,?)",
        (wid, company_id, "Depósito Principal", "PRINCIPAL"),
    )
    return wid


class CatalogService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def _get_product_row(self, pid: str):
        return self.conn.execute("SELECT * FROM products WHERE id=? AND company_id=?", (pid, self._cid())).fetchone()

    @requires("catalog:write")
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
        if self.conn.execute("SELECT 1 FROM products WHERE company_id=? AND sku=?", (self._cid(), sku.strip())).fetchone():
            raise ValueError("já existe produto com este SKU nesta empresa")
        stock = 0 if kind == "service" else int(kw.get("stock_milli", 0))
        if stock < 0:
            raise ValueError("estoque inicial não pode ser negativo")
        min_stock = int(kw.get("min_stock_milli", 0))
        if min_stock < 0:
            raise ValueError("estoque mínimo não pode ser negativo")
        max_stock = int(kw.get("max_stock_milli", 0))
        if max_stock < 0:
            raise ValueError("estoque máximo não pode ser negativo")
        pid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO products(id,sku,name,kind,category_id,unit,price_cents,cost_cents,
                   stock_milli,min_stock_milli,description,max_stock_milli,location,barcode,company_id)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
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
                    max_stock,
                    str(kw.get("location", "")).strip(),
                    str(kw.get("barcode", "")).strip(),
                    self._cid(),
                ),
            )
            if kind == "product" and stock > 0:
                wid = ensure_default_warehouse(self.conn, self._cid())
                self.conn.execute(
                    "INSERT INTO warehouse_stock(warehouse_id, product_id, company_id, qty_milli) VALUES(?,?,?,?)",
                    (wid, pid, self._cid(), stock),
                )
            self.db.audit("product", pid, "create", {"sku": sku})
        return pid

    @requires("catalog:read")
    def get_product(self, pid: str):
        r = self._get_product_row(pid)
        return dict(r) if r else None

    @requires("catalog:read")
    def get_by_sku(self, sku: str):
        r = self.conn.execute("SELECT * FROM products WHERE sku=? AND company_id=?", (sku, self._cid())).fetchone()
        return dict(r) if r else None

    @requires("catalog:read")
    def get_by_barcode(self, barcode: str):
        clean = str(barcode).strip()
        if not clean:
            return None
        r = self.conn.execute(
            "SELECT * FROM products WHERE barcode=? AND active=1 AND company_id=? ORDER BY name LIMIT 1",
            (clean, self._cid()),
        ).fetchone()
        return dict(r) if r else None

    @requires("catalog:read")
    def list_products(self, kind: str | None = None, search: str = "", only_active: bool = True):
        sql = "SELECT * FROM products WHERE company_id=?"
        args: list = [self._cid()]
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

    @requires("catalog:write")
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
            "max_stock_milli",
            "description",
            "active",
            "location",
            "barcode",
        }
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        current = self._get_product_row(pid)
        if not current:
            raise ValueError("produto não encontrado")
        if "kind" in kw:
            if kw["kind"] not in ("product", "service"):
                raise ValueError("kind deve ser product ou service")
            if kw["kind"] == "service" and current["kind"] != "service" and current["stock_milli"] != 0:
                raise ValueError("zere o estoque antes de converter produto em serviço")
        for key in ("price_cents", "cost_cents", "min_stock_milli", "max_stock_milli"):
            if key in kw and int(kw[key]) < 0:
                raise ValueError(f"{key} não pode ser negativo")
        for key in ("name", "sku"):
            if key in kw:
                kw[key] = str(kw[key]).strip()
                if not kw[key]:
                    raise ValueError(f"{key} é obrigatório")
        for key in ("location", "barcode"):
            if key in kw:
                kw[key] = str(kw[key]).strip()
        if (
            "sku" in kw
            and self.conn.execute("SELECT 1 FROM products WHERE company_id=? AND sku=? AND id!=?", (self._cid(), kw["sku"], pid)).fetchone()
        ):
            raise ValueError("já existe produto com este SKU nesta empresa")
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(  # nosec B608 - whitelist
                f"UPDATE products SET {sets} WHERE id=? AND company_id=?",  # nosec B608
                (*kw.values(), pid, self._cid()),
            )

    def _warehouse_row(self, warehouse_id: str, cid: str, active_only: bool = False):
        row = self.conn.execute("SELECT id, active FROM warehouses WHERE id=? AND company_id=?", (warehouse_id, cid)).fetchone()
        if not row:
            raise ValueError("depósito não encontrado")
        if active_only and not row["active"]:
            raise ValueError("depósito inativo")
        return row

    def _add_warehouse_stock(self, product_id: str, warehouse_id: str, delta_qty: int, cid: str) -> None:
        self._warehouse_row(warehouse_id, cid)
        row = self.conn.execute(
            "SELECT qty_milli FROM warehouse_stock WHERE warehouse_id=? AND product_id=?",
            (warehouse_id, product_id),
        ).fetchone()
        new_qty = (int(row["qty_milli"]) if row else 0) + int(delta_qty)
        if new_qty < 0:
            raise ValueError("estoque insuficiente no depósito")
        if row:
            self.conn.execute(
                "UPDATE warehouse_stock SET qty_milli=? WHERE warehouse_id=? AND product_id=?",
                (new_qty, warehouse_id, product_id),
            )
        else:
            self.conn.execute(
                "INSERT INTO warehouse_stock(warehouse_id, product_id, company_id, qty_milli) VALUES(?,?,?,?)",
                (warehouse_id, product_id, cid, new_qty),
            )

    def _consume_warehouse_stock(self, product_id: str, qty: int, cid: str, warehouse_id: str | None = None) -> None:
        if warehouse_id:
            self._warehouse_row(warehouse_id, cid)
            row = self.conn.execute(
                "SELECT qty_milli FROM warehouse_stock WHERE warehouse_id=? AND product_id=? AND company_id=?",
                (warehouse_id, product_id, cid),
            ).fetchone()
            if not row or int(row["qty_milli"]) < qty:
                raise ValueError("estoque insuficiente no depósito")
            self.conn.execute(
                "UPDATE warehouse_stock SET qty_milli=qty_milli-? WHERE warehouse_id=? AND product_id=?",
                (qty, warehouse_id, product_id),
            )
            return
        rows = self.conn.execute(
            """SELECT ws.warehouse_id, ws.qty_milli FROM warehouse_stock ws
               JOIN warehouses w ON w.id=ws.warehouse_id
               WHERE ws.product_id=? AND ws.company_id=? AND ws.qty_milli > 0
               ORDER BY CASE WHEN w.code='PRINCIPAL' THEN 0 ELSE 1 END, w.created_at, w.rowid""",
            (product_id, cid),
        ).fetchall()
        available = sum(int(r["qty_milli"]) for r in rows)
        if available < qty:
            raise ValueError("estoque insuficiente")
        remaining = qty
        for r in rows:
            if remaining <= 0:
                break
            take = min(remaining, int(r["qty_milli"]))
            self.conn.execute(
                "UPDATE warehouse_stock SET qty_milli=qty_milli-? WHERE warehouse_id=? AND product_id=?",
                (take, r["warehouse_id"], product_id),
            )
            remaining -= take

    @requires("catalog:write")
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
        warehouse_id: str | None = None,
    ) -> str:
        """kind: in|out|adjust. 'adjust' define o saldo exato (qty_milli = novo saldo).

        Mantém o saldo por depósito (padrão: Depósito Principal) alinhado ao total
        do produto e atualiza o custo médio ponderado em entradas com custo > 0.
        """
        row = self._get_product_row(product_id)
        if not row:
            raise ValueError("produto não encontrado")
        prod = dict(row)
        if prod["kind"] == "service":
            raise ValueError("serviços não possuem estoque")
        if kind not in ("in", "out", "adjust"):
            raise ValueError("kind deve ser in, out ou adjust")
        mid = new_id()
        cid = self._cid()

        def _apply():
            old_stock = int(prod["stock_milli"])
            old_cost = int(prod["cost_cents"] or 0)
            new_cost = old_cost
            if kind == "adjust":
                qty_int = int(qty_milli)
                if qty_int < 0:
                    raise ValueError("estoque não pode ser negativo")
                delta = qty_int - old_stock
                new_stock = qty_int
                if delta > 0:
                    wid = warehouse_id or ensure_default_warehouse(self.conn, cid)
                    self._add_warehouse_stock(product_id, wid, delta, cid)
                elif delta < 0:
                    self._consume_warehouse_stock(product_id, -delta, cid, warehouse_id)
            elif kind == "in":
                if int(qty_milli) <= 0:
                    raise ValueError("quantidade deve ser > 0")
                qty_int = int(qty_milli)
                delta, new_stock = qty_int, old_stock + qty_int
                wid = warehouse_id or ensure_default_warehouse(self.conn, cid)
                self._add_warehouse_stock(product_id, wid, qty_int, cid)
                if int(unit_cost_cents) > 0:
                    new_cost = (old_stock * old_cost + qty_int * int(unit_cost_cents) + new_stock // 2) // new_stock
            else:
                if int(qty_milli) <= 0:
                    raise ValueError("quantidade deve ser > 0")
                qty_int = int(qty_milli)
                delta, new_stock = -qty_int, old_stock - qty_int
                if new_stock < 0:
                    raise ValueError("estoque insuficiente")
                self._consume_warehouse_stock(product_id, qty_int, cid, warehouse_id)
            self.conn.execute(
                """INSERT INTO stock_movements(id,product_id,kind,qty_milli,unit_cost_cents,ref_type,ref_id,notes,company_id)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (mid, product_id, kind, delta, unit_cost_cents, ref_type, ref_id, notes, cid),
            )
            self.conn.execute(
                "UPDATE products SET stock_milli=?, cost_cents=? WHERE id=? AND company_id=?",
                (new_stock, new_cost, product_id, cid),
            )
            self.db.audit("product", product_id, "stock_" + kind, {"qty_milli": delta, "cost_cents": int(new_cost)})

        if commit:
            with self.conn:
                _apply()
        else:
            _apply()
        return mid

    @requires("catalog:read")
    def movements(self, product_id: str):
        if not self._get_product_row(product_id):
            return []
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM stock_movements WHERE product_id=? AND company_id=? ORDER BY created_at, rowid",
                (product_id, self._cid()),
            )
        ]

    @requires("catalog:read")
    def low_stock(self):
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM products WHERE company_id=? AND kind='product' AND active=1 "
                "AND min_stock_milli > 0 AND stock_milli <= min_stock_milli ORDER BY name",
                (self._cid(),),
            )
        ]

    # -- inventário guiado ---------------------------------------------------------
    @requires("catalog:write")
    def inventory_count(self, counts_milli: dict[str, int], reason: str = "Inventário") -> list[dict]:
        for pid, counted in counts_milli.items():
            prod = self._get_product_row(pid)
            if not prod:
                raise ValueError(f"produto não encontrado: {pid}")
            if prod["kind"] == "service":
                raise ValueError(f"serviço não possui estoque: {prod['sku']}")
            if int(counted) < 0:
                raise ValueError("contagem não pode ser negativa")
        diffs = []
        with self.conn:
            for pid, counted in counts_milli.items():
                prod = dict(self._get_product_row(pid))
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

    # -- lotes, validade e localização ------------------------------------------
    @requires("catalog:write")
    def receive_lot(
        self,
        product_id: str,
        lot_code: str,
        qty_milli: int,
        expires_on: str = "",
        location: str = "",
        unit_cost_cents: int = 0,
    ) -> str:
        row = self._get_product_row(product_id)
        if not row:
            raise ValueError("produto não encontrado")
        prod = dict(row)
        if prod["kind"] != "product":
            raise ValueError("serviços não possuem lote/estoque")
        qty = int(qty_milli)
        if qty <= 0:
            raise ValueError("quantidade do lote deve ser > 0")
        if int(unit_cost_cents) < 0:
            raise ValueError("custo unitário não pode ser negativo")
        expires = validate_date_opt(expires_on, "validade")
        code = str(lot_code).strip()
        loc = str(location).strip()
        with self.conn:
            existing = None
            if code:
                existing = self.conn.execute(
                    """SELECT id, qty_milli FROM stock_lots
                       WHERE product_id=? AND lot_code=? AND expires_on=? AND location=? AND company_id=?""",
                    (product_id, code, expires, loc, self._cid()),
                ).fetchone()
            if existing:
                lid = existing["id"]
                self.conn.execute(
                    "UPDATE stock_lots SET qty_milli=qty_milli+?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                    (qty, lid, self._cid()),
                )
            else:
                lid = new_id()
                self.conn.execute(
                    "INSERT INTO stock_lots(id,product_id,lot_code,expires_on,location,qty_milli,company_id) VALUES(?,?,?,?,?,?,?)",
                    (lid, product_id, code, expires, loc, qty, self._cid()),
                )
            self.adjust_stock(
                product_id,
                "in",
                qty,
                int(unit_cost_cents),
                "lot",
                lid,
                notes=f"Entrada de lote {code}".strip(),
                commit=False,
            )
            self.db.audit("stock_lot", lid, "receive", {"product_id": product_id, "qty_milli": qty, "expires_on": expires})
        return lid

    @requires("catalog:write")
    def consume_lot(self, lot_id: str, qty_milli: int, notes: str = "") -> None:
        lot = self.conn.execute("SELECT * FROM stock_lots WHERE id=? AND company_id=?", (lot_id, self._cid())).fetchone()
        if not lot:
            raise ValueError("lote não encontrado")
        qty = int(qty_milli)
        if qty <= 0:
            raise ValueError("quantidade deve ser > 0")
        if qty > lot["qty_milli"]:
            raise ValueError("quantidade maior que o saldo do lote")
        with self.conn:
            self.adjust_stock(
                lot["product_id"],
                "out",
                qty,
                ref_type="lot",
                ref_id=lot_id,
                notes=notes or f"Saída do lote {lot['lot_code']}".strip(),
                commit=False,
            )
            self.conn.execute(
                "UPDATE stock_lots SET qty_milli=qty_milli-?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (qty, lot_id, self._cid()),
            )
            self.db.audit("stock_lot", lot_id, "consume", {"qty_milli": qty})

    @requires("catalog:read")
    def list_lots(self, product_id: str | None = None, only_available: bool = False):
        sql = """SELECT l.*, p.name AS product_name, p.sku AS sku
                 FROM stock_lots l JOIN products p ON p.id=l.product_id WHERE l.company_id=?"""
        args: list = [self._cid()]
        if product_id:
            sql += " AND l.product_id=?"
            args.append(product_id)
        if only_available:
            sql += " AND l.qty_milli > 0"
        sql += " ORDER BY CASE WHEN l.expires_on='' THEN 1 ELSE 0 END, l.expires_on, l.created_at"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("catalog:read")
    def expiring_lots(self, today: str, within_days: int = 30):
        today = validate_date_opt(today, "data de referência")
        if not today:
            raise ValueError("data de referência é obrigatória")
        days = int(within_days)
        if days < 0:
            raise ValueError("janela de dias não pode ser negativa")
        rows = self.conn.execute(
            """SELECT l.*, p.name AS product_name, p.sku AS sku
               FROM stock_lots l JOIN products p ON p.id=l.product_id
               WHERE l.company_id=? AND l.qty_milli > 0 AND l.expires_on != ''
                 AND l.expires_on <= date(?, '+' || ? || ' days')
               ORDER BY l.expires_on, p.name""",
            (self._cid(), today, days),
        ).fetchall()
        ref = date.fromisoformat(today)
        out = []
        for r in rows:
            d = dict(r)
            d["days_to_expire"] = (date.fromisoformat(d["expires_on"]) - ref).days
            d["expired"] = d["days_to_expire"] < 0
            out.append(d)
        return out

    @requires("catalog:read")
    def overstock(self):
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM products WHERE company_id=? AND kind='product' AND active=1 "
                "AND max_stock_milli > 0 AND stock_milli > max_stock_milli ORDER BY name",
                (self._cid(),),
            )
        ]

    @requires("catalog:read")
    def stock_valuation_cents(self) -> int:
        total = 0
        for r in self.conn.execute(
            "SELECT stock_milli, cost_cents FROM products WHERE company_id=? AND kind='product' AND stock_milli > 0",
            (self._cid(),),
        ):
            total += (int(r["stock_milli"]) * int(r["cost_cents"]) + 500) // 1000
        return total

    # -- depósitos e transferências internas -------------------------------------
    @requires("catalog:write")
    def create_warehouse(self, name: str, code: str = "", address: str = "", active: int = 1) -> str:
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome do depósito é obrigatório")
        clean_code = str(code or "").strip()
        cid = self._cid()
        if self.conn.execute("SELECT 1 FROM warehouses WHERE company_id=? AND name=?", (cid, clean)).fetchone():
            raise ValueError("já existe depósito com este nome")
        if clean_code and self.conn.execute("SELECT 1 FROM warehouses WHERE company_id=? AND code=?", (cid, clean_code)).fetchone():
            raise ValueError("já existe depósito com este código")
        wid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO warehouses(id,company_id,name,code,address,active) VALUES(?,?,?,?,?,?)",
                (wid, cid, clean, clean_code, str(address or "").strip(), 1 if active else 0),
            )
            self.db.audit("warehouse", wid, "create", {"name": clean, "code": clean_code})
        return wid

    @requires("catalog:read")
    def list_warehouses(self, include_inactive: bool = False):
        sql = "SELECT * FROM warehouses WHERE company_id=?"
        args: list = [self._cid()]
        if not include_inactive:
            sql += " AND active=1"
        sql += " ORDER BY CASE WHEN code='PRINCIPAL' THEN 0 ELSE 1 END, name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("catalog:read")
    def get_warehouse(self, warehouse_id: str):
        r = self.conn.execute("SELECT * FROM warehouses WHERE id=? AND company_id=?", (warehouse_id, self._cid())).fetchone()
        return dict(r) if r else None

    @requires("catalog:write")
    def update_warehouse(self, warehouse_id: str, **kw) -> None:
        allowed = {"name", "code", "address", "active"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        current = self.get_warehouse(warehouse_id)
        if not current:
            raise ValueError("depósito não encontrado")
        cid = self._cid()
        if "name" in kw:
            kw["name"] = str(kw["name"]).strip()
            if not kw["name"]:
                raise ValueError("nome do depósito é obrigatório")
            if self.conn.execute(
                "SELECT 1 FROM warehouses WHERE company_id=? AND name=? AND id!=?", (cid, kw["name"], warehouse_id)
            ).fetchone():
                raise ValueError("já existe depósito com este nome")
        if "code" in kw:
            kw["code"] = str(kw["code"] or "").strip()
            if (
                kw["code"]
                and self.conn.execute(
                    "SELECT 1 FROM warehouses WHERE company_id=? AND code=? AND id!=?", (cid, kw["code"], warehouse_id)
                ).fetchone()
            ):
                raise ValueError("já existe depósito com este código")
        if "address" in kw:
            kw["address"] = str(kw["address"] or "").strip()
        if "active" in kw:
            kw["active"] = 1 if kw["active"] else 0
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(
                f"UPDATE warehouses SET {sets} WHERE id=? AND company_id=?",  # nosec B608
                (*kw.values(), warehouse_id, cid),
            )
            self.db.audit("warehouse", warehouse_id, "update", {"fields": list(kw)})

    @requires("catalog:read")
    def warehouse_stock(self, product_id: str | None = None, warehouse_id: str | None = None, only_available: bool = True):
        sql = """SELECT ws.warehouse_id, w.name AS warehouse_name, ws.product_id, p.sku, p.name AS product_name,
                        ws.qty_milli
                 FROM warehouse_stock ws
                 JOIN warehouses w ON w.id=ws.warehouse_id
                 JOIN products p ON p.id=ws.product_id
                 WHERE ws.company_id=?"""
        args: list = [self._cid()]
        if only_available:
            sql += " AND ws.qty_milli > 0"
        if product_id:
            sql += " AND ws.product_id=?"
            args.append(product_id)
        if warehouse_id:
            sql += " AND ws.warehouse_id=?"
            args.append(warehouse_id)
        sql += " ORDER BY w.name, p.name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("catalog:write")
    def transfer_stock(self, product_id: str, from_warehouse_id: str, to_warehouse_id: str, qty_milli: int, notes: str = "") -> str:
        row = self._get_product_row(product_id)
        if not row:
            raise ValueError("produto não encontrado")
        if row["kind"] != "product":
            raise ValueError("serviços não possuem estoque")
        qty = int(qty_milli)
        if qty <= 0:
            raise ValueError("quantidade deve ser > 0")
        if from_warehouse_id == to_warehouse_id:
            raise ValueError("depósitos de origem e destino devem ser diferentes")
        cid = self._cid()
        self._warehouse_row(from_warehouse_id, cid)
        self._warehouse_row(to_warehouse_id, cid)
        src = self.conn.execute(
            "SELECT qty_milli FROM warehouse_stock WHERE warehouse_id=? AND product_id=? AND company_id=?",
            (from_warehouse_id, product_id, cid),
        ).fetchone()
        if not src or int(src["qty_milli"]) < qty:
            raise ValueError("estoque insuficiente no depósito de origem")
        tid = new_id()
        with self.conn:
            self.conn.execute(
                "UPDATE warehouse_stock SET qty_milli=qty_milli-? WHERE warehouse_id=? AND product_id=?",
                (qty, from_warehouse_id, product_id),
            )
            self.conn.execute(
                """INSERT INTO warehouse_stock(warehouse_id, product_id, company_id, qty_milli) VALUES(?,?,?,?)
                   ON CONFLICT(warehouse_id, product_id) DO UPDATE SET qty_milli=qty_milli+excluded.qty_milli""",
                (to_warehouse_id, product_id, cid, qty),
            )
            self.conn.execute(
                """INSERT INTO stock_transfers(id,company_id,product_id,from_warehouse_id,to_warehouse_id,qty_milli,notes)
                   VALUES(?,?,?,?,?,?,?)""",
                (tid, cid, product_id, from_warehouse_id, to_warehouse_id, qty, notes),
            )
            self.db.audit(
                "stock_transfer",
                tid,
                "create",
                {"product_id": product_id, "from": from_warehouse_id, "to": to_warehouse_id, "qty_milli": qty},
            )
        return tid

    @requires("catalog:read")
    def list_transfers(self, product_id: str | None = None, limit: int = 100):
        sql = """SELECT t.*, p.name AS product_name, p.sku AS sku,
                        wf.name AS from_warehouse_name, wt.name AS to_warehouse_name
                 FROM stock_transfers t
                 JOIN products p ON p.id=t.product_id
                 JOIN warehouses wf ON wf.id=t.from_warehouse_id
                 JOIN warehouses wt ON wt.id=t.to_warehouse_id
                 WHERE t.company_id=?"""
        args: list = [self._cid()]
        if product_id:
            sql += " AND t.product_id=?"
            args.append(product_id)
        sql += " ORDER BY t.created_at DESC, t.rowid DESC LIMIT ?"
        args.append(max(1, min(int(limit), 1000)))
        return [dict(r) for r in self.conn.execute(sql, args)]
