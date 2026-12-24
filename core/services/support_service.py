# SPDX-License-Identifier: MIT
"""Atendimento empresarial local: chamados/tickets, interações, prazos e indicadores."""

from __future__ import annotations

from datetime import date

from core.domain.dates import validate_date_opt
from core.domain.security import current_actor, requires
from core.repositories.database import Database, new_id

PRIORITIES = ("low", "medium", "high", "urgent")
STATUSES = ("open", "in_progress", "waiting", "resolved", "closed", "cancelled")
INTERACTION_KINDS = ("note", "reply", "status", "assignment", "resolution")


class SupportService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def _actor_id(self) -> str | None:
        actor = current_actor.get()
        return actor.get("id") if actor else None

    def _party_belongs(self, party_id: str | None) -> bool:
        if not party_id:
            return True
        return self.conn.execute("SELECT 1 FROM parties WHERE id=? AND company_id=?", (party_id, self._cid())).fetchone() is not None

    def _user_belongs(self, user_id: str | None) -> bool:
        if not user_id:
            return True
        return (
            self.conn.execute("SELECT 1 FROM users WHERE id=? AND company_id=? AND active=1", (user_id, self._cid())).fetchone() is not None
        )

    @requires("support:write")
    def create_ticket(
        self,
        subject: str,
        party_id: str | None = None,
        description: str = "",
        category: str = "geral",
        priority: str = "medium",
        assignee_user_id: str | None = None,
        due_date: str = "",
    ) -> str:
        clean = str(subject or "").strip()
        if not clean:
            raise ValueError("assunto do chamado é obrigatório")
        if priority not in PRIORITIES:
            raise ValueError(f"prioridade inválida: {priority}")
        if not self._party_belongs(party_id):
            raise ValueError("cliente não encontrado")
        if not self._user_belongs(assignee_user_id):
            raise ValueError("responsável não encontrado ou inativo")
        due_date = validate_date_opt(due_date, "prazo")
        tid = new_id()
        with self.conn:
            number = self.db.next_number("SUP", "support_tickets")
            self.conn.execute(
                """INSERT INTO support_tickets(id, company_id, number, party_id, subject, description, category,
                   priority, status, assignee_user_id, due_date) VALUES(?,?,?,?,?,?,?,?,'open',?,?)""",
                (
                    tid,
                    self._cid(),
                    number,
                    party_id,
                    clean,
                    str(description or "").strip(),
                    str(category or "geral").strip() or "geral",
                    priority,
                    assignee_user_id,
                    due_date,
                ),
            )
            self.conn.execute(
                """INSERT INTO ticket_interactions(id, ticket_id, actor_user_id, kind, message)
                   VALUES(?,?,?,'note',?)""",
                (new_id(), tid, self._actor_id(), str(description or "").strip() or "Chamado aberto"),
            )
            self.db.audit("support_ticket", tid, "create", {"number": number, "priority": priority})
        return tid

    @requires("support:read")
    def get_ticket(self, ticket_id: str):
        row = self.conn.execute(
            """SELECT t.*, p.name AS party_name, u.username AS assignee_username
               FROM support_tickets t LEFT JOIN parties p ON p.id=t.party_id
               LEFT JOIN users u ON u.id=t.assignee_user_id
               WHERE t.id=? AND t.company_id=?""",
            (ticket_id, self._cid()),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["interactions"] = [
            dict(r)
            for r in self.conn.execute("SELECT * FROM ticket_interactions WHERE ticket_id=? ORDER BY created_at, rowid", (ticket_id,))
        ]
        return data

    @requires("support:read")
    def list_tickets(
        self,
        status: str | None = None,
        priority: str | None = None,
        party_id: str | None = None,
        assignee_user_id: str | None = None,
        overdue_only: bool = False,
        today: str = "",
    ):
        sql = (
            "SELECT t.*, p.name AS party_name, u.username AS assignee_username FROM support_tickets t "
            "LEFT JOIN parties p ON p.id=t.party_id LEFT JOIN users u ON u.id=t.assignee_user_id "
            "WHERE t.company_id=?"
        )
        args: list = [self._cid()]
        if status:
            sql += " AND t.status=?"
            args.append(status)
        if priority:
            sql += " AND t.priority=?"
            args.append(priority)
        if party_id:
            sql += " AND t.party_id=?"
            args.append(party_id)
        if assignee_user_id:
            sql += " AND t.assignee_user_id=?"
            args.append(assignee_user_id)
        if overdue_only:
            ref = validate_date_opt(today, "data de referência") or date.today().isoformat()
            sql += " AND t.due_date != '' AND t.due_date < ? AND t.status NOT IN ('resolved','closed','cancelled')"
            args.append(ref)
        sql += " ORDER BY CASE t.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, t.created_at"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("support:write")
    def update_ticket(self, ticket_id: str, **kw) -> None:
        allowed = {"subject", "description", "category", "priority", "assignee_user_id", "due_date"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        row = self.conn.execute("SELECT * FROM support_tickets WHERE id=? AND company_id=?", (ticket_id, self._cid())).fetchone()
        if not row:
            raise ValueError("chamado não encontrado")
        if "subject" in kw:
            kw["subject"] = str(kw["subject"]).strip()
            if not kw["subject"]:
                raise ValueError("assunto do chamado é obrigatório")
        if "priority" in kw and kw["priority"] not in PRIORITIES:
            raise ValueError(f"prioridade inválida: {kw['priority']}")
        if "assignee_user_id" in kw and not self._user_belongs(kw["assignee_user_id"]):
            raise ValueError("responsável não encontrado ou inativo")
        if "due_date" in kw:
            kw["due_date"] = validate_date_opt(kw["due_date"], "prazo")
        if "description" in kw:
            kw["description"] = str(kw["description"] or "").strip()
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(
                f"UPDATE support_tickets SET {sets} WHERE id=? AND company_id=?",  # nosec B608
                (*kw.values(), ticket_id, self._cid()),
            )
            self.db.audit("support_ticket", ticket_id, "update", {"fields": list(kw)})

    @requires("support:write")
    def add_interaction(self, ticket_id: str, message: str, kind: str = "note", actor_user_id: str | None = None) -> str:
        if kind not in INTERACTION_KINDS:
            raise ValueError(f"tipo de interação inválido: {kind}")
        if not str(message or "").strip():
            raise ValueError("mensagem da interação é obrigatória")
        if not self.conn.execute("SELECT 1 FROM support_tickets WHERE id=? AND company_id=?", (ticket_id, self._cid())).fetchone():
            raise ValueError("chamado não encontrado")
        iid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO ticket_interactions(id, ticket_id, actor_user_id, kind, message) VALUES(?,?,?,?,?)",
                (iid, ticket_id, actor_user_id or self._actor_id(), kind, str(message).strip()),
            )
            self.conn.execute(
                "UPDATE support_tickets SET updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (ticket_id, self._cid()),
            )
            self.db.audit("support_ticket", ticket_id, "interaction", {"kind": kind})
        return iid

    @requires("support:write")
    def change_status(self, ticket_id: str, status: str, message: str = "") -> None:
        if status not in STATUSES:
            raise ValueError(f"status inválido: {status}")
        row = self.conn.execute("SELECT * FROM support_tickets WHERE id=? AND company_id=?", (ticket_id, self._cid())).fetchone()
        if not row:
            raise ValueError("chamado não encontrado")
        resolved_at = row["resolved_at"]
        closed_at = row["closed_at"]
        if status == "resolved":
            resolved_at = resolved_at or date.today().isoformat() + " 00:00:00"
        elif status == "closed":
            resolved_at = resolved_at or date.today().isoformat() + " 00:00:00"
            closed_at = date.today().isoformat() + " 00:00:00"
        elif status in ("open", "in_progress", "waiting"):
            resolved_at = ""
            closed_at = ""
        with self.conn:
            self.conn.execute(
                """UPDATE support_tickets SET status=?, resolved_at=?, closed_at=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND company_id=?""",
                (status, resolved_at, closed_at, ticket_id, self._cid()),
            )
            self.conn.execute(
                "INSERT INTO ticket_interactions(id, ticket_id, actor_user_id, kind, message) VALUES(?,?,?,?,?)",
                (new_id(), ticket_id, self._actor_id(), "status", str(message or f"Status alterado para {status}").strip()),
            )
            self.db.audit("support_ticket", ticket_id, "status", {"status": status})
        if status in ("resolved", "closed"):
            self.conn.execute(
                """UPDATE support_tickets SET resolved_at=CURRENT_TIMESTAMP,
                   closed_at=CASE WHEN ?='closed' THEN CURRENT_TIMESTAMP ELSE closed_at END WHERE id=?""",
                (status, ticket_id),
            )
            self.conn.commit()

    @requires("support:write")
    def assign_ticket(self, ticket_id: str, assignee_user_id: str | None) -> None:
        if not self._user_belongs(assignee_user_id):
            raise ValueError("responsável não encontrado ou inativo")
        row = self.conn.execute("SELECT * FROM support_tickets WHERE id=? AND company_id=?", (ticket_id, self._cid())).fetchone()
        if not row:
            raise ValueError("chamado não encontrado")
        with self.conn:
            self.conn.execute(
                "UPDATE support_tickets SET assignee_user_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (assignee_user_id, ticket_id, self._cid()),
            )
            self.conn.execute(
                "INSERT INTO ticket_interactions(id, ticket_id, actor_user_id, kind, message) VALUES(?,?,?,?,?)",
                (new_id(), ticket_id, self._actor_id(), "assignment", f"Responsável: {assignee_user_id or 'nenhum'}"),
            )
            self.db.audit("support_ticket", ticket_id, "assign", {"assignee_user_id": assignee_user_id})

    @requires("support:write")
    def rate_ticket(self, ticket_id: str, score: int) -> None:
        value = int(score)
        if not 0 <= value <= 5:
            raise ValueError("avaliação deve estar entre 0 e 5")
        if not self.conn.execute("SELECT 1 FROM support_tickets WHERE id=? AND company_id=?", (ticket_id, self._cid())).fetchone():
            raise ValueError("chamado não encontrado")
        with self.conn:
            self.conn.execute(
                "UPDATE support_tickets SET satisfaction=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (value, ticket_id, self._cid()),
            )
            self.db.audit("support_ticket", ticket_id, "rate", {"score": value})

    @requires("support:read")
    def ticket_metrics(self, today: str = "") -> dict:
        ref = validate_date_opt(today, "data de referência") or date.today().isoformat()
        rows = self.conn.execute(
            "SELECT status, COUNT(*) n FROM support_tickets WHERE company_id=? GROUP BY status", (self._cid(),)
        ).fetchall()
        by_status = {r["status"]: int(r["n"]) for r in rows}
        by_priority = {
            r["priority"]: int(r["n"])
            for r in self.conn.execute(
                "SELECT priority, COUNT(*) n FROM support_tickets WHERE company_id=? GROUP BY priority", (self._cid(),)
            )
        }
        overdue = self.conn.execute(
            """SELECT COUNT(*) FROM support_tickets WHERE company_id=? AND due_date != '' AND due_date < ?
               AND status NOT IN ('resolved','closed','cancelled')""",
            (self._cid(), ref),
        ).fetchone()[0]
        avg_hours = self.conn.execute(
            """SELECT AVG((julianday(resolved_at)-julianday(created_at))*24) FROM support_tickets
               WHERE company_id=? AND resolved_at != ''""",
            (self._cid(),),
        ).fetchone()[0]
        avg_sat = self.conn.execute(
            "SELECT AVG(satisfaction) FROM support_tickets WHERE company_id=? AND satisfaction > 0", (self._cid(),)
        ).fetchone()[0]
        return {
            "total": sum(by_status.values()),
            "by_status": by_status,
            "by_priority": by_priority,
            "overdue": int(overdue or 0),
            "avg_resolution_hours": round(float(avg_hours), 2) if avg_hours is not None else None,
            "avg_satisfaction": round(float(avg_sat), 2) if avg_sat is not None else None,
        }

    @requires("support:read")
    def overdue_tickets(self, today: str = ""):
        return self.list_tickets(overdue_only=True, today=today)
