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

from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from core.domain.dates import validate_date_opt, validate_period
from core.domain.money import split_installments
from core.domain.security import requires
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
ACCOUNT_KINDS = ("bank", "cash", "credit", "investment", "other")


def add_months(iso_date: str, months: int) -> str:
    """Soma meses a uma data AAAA-MM-DD, limitando o dia ao último do mês."""
    clean = validate_date_opt(iso_date, "data")
    if not clean:
        raise ValueError("data inválida (use AAAA-MM-DD): vazia")
    y, m, d = (int(x) for x in clean.split("-"))
    total = y * 12 + (m - 1) + months
    yy, mm = divmod(total, 12)
    return f"{yy:04d}-{mm + 1:02d}-{min(d, monthrange(yy, mm + 1)[1]):02d}"


class FinanceService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def _get_entry_row(self, eid: str):
        return self.conn.execute("SELECT * FROM financial_entries WHERE id=? AND company_id=?", (eid, self._cid())).fetchone()

    # -- contas e centros ------------------------------------------------------
    @requires("finance:write")
    def create_account(self, name: str, kind: str = "bank", opening_balance_cents: int = 0) -> str:
        if not str(name).strip():
            raise ValueError("nome da conta é obrigatório")
        if kind not in ACCOUNT_KINDS:
            raise ValueError(f"tipo de conta inválido (use {'|'.join(ACCOUNT_KINDS)})")
        try:
            opening = int(opening_balance_cents)
        except (TypeError, ValueError) as exc:
            raise ValueError("saldo inicial deve ser inteiro em centavos") from exc
        if self.conn.execute("SELECT 1 FROM financial_accounts WHERE company_id=? AND name=?", (self._cid(), name.strip())).fetchone():
            raise ValueError("já existe conta financeira com este nome nesta empresa")
        aid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO financial_accounts(id,name,kind,opening_balance_cents,company_id) VALUES(?,?,?,?,?)",
                (aid, name.strip(), kind, opening, self._cid()),
            )
            self.db.audit("financial_account", aid, "create", {"name": name.strip(), "kind": kind})
        return aid

    @requires("finance:read")
    def list_accounts(self):
        return [
            dict(r)
            for r in self.conn.execute("SELECT * FROM financial_accounts WHERE active=1 AND company_id=? ORDER BY name", (self._cid(),))
        ]

    def _account_balance_raw(self, account_id: str) -> int:
        acc = self.conn.execute(
            "SELECT opening_balance_cents FROM financial_accounts WHERE id=? AND company_id=?",
            (account_id, self._cid()),
        ).fetchone()
        if not acc:
            raise ValueError("conta financeira não encontrada")
        total = acc[0]
        for kind, amt in self.conn.execute(
            "SELECT kind, SUM(amount_cents) FROM cash_movements WHERE account_id=? AND company_id=? GROUP BY kind",
            (account_id, self._cid()),
        ):
            total += SIGN[kind] * int(amt or 0)
        return total

    @requires("finance:read")
    def account_balance(self, account_id: str) -> int:
        return self._account_balance_raw(account_id)

    def _total_balance_raw(self) -> int:
        total = 0
        for a in self.conn.execute("SELECT id FROM financial_accounts WHERE active=1 AND company_id=?", (self._cid(),)).fetchall():
            total += self._account_balance_raw(a["id"])
        return total

    @requires("finance:read")
    def total_balance(self) -> int:
        return self._total_balance_raw()

    @requires("finance:write")
    def create_cost_center(
        self,
        name: str,
        code: str = "",
        description: str = "",
        branch_id: str | None = None,
        department_id: str | None = None,
    ) -> str:
        clean = str(name).strip()
        if not clean:
            raise ValueError("nome do centro de custo é obrigatório")
        cid_company = self._cid()
        branch = str(branch_id).strip() if branch_id else None
        dept = str(department_id).strip() if department_id else None
        if branch:
            row = self.conn.execute("SELECT company_id FROM branches WHERE id=?", (branch,)).fetchone()
            if not row:
                raise ValueError("filial não encontrada")
            if row["company_id"] != cid_company:
                raise ValueError("filial pertence a outra empresa")
        if dept:
            row = self.conn.execute("SELECT company_id FROM departments WHERE id=?", (dept,)).fetchone()
            if not row:
                raise ValueError("departamento não encontrado")
            if row["company_id"] != cid_company:
                raise ValueError("departamento pertence a outra empresa")
        if self.conn.execute("SELECT 1 FROM cost_centers WHERE name=? AND company_id=?", (clean, cid_company)).fetchone():
            raise ValueError("já existe centro de custo com este nome")
        ccid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO cost_centers(id,name,code,description,branch_id,department_id,company_id)
                   VALUES(?,?,?,?,?,?,?)""",
                (ccid, clean, str(code or "").strip(), str(description or "").strip(), branch, dept, cid_company),
            )
            self.db.audit("cost_center", ccid, "create", {"name": clean})
        return ccid

    @requires("finance:read")
    def list_cost_centers(self, include_inactive: bool = False):
        sql = """SELECT cc.*, b.name AS branch_name, d.name AS department_name
                 FROM cost_centers cc
                 LEFT JOIN branches b ON b.id=cc.branch_id
                 LEFT JOIN departments d ON d.id=cc.department_id
                 WHERE cc.company_id=?"""
        args: list = [self._cid()]
        if not include_inactive:
            sql += " AND cc.active=1"
        sql += " ORDER BY cc.name"
        return [dict(r) for r in self.conn.execute(sql, args)]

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
        due_date = validate_date_opt(due_date, "vencimento")
        competence_date = validate_date_opt(competence_date, "competência") or date.today().isoformat()
        self._ensure_period_open(competence_date, "competência")
        cid_company = self._cid()
        if party_id and not self.conn.execute("SELECT 1 FROM parties WHERE id=? AND company_id=?", (party_id, cid_company)).fetchone():
            raise ValueError("parte não encontrada")
        if (
            cost_center_id
            and not self.conn.execute("SELECT 1 FROM cost_centers WHERE id=? AND company_id=?", (cost_center_id, cid_company)).fetchone()
        ):
            raise ValueError("centro de custo não encontrado")
        if (
            account_id
            and not self.conn.execute("SELECT 1 FROM financial_accounts WHERE id=? AND company_id=?", (account_id, cid_company)).fetchone()
        ):
            raise ValueError("conta financeira não encontrada")
        if sale_id:
            exists = self.conn.execute(
                "SELECT id FROM financial_entries WHERE sale_id=? AND company_id=?", (sale_id, cid_company)
            ).fetchone()
            if exists:
                raise ValueError("já existe conta a receber para esta venda")
        if purchase_id:
            exists = self.conn.execute(
                "SELECT id FROM financial_entries WHERE purchase_id=? AND company_id=?", (purchase_id, cid_company)
            ).fetchone()
            if exists:
                raise ValueError("já existe conta a pagar para esta compra")
        eid = new_id()
        number = self.db.next_number(PREFIX[direction], "financial_entries")
        self.conn.execute(
            """INSERT INTO financial_entries(id,number,direction,party_id,category_id,cost_center_id,
               account_id,description,amount_cents,paid_cents,due_date,competence_date,status,
               sale_id,purchase_id,installment_index,installment_total,recurrence_group,notes,company_id)
               VALUES(?,?,?,?,?,?,?,?,?,0,?,?,'pending',?,?,?,?,?,?,?)""",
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
                competence_date,
                sale_id,
                purchase_id,
                installment_index,
                installment_total,
                recurrence_group,
                notes,
                cid_company,
            ),
        )
        self.db.audit("financial_entry", eid, "create", {"number": number, "direction": direction})
        return eid

    @requires("finance:write")
    def create_entry(self, direction, amount_cents, **kw) -> str:
        if kw.get("competence_date") is None:
            kw["competence_date"] = ""
        with self.conn:
            return self._create_entry_tx(direction, amount_cents, **kw)

    @requires("finance:write")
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
                        due_date=add_months(first_due_date, i - 1) if first_due_date else "",
                        installment_index=i,
                        installment_total=n,
                        recurrence_group=group,
                        **kw,
                    )
                )
        return ids

    @requires("finance:read")
    def get_entry(self, eid: str):
        r = self._get_entry_row(eid)
        return dict(r) if r else None

    @requires("finance:read")
    def list_entries(
        self,
        direction: str | None = None,
        status: str | None = None,
        search: str = "",
        overdue_only: bool = False,
        today: str = "",
    ):
        sql = "SELECT * FROM financial_entries WHERE company_id=?"
        args: list = [self._cid()]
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
        r = self._get_entry_row(eid)
        if not r or r["status"] == "cancelled":
            return
        e = dict(r)
        status = "paid" if e["paid_cents"] >= e["amount_cents"] else "partial" if e["paid_cents"] > 0 else "pending"
        self.conn.execute(
            "UPDATE financial_entries SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
            (status, eid, self._cid()),
        )

    # -- baixa (pagamento/recebimento, total ou parcial, com ajustes) ------------
    @requires("finance:write")
    def settle(
        self,
        entry_id: str,
        account_id: str,
        amount_cents: int,
        occurred_date: str = "",
        description: str = "",
        payment_method_id: str | None = None,
        discount_cents: int = 0,
        interest_cents: int = 0,
        fine_cents: int = 0,
    ) -> str:
        """Baixa com caixa (`amount_cents`) e ajustes: principal = caixa + desconto - juros - multa."""
        row = self._get_entry_row(entry_id)
        if not row:
            raise ValueError("lançamento não encontrado")
        e = dict(row)
        if e["status"] == "cancelled":
            raise ValueError("lançamento cancelado não pode ser baixado")
        amount = int(amount_cents)
        discount = int(discount_cents)
        interest = int(interest_cents)
        fine = int(fine_cents)
        if amount <= 0:
            raise ValueError("valor da baixa deve ser > 0")
        if discount < 0 or interest < 0 or fine < 0:
            raise ValueError("desconto, juros e multa não podem ser negativos")
        principal = amount + discount - interest - fine
        if principal <= 0:
            raise ValueError("valor aplicado ao principal deve ser > 0")
        remaining = e["amount_cents"] - e["paid_cents"]
        if principal > remaining:
            raise ValueError(f"baixa maior que o saldo (restante: {remaining} centavos)")
        if not self.conn.execute("SELECT 1 FROM financial_accounts WHERE id=? AND company_id=?", (account_id, self._cid())).fetchone():
            raise ValueError("conta financeira não encontrada")
        if payment_method_id and not self.conn.execute("SELECT 1 FROM payment_methods WHERE id=?", (payment_method_id,)).fetchone():
            raise ValueError("forma de pagamento não encontrada")
        occurred_date = validate_date_opt(occurred_date, "data da baixa") or date.today().isoformat()
        self._ensure_period_open(occurred_date, "data da baixa")
        kind = "receipt" if e["direction"] == "receivable" else "payment"
        mid = new_id()
        adj_id = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO cash_movements(id,financial_entry_id,account_id,kind,amount_cents,occurred_date,
                   description,company_id,principal_cents) VALUES(?,?,?,?,?,?,?,?,?)""",
                (
                    mid,
                    entry_id,
                    account_id,
                    kind,
                    amount,
                    occurred_date,
                    description or e["description"],
                    self._cid(),
                    principal,
                ),
            )
            self.conn.execute(
                """INSERT INTO settlement_adjustments(id,company_id,entry_id,movement_id,discount_cents,
                   interest_cents,fine_cents,principal_cents) VALUES(?,?,?,?,?,?,?,?)""",
                (adj_id, self._cid(), entry_id, mid, discount, interest, fine, principal),
            )
            self.conn.execute(
                "UPDATE financial_entries SET paid_cents=paid_cents+?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (principal, entry_id, self._cid()),
            )
            if payment_method_id:
                self.conn.execute(
                    "UPDATE financial_entries SET payment_method_id=? WHERE id=?",
                    (payment_method_id, entry_id),
                )
            self._refresh_status(entry_id)
            self.db.audit(
                "financial_entry",
                entry_id,
                "settle",
                {
                    "amount_cents": amount,
                    "principal_cents": principal,
                    "discount_cents": discount,
                    "interest_cents": interest,
                    "fine_cents": fine,
                    "kind": kind,
                },
            )
        return mid

    # -- estorno (preserva o original) --------------------------------------------
    @requires("finance:write")
    def reverse_movement(self, movement_id: str, occurred_date: str = "", reason: str = "") -> str:
        m = self.conn.execute("SELECT * FROM cash_movements WHERE id=? AND company_id=?", (movement_id, self._cid())).fetchone()
        if not m:
            raise ValueError("movimento não encontrado")
        m = dict(m)
        if m["reversed"]:
            raise ValueError("movimento já estornado")
        if m["kind"] not in ("receipt", "payment"):
            raise ValueError("somente recebimentos/pagamentos podem ser estornados")
        occurred_date = validate_date_opt(occurred_date, "data do estorno") or date.today().isoformat()
        self._ensure_period_open(occurred_date, "data do estorno")
        new_kind = "reversal_receipt" if m["kind"] == "receipt" else "reversal_payment"
        principal = int(m.get("principal_cents") or 0) or int(m["amount_cents"])
        mid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO cash_movements(id,financial_entry_id,account_id,kind,amount_cents,
                   occurred_date,description,reverses_movement_id,company_id,principal_cents)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (
                    mid,
                    m["financial_entry_id"],
                    m["account_id"],
                    new_kind,
                    m["amount_cents"],
                    occurred_date,
                    reason or f"Estorno de {m['kind']}",
                    movement_id,
                    self._cid(),
                    principal,
                ),
            )
            self.conn.execute("UPDATE cash_movements SET reversed=1 WHERE id=? AND company_id=?", (movement_id, self._cid()))
            self.conn.execute(
                "UPDATE settlement_adjustments SET reversed=1 WHERE movement_id=? AND company_id=?",
                (movement_id, self._cid()),
            )
            if m.get("financial_entry_id"):
                self.conn.execute(
                    "UPDATE financial_entries SET paid_cents=paid_cents-?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                    (principal, m["financial_entry_id"], self._cid()),
                )
                self._refresh_status(m["financial_entry_id"])
            self.db.audit("cash_movement", movement_id, "reverse", {"reversal_id": mid, "principal_cents": principal})
        return mid

    # -- transferência entre contas próprias (não é receita/despesa) ----------------
    @requires("finance:write")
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
        for account_id, label in ((from_account, "origem"), (to_account, "destino")):
            if not self.conn.execute("SELECT 1 FROM financial_accounts WHERE id=? AND company_id=?", (account_id, self._cid())).fetchone():
                raise ValueError(f"conta de {label} não encontrada")
        occurred_date = validate_date_opt(occurred_date, "data da transferência") or date.today().isoformat()
        self._ensure_period_open(occurred_date, "data da transferência")
        group = new_id()
        out_id, in_id = new_id(), new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO cash_movements(id,account_id,kind,amount_cents,occurred_date,description,transfer_group,company_id)
                   VALUES(?,?, 'transfer_out', ?,?,?,?,?)""",
                (out_id, from_account, amount_cents, occurred_date, description, group, self._cid()),
            )
            self.conn.execute(
                """INSERT INTO cash_movements(id,account_id,kind,amount_cents,occurred_date,description,transfer_group,company_id)
                   VALUES(?,?, 'transfer_in', ?,?,?,?,?)""",
                (in_id, to_account, amount_cents, occurred_date, description, group, self._cid()),
            )
            self.db.audit("cash_movement", group, "transfer", {"amount_cents": amount_cents})
        return out_id, in_id

    # -- cancelamento ------------------------------------------------------------
    @requires("finance:write")
    def cancel_entry(self, entry_id: str, reason: str = "") -> None:
        row = self._get_entry_row(entry_id)
        e = dict(row) if row else None
        if not e:
            raise ValueError("lançamento não encontrado")
        if e.get("sale_id") or e.get("purchase_id"):
            raise ValueError("lançamento vinculado a venda/compra deve ser cancelado pela própria venda/compra")
        self._ensure_period_open(e.get("competence_date") or "", "competência")
        if e["paid_cents"] > 0:
            raise ValueError("lançamento com baixas não pode ser cancelado; estorne as baixas primeiro")
        with self.conn:
            self.conn.execute(
                "UPDATE financial_entries SET status='cancelled', notes=notes||?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                ((f" [cancelado: {reason}]" if reason else ""), entry_id, self._cid()),
            )
            self.db.audit("financial_entry", entry_id, "cancel", {"reason": reason})

    # -- consultas -----------------------------------------------------------------
    @requires("finance:read")
    def cash_movements(self, account_id: str | None = None, limit: int = 200):
        sql = "SELECT * FROM cash_movements WHERE company_id=?"
        args: list = [self._cid()]
        if account_id:
            sql += " AND account_id=?"
            args.append(account_id)
        sql += " ORDER BY occurred_date DESC, created_at DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in self.conn.execute(sql, args)]

    def _cashflow_projection_raw(self, today: str = ""):
        rows = self.conn.execute(
            """SELECT due_date,
                 SUM(CASE WHEN direction='receivable' THEN amount_cents-paid_cents ELSE 0 END) rec,
                 SUM(CASE WHEN direction='payable' THEN amount_cents-paid_cents ELSE 0 END) pag
               FROM financial_entries
               WHERE company_id=? AND status IN ('pending','partial') AND due_date != ''
               GROUP BY due_date ORDER BY due_date""",
            (self._cid(),),
        ).fetchall()
        bal = self._total_balance_raw()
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

    @requires("finance:read")
    def cashflow_projection(self, today: str = ""):
        """Previsto por vencimento (competência/caixa previsto), excluindo cancelados/baixados."""
        return self._cashflow_projection_raw(today)

    @requires("finance:read")
    def overdue(self, today: str):
        return self.list_entries(status=None, overdue_only=True, today=today)

    # -- formas de pagamento -----------------------------------------------------
    @requires("finance:read")
    def list_payment_methods(self, only_active: bool = True):
        sql = "SELECT * FROM payment_methods"
        if only_active:
            sql += " WHERE active=1"
        sql += " ORDER BY name"
        return [dict(r) for r in self.conn.execute(sql)]

    @requires("finance:write")
    def create_payment_method(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise ValueError("nome da forma de pagamento é obrigatório")
        mid = new_id()
        with self.conn:
            self.conn.execute("INSERT INTO payment_methods(id,name) VALUES(?,?)", (mid, name))
        return mid

    # -- recorrências mensais -------------------------------------------------------
    @requires("finance:write")
    def create_recurring(self, direction, amount_cents, n: int, first_due_date: str, interval_months: int = 1, **kw) -> list[str]:
        """n lançamentos mensais (mesmo valor) com vencimentos somando meses (dia limitado ao mês)."""
        if n < 1:
            raise ValueError("número de recorrências deve ser >= 1")
        if interval_months < 1:
            raise ValueError("intervalo deve ser >= 1 mês")
        add_months(first_due_date, 0)  # valida a data antes de qualquer gravação
        ids = []
        group = kw.pop("recurrence_group", "") or new_id()
        with self.conn:
            for i in range(n):
                due = add_months(first_due_date, i * interval_months)
                ids.append(
                    self._create_entry_tx(
                        direction,
                        amount_cents,
                        due_date=due,
                        installment_index=i + 1,
                        installment_total=n,
                        recurrence_group=group,
                        **kw,
                    )
                )
        return ids

    # -- conciliação ------------------------------------------------------------------
    @requires("finance:write")
    def reconcile_movement(self, movement_id: str, reconciled: bool = True) -> None:
        mov = self.conn.execute(
            "SELECT occurred_date FROM cash_movements WHERE id=? AND company_id=?", (movement_id, self._cid())
        ).fetchone()
        if not mov:
            raise ValueError("movimento não encontrado")
        self._ensure_period_open(mov["occurred_date"] or "", "data do movimento")
        with self.conn:
            cur = self.conn.execute(
                "UPDATE cash_movements SET reconciled=? WHERE id=? AND company_id=?",
                (1 if reconciled else 0, movement_id, self._cid()),
            )
            if cur.rowcount == 0:
                raise ValueError("movimento não encontrado")
            self.db.audit("cash_movement", movement_id, "reconcile", {"reconciled": reconciled})

    @requires("finance:read")
    def unreconciled_movements(self, account_id: str | None = None):
        sql = "SELECT * FROM cash_movements WHERE reconciled=0 AND company_id=?"
        args: list = [self._cid()]
        if account_id:
            sql += " AND account_id=?"
            args.append(account_id)
        sql += " ORDER BY occurred_date, created_at"
        return [dict(r) for r in self.conn.execute(sql, args)]

    # -- fechamento contábil gerencial do período -----------------------------------
    def _ensure_period_open(self, iso_date: str, label: str = "data") -> None:
        if not iso_date:
            return
        period = str(iso_date)[:7]
        if self.conn.execute("SELECT 1 FROM financial_closings WHERE company_id=? AND period=?", (self._cid(), period)).fetchone():
            raise ValueError(f"{label} {period} está em período fechado; reabra o período para alterar")

    @requires("finance:read")
    def is_period_closed(self, period: str) -> bool:
        clean = validate_period(period, "período")
        return (
            self.conn.execute("SELECT 1 FROM financial_closings WHERE company_id=? AND period=?", (self._cid(), clean)).fetchone()
            is not None
        )

    @requires("finance:close")
    def close_period(self, period: str, notes: str = "") -> None:
        """Fecha o mês financeiro: bloqueia novas mutações de competência/caixa no período."""
        clean = validate_period(period, "período de fechamento")
        if self.conn.execute("SELECT 1 FROM financial_closings WHERE company_id=? AND period=?", (self._cid(), clean)).fetchone():
            raise ValueError(f"período {clean} já está fechado")
        with self.conn:
            self.conn.execute(
                "INSERT INTO financial_closings(company_id, period, notes) VALUES(?,?,?)",
                (self._cid(), clean, str(notes or "")),
            )
            self.db.audit("financial_closing", clean, "close", {"notes": notes})

    @requires("finance:close")
    def reopen_period(self, period: str, reason: str = "") -> None:
        """Reabre um período fechado (ação auditada; exige motivo opcional)."""
        clean = validate_period(period, "período")
        if not self.conn.execute("SELECT 1 FROM financial_closings WHERE company_id=? AND period=?", (self._cid(), clean)).fetchone():
            raise ValueError(f"período {clean} não está fechado")
        with self.conn:
            self.conn.execute("DELETE FROM financial_closings WHERE company_id=? AND period=?", (self._cid(), clean))
            self.db.audit("financial_closing", clean, "reopen", {"reason": reason})

    @requires("finance:read")
    def list_closings(self):
        return [
            dict(r) for r in self.conn.execute("SELECT * FROM financial_closings WHERE company_id=? ORDER BY period DESC", (self._cid(),))
        ]

    def _income_statement_raw(self, start_date: str, end_date: str) -> dict:
        """DRE gerencial (uso interno: Dashboard reports:read delega para cá)."""
        start = validate_date_opt(start_date, "data inicial")
        end = validate_date_opt(end_date, "data final")
        if not start or not end:
            raise ValueError("informe data inicial e final (AAAA-MM-DD)")
        if start > end:
            raise ValueError("data inicial posterior à data final")

        def _breakdown(direction: str) -> list[dict]:
            rows = self.conn.execute(
                """SELECT e.category_id AS category_id, COALESCE(c.name,'Sem categoria') AS category,
                          COALESCE(SUM(e.amount_cents),0) AS amount_cents
                   FROM financial_entries e LEFT JOIN categories c ON c.id=e.category_id
                   WHERE e.company_id=? AND e.direction=? AND e.status!='cancelled'
                     AND e.competence_date >= ? AND e.competence_date <= ?
                   GROUP BY e.category_id, COALESCE(c.name,'Sem categoria')
                   ORDER BY amount_cents DESC, category""",
                (self._cid(), direction, start, end),
            ).fetchall()
            return [
                {
                    "category_id": r["category_id"],
                    "category": r["category"],
                    "amount_cents": int(r["amount_cents"] or 0),
                }
                for r in rows
            ]

        revenue_rows = _breakdown("receivable")
        expense_rows = _breakdown("payable")
        revenue = sum(x["amount_cents"] for x in revenue_rows)
        expense = sum(x["amount_cents"] for x in expense_rows)
        result = revenue - expense
        return {
            "start_date": start,
            "end_date": end,
            "revenue_cents": revenue,
            "expense_cents": expense,
            "result_cents": result,
            "margin_pct": round(result * 100 / revenue, 2) if revenue else 0.0,
            "revenue_by_category": revenue_rows,
            "expense_by_category": expense_rows,
        }

    @requires("finance:read")
    def income_statement(self, start_date: str, end_date: str) -> dict:
        """DRE gerencial por competência (não substitui demonstrações contábeis oficiais)."""
        return self._income_statement_raw(start_date, end_date)

    # -- encargos por atraso (cálculo informativo; não lança automaticamente) -----
    @requires("finance:read")
    def late_charges(self, entry_id: str, today: str, monthly_rate_pct=0, fine_pct=0) -> dict:
        """Multa (% sobre o saldo) + juros simples pro-rata (saldo × taxa%/mês × dias/30)."""
        row = self._get_entry_row(entry_id)
        if not row:
            raise ValueError("lançamento não encontrado")
        e = dict(row)
        remaining = e["amount_cents"] - e["paid_cents"]
        zero = {"days_overdue": 0, "fine_cents": 0, "interest_cents": 0, "total_cents": remaining}
        if not e.get("due_date") or remaining <= 0 or e["status"] == "cancelled":
            return zero
        days = (date.fromisoformat(today) - date.fromisoformat(e["due_date"])).days
        if days <= 0:
            return zero
        rem = Decimal(remaining)
        fine = int((rem * Decimal(str(fine_pct)) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        interest = int(
            (rem * Decimal(str(monthly_rate_pct)) / 100 * Decimal(days) / Decimal(30)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        return {
            "days_overdue": days,
            "fine_cents": fine,
            "interest_cents": interest,
            "total_cents": remaining + fine + interest,
        }

    @requires("finance:write")
    def apply_late_charges(self, entry_id: str, today: str, monthly_rate_pct=0, fine_pct=0) -> str | None:
        """Lança multa+juros como novo lançamento (mesma direção), idempotente por dia."""
        row = self._get_entry_row(entry_id)
        if not row:
            raise ValueError("lançamento não encontrado")
        entry = dict(row)
        charges = self.late_charges(entry_id, today, monthly_rate_pct=monthly_rate_pct, fine_pct=fine_pct)
        amount = charges["fine_cents"] + charges["interest_cents"]
        if amount <= 0 or charges["days_overdue"] <= 0:
            return None
        marker = f"late_charges:{entry_id}:{today}"
        exists = self.conn.execute(
            "SELECT id FROM financial_entries WHERE notes LIKE ? AND company_id=?", (f"%{marker}%", self._cid())
        ).fetchone()
        if exists:
            return None
        with self.conn:
            return self._create_entry_tx(
                entry["direction"],
                amount,
                party_id=entry.get("party_id"),
                category_id=entry.get("category_id"),
                cost_center_id=entry.get("cost_center_id"),
                account_id=entry.get("account_id"),
                description=f"Encargos de atraso de {entry['number']}",
                due_date=entry.get("due_date", ""),
                competence_date=today,
                notes=marker,
            )

    # -- rateios por centro de custo e relatórios avançados ----------------------
    @requires("finance:write")
    def set_entry_allocations(self, entry_id: str, allocations: list[dict]) -> list[dict]:
        row = self._get_entry_row(entry_id)
        if not row:
            raise ValueError("lançamento não encontrado")
        if not isinstance(allocations, list) or not allocations:
            raise ValueError("informe ao menos um rateio")
        seen: set[str] = set()
        prepared: list[tuple[str, int]] = []
        total = 0
        for item in allocations:
            cc_id = str(item.get("cost_center_id") or "").strip()
            amount = int(item.get("amount_cents", 0))
            if not cc_id or amount <= 0:
                raise ValueError("rateio inválido (centro de custo e valor > 0)")
            if cc_id in seen:
                raise ValueError("centro de custo duplicado no rateio")
            if not self.conn.execute("SELECT 1 FROM cost_centers WHERE id=? AND company_id=?", (cc_id, self._cid())).fetchone():
                raise ValueError("centro de custo não encontrado")
            seen.add(cc_id)
            total += amount
            prepared.append((cc_id, amount))
        if total != int(row["amount_cents"]):
            raise ValueError("soma dos rateios deve igualar o valor do lançamento")
        with self.conn:
            self.conn.execute("DELETE FROM entry_allocations WHERE entry_id=? AND company_id=?", (entry_id, self._cid()))
            for cc_id, amount in prepared:
                self.conn.execute(
                    """INSERT INTO entry_allocations(id, company_id, entry_id, cost_center_id, amount_cents)
                       VALUES(?,?,?,?,?)""",
                    (new_id(), self._cid(), entry_id, cc_id, amount),
                )
            self.db.audit("financial_entry", entry_id, "allocate", {"allocations": len(prepared), "total_cents": total})
        return self.list_allocations(entry_id)

    @requires("finance:read")
    def list_allocations(self, entry_id: str) -> list[dict]:
        if not self._get_entry_row(entry_id):
            return []
        return [
            dict(r)
            for r in self.conn.execute(
                """SELECT a.*, c.name AS cost_center_name FROM entry_allocations a
                   JOIN cost_centers c ON c.id=a.cost_center_id
                   WHERE a.entry_id=? AND a.company_id=? ORDER BY c.name""",
                (entry_id, self._cid()),
            )
        ]

    @requires("finance:read")
    def income_statement_by_cost_center(self, start_date: str, end_date: str) -> dict:
        start = validate_date_opt(start_date, "data inicial")
        end = validate_date_opt(end_date, "data final")
        if not start or not end:
            raise ValueError("informe data inicial e final (AAAA-MM-DD)")
        if start > end:
            raise ValueError("data inicial posterior à data final")
        entries = self.conn.execute(
            """SELECT id, direction, amount_cents, cost_center_id FROM financial_entries
               WHERE company_id=? AND status!='cancelled' AND competence_date >= ? AND competence_date <= ?""",
            (self._cid(), start, end),
        ).fetchall()
        centers: dict[str, dict] = {}

        def bucket(cc_id: str) -> dict:
            key = cc_id or ""
            if key not in centers:
                name = "Sem centro de custo"
                if key:
                    row = self.conn.execute("SELECT name FROM cost_centers WHERE id=?", (key,)).fetchone()
                    name = row["name"] if row else key
                centers[key] = {
                    "cost_center_id": key,
                    "cost_center": name,
                    "revenue_cents": 0,
                    "expense_cents": 0,
                }
            return centers[key]

        for e in entries:
            allocs = self.conn.execute(
                "SELECT cost_center_id, amount_cents FROM entry_allocations WHERE entry_id=? AND company_id=?",
                (e["id"], self._cid()),
            ).fetchall()
            if allocs:
                parts = [(a["cost_center_id"], int(a["amount_cents"])) for a in allocs]
            else:
                parts = [(e["cost_center_id"] or "", int(e["amount_cents"]))]
            for cc_id, amount in parts:
                b = bucket(cc_id)
                if e["direction"] == "receivable":
                    b["revenue_cents"] += amount
                else:
                    b["expense_cents"] += amount
        out = []
        for b in centers.values():
            b["result_cents"] = b["revenue_cents"] - b["expense_cents"]
            out.append(b)
        out.sort(key=lambda x: (x["cost_center_id"] == "", x["cost_center"]))
        total_revenue = sum(c["revenue_cents"] for c in out)
        total_expense = sum(c["expense_cents"] for c in out)
        return {
            "start_date": start,
            "end_date": end,
            "centers": out,
            "total_revenue_cents": total_revenue,
            "total_expense_cents": total_expense,
            "total_result_cents": total_revenue - total_expense,
        }

    @requires("finance:read")
    def cashflow_report(self, start_date: str, end_date: str) -> dict:
        start = validate_date_opt(start_date, "data inicial")
        end = validate_date_opt(end_date, "data final")
        if not start or not end:
            raise ValueError("informe data inicial e final (AAAA-MM-DD)")
        if start > end:
            raise ValueError("data inicial posterior à data final")
        accounts = self.conn.execute(
            "SELECT * FROM financial_accounts WHERE active=1 AND company_id=? ORDER BY name", (self._cid(),)
        ).fetchall()
        by_account = []
        for acc in accounts:
            opening = int(acc["opening_balance_cents"] or 0)
            for kind, amt in self.conn.execute(
                """SELECT kind, SUM(amount_cents) FROM cash_movements
                   WHERE account_id=? AND company_id=? AND occurred_date < ? GROUP BY kind""",
                (acc["id"], self._cid(), start),
            ):
                opening += SIGN[kind] * int(amt or 0)
            sums = {"receipt": 0, "reversal_receipt": 0, "payment": 0, "reversal_payment": 0, "transfer_in": 0, "transfer_out": 0}
            for kind, amt in self.conn.execute(
                """SELECT kind, SUM(amount_cents) FROM cash_movements
                   WHERE account_id=? AND company_id=? AND occurred_date >= ? AND occurred_date <= ? GROUP BY kind""",
                (acc["id"], self._cid(), start, end),
            ):
                if kind in sums:
                    sums[kind] = int(amt or 0)
            receipts = sums["receipt"] - sums["reversal_receipt"]
            payments = sums["payment"] - sums["reversal_payment"]
            transfers = sums["transfer_in"] - sums["transfer_out"]
            closing = opening + receipts - payments + transfers
            by_account.append(
                {
                    "account_id": acc["id"],
                    "account_name": acc["name"],
                    "opening_cents": opening,
                    "receipts_cents": receipts,
                    "payments_cents": payments,
                    "transfers_net_cents": transfers,
                    "closing_cents": closing,
                }
            )
        opening_total = sum(a["opening_cents"] for a in by_account)
        receipts_total = sum(a["receipts_cents"] for a in by_account)
        payments_total = sum(a["payments_cents"] for a in by_account)
        closing_total = sum(a["closing_cents"] for a in by_account)
        return {
            "start_date": start,
            "end_date": end,
            "opening_balance_cents": opening_total,
            "receipts_cents": receipts_total,
            "payments_cents": payments_total,
            "net_cents": receipts_total - payments_total,
            "closing_balance_cents": closing_total,
            "by_account": by_account,
            "projection": self._cashflow_projection_raw(),
        }

    @requires("finance:read")
    def closing_checklist(self, period: str) -> dict:
        clean = validate_period(period, "período")
        pending_rec = self.conn.execute(
            """SELECT COUNT(*) n, COALESCE(SUM(amount_cents-paid_cents),0) total FROM financial_entries
               WHERE company_id=? AND direction='receivable' AND status IN ('pending','partial')
                 AND substr(competence_date,1,7)=?""",
            (self._cid(), clean),
        ).fetchone()
        pending_pay = self.conn.execute(
            """SELECT COUNT(*) n, COALESCE(SUM(amount_cents-paid_cents),0) total FROM financial_entries
               WHERE company_id=? AND direction='payable' AND status IN ('pending','partial')
                 AND substr(competence_date,1,7)=?""",
            (self._cid(), clean),
        ).fetchone()
        closed = (
            self.conn.execute("SELECT 1 FROM financial_closings WHERE company_id=? AND period=?", (self._cid(), clean)).fetchone()
            is not None
        )
        return {
            "period": clean,
            "closed": closed,
            "pending_receivables_count": int(pending_rec["n"]),
            "pending_receivables_cents": int(pending_rec["total"] or 0),
            "pending_payables_count": int(pending_pay["n"]),
            "pending_payables_cents": int(pending_pay["total"] or 0),
        }

    # -- orçamento financeiro gerencial (planejado x realizado) ------------------
    @requires("finance:write")
    def set_budget(
        self,
        period: str,
        amount_cents: int,
        cost_center_id: str | None = None,
        category_id: str | None = None,
        notes: str = "",
    ) -> str:
        clean_period = validate_period(period, "período do orçamento")
        amount = int(amount_cents)
        if amount < 0:
            raise ValueError("valor do orçamento não pode ser negativo")
        center = str(cost_center_id or "").strip()
        category = str(category_id or "").strip()
        if center and not self.conn.execute("SELECT 1 FROM cost_centers WHERE id=? AND company_id=?", (center, self._cid())).fetchone():
            raise ValueError("centro de custo não encontrado")
        if category and not self.conn.execute("SELECT 1 FROM categories WHERE id=? AND company_id=?", (category, self._cid())).fetchone():
            raise ValueError("categoria não encontrada")
        existing = self.conn.execute(
            """SELECT id FROM financial_budgets WHERE company_id=? AND period=?
               AND cost_center_id=? AND category_id=?""",
            (self._cid(), clean_period, center, category),
        ).fetchone()
        with self.conn:
            if existing:
                bid = existing["id"]
                self.conn.execute(
                    """UPDATE financial_budgets SET amount_cents=?, notes=?, updated_at=CURRENT_TIMESTAMP
                       WHERE id=? AND company_id=?""",
                    (amount, str(notes or "").strip(), bid, self._cid()),
                )
                action = "update"
            else:
                bid = new_id()
                self.conn.execute(
                    """INSERT INTO financial_budgets(id, company_id, period, cost_center_id, category_id,
                       amount_cents, notes) VALUES(?,?,?,?,?,?,?)""",
                    (bid, self._cid(), clean_period, center, category, amount, str(notes or "").strip()),
                )
                action = "create"
            self.db.audit(
                "financial_budget",
                bid,
                action,
                {"period": clean_period, "cost_center_id": center, "category_id": category, "amount_cents": amount},
            )
        return bid

    @requires("finance:read")
    def list_budgets(self, period: str | None = None):
        sql = """SELECT b.*, cc.name AS cost_center_name, c.name AS category_name
                 FROM financial_budgets b
                 LEFT JOIN cost_centers cc ON cc.id=b.cost_center_id
                 LEFT JOIN categories c ON c.id=b.category_id
                 WHERE b.company_id=?"""
        args: list = [self._cid()]
        if period:
            sql += " AND b.period=?"
            args.append(validate_period(period, "período do orçamento"))
        sql += " ORDER BY b.period DESC, cc.name, c.name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("finance:write")
    def delete_budget(self, budget_id: str) -> None:
        if not self.conn.execute("SELECT 1 FROM financial_budgets WHERE id=? AND company_id=?", (budget_id, self._cid())).fetchone():
            raise ValueError("orçamento não encontrado")
        with self.conn:
            self.conn.execute("DELETE FROM financial_budgets WHERE id=? AND company_id=?", (budget_id, self._cid()))
            self.db.audit("financial_budget", budget_id, "delete", {})

    @requires("finance:read")
    def budget_vs_actual(self, period: str) -> dict:
        clean = validate_period(period, "período do orçamento")
        entries = self.conn.execute(
            """SELECT id, category_id, cost_center_id, amount_cents FROM financial_entries
               WHERE company_id=? AND direction='payable' AND status!='cancelled'
                 AND substr(competence_date,1,7)=?""",
            (self._cid(), clean),
        ).fetchall()
        parts: list[tuple[str, str, int]] = []
        total_actual = 0
        for e in entries:
            total_actual += int(e["amount_cents"])
            allocs = self.conn.execute(
                "SELECT cost_center_id, amount_cents FROM entry_allocations WHERE entry_id=? AND company_id=?",
                (e["id"], self._cid()),
            ).fetchall()
            if allocs:
                for a in allocs:
                    parts.append((a["cost_center_id"], e["category_id"] or "", int(a["amount_cents"])))
            else:
                parts.append((e["cost_center_id"] or "", e["category_id"] or "", int(e["amount_cents"])))
        budgets = self.conn.execute(
            """SELECT b.*, cc.name AS cost_center_name, c.name AS category_name
               FROM financial_budgets b
               LEFT JOIN cost_centers cc ON cc.id=b.cost_center_id
               LEFT JOIN categories c ON c.id=b.category_id
               WHERE b.company_id=? AND b.period=? ORDER BY cc.name, c.name, b.rowid""",
            (self._cid(), clean),
        ).fetchall()
        items = []
        for b in budgets:
            center = b["cost_center_id"] or ""
            category = b["category_id"] or ""
            actual = sum(amt for pc, pcat, amt in parts if (not center or pc == center) and (not category or pcat == category))
            budgeted = int(b["amount_cents"])
            items.append(
                {
                    "budget_id": b["id"],
                    "cost_center_id": center,
                    "cost_center_name": b["cost_center_name"] or "Todos",
                    "category_id": category,
                    "category_name": b["category_name"] or "Todas",
                    "budget_cents": budgeted,
                    "actual_cents": actual,
                    "variance_cents": budgeted - actual,
                    "variance_pct": round((budgeted - actual) * 100 / budgeted, 2) if budgeted else 0.0,
                    "notes": b["notes"],
                }
            )
        total_budget = sum(i["budget_cents"] for i in items)
        return {
            "period": clean,
            "items": items,
            "total_budget_cents": total_budget,
            "total_actual_cents": total_actual,
            "total_variance_cents": total_budget - total_actual,
        }
