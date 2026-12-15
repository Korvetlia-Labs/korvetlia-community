# SPDX-License-Identifier: MIT
"""Financeiro: contas a pagar/receber, caixa, transferências e estornos.

Regras invioláveis:
- Transferência entre contas próprias NÃO é receita/despesa (transfer_in/out).
- Pagamento/recebimento parcial atualiza paid_cents e status.
- Estorno cria movimento reverso e marca o original; nunca apaga histórico.
- Cancelamento exige paid_cents=0 e não apaga movimentações.
- Competência (competence_date) ≠ caixa (occurred_date).
- Saldo da conta = opening + Σ movimentos com sinal derivado do kind.
"""

from __future__ import annotations

from datetime import date

from core.domain.money import split_installments
from core.repositories.database import Database, new_id

SIGN = {
    "receipt": 1,
    "transfer_in": 1,
    "reversal_payment": 1,
    "payment": -1,
    "transfer_out": -1,
    "reversal_receipt": -1,
    "opening": 1,
}
PREFIX = {"receivable": "REC", "payable": "PAG"}


class FinanceService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    # -- contas e centros ------------------------------------------------------
    def create_account(self, name: str, kind: str = "bank", opening_balance_cents: int = 0) -> str:
        aid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO financial_accounts(id,name,kind,opening_balance_cents) VALUES(?,?,?,?)",
                (aid, name.strip(), kind, opening_balance_cents),
            )
        return aid

    def list_accounts(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM financial_accounts WHERE active=1 ORDER BY name")]

    def account_balance(self, account_id: str) -> int:
        acc = self.conn.execute("SELECT opening_balance_cents FROM financial_accounts WHERE id=?", (account_id,)).fetchone()
        if not acc:
            raise ValueError("conta financeira não encontrada")
        total = acc[0]
        for kind, amt in self.conn.execute(
            "SELECT kind, SUM(amount_cents) FROM cash_movements WHERE account_id=? GROUP BY kind",
            (account_id,),
        ):
            total += SIGN[kind] * int(amt or 0)
        return total

    def total_balance(self) -> int:
        return sum(self.account_balance(a["id"]) for a in self.list_accounts())

    def create_cost_center(self, name: str) -> str:
        cid = new_id()
        with self.conn:
            self.conn.execute("INSERT INTO cost_centers(id,name) VALUES(?,?)", (cid, name.strip()))
        return cid

    # -- lançamentos -------------------------------------------------------------
    def _create_entry_tx(
        self,
        direction,
        amount_cents,
        party_id=None,
        category_id=None,
        cost_center_id=None,
        account_id=None,
        description="",
        due_date="",
        competence_date="",
        sale_id=None,
        purchase_id=None,
        notes="",
        installment_index=0,
        installment_total=0,
        recurrence_group="",
    ):
        """Insere sem abrir transação própria (para compor a transação do chamador)."""
        if direction not in PREFIX:
            raise ValueError("direction deve ser receivable ou payable")
        if amount_cents <= 0:
            raise ValueError("valor deve ser > 0")
        if sale_id:
            exists = self.conn.execute("SELECT id FROM financial_entries WHERE sale_id=?", (sale_id,)).fetchone()
            if exists:
                raise ValueError("já existe conta a receber para esta venda")
        if purchase_id:
            exists = self.conn.execute("SELECT id FROM financial_entries WHERE purchase_id=?", (purchase_id,)).fetchone()
            if exists:
                raise ValueError("já existe conta a pagar para esta compra")
        eid = new_id()
        number = self.db.next_number(PREFIX[direction], "financial_entries")
        self.conn.execute(
            """INSERT INTO financial_entries(id,number,direction,party_id,category_id,cost_center_id,
               account_id,description,amount_cents,paid_cents,due_date,competence_date,status,
               sale_id,purchase_id,installment_index,installment_total,recurrence_group,notes)
               VALUES(?,?,?,?,?,?,?,?,?,0,?,?,'pending',?,?,?,?,?,?)""",
            (
                eid,
                number,
                direction,
                party_id,
                category_id,
                cost_center_id,
                account_id,
                description,
                amount_cents,
                due_date,
                competence_date or date.today().isoformat(),
                sale_id,
                purchase_id,
                installment_index,
                installment_total,
                recurrence_group,
                notes,
            ),
        )
        self.db.audit("financial_entry", eid, "create", {"number": number, "direction": direction})
        return eid

    def create_entry(self, direction, amount_cents, **kw) -> str:
        if kw.get("competence_date") is None:
            kw["competence_date"] = ""
        with self.conn:
            return self._create_entry_tx(direction, amount_cents, **kw)

    def create_installments(self, direction, total_cents, n: int, first_due_date: str, **kw) -> list[str]:
        """Parcelamento: n lançamentos somando exatamente total_cents."""
        amounts = split_installments(total_cents, n)
        group = kw.pop("recurrence_group", "") or new_id()
        ids = []
        with self.conn:
            for i, amt in enumerate(amounts, start=1):
                ids.append(
                    self._create_entry_tx(
                        direction,
                        amt,
                        due_date=first_due_date,
                        installment_index=i,
                        installment_total=n,
                        recurrence_group=group,
                        **kw,
                    )
                )
        return ids

    def get_entry(self, eid: str):
        r = self.conn.execute("SELECT * FROM financial_entries WHERE id=?", (eid,)).fetchone()
        return dict(r) if r else None

    def list_entries(
        self,
        direction: str | None = None,
        status: str | None = None,
        search: str = "",
        overdue_only: bool = False,
        today: str = "",
    ):
        sql = "SELECT * FROM financial_entries WHERE 1=1"
        args = []
        if direction:
            sql += " AND direction=?"
            args.append(direction)
        if status:
            sql += " AND status=?"
            args.append(status)
        if search:
            sql += " AND (description LIKE ? OR number LIKE ?)"
            args += [f"%{search}%"] * 2
        if overdue_only and today:
            sql += " AND status IN ('pending','partial') AND due_date != '' AND due_date < ?"
            args.append(today)
        sql += " ORDER BY due_date, created_at DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def _refresh_status(self, eid: str) -> None:
        e = self.get_entry(eid)
        if not e or e["status"] == "cancelled":
            return
        status = "paid" if e["paid_cents"] >= e["amount_cents"] else "partial" if e["paid_cents"] > 0 else "pending"
        self.conn.execute("UPDATE financial_entries SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (status, eid))

    # -- baixa (pagamento/recebimento, total ou parcial) -------------------------
    def settle(
        self,
        entry_id: str,
        account_id: str,
        amount_cents: int,
        occurred_date: str = "",
        description: str = "",
    ) -> str:
        e = self.get_entry(entry_id)
        if not e:
            raise ValueError("lançamento não encontrado")
        if e["status"] == "cancelled":
            raise ValueError("lançamento cancelado não pode ser baixado")
        if amount_cents <= 0:
            raise ValueError("valor da baixa deve ser > 0")
        remaining = e["amount_cents"] - e["paid_cents"]
        if amount_cents > remaining:
            raise ValueError(f"baixa maior que o saldo (restante: {remaining} centavos)")
        occurred_date = occurred_date or date.today().isoformat()
        kind = "receipt" if e["direction"] == "receivable" else "payment"
        mid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO cash_movements(id,financial_entry_id,account_id,kind,amount_cents,occurred_date,description) "
                "VALUES(?,?,?,?,?,?,?)",
                (
                    mid,
                    entry_id,
                    account_id,
                    kind,
                    amount_cents,
                    occurred_date,
                    description or e["description"],
                ),
            )
            self.conn.execute(
                "UPDATE financial_entries SET paid_cents=paid_cents+?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (amount_cents, entry_id),
            )
            self._refresh_status(entry_id)
            self.db.audit("financial_entry", entry_id, "settle", {"amount_cents": amount_cents, "kind": kind})
        return mid

    # -- estorno (preserva o original) --------------------------------------------
    def reverse_movement(self, movement_id: str, occurred_date: str = "", reason: str = "") -> str:
        m = self.conn.execute("SELECT * FROM cash_movements WHERE id=?", (movement_id,)).fetchone()
        if not m:
            raise ValueError("movimento não encontrado")
        m = dict(m)
        if m["reversed"]:
            raise ValueError("movimento já estornado")
        if m["kind"] not in ("receipt", "payment"):
            raise ValueError("somente recebimentos/pagamentos podem ser estornados")
        occurred_date = occurred_date or date.today().isoformat()
        new_kind = "reversal_receipt" if m["kind"] == "receipt" else "reversal_payment"
        mid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO cash_movements(id,financial_entry_id,account_id,kind,amount_cents,"
                "occurred_date,description,reverses_movement_id) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (
                    mid,
                    m["financial_entry_id"],
                    m["account_id"],
                    new_kind,
                    m["amount_cents"],
                    occurred_date,
                    reason or f"Estorno de {m['kind']}",
                    movement_id,
                ),
            )
            self.conn.execute("UPDATE cash_movements SET reversed=1 WHERE id=?", (movement_id,))
            if m.get("financial_entry_id"):
                self.conn.execute(
                    "UPDATE financial_entries SET paid_cents=paid_cents-?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (m["amount_cents"], m["financial_entry_id"]),
                )
                self._refresh_status(m["financial_entry_id"])
            self.db.audit("cash_movement", movement_id, "reverse", {"reversal_id": mid})
        return mid

    # -- transferência entre contas próprias (não é receita/despesa) ----------------
    def transfer(
        self,
        from_account: str,
        to_account: str,
        amount_cents: int,
        occurred_date: str = "",
        description: str = "",
    ) -> tuple[str, str]:
        if from_account == to_account:
            raise ValueError("contas de origem e destino devem ser diferentes")
        if amount_cents <= 0:
            raise ValueError("valor deve ser > 0")
        occurred_date = occurred_date or date.today().isoformat()
        group = new_id()
        out_id, in_id = new_id(), new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO cash_movements(id,account_id,kind,amount_cents,occurred_date,description,transfer_group) "
                "VALUES(?,?, 'transfer_out', ?,?,?,?)",
                (out_id, from_account, amount_cents, occurred_date, description, group),
            )
            self.conn.execute(
                "INSERT INTO cash_movements(id,account_id,kind,amount_cents,occurred_date,description,transfer_group) "
                "VALUES(?,?, 'transfer_in', ?,?,?,?)",
                (in_id, to_account, amount_cents, occurred_date, description, group),
            )
            self.db.audit("cash_movement", group, "transfer", {"amount_cents": amount_cents})
        return out_id, in_id

    # -- cancelamento ------------------------------------------------------------
    def cancel_entry(self, entry_id: str, reason: str = "") -> None:
        e = self.get_entry(entry_id)
        if not e:
            raise ValueError("lançamento não encontrado")
        if e["paid_cents"] > 0:
            raise ValueError("lançamento com baixas não pode ser cancelado; estorne as baixas primeiro")
        with self.conn:
            self.conn.execute(
                "UPDATE financial_entries SET status='cancelled', notes=notes||?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                ((f" [cancelado: {reason}]" if reason else ""), entry_id),
            )
            self.db.audit("financial_entry", entry_id, "cancel", {"reason": reason})

    # -- consultas -----------------------------------------------------------------
    def cash_movements(self, account_id: str | None = None, limit: int = 200):
        sql = "SELECT * FROM cash_movements"
        args = []
        if account_id:
            sql += " WHERE account_id=?"
            args.append(account_id)
        sql += " ORDER BY occurred_date DESC, created_at DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in self.conn.execute(sql, args)]

    def cashflow_projection(self, today: str = ""):
        """Previsto por vencimento (competência/caixa previsto), excluindo cancelados/baixados."""
        rows = self.conn.execute(
            """SELECT due_date,
                 SUM(CASE WHEN direction='receivable' THEN amount_cents-paid_cents ELSE 0 END) rec,
                 SUM(CASE WHEN direction='payable' THEN amount_cents-paid_cents ELSE 0 END) pag
               FROM financial_entries
               WHERE status IN ('pending','partial') AND due_date != ''
               GROUP BY due_date ORDER BY due_date"""
        ).fetchall()
        bal = self.total_balance()
        out = []
        for r in rows:
            net = int(r["rec"] or 0) - int(r["pag"] or 0)
            bal += net
            out.append(
                {
                    "date": r["due_date"],
                    "receivables_cents": int(r["rec"] or 0),
                    "payables_cents": int(r["pag"] or 0),
                    "net_cents": net,
                    "projected_balance_cents": bal,
                }
            )
        return out

    def overdue(self, today: str):
        return self.list_entries(status=None, overdue_only=True, today=today)
