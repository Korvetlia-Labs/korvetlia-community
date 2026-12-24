# SPDX-License-Identifier: MIT
"""Projetos e tarefas — planejamento operacional vinculado ao CRM."""

from __future__ import annotations

from core.domain.dates import validate_date_opt
from core.repositories.database import Database, new_id

STATUSES = ("active", "paused", "done", "cancelled")
PRIORITIES = ("low", "medium", "high", "urgent")


class ProjectService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def create_project(
        self, name: str, party_id: str | None = None, budget_cents: int = 0, start_date: str = "", end_date: str = "", description: str = ""
    ) -> str:
        if not name.strip():
            raise ValueError("nome do projeto é obrigatório")
        if budget_cents < 0:
            raise ValueError("orçamento não pode ser negativo")
        start_date = validate_date_opt(start_date, "data de início")
        end_date = validate_date_opt(end_date, "data de término")
        if start_date and end_date and end_date < start_date:
            raise ValueError("data de término anterior ao início")
        pid = new_id()
        with self.conn:
            number = self.db.next_number("PRJ", "projects")
            self.conn.execute(
                "INSERT INTO projects(id,number,name,party_id,status,budget_cents,start_date,end_date,description) "
                "VALUES(?,?,?,?,'active',?,?,?,?)",
                (pid, number, name.strip(), party_id, budget_cents, start_date, end_date, description),
            )
            self.db.audit("project", pid, "create", {"number": number})
        return pid

    def get_project(self, pid: str):
        r = self.conn.execute(
            "SELECT p.*, c.name AS party_name FROM projects p LEFT JOIN parties c ON c.id=p.party_id WHERE p.id=?",
            (pid,),
        ).fetchone()
        if not r:
            return None
        d = dict(r)
        d["tasks"] = [
            dict(x) for x in self.conn.execute("SELECT * FROM project_tasks WHERE project_id=? ORDER BY done, due_date, created_at", (pid,))
        ]
        return d

    def list_projects(self, status: str | None = None):
        sql = "SELECT p.*, c.name AS party_name FROM projects p LEFT JOIN parties c ON c.id=p.party_id WHERE 1=1"
        args: list = []
        if status:
            sql += " AND p.status=?"
            args.append(status)
        sql += " ORDER BY p.status, p.end_date, p.created_at DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def update_status(self, pid: str, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"status inválido: {status} (use {'|'.join(STATUSES)})")
        if not self.get_project(pid):
            raise ValueError("projeto não encontrado")
        with self.conn:
            self.conn.execute("UPDATE projects SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (status, pid))
            self.db.audit("project", pid, "status", {"status": status})

    def get_task(self, task_id: str):
        r = self.conn.execute("SELECT * FROM project_tasks WHERE id=?", (task_id,)).fetchone()
        return dict(r) if r else None

    def add_task(
        self,
        project_id: str,
        title: str,
        due_date: str = "",
        assignee: str = "",
        priority: str = "medium",
        parent_task_id: str | None = None,
        notes: str = "",
    ) -> str:
        if not self.get_project(project_id):
            raise ValueError("projeto não encontrado")
        if not str(title).strip():
            raise ValueError("título da tarefa é obrigatório")
        if priority not in PRIORITIES:
            raise ValueError(f"prioridade inválida: {priority} (use {'|'.join(PRIORITIES)})")
        due_date = validate_date_opt(due_date, "vencimento")
        parent = str(parent_task_id).strip() if parent_task_id else None
        if parent:
            row = self.conn.execute("SELECT project_id FROM project_tasks WHERE id=?", (parent,)).fetchone()
            if not row:
                raise ValueError("tarefa-mãe não encontrada")
            if row["project_id"] != project_id:
                raise ValueError("tarefa-mãe pertence a outro projeto")
        tid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO project_tasks(id,project_id,title,assignee,due_date,priority,parent_task_id,notes) VALUES(?,?,?,?,?,?,?,?)",
                (tid, project_id, str(title).strip(), assignee, due_date, priority, parent, notes),
            )
            self.db.audit("project_task", tid, "create", {"project_id": project_id, "priority": priority})
        return tid

    def update_task(self, task_id: str, **kw) -> None:
        allowed = {"title", "assignee", "due_date", "priority", "notes"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        current = self.get_task(task_id)
        if not current:
            raise ValueError("tarefa não encontrada")
        if "title" in kw:
            kw["title"] = str(kw["title"]).strip()
            if not kw["title"]:
                raise ValueError("título da tarefa é obrigatório")
        if "priority" in kw and kw["priority"] not in PRIORITIES:
            raise ValueError(f"prioridade inválida: {kw['priority']} (use {'|'.join(PRIORITIES)})")
        if "due_date" in kw:
            kw["due_date"] = validate_date_opt(kw["due_date"], "vencimento")
        sets = ", ".join(f"{k}=?" for k in kw)
        with self.conn:
            self.conn.execute(
                f"UPDATE project_tasks SET {sets} WHERE id=?",
                (*kw.values(), task_id),  # nosec B608
            )
            self.db.audit("project_task", task_id, "update", {"fields": list(kw)})

    def complete_task(self, task_id: str, done: bool = True) -> None:
        if not self.conn.execute("SELECT 1 FROM project_tasks WHERE id=?", (task_id,)).fetchone():
            raise ValueError("tarefa não encontrada")
        with self.conn:
            if done:
                self.conn.execute("UPDATE project_tasks SET done=1, completed_at=CURRENT_TIMESTAMP WHERE id=?", (task_id,))
            else:
                self.conn.execute("UPDATE project_tasks SET done=0, completed_at='' WHERE id=?", (task_id,))
            self.db.audit("project_task", task_id, "complete" if done else "reopen", {})

    def delete_task(self, task_id: str) -> None:
        if not self.get_task(task_id):
            raise ValueError("tarefa não encontrada")
        with self.conn:
            self.conn.execute("DELETE FROM project_tasks WHERE id=?", (task_id,))
            self.db.audit("project_task", task_id, "delete", {})

    def overdue_tasks(self, today: str):
        return [
            dict(r)
            for r in self.conn.execute(
                """SELECT t.*, p.name AS project_name FROM project_tasks t
                   JOIN projects p ON p.id=t.project_id
                   WHERE t.done=0 AND t.due_date != '' AND t.due_date < ?
                     AND p.status NOT IN ('done','cancelled')
                   ORDER BY t.due_date, t.priority""",
                (today,),
            )
        ]

    def progress(self, project_id: str) -> dict:
        row = self.conn.execute(
            "SELECT COUNT(*) total, COALESCE(SUM(done),0) done FROM project_tasks WHERE project_id=?",
            (project_id,),
        ).fetchone()
        total, done = int(row[0]), int(row[1])
        return {"total": total, "done": done, "pct": round(done * 100 / total, 1) if total else 0.0}
