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

    # -- contas e centros ------------------------------------------------------
    def create_account(self, name: str, kind: str = "bank", opening_balance_cents: int = 0) -> str:
        if not str(name).strip():
            raise ValueError("nome da conta é obrigatório")
        if kind not in ACCOUNT_KINDS:
            raise ValueError(f"tipo de conta inválido (use {'|'.join(ACCOUNT_KINDS)})")
        try:
            opening = int(opening_balance_cents)
        except (TypeError, ValueError) as exc:
            raise ValueError("saldo inicial deve ser inteiro em centavos") from exc
        aid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO financial_accounts(id,name,kind,opening_balance_cents) VALUES(?,?,?,?)",
                (aid, name.strip(), kind, opening),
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
        clean = str(name).strip()
        if not clean:
            raise ValueError("nome do centro de custo é obrigatório")
        cid = new_id()
        with self.conn:
            self.conn.execute("INSERT INTO cost_centers(id,name) VALUES(?,?)", (cid, clean))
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
        due_date = validate_date_opt(due_date, "vencimento")
        competence_date = validate_date_opt(competence_date, "competência") or date.today().isoformat()
        self._ensure_period_open(competence_date, "competência")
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
                competence_date,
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
                        due_date=add_months(first_due_date, i - 1) if first_due_date else "",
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
        payment_method_id: str | None = None,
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
        if not self.conn.execute("SELECT 1 FROM financial_accounts WHERE id=?", (account_id,)).fetchone():
            raise ValueError("conta financeira não encontrada")
        if payment_method_id and not self.conn.execute("SELECT 1 FROM payment_methods WHERE id=?", (payment_method_id,)).fetchone():
            raise ValueError("forma de pagamento não encontrada")
        occurred_date = validate_date_opt(occurred_date, "data da baixa") or date.today().isoformat()
        self._ensure_period_open(occurred_date, "data da baixa")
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
            if payment_method_id:
                self.conn.execute(
                    "UPDATE financial_entries SET payment_method_id=? WHERE id=?",
                    (payment_method_id, entry_id),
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
        occurred_date = validate_date_opt(occurred_date, "data do estorno") or date.today().isoformat()
        self._ensure_period_open(occurred_date, "data do estorno")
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
        for account_id, label in ((from_account, "origem"), (to_account, "destino")):
            if not self.conn.execute("SELECT 1 FROM financial_accounts WHERE id=?", (account_id,)).fetchone():
                raise ValueError(f"conta de {label} não encontrada")
        occurred_date = validate_date_opt(occurred_date, "data da transferência") or date.today().isoformat()
        self._ensure_period_open(occurred_date, "data da transferência")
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
        if e.get("sale_id") or e.get("purchase_id"):
            raise ValueError("lançamento vinculado a venda/compra deve ser cancelado pela própria venda/compra")
        self._ensure_period_open(e.get("competence_date") or "", "competência")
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
        args: list = []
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

    # -- formas de pagamento -----------------------------------------------------
    def list_payment_methods(self, only_active: bool = True):
        sql = "SELECT * FROM payment_methods"
        if only_active:
            sql += " WHERE active=1"
        sql += " ORDER BY name"
        return [dict(r) for r in self.conn.execute(sql)]

    def create_payment_method(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise ValueError("nome da forma de pagamento é obrigatório")
        mid = new_id()
        with self.conn:
            self.conn.execute("INSERT INTO payment_methods(id,name) VALUES(?,?)", (mid, name))
        return mid

    # -- recorrências mensais -------------------------------------------------------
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
    def reconcile_movement(self, movement_id: str, reconciled: bool = True) -> None:
        mov = self.conn.execute("SELECT occurred_date FROM cash_movements WHERE id=?", (movement_id,)).fetchone()
        if not mov:
            raise ValueError("movimento não encontrado")
        self._ensure_period_open(mov["occurred_date"] or "", "data do movimento")
        with self.conn:
            cur = self.conn.execute(
                "UPDATE cash_movements SET reconciled=? WHERE id=?",
                (1 if reconciled else 0, movement_id),
            )
            if cur.rowcount == 0:
                raise ValueError("movimento não encontrado")
            self.db.audit("cash_movement", movement_id, "reconcile", {"reconciled": reconciled})

    def unreconciled_movements(self, account_id: str | None = None):
        sql = "SELECT * FROM cash_movements WHERE reconciled=0"
        args: list = []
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
        if self.conn.execute("SELECT 1 FROM financial_closings WHERE period=?", (period,)).fetchone():
            raise ValueError(f"{label} {period} está em período fechado; reabra o período para alterar")

    def is_period_closed(self, period: str) -> bool:
        clean = validate_period(period, "período")
        return self.conn.execute("SELECT 1 FROM financial_closings WHERE period=?", (clean,)).fetchone() is not None

    def close_period(self, period: str, notes: str = "") -> None:
        """Fecha o mês financeiro: bloqueia novas mutações de competência/caixa no período."""
        clean = validate_period(period, "período de fechamento")
        if self.conn.execute("SELECT 1 FROM financial_closings WHERE period=?", (clean,)).fetchone():
            raise ValueError(f"período {clean} já está fechado")
        with self.conn:
            self.conn.execute("INSERT INTO financial_closings(period, notes) VALUES(?,?)", (clean, str(notes or "")))
            self.db.audit("financial_closing", clean, "close", {"notes": notes})

    def reopen_period(self, period: str, reason: str = "") -> None:
        """Reabre um período fechado (ação auditada; exige motivo opcional)."""
        clean = validate_period(period, "período")
        if not self.conn.execute("SELECT 1 FROM financial_closings WHERE period=?", (clean,)).fetchone():
            raise ValueError(f"período {clean} não está fechado")
        with self.conn:
            self.conn.execute("DELETE FROM financial_closings WHERE period=?", (clean,))
            self.db.audit("financial_closing", clean, "reopen", {"reason": reason})

    def list_closings(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM financial_closings ORDER BY period DESC")]

    def income_statement(self, start_date: str, end_date: str) -> dict:
        """DRE gerencial por competência (receitas − despesas), excluindo cancelados.

        É um relatório gerencial interno; não substitui demonstrações contábeis
        oficiais nem apuração fiscal.
        """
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
                   WHERE e.direction=? AND e.status!='cancelled'
                     AND e.competence_date >= ? AND e.competence_date <= ?
                   GROUP BY e.category_id, COALESCE(c.name,'Sem categoria')
                   ORDER BY amount_cents DESC, category""",
                (direction, start, end),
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

    # -- encargos por atraso (cálculo informativo; não lança automaticamente) -----
    def late_charges(self, entry_id: str, today: str, monthly_rate_pct=0, fine_pct=0) -> dict:
        """Multa (% sobre o saldo) + juros simples pro-rata (saldo × taxa%/mês × dias/30)."""
        e = self.get_entry(entry_id)
        if not e:
            raise ValueError("lançamento não encontrado")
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

    def apply_late_charges(self, entry_id: str, today: str, monthly_rate_pct=0, fine_pct=0) -> str | None:
        """Lança multa+juros como novo lançamento (mesma direção), idempotente por dia."""
        entry = self.get_entry(entry_id)
        if not entry:
            raise ValueError("lançamento não encontrado")
        charges = self.late_charges(entry_id, today, monthly_rate_pct=monthly_rate_pct, fine_pct=fine_pct)
        amount = charges["fine_cents"] + charges["interest_cents"]
        if amount <= 0 or charges["days_overdue"] <= 0:
            return None
        marker = f"late_charges:{entry_id}:{today}"
        exists = self.conn.execute("SELECT id FROM financial_entries WHERE notes LIKE ?", (f"%{marker}%",)).fetchone()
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
