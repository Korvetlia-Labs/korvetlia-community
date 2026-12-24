# SPDX-License-Identifier: MIT
"""Contratos: registro operacional com número humano, vigência, status e empresa ativa."""

from __future__ import annotations

from core.domain.dates import validate_date_opt
from core.domain.security import requires
from core.repositories.database import Database, new_id

STATUSES = ("active", "ended", "cancelled")


class ContractService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def _party_belongs(self, party_id: str | None) -> bool:
        if not party_id:
            return True
        return self.conn.execute("SELECT 1 FROM parties WHERE id=? AND company_id=?", (party_id, self._cid())).fetchone() is not None

    @requires("contracts:write")
    def create_contract(
        self,
        title: str,
        party_id: str | None = None,
        amount_cents: int = 0,
        start_date: str = "",
        end_date: str = "",
        notes: str = "",
        sale_id: str | None = None,
    ) -> str:
        if not title.strip():
            raise ValueError("título do contrato é obrigatório")
        if amount_cents < 0:
            raise ValueError("valor do contrato não pode ser negativo")
        if not self._party_belongs(party_id):
            raise ValueError("parte não encontrada")
        if sale_id and not self.conn.execute("SELECT 1 FROM sales WHERE id=? AND company_id=?", (sale_id, self._cid())).fetchone():
            raise ValueError("venda não encontrada")
        start_date = validate_date_opt(start_date, "data de início")
        end_date = validate_date_opt(end_date, "data de término")
        if start_date and end_date and end_date < start_date:
            raise ValueError("data de término anterior ao início")
        cid = new_id()
        with self.conn:
            number = self.db.next_number("CTR", "contracts")
            self.conn.execute(
                "INSERT INTO contracts(id,number,party_id,title,amount_cents,start_date,end_date,status,notes,company_id,sale_id) "
                "VALUES(?,?,?,?,?,?,?,'active',?,?,?)",
                (cid, number, party_id, title.strip(), amount_cents, start_date, end_date, notes, self._cid(), sale_id),
            )
            self.db.audit("contract", cid, "create", {"number": number})
        return cid

    @requires("contracts:read")
    def get_contract(self, cid: str):
        r = self.conn.execute(
            """SELECT c.*, p.name AS party_name FROM contracts c
               LEFT JOIN parties p ON p.id=c.party_id WHERE c.id=? AND c.company_id=?""",
            (cid, self._cid()),
        ).fetchone()
        return dict(r) if r else None

    @requires("contracts:read")
    def list_contracts(self, status: str | None = None, party_id: str | None = None):
        sql = "SELECT c.*, p.name AS party_name FROM contracts c LEFT JOIN parties p ON p.id=c.party_id WHERE c.company_id=?"
        args: list = [self._cid()]
        if status:
            sql += " AND c.status=?"
            args.append(status)
        if party_id:
            sql += " AND c.party_id=?"
            args.append(party_id)
        sql += " ORDER BY c.end_date, c.created_at DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("contracts:write")
    def update_status(self, cid: str, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"status inválido: {status} (use active|ended|cancelled)")
        if not self.conn.execute("SELECT 1 FROM contracts WHERE id=? AND company_id=?", (cid, self._cid())).fetchone():
            raise ValueError("contrato não encontrado")
        with self.conn:
            self.conn.execute(
                "UPDATE contracts SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (status, cid, self._cid()),
            )
            self.db.audit("contract", cid, "status", {"status": status})

    @requires("contracts:read")
    def expiring_between(self, today: str, within_days: int = 30) -> list[dict]:
        """Contratos ativos com término entre hoje e hoje+within_days (cálculo em SQL)."""
        return [
            dict(r)
            for r in self.conn.execute(
                """SELECT c.*, p.name AS party_name FROM contracts c
                   LEFT JOIN parties p ON p.id=c.party_id
                   WHERE c.company_id=? AND c.status='active' AND c.end_date != '' AND c.end_date >= ?
                     AND c.end_date <= date(?, '+' || ? || ' days')
                   ORDER BY c.end_date""",
                (self._cid(), today, today, int(within_days)),
            )
        ]
