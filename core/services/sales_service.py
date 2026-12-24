# SPDX-License-Identifier: MIT
"""Vendas, orçamentos, pedidos, ordens de serviço, compras e metas — integrados.

Confirmar uma VENDA baixa estoque (produtos) e gera UM recebível.
Confirmar uma COMPRA entra estoque e gera UM pagável. Idempotente.
Todas as operações são isoladas pela empresa ativa e protegidas por permissão.
"""

from __future__ import annotations

from datetime import date

from core.domain.dates import validate_date_opt, validate_period
from core.domain.security import requires
from core.repositories.database import Database, new_id
from core.services.catalog_service import CatalogService

PREFIX = {"quote": "ORC", "order": "PED", "service_order": "OS", "sale": "SAL"}


def _line_total(qty_milli: int, unit_cents: int, discount_cents: int = 0) -> int:
    # qty em milésimos: total = qty_milli * unit / 1000 (arredondamento half-up)
    gross = (qty_milli * unit_cents + 500) // 1000
    return max(gross - discount_cents, 0)


class SalesService:
    def __init__(self, db: Database, catalog: CatalogService, finance=None):
        self.db = db
        self.conn = db.conn
        self.catalog = catalog
        self.finance = finance  # FinanceService injetado (evita import circular)

    def _cid(self) -> str:
        return self.db.company_id()

    def _party_belongs(self, party_id: str | None) -> bool:
        if not party_id:
            return True
        return self.conn.execute("SELECT 1 FROM parties WHERE id=? AND company_id=?", (party_id, self._cid())).fetchone() is not None

    def _get_sale(self, sid: str):
        r = self.conn.execute("SELECT * FROM sales WHERE id=? AND company_id=?", (sid, self._cid())).fetchone()
        if not r:
            return None
        d = dict(r)
        d["items"] = [dict(x) for x in self.conn.execute("SELECT * FROM sale_items WHERE sale_id=?", (sid,))]
        return d

    def _get_purchase(self, pid: str):
        r = self.conn.execute("SELECT * FROM purchases WHERE id=? AND company_id=?", (pid, self._cid())).fetchone()
        if not r:
            return None
        d = dict(r)
        d["items"] = [dict(x) for x in self.conn.execute("SELECT * FROM purchase_items WHERE purchase_id=?", (pid,))]
        return d

    @requires("sales:write")
    def create_sale(
        self,
        kind: str,
        party_id: str | None,
        items: list[dict],
        discount_cents: int = 0,
        competence_date: str = "",
        notes: str = "",
        seller_party_id: str | None = None,
        commission_pct_x100: int = 0,
        opportunity_id: str | None = None,
        price_table_id: str | None = None,
    ) -> str:
        if kind not in PREFIX:
            raise ValueError(f"kind inválido: {kind}")
        if not items:
            raise ValueError("venda/orçamento precisa de ao menos um item")
        if not self._party_belongs(party_id):
            raise ValueError("parte não encontrada")
        if seller_party_id and not self._party_belongs(seller_party_id):
            raise ValueError("vendedor não encontrado")
        if (
            opportunity_id
            and not self.conn.execute("SELECT 1 FROM opportunities WHERE id=? AND company_id=?", (opportunity_id, self._cid())).fetchone()
        ):
            raise ValueError("oportunidade não encontrada")
        table = None
        if price_table_id:
            table = self.conn.execute(
                "SELECT * FROM price_tables WHERE id=? AND company_id=? AND active=1", (price_table_id, self._cid())
            ).fetchone()
            if not table:
                raise ValueError("tabela de preços não encontrada ou inativa")
        competence_date = validate_date_opt(competence_date, "competência")
        sid = new_id()
        total_items = 0
        prepared = []
        for it in items:
            qty = int(it.get("qty_milli", 1000))
            raw_unit = it.get("unit_price_cents")
            unit = int(raw_unit) if raw_unit is not None else 0
            disc = int(it.get("discount_cents", 0))
            if qty <= 0 or unit < 0 or disc < 0:
                raise ValueError("item inválido (quantidade/preço/desconto)")
            prod = self.catalog.get_product(it["product_id"]) if it.get("product_id") else None
            desc = it.get("description") or (prod["name"] if prod else "")
            if prod and raw_unit is None:
                unit = prod["price_cents"]
                if table is not None:
                    titem = self.conn.execute(
                        "SELECT * FROM price_table_items WHERE price_table_id=? AND product_id=?",
                        (price_table_id, prod["id"]),
                    ).fetchone()
                    if titem:
                        unit = int(titem["price_cents"])
                        pct = int(titem["discount_pct_x100"]) or int(table["default_discount_pct_x100"])
                    else:
                        pct = int(table["default_discount_pct_x100"])
                    if "discount_cents" not in it and pct > 0:
                        gross = _line_total(qty, unit, 0)
                        disc = (gross * pct + 5000) // 10000
            lt = _line_total(qty, unit, disc)
            total_items += lt
            prepared.append((it.get("product_id"), desc, qty, unit, disc, lt))
        if not 0 <= discount_cents <= total_items:
            raise ValueError("desconto deve estar entre 0 e o total dos itens")
        total = total_items - discount_cents
        with self.conn:
            number = self.db.next_number(PREFIX[kind], "sales")
            if commission_pct_x100 < 0:
                raise ValueError("comissão não pode ser negativa")
            self.conn.execute(
                "INSERT INTO sales(id,number,kind,party_id,status,competence_date,discount_cents,total_cents,notes,"
                "seller_party_id,commission_pct_x100,company_id,opportunity_id,price_table_id) "
                "VALUES(?,?,?,?, 'draft', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    sid,
                    number,
                    kind,
                    party_id,
                    competence_date,
                    discount_cents,
                    total,
                    notes,
                    seller_party_id,
                    commission_pct_x100,
                    self._cid(),
                    opportunity_id,
                    price_table_id or "",
                ),
            )
            for pid, desc, qty, unit, disc, lt in prepared:
                self.conn.execute(
                    "INSERT INTO sale_items(id,sale_id,product_id,description,qty_milli,unit_price_cents,discount_cents,line_total_cents) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (new_id(), sid, pid, desc, qty, unit, disc, lt),
                )
            self.db.audit("sale", sid, "create", {"kind": kind, "number": number})
        return sid

    @requires("sales:read")
    def get_sale(self, sid: str):
        return self._get_sale(sid)

    @requires("sales:read")
    def list_sales(self, kind: str | None = None, status: str | None = None):
        sql = "SELECT s.*, p.name party_name FROM sales s LEFT JOIN parties p ON p.id=s.party_id WHERE s.company_id=?"
        args: list = [self._cid()]
        if kind:
            sql += " AND s.kind=?"
            args.append(kind)
        if status:
            sql += " AND s.status=?"
            args.append(status)
        sql += " ORDER BY s.created_at DESC, s.number"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("sales:write")
    def confirm_sale(self, sid: str, due_date: str = "", account_id: str | None = None) -> str | None:
        """Baixa estoque e gera recebível (somente kind=sale). Retorna entry id ou None."""
        sale = self._get_sale(sid)
        if not sale:
            raise ValueError("venda não encontrada")
        due_date = validate_date_opt(due_date, "vencimento")
        if sale["status"] == "cancelled":
            raise ValueError("venda cancelada não pode ser confirmada")
        if sale["status"] in ("confirmed", "paid"):
            return None  # idempotente
        checked: dict[str, int] = {}
        for it in sale["items"]:
            pid = it.get("product_id")
            if pid:
                prod = self.catalog.get_product(pid)
                if prod and prod["kind"] == "product":
                    checked[pid] = checked.get(pid, prod["stock_milli"])
                    if checked[pid] < it["qty_milli"]:
                        raise ValueError(f"estoque insuficiente para {prod['name']}")
                    checked[pid] -= it["qty_milli"]
        if sale["kind"] == "sale" and self.finance is not None:
            if self.conn.execute("SELECT 1 FROM financial_entries WHERE sale_id=? AND company_id=?", (sid, self._cid())).fetchone():
                raise ValueError("já existe conta a receber para esta venda")
        entry_id = None
        with self.conn:
            for it in sale["items"]:
                pid = it.get("product_id")
                if pid:
                    prod = self.catalog.get_product(pid)
                    if prod and prod["kind"] == "product":
                        self.catalog.adjust_stock(pid, "out", it["qty_milli"], prod["cost_cents"], "sale", sid, commit=False)
            self.conn.execute("UPDATE sales SET status='confirmed' WHERE id=? AND company_id=?", (sid, self._cid()))
            if sale["kind"] == "sale" and sale["total_cents"] > 0 and self.finance is not None:
                entry_id = self.finance._create_entry_tx(
                    "receivable",
                    sale["total_cents"],
                    party_id=sale.get("party_id"),
                    description=f"Venda {sale['number']}",
                    due_date=due_date,
                    competence_date=sale.get("competence_date") or "",
                    account_id=account_id,
                    sale_id=sid,
                )
            self.db.audit("sale", sid, "confirm", {"entry": entry_id})
        return entry_id

    @requires("sales:write")
    def cancel_sale(self, sid: str) -> None:
        """Cancela preservando histórico: devolve estoque e cancela o recebível sem baixas."""
        sale = self._get_sale(sid)
        if not sale:
            raise ValueError("venda não encontrada")
        if sale["status"] == "cancelled":
            return  # idempotente
        if sale["status"] == "paid":
            raise ValueError("venda paga não pode ser cancelada; estorne os recebimentos antes")
        entry = self.conn.execute("SELECT * FROM financial_entries WHERE sale_id=? AND company_id=?", (sid, self._cid())).fetchone()
        if entry and entry["paid_cents"] > 0:
            raise ValueError("venda com recebimentos não pode ser cancelada; estorne as baixas antes")
        with self.conn:
            if sale["status"] == "confirmed":
                for it in sale["items"]:
                    pid = it.get("product_id")
                    if not pid:
                        continue
                    prod = self.catalog.get_product(pid)
                    if prod and prod["kind"] == "product":
                        self.catalog.adjust_stock(
                            pid,
                            "in",
                            it["qty_milli"],
                            prod["cost_cents"],
                            "sale_cancel",
                            sid,
                            notes="Estorno por cancelamento",
                            commit=False,
                        )
            if entry:
                self.conn.execute(
                    "UPDATE financial_entries SET status='cancelled', notes=notes||?, updated_at=CURRENT_TIMESTAMP "
                    "WHERE id=? AND company_id=?",
                    (" [cancelada: venda cancelada]", entry["id"], self._cid()),
                )
            self.conn.execute("UPDATE sales SET status='cancelled' WHERE id=? AND company_id=?", (sid, self._cid()))
            self.db.audit("sale", sid, "cancel", {"entry_cancelled": bool(entry)})

    # -- compras ------------------------------------------------------------------
    @requires("purchases:write")
    def create_purchase(
        self,
        supplier_party_id,
        items: list[dict],
        discount_cents: int = 0,
        competence_date: str = "",
        notes: str = "",
    ) -> str:
        if not items:
            raise ValueError("compra precisa de ao menos um item")
        if not self._party_belongs(supplier_party_id):
            raise ValueError("fornecedor não encontrado")
        competence_date = validate_date_opt(competence_date, "competência")
        pid = new_id()
        total = 0
        prepared = []
        for it in items:
            qty = int(it.get("qty_milli", 1000))
            unit = int(it.get("unit_cost_cents", 0))
            if qty <= 0 or unit < 0:
                raise ValueError("item inválido")
            lt = _line_total(qty, unit, 0)
            total += lt
            prod = self.catalog.get_product(it["product_id"]) if it.get("product_id") else None
            prepared.append((it.get("product_id"), it.get("description") or (prod["name"] if prod else ""), qty, unit, lt))
        if not 0 <= discount_cents <= total:
            raise ValueError("desconto deve estar entre 0 e o total dos itens")
        total = total - discount_cents
        with self.conn:
            number = self.db.next_number("COM", "purchases")
            self.conn.execute(
                "INSERT INTO purchases(id,number,supplier_party_id,status,competence_date,discount_cents,total_cents,notes,company_id) "
                "VALUES(?,?,?,'draft',?,?,?,?,?)",
                (pid, number, supplier_party_id, competence_date, discount_cents, total, notes, self._cid()),
            )
            for prod_id, desc, qty, unit, lt in prepared:
                self.conn.execute(
                    "INSERT INTO purchase_items(id,purchase_id,product_id,description,qty_milli,unit_cost_cents,line_total_cents) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (new_id(), pid, prod_id, desc, qty, unit, lt),
                )
            self.db.audit("purchase", pid, "create", {"number": number})
        return pid

    @requires("purchases:read")
    def list_purchases(self, status: str | None = None):
        sql = "SELECT pu.*, p.name supplier_name FROM purchases pu LEFT JOIN parties p ON p.id=pu.supplier_party_id WHERE pu.company_id=?"
        args: list = [self._cid()]
        if status:
            sql += " AND pu.status=?"
            args.append(status)
        sql += " ORDER BY pu.created_at DESC, pu.number"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("purchases:read")
    def get_purchase(self, pid: str):
        return self._get_purchase(pid)

    @requires("purchases:write")
    def confirm_purchase(self, pid: str, due_date: str = "", account_id: str | None = None) -> str | None:
        pur = self._get_purchase(pid)
        if not pur:
            raise ValueError("compra não encontrada")
        due_date = validate_date_opt(due_date, "vencimento")
        if pur["status"] == "confirmed":
            return None
        if pur["status"] == "cancelled":
            raise ValueError("compra cancelada")
        if self.conn.execute("SELECT 1 FROM goods_receipts WHERE purchase_id=? LIMIT 1", (pid,)).fetchone():
            raise ValueError("compra possui recebimentos parciais; conclua pelo fluxo de recebimento")
        entry_id = None
        with self.conn:
            for it in pur["items"]:
                prod_id = it.get("product_id")
                if prod_id:
                    prod = self.catalog.get_product(prod_id)
                    if prod and prod["kind"] == "product":
                        self.catalog.adjust_stock(prod_id, "in", it["qty_milli"], it["unit_cost_cents"], "purchase", pid, commit=False)
            self.conn.execute("UPDATE purchases SET status='confirmed' WHERE id=? AND company_id=?", (pid, self._cid()))
            if pur["total_cents"] > 0 and self.finance is not None:
                entry_id = self.finance._create_entry_tx(
                    "payable",
                    pur["total_cents"],
                    party_id=pur.get("supplier_party_id"),
                    description=f"Compra {pur['number']}",
                    due_date=due_date,
                    competence_date=pur.get("competence_date") or "",
                    account_id=account_id,
                    purchase_id=pid,
                )
            self.db.audit("purchase", pid, "confirm", {"entry": entry_id})
        return entry_id

    @requires("purchases:write")
    def cancel_purchase(self, pid: str) -> None:
        """Cancela compra preservando histórico: estorna estoque e cancela o pagável sem baixas."""
        pur = self._get_purchase(pid)
        if not pur:
            raise ValueError("compra não encontrada")
        if pur["status"] == "cancelled":
            return  # idempotente
        if self.conn.execute("SELECT 1 FROM goods_receipts WHERE purchase_id=? LIMIT 1", (pid,)).fetchone():
            raise ValueError("compra com recebimentos não pode ser cancelada; preserve o histórico de recebimento")
        entry = self.conn.execute("SELECT * FROM financial_entries WHERE purchase_id=? AND company_id=?", (pid, self._cid())).fetchone()
        if entry and entry["paid_cents"] > 0:
            raise ValueError("compra com pagamentos não pode ser cancelada; estorne as baixas antes")
        needed: dict[str, int] = {}
        if pur["status"] == "confirmed":
            for it in pur["items"]:
                prod_id = it.get("product_id")
                if prod_id:
                    prod = self.catalog.get_product(prod_id)
                    if prod and prod["kind"] == "product":
                        needed[prod_id] = needed.get(prod_id, 0) + it["qty_milli"]
            for prod_id, qty in needed.items():
                prod = self.catalog.get_product(prod_id)
                if prod["stock_milli"] < qty:
                    raise ValueError(f"estoque insuficiente para estornar a compra de {prod['name']}")
        with self.conn:
            if pur["status"] == "confirmed":
                for it in pur["items"]:
                    prod_id = it.get("product_id")
                    if prod_id:
                        prod = self.catalog.get_product(prod_id)
                        if prod and prod["kind"] == "product":
                            self.catalog.adjust_stock(
                                prod_id,
                                "out",
                                it["qty_milli"],
                                prod["cost_cents"],
                                "purchase_cancel",
                                pid,
                                notes="Estorno por cancelamento",
                                commit=False,
                            )
            if entry:
                self.conn.execute(
                    "UPDATE financial_entries SET status='cancelled', notes=notes||?, updated_at=CURRENT_TIMESTAMP "
                    "WHERE id=? AND company_id=?",
                    (" [cancelada: compra cancelada]", entry["id"], self._cid()),
                )
            self.conn.execute("UPDATE purchases SET status='cancelled' WHERE id=? AND company_id=?", (pid, self._cid()))
            self.db.audit("purchase", pid, "cancel", {"entry_cancelled": bool(entry)})

    # -- comissão por vendedor ---------------------------------------------------
    @requires("sales:read")
    def commission_cents_for_sale(self, sale_id: str) -> int:
        """Comissão (centavos) se a venda estiver confirmada/paga; 0 caso contrário."""
        from decimal import ROUND_HALF_UP, Decimal

        sale = self._get_sale(sale_id)
        if not sale or sale["kind"] != "sale" or sale["status"] not in ("confirmed", "paid"):
            return 0
        pct = int(sale.get("commission_pct_x100") or 0)
        if pct <= 0:
            return 0
        return int((Decimal(sale["total_cents"]) * Decimal(pct) / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    @requires("sales:read")
    def commission_total_cents(self, seller_party_id: str | None = None) -> int:
        sql = "SELECT id FROM sales WHERE company_id=? AND kind='sale' AND status IN ('confirmed','paid') AND commission_pct_x100 > 0"
        args: list = [self._cid()]
        if seller_party_id:
            sql += " AND seller_party_id=?"
            args.append(seller_party_id)
        return sum(self.commission_cents_for_sale(r[0]) for r in self.conn.execute(sql, args))

    # -- conversão de orçamento/pedido -------------------------------------------
    CONVERT_TARGETS = {
        "quote": ("order", "sale", "service_order"),
        "order": ("sale", "service_order"),
    }

    @requires("sales:write")
    def convert_sale(self, sale_id: str, target_kind: str) -> str:
        """Converte orçamento em pedido/venda/OS ou pedido em venda/OS sem duplicar."""
        source = self._get_sale(sale_id)
        if not source:
            raise ValueError("documento de origem não encontrado")
        allowed = self.CONVERT_TARGETS.get(source["kind"])
        if not allowed:
            raise ValueError(f"tipo de origem não pode ser convertido: {source['kind']}")
        if target_kind not in allowed:
            raise ValueError(f"conversão inválida: {source['kind']} → {target_kind} (use {'|'.join(allowed)})")
        if source["status"] == "cancelled":
            raise ValueError("documento cancelado não pode ser convertido")
        if source.get("converted_to_id"):
            raise ValueError("documento já foi convertido")
        items = [
            {
                "product_id": it["product_id"],
                "description": it["description"],
                "qty_milli": it["qty_milli"],
                "unit_price_cents": it["unit_price_cents"],
                "discount_cents": it["discount_cents"],
            }
            for it in source["items"]
        ]
        if not items:
            raise ValueError("documento sem itens não pode ser convertido")
        notes = f"Convertido de {source['number']}"
        if source.get("notes"):
            notes += f" — {source['notes']}"
        with self.conn:
            new_id_value = self.create_sale(
                target_kind,
                source.get("party_id"),
                items,
                discount_cents=source["discount_cents"],
                competence_date=date.today().isoformat(),
                notes=notes,
                seller_party_id=source.get("seller_party_id"),
                commission_pct_x100=int(source.get("commission_pct_x100") or 0),
                opportunity_id=source.get("opportunity_id"),
                price_table_id=source.get("price_table_id") or None,
            )
            self.conn.execute(
                "UPDATE sales SET converted_to_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (new_id_value, sale_id, self._cid()),
            )
            self.db.audit("sale", sale_id, "convert", {"to_kind": target_kind, "to_id": new_id_value})
        return new_id_value

    # -- metas de vendas -----------------------------------------------------------
    @requires("sales:write")
    def set_goal(self, period: str, target_cents: int, seller_party_id: str = "") -> str:
        """Define/atualiza a meta de vendas do período (AAAA-MM) para a equipe ou vendedor."""
        period = validate_period(period, "período da meta")
        target = int(target_cents)
        if target < 0:
            raise ValueError("meta não pode ser negativa")
        seller = str(seller_party_id or "").strip()
        if seller and not self._party_belongs(seller):
            raise ValueError("vendedor não encontrado")
        existing = self.conn.execute(
            "SELECT id FROM sales_goals WHERE company_id=? AND period=? AND seller_party_id=?",
            (self._cid(), period, seller),
        ).fetchone()
        with self.conn:
            if existing:
                gid = existing["id"]
                self.conn.execute(
                    "UPDATE sales_goals SET target_cents=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                    (target, gid, self._cid()),
                )
                action = "update"
            else:
                gid = new_id()
                self.conn.execute(
                    "INSERT INTO sales_goals(id, company_id, period, seller_party_id, target_cents) VALUES(?,?,?,?,?)",
                    (gid, self._cid(), period, seller, target),
                )
                action = "create"
            self.db.audit("sales_goal", gid, action, {"period": period, "seller_party_id": seller, "target_cents": target})
        return gid

    @requires("sales:read")
    def list_goals(self, period: str | None = None):
        sql = "SELECT * FROM sales_goals WHERE company_id=?"
        args: list = [self._cid()]
        if period:
            sql += " AND period=?"
            args.append(validate_period(period, "período da meta"))
        sql += " ORDER BY period DESC, seller_party_id"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("sales:read")
    def goal_progress(self, period: str, seller_party_id: str | None = None) -> dict:
        """Progresso da meta: vendas confirmadas/pagas pela competência do período."""
        period = validate_period(period, "período da meta")
        cid = self._cid()
        sold_filter = " AND seller_party_id=?" if seller_party_id else ""
        goal_filter = " AND seller_party_id=?" if seller_party_id else " AND seller_party_id=''"
        params_sold: list = [cid, period] + ([seller_party_id] if seller_party_id else [])
        params_goal: list = [cid, period] + ([seller_party_id] if seller_party_id else [])
        target = int(
            self.conn.execute(
                f"SELECT COALESCE(SUM(target_cents),0) FROM sales_goals WHERE company_id=? AND period=?{goal_filter}",  # nosec B608
                params_goal,
            ).fetchone()[0]
            or 0
        )
        achieved = int(
            self.conn.execute(
                f"""SELECT COALESCE(SUM(total_cents),0) FROM sales
                    WHERE company_id=? AND kind='sale' AND status IN ('confirmed','paid')
                      AND substr(competence_date,1,7)=?{sold_filter}""",  # nosec B608
                params_sold,
            ).fetchone()[0]
            or 0
        )
        return {
            "period": period,
            "seller_party_id": seller_party_id or "",
            "target_cents": target,
            "achieved_cents": achieved,
            "remaining_cents": max(target - achieved, 0),
            "pct": round(achieved * 100 / target, 2) if target else 0.0,
        }
