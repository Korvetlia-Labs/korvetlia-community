# SPDX-License-Identifier: MIT
"""Dashboard e relatórios — agregações sobre dados reais da empresa ativa."""

from __future__ import annotations

from datetime import date

from core.domain.security import requires
from core.repositories.database import Database
from core.services.finance_service import FinanceService


class DashboardService:
    def __init__(self, db: Database, finance: FinanceService):
        self.db = db
        self.conn = db.conn
        self.finance = finance

    def _cid(self) -> str:
        return self.db.company_id()

    def _sum(self, sql: str, args=()) -> int:
        v = self.conn.execute(sql, args).fetchone()[0]
        return int(v or 0)

    @requires("reports:read")
    def summary(self, today: str = "") -> dict:
        today = today or date.today().isoformat()
        month = today[:7]
        cid = self._cid()
        return {
            "balance_cents": self.finance._total_balance_raw(),
            "receivables_open_cents": self._sum(
                "SELECT SUM(amount_cents-paid_cents) FROM financial_entries "
                "WHERE company_id=? AND direction='receivable' AND status IN ('pending','partial')",
                (cid,),
            ),
            "payables_open_cents": self._sum(
                "SELECT SUM(amount_cents-paid_cents) FROM financial_entries "
                "WHERE company_id=? AND direction='payable' AND status IN ('pending','partial')",
                (cid,),
            ),
            "received_this_month_cents": self._sum(
                "SELECT SUM(amount_cents) FROM cash_movements WHERE company_id=? AND kind='receipt' AND substr(occurred_date,1,7)=?",
                (cid, month),
            )
            - self._sum(
                "SELECT SUM(amount_cents) FROM cash_movements "
                "WHERE company_id=? AND kind='reversal_receipt' AND substr(occurred_date,1,7)=?",
                (cid, month),
            ),
            "paid_this_month_cents": self._sum(
                "SELECT SUM(amount_cents) FROM cash_movements WHERE company_id=? AND kind='payment' AND substr(occurred_date,1,7)=?",
                (cid, month),
            )
            - self._sum(
                "SELECT SUM(amount_cents) FROM cash_movements "
                "WHERE company_id=? AND kind='reversal_payment' AND substr(occurred_date,1,7)=?",
                (cid, month),
            ),
            "overdue_receivables_cents": self._sum(
                "SELECT SUM(amount_cents-paid_cents) FROM financial_entries "
                "WHERE company_id=? AND direction='receivable' AND status IN ('pending','partial') AND due_date!='' AND due_date<?",
                (cid, today),
            ),
            "overdue_count": self._sum(
                "SELECT COUNT(*) FROM financial_entries "
                "WHERE company_id=? AND status IN ('pending','partial') AND due_date!='' AND due_date<?",
                (cid, today),
            ),
            "sales_confirmed_cents": self._sum(
                "SELECT SUM(total_cents) FROM sales WHERE company_id=? AND kind='sale' AND status IN ('confirmed','paid')",
                (cid,),
            ),
            "purchases_confirmed_cents": self._sum(
                "SELECT SUM(total_cents) FROM purchases WHERE company_id=? AND status='confirmed'", (cid,)
            ),
            "parties_count": self._sum("SELECT COUNT(*) FROM parties WHERE company_id=? AND archived=0", (cid,)),
            "products_count": self._sum("SELECT COUNT(*) FROM products WHERE company_id=? AND active=1", (cid,)),
            "open_opportunities": self._sum("SELECT COUNT(*) FROM opportunities WHERE company_id=? AND status='open'", (cid,)),
            "low_stock_count": self._sum(
                "SELECT COUNT(*) FROM products WHERE company_id=? AND kind='product' AND active=1 "
                "AND min_stock_milli > 0 AND stock_milli <= min_stock_milli",
                (cid,),
            ),
            "stock_value_cents": sum(
                (int(r["stock_milli"]) * int(r["cost_cents"]) + 500) // 1000
                for r in self.conn.execute(
                    "SELECT stock_milli, cost_cents FROM products WHERE company_id=? AND kind='product' AND stock_milli > 0",
                    (cid,),
                )
            ),
            "active_projects_count": self._sum("SELECT COUNT(*) FROM projects WHERE company_id=? AND status='active'", (cid,)),
            "overdue_activities_count": self._sum(
                "SELECT COUNT(*) FROM activities WHERE company_id=? AND done=0 AND due_date != '' AND due_date < ?",
                (cid, today),
            ),
            "overdue_tasks_count": self._sum(
                """SELECT COUNT(*) FROM project_tasks t JOIN projects p ON p.id=t.project_id
                   WHERE p.company_id=? AND t.done=0 AND t.due_date != '' AND t.due_date < ?
                     AND p.status NOT IN ('done','cancelled')""",
                (cid, today),
            ),
        }

    @requires("reports:read")
    def cashflow_by_month(self, months_back: int = 6, today: str = "") -> list[dict]:
        """Recebido/pago por mês de caixa (occurred_date), meses sem movimento zerados."""
        today = today or date.today().isoformat()
        y, m = int(today[:4]), int(today[5:7])
        cid = self._cid()
        keys = []
        for i in range(months_back - 1, -1, -1):
            mm, yy = m - i, y
            while mm <= 0:
                mm += 12
                yy -= 1
            keys.append(f"{yy:04d}-{mm:02d}")
        out = []
        for k in keys:
            rec = self._sum(
                "SELECT SUM(amount_cents) FROM cash_movements WHERE company_id=? AND kind='receipt' AND substr(occurred_date,1,7)=?",
                (cid, k),
            )
            pag = self._sum(
                "SELECT SUM(amount_cents) FROM cash_movements WHERE company_id=? AND kind='payment' AND substr(occurred_date,1,7)=?",
                (cid, k),
            )
            rr = self._sum(
                "SELECT SUM(amount_cents) FROM cash_movements "
                "WHERE company_id=? AND kind='reversal_receipt' AND substr(occurred_date,1,7)=?",
                (cid, k),
            )
            rp = self._sum(
                "SELECT SUM(amount_cents) FROM cash_movements "
                "WHERE company_id=? AND kind='reversal_payment' AND substr(occurred_date,1,7)=?",
                (cid, k),
            )
            out.append(
                {
                    "month": k,
                    "received_cents": rec - rr,
                    "paid_cents": pag - rp,
                    "net_cents": (rec - rr) - (pag - rp),
                }
            )
        return out

    @requires("reports:read")
    def sales_by_party(self, limit: int = 10):
        rows = self.conn.execute(
            """SELECT p.name party, COALESCE(SUM(s.total_cents),0) total, COUNT(*) n
               FROM sales s JOIN parties p ON p.id=s.party_id
               WHERE s.company_id=? AND s.kind='sale' AND s.status IN ('confirmed','paid')
               GROUP BY p.id ORDER BY total DESC LIMIT ?""",
            (self._cid(), limit),
        ).fetchall()
        return [{"party": r["party"], "total_cents": int(r["total"]), "count": r["n"]} for r in rows]

    @requires("reports:read")
    def expenses_by_category(self):
        rows = self.conn.execute(
            """SELECT COALESCE(c.name,'Sem categoria') cat, COALESCE(SUM(e.amount_cents-e.paid_cents),0) open_cents,
                      COALESCE(SUM(e.paid_cents),0) paid_cents
               FROM financial_entries e LEFT JOIN categories c ON c.id=e.category_id
               WHERE e.company_id=? AND e.direction='payable' AND e.status!='cancelled'
               GROUP BY COALESCE(c.id,'') ORDER BY paid_cents DESC""",
            (self._cid(),),
        ).fetchall()
        return [{"category": r["cat"], "open_cents": int(r["open_cents"]), "paid_cents": int(r["paid_cents"])} for r in rows]

    @requires("reports:read")
    def best_products(self, limit: int = 10):
        rows = self.conn.execute(
            """SELECT pr.name, SUM(si.qty_milli)/1000.0 qty, SUM(si.line_total_cents) total
               FROM sale_items si JOIN products pr ON pr.id=si.product_id
               JOIN sales s ON s.id=si.sale_id
               WHERE s.company_id=? AND s.kind='sale' AND s.status IN ('confirmed','paid')
               GROUP BY pr.id ORDER BY total DESC LIMIT ?""",
            (self._cid(), limit),
        ).fetchall()
        return [{"product": r["name"], "qty": float(r["qty"] or 0), "total_cents": int(r["total"] or 0)} for r in rows]

    @requires("reports:read")
    def projection(self):
        return self.finance._cashflow_projection_raw()

    @requires("reports:read")
    def income_statement(self, start_date: str, end_date: str) -> dict:
        """DRE gerencial (delega ao FinanceService para manter uma única regra)."""
        return self.finance._income_statement_raw(start_date, end_date)
