# SPDX-License-Identifier: MIT
"""Compras avançadas: requisições, cotações, comparação, aprovação e recebimento parcial.

Fluxo: requisição (rascunho → submetida → aprovada) → cotações de fornecedores →
comparação por menor total → seleção (gera pedido de compra em rascunho) →
recebimentos parciais por nota (estoque/depósito + custo médio) → conclusão
(compra confirmada e pagável único). Tudo isolado por empresa e por permissão.
"""

from __future__ import annotations

from datetime import date

from core.domain.dates import validate_date_opt
from core.domain.security import requires
from core.repositories.database import Database, new_id
from core.services.catalog_service import CatalogService
from core.services.sales_service import SalesService, _line_total


class PurchaseService:
    MAX_ITEMS = 500

    def __init__(self, db: Database, catalog: CatalogService, finance=None, sales: SalesService | None = None):
        self.db = db
        self.conn = db.conn
        self.catalog = catalog
        self.finance = finance
        self.sales = sales or SalesService(db, catalog, finance=finance)

    def _cid(self) -> str:
        return self.db.company_id()

    def _product(self, product_id: str | None):
        if not product_id:
            return None
        row = self.conn.execute("SELECT * FROM products WHERE id=? AND company_id=?", (product_id, self._cid())).fetchone()
        if not row:
            raise ValueError("produto não encontrado")
        return dict(row)

    def _party(self, party_id: str | None):
        if not party_id:
            raise ValueError("fornecedor é obrigatório")
        row = self.conn.execute("SELECT * FROM parties WHERE id=? AND company_id=?", (party_id, self._cid())).fetchone()
        if not row:
            raise ValueError("fornecedor não encontrado")
        return dict(row)

    # -- requisições -----------------------------------------------------------
    @requires("purchases:write")
    def create_request(
        self,
        items: list[dict],
        requester: str = "",
        notes: str = "",
        competence_date: str = "",
    ) -> str:
        if not items:
            raise ValueError("requisição precisa de ao menos um item")
        if len(items) > self.MAX_ITEMS:
            raise ValueError("requisição excede o limite de itens")
        competence_date = validate_date_opt(competence_date, "competência") or date.today().isoformat()
        prepared = []
        for it in items:
            qty = int(it.get("qty_milli", 0))
            est = int(it.get("estimated_unit_cost_cents", 0))
            if qty <= 0 or est < 0:
                raise ValueError("item inválido (quantidade/custo estimado)")
            prod = self._product(it.get("product_id"))
            description = str(it.get("description") or (prod["name"] if prod else "")).strip()
            if not description:
                raise ValueError("descrição do item é obrigatória")
            line_total = _line_total(qty, est)
            prepared.append((it.get("product_id"), description, qty, est, line_total))
        rid = new_id()
        with self.conn:
            number = self.db.next_number("PRQ", "purchase_requests")
            self.conn.execute(
                """INSERT INTO purchase_requests(id, company_id, number, requester, notes, status, competence_date)
                   VALUES(?,?,?,?,?,'draft',?)""",
                (rid, self._cid(), number, str(requester or "").strip(), str(notes or "").strip(), competence_date),
            )
            for product_id, description, qty, est, line_total in prepared:
                self.conn.execute(
                    """INSERT INTO purchase_request_items(id, request_id, product_id, description, qty_milli,
                       estimated_unit_cost_cents, line_total_cents) VALUES(?,?,?,?,?,?,?)""",
                    (new_id(), rid, product_id, description, qty, est, line_total),
                )
            self.db.audit("purchase_request", rid, "create", {"number": number, "items": len(prepared)})
        return rid

    @requires("purchases:read")
    def get_request(self, request_id: str):
        row = self.conn.execute("SELECT * FROM purchase_requests WHERE id=? AND company_id=?", (request_id, self._cid())).fetchone()
        if not row:
            return None
        data = dict(row)
        data["items"] = [
            dict(r) for r in self.conn.execute("SELECT * FROM purchase_request_items WHERE request_id=? ORDER BY rowid", (request_id,))
        ]
        data["estimated_total_cents"] = sum(int(i["line_total_cents"]) for i in data["items"])
        return data

    @requires("purchases:read")
    def list_requests(self, status: str | None = None):
        sql = "SELECT * FROM purchase_requests WHERE company_id=?"
        args: list = [self._cid()]
        if status:
            sql += " AND status=?"
            args.append(status)
        sql += " ORDER BY created_at DESC, rowid DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def _transition_request(self, request_id: str, allowed: tuple[str, ...], new_status: str, note: str = "") -> None:
        row = self.conn.execute("SELECT * FROM purchase_requests WHERE id=? AND company_id=?", (request_id, self._cid())).fetchone()
        if not row:
            raise ValueError("requisição não encontrada")
        if row["status"] not in allowed:
            raise ValueError(f"transição inválida de {row['status']} para {new_status}")
        notes = row["notes"] or ""
        if note:
            notes = (notes + f" [{new_status}: {note}]").strip()
        with self.conn:
            self.conn.execute(
                "UPDATE purchase_requests SET status=?, notes=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (new_status, notes, request_id, self._cid()),
            )
            self.db.audit("purchase_request", request_id, new_status, {"from": row["status"], "note": note})

    @requires("purchases:write")
    def submit_request(self, request_id: str) -> None:
        self._transition_request(request_id, ("draft",), "submitted")

    @requires("purchases:write")
    def approve_request(self, request_id: str) -> None:
        self._transition_request(request_id, ("submitted",), "approved")

    @requires("purchases:write")
    def reject_request(self, request_id: str, reason: str = "") -> None:
        self._transition_request(request_id, ("draft", "submitted", "approved"), "rejected", note=reason)

    @requires("purchases:write")
    def cancel_request(self, request_id: str, reason: str = "") -> None:
        self._transition_request(request_id, ("draft", "submitted", "approved"), "cancelled", note=reason)

    # -- cotações --------------------------------------------------------------
    @requires("purchases:write")
    def create_quote(
        self,
        request_id: str,
        supplier_party_id: str,
        items: list[dict],
        valid_until: str = "",
        delivery_days: int = 0,
        notes: str = "",
    ) -> str:
        request = self.conn.execute("SELECT * FROM purchase_requests WHERE id=? AND company_id=?", (request_id, self._cid())).fetchone()
        if not request:
            raise ValueError("requisição não encontrada")
        if request["status"] not in ("submitted", "approved"):
            raise ValueError("cotações exigem requisição submetida ou aprovada")
        self._party(supplier_party_id)
        if not items:
            raise ValueError("cotação precisa de ao menos um item")
        if len(items) > self.MAX_ITEMS:
            raise ValueError("cotação excede o limite de itens")
        valid_until = validate_date_opt(valid_until, "validade")
        days = int(delivery_days)
        if days < 0:
            raise ValueError("prazo de entrega não pode ser negativo")
        prepared = []
        total = 0
        for it in items:
            qty = int(it.get("qty_milli", 0))
            unit = int(it.get("unit_cost_cents", 0))
            if qty <= 0 or unit < 0:
                raise ValueError("item inválido (quantidade/custo unitário)")
            prod = self._product(it.get("product_id"))
            description = str(it.get("description") or (prod["name"] if prod else "")).strip()
            if not description:
                raise ValueError("descrição do item é obrigatória")
            line_total = _line_total(qty, unit)
            total += line_total
            prepared.append((it.get("product_id"), description, qty, unit, line_total))
        qid = new_id()
        with self.conn:
            number = self.db.next_number("PCQ", "purchase_quotes")
            self.conn.execute(
                """INSERT INTO purchase_quotes(id, company_id, number, request_id, supplier_party_id, status,
                   total_cents, valid_until, delivery_days, notes) VALUES(?,?,?,?,?,'submitted',?,?,?,?)""",
                (
                    qid,
                    self._cid(),
                    number,
                    request_id,
                    supplier_party_id,
                    total,
                    valid_until,
                    days,
                    str(notes or "").strip(),
                ),
            )
            for product_id, description, qty, unit, line_total in prepared:
                self.conn.execute(
                    """INSERT INTO purchase_quote_items(id, quote_id, product_id, description, qty_milli,
                       unit_cost_cents, line_total_cents) VALUES(?,?,?,?,?,?,?)""",
                    (new_id(), qid, product_id, description, qty, unit, line_total),
                )
            self.db.audit("purchase_quote", qid, "create", {"number": number, "request_id": request_id, "total_cents": total})
        return qid

    @requires("purchases:read")
    def get_quote(self, quote_id: str):
        row = self.conn.execute("SELECT * FROM purchase_quotes WHERE id=? AND company_id=?", (quote_id, self._cid())).fetchone()
        if not row:
            return None
        data = dict(row)
        data["items"] = [
            dict(r) for r in self.conn.execute("SELECT * FROM purchase_quote_items WHERE quote_id=? ORDER BY rowid", (quote_id,))
        ]
        return data

    @requires("purchases:read")
    def list_quotes(self, request_id: str | None = None):
        sql = "SELECT * FROM purchase_quotes WHERE company_id=?"
        args: list = [self._cid()]
        if request_id:
            sql += " AND request_id=?"
            args.append(request_id)
        sql += " ORDER BY total_cents, created_at DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("purchases:read")
    def compare_quotes(self, request_id: str, today: str = ""):
        request = self.conn.execute("SELECT * FROM purchase_requests WHERE id=? AND company_id=?", (request_id, self._cid())).fetchone()
        if not request:
            raise ValueError("requisição não encontrada")
        ref = validate_date_opt(today, "data de referência") or date.today().isoformat()
        rows = self.conn.execute(
            """SELECT q.id AS quote_id, q.number, q.supplier_party_id, p.name AS supplier_name, q.total_cents,
                      q.valid_until, q.delivery_days, q.status
               FROM purchase_quotes q JOIN parties p ON p.id=q.supplier_party_id
               WHERE q.company_id=? AND q.request_id=? AND q.status IN ('submitted','selected')
               ORDER BY q.total_cents ASC, q.delivery_days ASC, q.number ASC""",
            (self._cid(), request_id),
        ).fetchall()
        out = []
        for idx, row in enumerate(rows, start=1):
            d = dict(row)
            d["rank"] = idx
            d["is_best"] = idx == 1
            d["expired"] = bool(d["valid_until"] and d["valid_until"] < ref)
            out.append(d)
        return out

    @requires("purchases:write")
    def reject_quote(self, quote_id: str, reason: str = "") -> None:
        row = self.conn.execute("SELECT * FROM purchase_quotes WHERE id=? AND company_id=?", (quote_id, self._cid())).fetchone()
        if not row:
            raise ValueError("cotação não encontrada")
        if row["status"] != "submitted":
            raise ValueError("somente cotação submetida pode ser rejeitada")
        notes = (row["notes"] or "") + (f" [rejeitada: {reason}]" if reason else "")
        with self.conn:
            self.conn.execute(
                "UPDATE purchase_quotes SET status='rejected', notes=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (notes.strip(), quote_id, self._cid()),
            )
            self.db.audit("purchase_quote", quote_id, "reject", {"reason": reason})

    @requires("purchases:write")
    def select_quote(self, quote_id: str) -> str:
        quote = self.conn.execute("SELECT * FROM purchase_quotes WHERE id=? AND company_id=?", (quote_id, self._cid())).fetchone()
        if not quote:
            raise ValueError("cotação não encontrada")
        if quote["status"] != "submitted":
            raise ValueError("somente cotação submetida pode ser selecionada")
        if quote["purchase_id"]:
            raise ValueError("cotação já convertida em pedido")
        request = self.conn.execute(
            "SELECT * FROM purchase_requests WHERE id=? AND company_id=?", (quote["request_id"], self._cid())
        ).fetchone()
        if not request:
            raise ValueError("requisição não encontrada")
        if request["status"] != "approved":
            raise ValueError("requisição precisa estar aprovada para gerar pedido")
        items = [
            {
                "product_id": it["product_id"],
                "description": it["description"],
                "qty_milli": it["qty_milli"],
                "unit_cost_cents": it["unit_cost_cents"],
            }
            for it in self.conn.execute("SELECT * FROM purchase_quote_items WHERE quote_id=? ORDER BY rowid", (quote_id,))
        ]
        if not items:
            raise ValueError("cotação sem itens")
        notes = f"Pedido da cotação {quote['number']} (requisição {request['number']})"
        if quote["notes"]:
            notes += f" — {quote['notes']}"
        purchase_id = self.sales.create_purchase(
            quote["supplier_party_id"],
            items,
            competence_date=date.today().isoformat(),
            notes=notes,
        )
        with self.conn:
            self.conn.execute(
                "UPDATE purchase_quotes SET status='selected', purchase_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (purchase_id, quote_id, self._cid()),
            )
            self.conn.execute(
                """UPDATE purchase_quotes SET status='rejected', updated_at=CURRENT_TIMESTAMP
                   WHERE company_id=? AND request_id=? AND id!=? AND status='submitted'""",
                (self._cid(), quote["request_id"], quote_id),
            )
            self.db.audit("purchase_quote", quote_id, "select", {"purchase_id": purchase_id, "request_id": quote["request_id"]})
        return purchase_id

    # -- recebimento parcial -----------------------------------------------------
    def _purchase_row(self, purchase_id: str):
        return self.conn.execute("SELECT * FROM purchases WHERE id=? AND company_id=?", (purchase_id, self._cid())).fetchone()

    def _progress_items(self, purchase_id: str):
        rows = self.conn.execute(
            """SELECT pi.id AS purchase_item_id, pi.product_id, pi.description, pi.qty_milli AS ordered_milli,
                      pi.unit_cost_cents,
                      COALESCE((SELECT SUM(gri.qty_milli) FROM goods_receipt_items gri
                                JOIN goods_receipts gr ON gr.id=gri.receipt_id
                                WHERE gr.purchase_id=? AND gri.purchase_item_id=pi.id), 0) AS received_milli
               FROM purchase_items pi WHERE pi.purchase_id=? ORDER BY pi.rowid""",
            (purchase_id, purchase_id),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["ordered_milli"] = int(d["ordered_milli"])
            d["received_milli"] = int(d["received_milli"])
            d["pending_milli"] = max(d["ordered_milli"] - d["received_milli"], 0)
            out.append(d)
        return out

    @requires("purchases:read")
    def receipt_progress(self, purchase_id: str):
        pur = self._purchase_row(purchase_id)
        if not pur:
            return None
        items = self._progress_items(purchase_id)
        has_receipts = self.conn.execute("SELECT 1 FROM goods_receipts WHERE purchase_id=? LIMIT 1", (purchase_id,)).fetchone() is not None
        if pur["status"] == "confirmed" and not has_receipts:
            for it in items:
                it["received_milli"] = it["ordered_milli"]
                it["pending_milli"] = 0
        all_received = bool(items) and all(it["pending_milli"] == 0 for it in items)
        if pur["status"] == "cancelled":
            status = "cancelled"
        elif all_received:
            status = "complete"
        elif any(it["received_milli"] > 0 for it in items):
            status = "partial"
        else:
            status = "pending"
        return {
            "purchase_id": purchase_id,
            "number": pur["number"],
            "status": status,
            "all_received": all_received,
            "items": items,
        }

    @requires("purchases:write")
    def receive_purchase(self, purchase_id: str, items: list[dict], received_date: str = "", notes: str = "") -> dict:
        pur_row = self._purchase_row(purchase_id)
        if not pur_row:
            raise ValueError("compra não encontrada")
        pur = dict(pur_row)
        if pur["status"] == "cancelled":
            raise ValueError("compra cancelada não pode receber")
        if pur["status"] == "confirmed":
            raise ValueError("compra já recebida/confirmada")
        if not items:
            raise ValueError("informe os itens recebidos")
        received_date = validate_date_opt(received_date, "data de recebimento") or date.today().isoformat()
        pur_items = {r["id"]: dict(r) for r in self.conn.execute("SELECT * FROM purchase_items WHERE purchase_id=?", (purchase_id,))}
        requested: dict[str, int] = {}
        for entry in items:
            item_id = str(entry.get("purchase_item_id") or "").strip()
            qty = int(entry.get("qty_milli", 0))
            if item_id not in pur_items:
                raise ValueError("item de compra não pertence a este pedido")
            if qty <= 0:
                raise ValueError("quantidade recebida deve ser > 0")
            requested[item_id] = requested.get(item_id, 0) + qty
        current = {it["purchase_item_id"]: it["received_milli"] for it in self._progress_items(purchase_id)}
        for item_id, qty in requested.items():
            ordered = int(pur_items[item_id]["qty_milli"])
            if current.get(item_id, 0) + qty > ordered:
                raise ValueError("recebimento excede a quantidade do pedido")
        receipt_id = new_id()
        entry_id = None
        complete = False
        with self.conn:
            number = self.db.next_number("GR", "goods_receipts")
            self.conn.execute(
                """INSERT INTO goods_receipts(id, company_id, purchase_id, number, received_date, notes)
                   VALUES(?,?,?,?,?,?)""",
                (receipt_id, self._cid(), purchase_id, number, received_date, str(notes or "").strip()),
            )
            for item_id, qty in requested.items():
                item = pur_items[item_id]
                line_total = _line_total(qty, int(item["unit_cost_cents"]))
                self.conn.execute(
                    """INSERT INTO goods_receipt_items(id, receipt_id, purchase_item_id, product_id, qty_milli,
                       unit_cost_cents, line_total_cents) VALUES(?,?,?,?,?,?,?)""",
                    (
                        new_id(),
                        receipt_id,
                        item_id,
                        item["product_id"],
                        qty,
                        item["unit_cost_cents"],
                        line_total,
                    ),
                )
                if item["product_id"]:
                    prod = self.conn.execute(
                        "SELECT kind FROM products WHERE id=? AND company_id=?", (item["product_id"], self._cid())
                    ).fetchone()
                    if prod and prod["kind"] == "product":
                        self.catalog.adjust_stock(
                            item["product_id"],
                            "in",
                            qty,
                            int(item["unit_cost_cents"]),
                            "purchase_receipt",
                            receipt_id,
                            notes=f"Recebimento {number} da compra {pur['number']}",
                            commit=False,
                        )
            self.db.audit(
                "goods_receipt",
                receipt_id,
                "create",
                {"purchase_id": purchase_id, "number": number, "items": len(requested)},
            )
            current = {it["purchase_item_id"]: it["received_milli"] for it in self._progress_items(purchase_id)}
            complete = all(current.get(iid, 0) >= int(item["qty_milli"]) for iid, item in pur_items.items())
            if complete:
                self.conn.execute(
                    "UPDATE purchases SET status='confirmed', updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                    (purchase_id, self._cid()),
                )
                if int(pur["total_cents"]) > 0 and self.finance is not None:
                    exists_entry = self.conn.execute(
                        "SELECT id FROM financial_entries WHERE purchase_id=? AND company_id=?",
                        (purchase_id, self._cid()),
                    ).fetchone()
                    if not exists_entry:
                        entry_id = self.finance._create_entry_tx(
                            "payable",
                            int(pur["total_cents"]),
                            party_id=pur.get("supplier_party_id"),
                            description=f"Compra {pur['number']}",
                            due_date="",
                            competence_date=pur.get("competence_date") or "",
                            purchase_id=purchase_id,
                        )
                self.db.audit("purchase", purchase_id, "receive_complete", {"receipt_id": receipt_id, "entry": entry_id})
        return {
            "receipt_id": receipt_id,
            "number": number,
            "complete": complete,
            "entry_id": entry_id,
            "progress": self.receipt_progress(purchase_id),
        }

    @requires("purchases:read")
    def list_receipts(self, purchase_id: str):
        if not self._purchase_row(purchase_id):
            return []
        receipts = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM goods_receipts WHERE purchase_id=? AND company_id=? ORDER BY created_at, rowid",
                (purchase_id, self._cid()),
            )
        ]
        for receipt in receipts:
            receipt["items"] = [
                dict(r) for r in self.conn.execute("SELECT * FROM goods_receipt_items WHERE receipt_id=? ORDER BY rowid", (receipt["id"],))
            ]
        return receipts
