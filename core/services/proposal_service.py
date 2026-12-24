# SPDX-License-Identifier: MIT
"""Propostas comerciais versionadas: validade, revisão, PDF e conversão em venda."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from core.domain.dates import validate_date_opt
from core.domain.security import requires
from core.exports.dataset import Dataset
from core.exports.writers import write_pdf
from core.repositories.database import Database, new_id
from core.services.price_table_service import PriceTableService
from core.services.sales_service import SalesService, _line_total


class ProposalService:
    MAX_ITEMS = 500

    def __init__(self, db: Database, sales: SalesService, price_tables: PriceTableService | None = None):
        self.db = db
        self.conn = db.conn
        self.sales = sales
        self.price_tables = price_tables or PriceTableService(db)

    def _cid(self) -> str:
        return self.db.company_id()

    def _party_belongs(self, party_id: str | None) -> bool:
        if not party_id:
            return False
        return self.conn.execute("SELECT 1 FROM parties WHERE id=? AND company_id=?", (party_id, self._cid())).fetchone() is not None

    def _get_row(self, proposal_id: str):
        return self.conn.execute("SELECT * FROM proposals WHERE id=? AND company_id=?", (proposal_id, self._cid())).fetchone()

    def _prepare_items(self, items: list[dict], price_table_id: str | None):
        if not items:
            raise ValueError("proposta precisa de ao menos um item")
        if len(items) > self.MAX_ITEMS:
            raise ValueError("proposta excede o limite de itens")
        if price_table_id:
            table = self.conn.execute(
                "SELECT * FROM price_tables WHERE id=? AND company_id=? AND active=1", (price_table_id, self._cid())
            ).fetchone()
            if not table:
                raise ValueError("tabela de preços não encontrada ou inativa")
        prepared = []
        total_items = 0
        for it in items:
            qty = int(it.get("qty_milli", 0))
            if qty <= 0:
                raise ValueError("quantidade do item deve ser > 0")
            product_id = it.get("product_id")
            prod = None
            if product_id:
                row = self.conn.execute("SELECT * FROM products WHERE id=? AND company_id=?", (product_id, self._cid())).fetchone()
                if not row:
                    raise ValueError("produto não encontrado")
                prod = dict(row)
            raw_unit = it.get("unit_price_cents")
            raw_disc = it.get("discount_cents")
            if raw_unit is None:
                if price_table_id and product_id:
                    resolved = self.price_tables.resolve_price(product_id, price_table_id=price_table_id, qty_milli=qty)
                    unit = resolved["unit_price_cents"]
                    disc = resolved["discount_cents"] if raw_disc is None else int(raw_disc)
                else:
                    unit = int(prod["price_cents"]) if prod else 0
                    disc = int(raw_disc or 0)
            else:
                unit = int(raw_unit)
                disc = int(raw_disc or 0)
            if unit < 0 or disc < 0:
                raise ValueError("item inválido (preço/desconto)")
            description = str(it.get("description") or (prod["name"] if prod else "")).strip()
            if not description:
                raise ValueError("descrição do item é obrigatória")
            line_total = _line_total(qty, unit, disc)
            total_items += line_total
            prepared.append((product_id, description, qty, unit, disc, line_total))
        return prepared, total_items

    def _insert_items(self, proposal_id: str, prepared) -> None:
        for product_id, description, qty, unit, disc, line_total in prepared:
            self.conn.execute(
                """INSERT INTO proposal_items(id, proposal_id, product_id, description, qty_milli,
                   unit_price_cents, discount_cents, line_total_cents) VALUES(?,?,?,?,?,?,?,?)""",
                (new_id(), proposal_id, product_id, description, qty, unit, disc, line_total),
            )

    def _snapshot(self, proposal_id: str, version: int, items: list[dict], total_cents: int, valid_until: str, notes: str) -> None:
        snapshot = json.dumps(
            {"version": version, "items": items, "total_cents": total_cents, "valid_until": valid_until, "notes": notes},
            ensure_ascii=False,
            sort_keys=True,
        )
        self.conn.execute(
            """INSERT INTO proposal_versions(id, proposal_id, version, snapshot_json, total_cents, valid_until, notes)
               VALUES(?,?,?,?,?,?,?)""",
            (new_id(), proposal_id, version, snapshot, total_cents, valid_until, notes),
        )

    @requires("sales:write")
    def create_proposal(
        self,
        title: str,
        party_id: str,
        items: list[dict],
        opportunity_id: str | None = None,
        valid_until: str = "",
        discount_cents: int = 0,
        seller_party_id: str | None = None,
        commission_pct_x100: int = 0,
        price_table_id: str | None = None,
        notes: str = "",
    ) -> str:
        clean_title = str(title or "").strip()
        if not clean_title:
            raise ValueError("título da proposta é obrigatório")
        if not self._party_belongs(party_id):
            raise ValueError("cliente não encontrado")
        if (
            opportunity_id
            and not self.conn.execute("SELECT 1 FROM opportunities WHERE id=? AND company_id=?", (opportunity_id, self._cid())).fetchone()
        ):
            raise ValueError("oportunidade não encontrada")
        if seller_party_id and not self._party_belongs(seller_party_id):
            raise ValueError("vendedor não encontrado")
        valid_until = validate_date_opt(valid_until, "validade")
        if int(commission_pct_x100) < 0:
            raise ValueError("comissão não pode ser negativa")
        prepared, total_items = self._prepare_items(items, price_table_id)
        discount = int(discount_cents)
        if not 0 <= discount <= total_items:
            raise ValueError("desconto deve estar entre 0 e o total dos itens")
        total = total_items - discount
        pid = new_id()
        with self.conn:
            number = self.db.next_number("PROP", "proposals")
            self.conn.execute(
                """INSERT INTO proposals(id, company_id, number, opportunity_id, party_id, title, status, version,
                   valid_until, total_cents, discount_cents, seller_party_id, commission_pct_x100, price_table_id, notes)
                   VALUES(?,?,?,?,?,?,'draft',1,?,?,?,?,?,?,?)""",
                (
                    pid,
                    self._cid(),
                    number,
                    opportunity_id,
                    party_id,
                    clean_title,
                    valid_until,
                    total,
                    discount,
                    seller_party_id,
                    int(commission_pct_x100),
                    price_table_id or "",
                    str(notes or "").strip(),
                ),
            )
            self._insert_items(pid, prepared)
            snapshot_items = [
                {
                    "product_id": p[0],
                    "description": p[1],
                    "qty_milli": p[2],
                    "unit_price_cents": p[3],
                    "discount_cents": p[4],
                    "line_total_cents": p[5],
                }
                for p in prepared
            ]
            self._snapshot(pid, 1, snapshot_items, total, valid_until, str(notes or "").strip())
            self.db.audit("proposal", pid, "create", {"number": number, "total_cents": total})
        return pid

    @requires("sales:read")
    def get_proposal(self, proposal_id: str):
        row = self._get_row(proposal_id)
        if not row:
            return None
        data = dict(row)
        data["items"] = [
            dict(r) for r in self.conn.execute("SELECT * FROM proposal_items WHERE proposal_id=? ORDER BY rowid", (proposal_id,))
        ]
        data["versions"] = [
            dict(r) for r in self.conn.execute("SELECT * FROM proposal_versions WHERE proposal_id=? ORDER BY version", (proposal_id,))
        ]
        data["is_expired"] = bool(
            data["valid_until"] and data["valid_until"] < date.today().isoformat() and data["status"] in ("draft", "sent")
        )
        return data

    @requires("sales:read")
    def list_proposals(self, status: str | None = None, party_id: str | None = None, opportunity_id: str | None = None):
        sql = "SELECT p.*, pa.name AS party_name FROM proposals p LEFT JOIN parties pa ON pa.id=p.party_id WHERE p.company_id=?"
        args: list = [self._cid()]
        if status:
            sql += " AND p.status=?"
            args.append(status)
        if party_id:
            sql += " AND p.party_id=?"
            args.append(party_id)
        if opportunity_id:
            sql += " AND p.opportunity_id=?"
            args.append(opportunity_id)
        sql += " ORDER BY p.created_at DESC, p.rowid DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("sales:read")
    def proposal_versions(self, proposal_id: str):
        if not self._get_row(proposal_id):
            raise ValueError("proposta não encontrada")
        return [dict(r) for r in self.conn.execute("SELECT * FROM proposal_versions WHERE proposal_id=? ORDER BY version", (proposal_id,))]

    @requires("sales:write")
    def revise_proposal(
        self,
        proposal_id: str,
        items: list[dict] | None = None,
        valid_until: str | None = None,
        notes: str | None = None,
        discount_cents: int | None = None,
    ) -> int:
        row = self._get_row(proposal_id)
        if not row:
            raise ValueError("proposta não encontrada")
        if row["status"] not in ("draft", "sent"):
            raise ValueError("somente proposta em rascunho/enviada pode ser revisada")
        current_items = [
            dict(r) for r in self.conn.execute("SELECT * FROM proposal_items WHERE proposal_id=? ORDER BY rowid", (proposal_id,))
        ]
        if items is not None:
            prepared, total_items = self._prepare_items(items, row["price_table_id"] or None)
        else:
            prepared = None
            total_items = sum(int(i["line_total_cents"]) for i in current_items)
        discount = int(row["discount_cents"]) if discount_cents is None else int(discount_cents)
        if not 0 <= discount <= total_items:
            raise ValueError("desconto deve estar entre 0 e o total dos itens")
        total = total_items - discount
        new_valid = validate_date_opt(valid_until, "validade") if valid_until is not None else row["valid_until"]
        new_notes = str(notes).strip() if notes is not None else row["notes"]
        new_version = int(row["version"]) + 1
        with self.conn:
            if prepared is not None:
                self.conn.execute("DELETE FROM proposal_items WHERE proposal_id=?", (proposal_id,))
                self._insert_items(proposal_id, prepared)
                snapshot_items = [
                    {
                        "product_id": p[0],
                        "description": p[1],
                        "qty_milli": p[2],
                        "unit_price_cents": p[3],
                        "discount_cents": p[4],
                        "line_total_cents": p[5],
                    }
                    for p in prepared
                ]
            else:
                snapshot_items = current_items
            self.conn.execute(
                """UPDATE proposals SET version=?, total_cents=?, discount_cents=?, valid_until=?, notes=?,
                   status='draft', updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?""",
                (new_version, total, discount, new_valid, new_notes, proposal_id, self._cid()),
            )
            self._snapshot(proposal_id, new_version, snapshot_items, total, new_valid, new_notes)
            self.db.audit("proposal", proposal_id, "revise", {"version": new_version, "total_cents": total})
        return new_version

    @requires("sales:write")
    def send_proposal(self, proposal_id: str) -> None:
        row = self._get_row(proposal_id)
        if not row:
            raise ValueError("proposta não encontrada")
        if row["status"] != "draft":
            raise ValueError("somente proposta em rascunho pode ser enviada")
        today = date.today().isoformat()
        if row["valid_until"] and row["valid_until"] < today:
            raise ValueError("proposta vencida; revise a validade antes de enviar")
        with self.conn:
            self.conn.execute(
                "UPDATE proposals SET status='sent', updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (proposal_id, self._cid()),
            )
            self.db.audit("proposal", proposal_id, "send", {})

    @requires("sales:write")
    def accept_proposal(self, proposal_id: str, target_kind: str = "sale") -> str:
        row = self._get_row(proposal_id)
        if not row:
            raise ValueError("proposta não encontrada")
        if row["status"] != "sent":
            raise ValueError("proposta precisa estar enviada para ser aceita/convertida")
        today = date.today().isoformat()
        if row["valid_until"] and row["valid_until"] < today:
            raise ValueError("proposta vencida")
        if row["sale_id"]:
            raise ValueError("proposta já convertida")
        items = [
            {
                "product_id": it["product_id"],
                "description": it["description"],
                "qty_milli": it["qty_milli"],
                "unit_price_cents": it["unit_price_cents"],
                "discount_cents": it["discount_cents"],
            }
            for it in self.conn.execute("SELECT * FROM proposal_items WHERE proposal_id=? ORDER BY rowid", (proposal_id,))
        ]
        if not items:
            raise ValueError("proposta sem itens")
        sale_id = self.sales.create_sale(
            target_kind,
            row["party_id"],
            items,
            discount_cents=int(row["discount_cents"]),
            competence_date=today,
            notes=f"Proposta {row['number']} — {row['title']}",
            seller_party_id=row["seller_party_id"],
            commission_pct_x100=int(row["commission_pct_x100"]),
            opportunity_id=row["opportunity_id"],
            price_table_id=row["price_table_id"] or None,
        )
        with self.conn:
            self.conn.execute(
                """UPDATE proposals SET status='accepted', sale_id=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND company_id=?""",
                (sale_id, proposal_id, self._cid()),
            )
            self.db.audit("proposal", proposal_id, "accept", {"sale_id": sale_id})
        if row["opportunity_id"]:
            opp = self.conn.execute(
                "SELECT status FROM opportunities WHERE id=? AND company_id=?", (row["opportunity_id"], self._cid())
            ).fetchone()
            won_stage = self.conn.execute(
                "SELECT code FROM pipeline_stages WHERE company_id=? AND is_won=1 AND active=1 ORDER BY position LIMIT 1",
                (self._cid(),),
            ).fetchone()
            if opp and opp["status"] == "open" and won_stage:
                from core.services.crm_service import CrmService

                CrmService(self.db).move_opportunity(row["opportunity_id"], won_stage["code"])
        return sale_id

    @requires("sales:write")
    def convert_proposal(self, proposal_id: str, target_kind: str = "sale") -> str:
        return self.accept_proposal(proposal_id, target_kind=target_kind)

    @requires("sales:write")
    def reject_proposal(self, proposal_id: str, reason: str = "") -> None:
        row = self._get_row(proposal_id)
        if not row:
            raise ValueError("proposta não encontrada")
        if row["status"] not in ("draft", "sent"):
            raise ValueError("somente proposta em rascunho/enviada pode ser rejeitada")
        notes = (row["notes"] or "") + (f" [rejeitada: {reason}]" if reason else "")
        with self.conn:
            self.conn.execute(
                "UPDATE proposals SET status='rejected', notes=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (notes.strip(), proposal_id, self._cid()),
            )
            self.db.audit("proposal", proposal_id, "reject", {"reason": reason})

    @requires("sales:write")
    def expire_proposals(self, today: str = "") -> int:
        ref = validate_date_opt(today, "data de referência") or date.today().isoformat()
        with self.conn:
            cur = self.conn.execute(
                """UPDATE proposals SET status='expired', updated_at=CURRENT_TIMESTAMP
                   WHERE company_id=? AND status IN ('draft','sent') AND valid_until != '' AND valid_until < ?""",
                (self._cid(), ref),
            )
            count = int(cur.rowcount)
            if count:
                self.db.audit("proposal", "expire", "expire", {"count": count, "today": ref})
        return count

    @requires("sales:read")
    def export_proposal_pdf(self, proposal_id: str, dest_dir: str | Path) -> Path:
        prop = self.get_proposal(proposal_id)
        if not prop:
            raise ValueError("proposta não encontrada")
        rows = []
        for it in prop["items"]:
            rows.append(
                [
                    it["description"],
                    f"{it['qty_milli'] / 1000:g}",
                    f"{it['unit_price_cents'] / 100:.2f}",
                    f"{it['discount_cents'] / 100:.2f}",
                    f"{it['line_total_cents'] / 100:.2f}",
                ]
            )
        rows.append(["", "", "", "Desconto da proposta", f"{prop['discount_cents'] / 100:.2f}"])
        rows.append(["", "", "", "Total", f"{prop['total_cents'] / 100:.2f}"])
        ds = Dataset(
            title=f"Proposta {prop['number']} — {prop['title']}",
            columns=["Item", "Qtd", "Unitário", "Desconto", "Total"],
            rows=rows,
        )
        dest = Path(dest_dir)
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / f"{prop['number'].lower()}-v{prop['version']}.pdf"
        write_pdf(ds, path)
        return path
