# SPDX-License-Identifier: MIT
"""Contratos: registro operacional com número humano, vigência e status."""

from __future__ import annotations

from core.domain.dates import validate_date_opt
from core.repositories.database import Database, new_id

STATUSES = ("active", "ended", "cancelled")


class ContractService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def create_contract(
        self, title: str, party_id: str | None = None, amount_cents: int = 0, start_date: str = "", end_date: str = "", notes: str = ""
    ) -> str:
        if not title.strip():
            raise ValueError("título do contrato é obrigatório")
        if amount_cents < 0:
            raise ValueError("valor do contrato não pode ser negativo")
        start_date = validate_date_opt(start_date, "data de início")
        end_date = validate_date_opt(end_date, "data de término")
        if start_date and end_date and end_date < start_date:
            raise ValueError("data de término anterior ao início")
        cid = new_id()
        with self.conn:
            number = self.db.next_number("CTR", "contracts")
            self.conn.execute(
                "INSERT INTO contracts(id,number,party_id,title,amount_cents,start_date,end_date,status,notes) "
                "VALUES(?,?,?,?,?,?,?,'active',?)",
                (cid, number, party_id, title.strip(), amount_cents, start_date, end_date, notes),
            )
            self.db.audit("contract", cid, "create", {"number": number})
        return cid

    def get_contract(self, cid: str):
        r = self.conn.execute(
            "SELECT c.*, p.name AS party_name FROM contracts c LEFT JOIN parties p ON p.id=c.party_id WHERE c.id=?",
            (cid,),
        ).fetchone()
        return dict(r) if r else None

    def list_contracts(self, status: str | None = None, party_id: str | None = None):
        sql = "SELECT c.*, p.name AS party_name FROM contracts c LEFT JOIN parties p ON p.id=c.party_id WHERE 1=1"
        args: list = []
        if status:
            sql += " AND c.status=?"
            args.append(status)
        if party_id:
            sql += " AND c.party_id=?"
            args.append(party_id)
        sql += " ORDER BY c.end_date, c.created_at DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def update_status(self, cid: str, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"status inválido: {status} (use active|ended|cancelled)")
        if not self.get_contract(cid):
            raise ValueError("contrato não encontrado")
        with self.conn:
            self.conn.execute("UPDATE contracts SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (status, cid))
            self.db.audit("contract", cid, "status", {"status": status})

    def expiring_between(self, today: str, within_days: int = 30) -> list[dict]:
        """Contratos ativos com término entre hoje e hoje+within_days (cálculo em SQL)."""
        return [
            dict(r)
            for r in self.conn.execute(
                """SELECT c.*, p.name AS party_name FROM contracts c
               LEFT JOIN parties p ON p.id=c.party_id
               WHERE c.status='active' AND c.end_date != '' AND c.end_date >= ?
                 AND c.end_date <= date(?, '+' || ? || ' days')
               ORDER BY c.end_date""",
                (today, today, int(within_days)),
            )
        ]
