# SPDX-License-Identifier: MIT
"""Automações locais, notificações offline e agenda empresarial integrada."""

from __future__ import annotations

import json
from datetime import date, timedelta

from core.domain.dates import validate_date_opt
from core.domain.security import requires
from core.repositories.database import Database, new_id

TRIGGER_EVENTS = (
    "overdue_financial_entries",
    "upcoming_activities",
    "expiring_contracts",
    "low_stock",
    "overdue_tickets",
)
ACTIONS = ("notify", "create_activity")


class AutomationService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def _user_belongs(self, user_id: str | None) -> bool:
        if not user_id:
            return True
        return (
            self.conn.execute("SELECT 1 FROM users WHERE id=? AND company_id=? AND active=1", (user_id, self._cid())).fetchone() is not None
        )

    # -- regras -----------------------------------------------------------------
    @requires("automation:write")
    def create_rule(
        self,
        name: str,
        trigger_event: str,
        action_type: str = "notify",
        conditions: dict | None = None,
        action_config: dict | None = None,
        active: bool = True,
    ) -> str:
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome da automação é obrigatório")
        if trigger_event not in TRIGGER_EVENTS:
            raise ValueError(f"gatilho inválido: {trigger_event}")
        if action_type not in ACTIONS:
            raise ValueError(f"ação inválida: {action_type}")
        if self.conn.execute("SELECT 1 FROM automation_rules WHERE company_id=? AND name=?", (self._cid(), clean)).fetchone():
            raise ValueError("já existe automação com este nome")
        conditions = dict(conditions or {})
        action_config = dict(action_config or {})
        if action_config.get("assigned_user_id") and not self._user_belongs(action_config["assigned_user_id"]):
            raise ValueError("responsável da ação não encontrado ou inativo")
        rid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO automation_rules(id, company_id, name, trigger_event, conditions_json,
                   action_type, action_config_json, active) VALUES(?,?,?,?,?,?,?,?)""",
                (
                    rid,
                    self._cid(),
                    clean,
                    trigger_event,
                    json.dumps(conditions, ensure_ascii=False),
                    action_type,
                    json.dumps(action_config, ensure_ascii=False),
                    1 if active else 0,
                ),
            )
            self.db.audit("automation_rule", rid, "create", {"name": clean, "trigger": trigger_event, "action": action_type})
        return rid

    def _public_rule(self, row) -> dict:
        data = dict(row)
        raw_c = data.pop("conditions_json", "{}")
        raw_a = data.pop("action_config_json", "{}")
        try:
            data["conditions"] = json.loads(raw_c or "{}")
        except ValueError:
            data["conditions"] = {}
        try:
            data["action_config"] = json.loads(raw_a or "{}")
        except ValueError:
            data["action_config"] = {}
        return data

    @requires("automation:read")
    def list_rules(self, include_inactive: bool = False):
        sql = "SELECT * FROM automation_rules WHERE company_id=?"
        args: list = [self._cid()]
        if not include_inactive:
            sql += " AND active=1"
        sql += " ORDER BY name"
        return [self._public_rule(r) for r in self.conn.execute(sql, args)]

    @requires("automation:read")
    def get_rule(self, rule_id: str):
        row = self.conn.execute("SELECT * FROM automation_rules WHERE id=? AND company_id=?", (rule_id, self._cid())).fetchone()
        return self._public_rule(row) if row else None

    @requires("automation:write")
    def update_rule(self, rule_id: str, **kw) -> None:
        allowed = {"name", "trigger_event", "action_type", "conditions", "action_config", "active"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        row = self.conn.execute("SELECT * FROM automation_rules WHERE id=? AND company_id=?", (rule_id, self._cid())).fetchone()
        if not row:
            raise ValueError("automação não encontrada")
        data: dict = {}
        if "name" in kw:
            data["name"] = str(kw["name"]).strip()
            if not data["name"]:
                raise ValueError("nome da automação é obrigatório")
            if self.conn.execute(
                "SELECT 1 FROM automation_rules WHERE company_id=? AND name=? AND id!=?",
                (self._cid(), data["name"], rule_id),
            ).fetchone():
                raise ValueError("já existe automação com este nome")
        if "trigger_event" in kw:
            if kw["trigger_event"] not in TRIGGER_EVENTS:
                raise ValueError(f"gatilho inválido: {kw['trigger_event']}")
            data["trigger_event"] = kw["trigger_event"]
        if "action_type" in kw:
            if kw["action_type"] not in ACTIONS:
                raise ValueError(f"ação inválida: {kw['action_type']}")
            data["action_type"] = kw["action_type"]
        if "conditions" in kw:
            data["conditions_json"] = json.dumps(dict(kw["conditions"] or {}), ensure_ascii=False)
        if "action_config" in kw:
            config = dict(kw["action_config"] or {})
            if config.get("assigned_user_id") and not self._user_belongs(config["assigned_user_id"]):
                raise ValueError("responsável da ação não encontrado ou inativo")
            data["action_config_json"] = json.dumps(config, ensure_ascii=False)
        if "active" in kw:
            data["active"] = 1 if kw["active"] else 0
        sets = ", ".join(f"{k}=?" for k in data) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(
                f"UPDATE automation_rules SET {sets} WHERE id=? AND company_id=?",  # nosec B608
                (*data.values(), rule_id, self._cid()),
            )
            self.db.audit("automation_rule", rule_id, "update", {"fields": list(data)})

    @requires("automation:write")
    def delete_rule(self, rule_id: str) -> None:
        if not self.conn.execute("SELECT 1 FROM automation_rules WHERE id=? AND company_id=?", (rule_id, self._cid())).fetchone():
            raise ValueError("automação não encontrada")
        with self.conn:
            self.conn.execute("DELETE FROM automation_rules WHERE id=? AND company_id=?", (rule_id, self._cid()))
            self.db.audit("automation_rule", rule_id, "delete", {})

    # -- avaliação --------------------------------------------------------------
    def _targets(self, rule: dict, today: str) -> list[dict]:
        event = rule["trigger_event"]
        cond = rule["conditions"]

        def end_plus(days: int) -> str:
            return (date.fromisoformat(today) + timedelta(days=int(days))).isoformat()

        targets: list[dict] = []
        if event == "overdue_financial_entries":
            min_days = max(0, int(cond.get("min_days_overdue", 1)))
            rows = self.conn.execute(
                """SELECT id, number, direction, description, amount_cents, paid_cents, due_date
                   FROM financial_entries WHERE company_id=? AND status IN ('pending','partial')
                     AND due_date != '' AND due_date < ?""",
                (self._cid(), today),
            ).fetchall()
            for r in rows:
                days = (date.fromisoformat(today) - date.fromisoformat(r["due_date"])).days
                if days >= min_days:
                    targets.append(
                        {
                            "entity_type": "financial_entry",
                            "entity_id": r["id"],
                            "title": f"Título vencido {r['number']}",
                            "message": f"{r['description'] or r['direction']} vencido há {days} dia(s).",
                        }
                    )
        elif event == "upcoming_activities":
            days = max(0, int(cond.get("days_ahead", 7)))
            rows = self.conn.execute(
                """SELECT id, title, due_date FROM activities
                   WHERE company_id=? AND done=0 AND due_date != '' AND due_date >= ? AND due_date <= ?
                     AND title NOT LIKE 'Automação:%'""",
                (self._cid(), today, end_plus(days)),
            ).fetchall()
            for r in rows:
                targets.append(
                    {
                        "entity_type": "activity",
                        "entity_id": r["id"],
                        "title": f"Atividade próxima: {r['title']}",
                        "message": f"Vencimento em {r['due_date']}.",
                    }
                )
        elif event == "expiring_contracts":
            days = max(0, int(cond.get("days_ahead", 30)))
            rows = self.conn.execute(
                """SELECT id, number, title, end_date FROM contracts
                   WHERE company_id=? AND status='active' AND end_date != '' AND end_date >= ? AND end_date <= ?""",
                (self._cid(), today, end_plus(days)),
            ).fetchall()
            for r in rows:
                targets.append(
                    {
                        "entity_type": "contract",
                        "entity_id": r["id"],
                        "title": f"Contrato expirando: {r['number']}",
                        "message": f"{r['title']} termina em {r['end_date']}.",
                    }
                )
        elif event == "low_stock":
            rows = self.conn.execute(
                """SELECT id, sku, name, stock_milli, min_stock_milli FROM products
                   WHERE company_id=? AND kind='product' AND active=1
                     AND min_stock_milli > 0 AND stock_milli <= min_stock_milli""",
                (self._cid(),),
            ).fetchall()
            for r in rows:
                targets.append(
                    {
                        "entity_type": "product",
                        "entity_id": r["id"],
                        "title": f"Estoque baixo: {r['name']}",
                        "message": f"SKU {r['sku']} abaixo do mínimo ({r['stock_milli']}/{r['min_stock_milli']} milésimos).",
                    }
                )
        elif event == "overdue_tickets":
            rows = self.conn.execute(
                """SELECT id, number, subject, due_date FROM support_tickets
                   WHERE company_id=? AND due_date != '' AND due_date < ?
                     AND status NOT IN ('resolved','closed','cancelled')""",
                (self._cid(), today),
            ).fetchall()
            for r in rows:
                targets.append(
                    {
                        "entity_type": "support_ticket",
                        "entity_id": r["id"],
                        "title": f"Chamado atrasado {r['number']}",
                        "message": f"{r['subject']} venceu em {r['due_date']}.",
                    }
                )
        return targets

    @requires("automation:write")
    def evaluate_all(self, today: str = "") -> dict:
        ref = validate_date_opt(today, "data de referência") or date.today().isoformat()
        rules = [
            dict(r)
            for r in self.conn.execute("SELECT * FROM automation_rules WHERE company_id=? AND active=1 ORDER BY name", (self._cid(),))
        ]
        created = skipped = failed = 0
        runs: list[dict] = []
        for raw in rules:
            rule = self._public_rule(raw)
            try:
                targets = self._targets(rule, ref)
                made = 0
                for target in targets:
                    dedupe = f"auto:{rule['id']}:{target['entity_type']}:{target['entity_id']}:{ref}"
                    if rule["action_type"] == "notify":
                        cfg = rule["action_config"]
                        title = str(cfg.get("title") or f"[{rule['name']}] {target['title']}")
                        message = str(cfg.get("message") or target["message"])
                        with self.conn:
                            cur = self.conn.execute(
                                """INSERT OR IGNORE INTO notifications(id, company_id, user_id, title, message,
                                   kind, entity_type, entity_id, dedupe_key) VALUES(?,?,?,?,?,?,?,?,?)""",
                                (
                                    new_id(),
                                    self._cid(),
                                    cfg.get("user_id"),
                                    title,
                                    message,
                                    "automation",
                                    target["entity_type"],
                                    target["entity_id"],
                                    dedupe,
                                ),
                            )
                            made += 1 if cur.rowcount else 0
                    else:
                        cfg = rule["action_config"]
                        title = str(cfg.get("title") or f"Automação: {target['title']}")[:200]
                        exists = self.conn.execute(
                            "SELECT 1 FROM activities WHERE company_id=? AND title=? AND kind='task' AND due_date=?",
                            (self._cid(), title, ref),
                        ).fetchone()
                        if not exists:
                            with self.conn:
                                self.conn.execute(
                                    """INSERT INTO activities(id, kind, title, description, due_date, company_id,
                                       assigned_user_id, priority) VALUES(?,'task',?,?,?,?,?,?)""",
                                    (
                                        new_id(),
                                        title,
                                        target["message"],
                                        ref,
                                        self._cid(),
                                        cfg.get("assigned_user_id"),
                                        cfg.get("priority", "medium"),
                                    ),
                                )
                            made += 1
                created += made
                skipped += max(len(targets) - made, 0)
                status = "success" if made else "skipped"
                summary = f"{len(targets)} alvo(s); {made} criado(s)"
            except Exception as exc:  # falha em uma regra não impede as demais
                status = "failed"
                summary = f"falha: {exc}"
                failed += 1
            run_id = new_id()
            with self.conn:
                self.conn.execute(
                    "INSERT INTO automation_runs(id, company_id, rule_id, status, summary) VALUES(?,?,?,?,?)",
                    (run_id, self._cid(), rule["id"], status, summary),
                )
                self.conn.execute(
                    "UPDATE automation_rules SET last_run_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                    (rule["id"], self._cid()),
                )
            runs.append({"id": run_id, "rule_id": rule["id"], "name": rule["name"], "status": status, "summary": summary})
        self.db.audit("automation", "evaluate", "run", {"rules": len(rules), "created": created, "failed": failed})
        return {"date": ref, "rules": len(rules), "created": created, "skipped": skipped, "failed": failed, "runs": runs}

    @requires("automation:read")
    def list_runs(self, rule_id: str | None = None, limit: int = 100):
        sql = "SELECT * FROM automation_runs WHERE company_id=?"
        args: list = [self._cid()]
        if rule_id:
            sql += " AND rule_id=?"
            args.append(rule_id)
        sql += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        args.append(max(1, min(int(limit), 1000)))
        return [dict(r) for r in self.conn.execute(sql, args)]

    # -- notificações -----------------------------------------------------------
    @requires("automation:read")
    def list_notifications(self, unread_only: bool = False, limit: int = 100):
        sql = "SELECT * FROM notifications WHERE company_id=?"
        args: list = [self._cid()]
        if unread_only:
            sql += " AND read_at=''"
        sql += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        args.append(max(1, min(int(limit), 1000)))
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("automation:write")
    def mark_notification_read(self, notification_id: str) -> None:
        if not self.conn.execute("SELECT 1 FROM notifications WHERE id=? AND company_id=?", (notification_id, self._cid())).fetchone():
            raise ValueError("notificação não encontrada")
        with self.conn:
            self.conn.execute(
                "UPDATE notifications SET read_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=? AND read_at=''",
                (notification_id, self._cid()),
            )
            self.db.audit("notification", notification_id, "read", {})

    @requires("automation:write")
    def mark_all_notifications_read(self) -> int:
        with self.conn:
            cur = self.conn.execute(
                "UPDATE notifications SET read_at=CURRENT_TIMESTAMP WHERE company_id=? AND read_at=''",
                (self._cid(),),
            )
            self.db.audit("notification", "all", "read", {"count": cur.rowcount})
            return int(cur.rowcount)

    # -- agenda integrada -------------------------------------------------------
    @requires("reports:read")
    def agenda(self, start_date: str, end_date: str, assigned_user_id: str | None = None) -> list[dict]:
        start = validate_date_opt(start_date, "data inicial")
        end = validate_date_opt(end_date, "data final")
        if not start or not end:
            raise ValueError("informe data inicial e final (AAAA-MM-DD)")
        if start > end:
            raise ValueError("data inicial posterior à data final")
        cid = self._cid()
        items: list[dict] = []

        def add(kind: str, row_id: str, when: str, title: str, detail: str, status: str):
            items.append({"type": kind, "id": row_id, "date": when, "title": title, "detail": detail, "status": status})

        act_filter = " AND a.assigned_user_id=?" if assigned_user_id else ""
        for r in self.conn.execute(
            f"""SELECT a.*, p.name AS party_name FROM activities a LEFT JOIN parties p ON p.id=a.party_id
                WHERE a.company_id=? AND a.done=0 AND a.due_date >= ? AND a.due_date <= ?{act_filter}""",  # nosec B608
            (cid, start, end, *([assigned_user_id] if assigned_user_id else [])),
        ):
            add("activity", r["id"], r["due_date"], r["title"], r["party_name"] or r["kind"], r["kind"])
        task_filter = " AND t.assignee=?" if assigned_user_id else ""
        for r in self.conn.execute(
            f"""SELECT t.*, p.name AS project_name FROM project_tasks t JOIN projects p ON p.id=t.project_id
                WHERE p.company_id=? AND t.done=0 AND t.due_date >= ? AND t.due_date <= ?{task_filter}""",  # nosec B608
            (cid, start, end, *([assigned_user_id] if assigned_user_id else [])),
        ):
            add("task", r["id"], r["due_date"], r["title"], r["project_name"], r["priority"])
        for r in self.conn.execute(
            """SELECT e.*, p.name AS party_name FROM financial_entries e LEFT JOIN parties p ON p.id=e.party_id
               WHERE e.company_id=? AND e.status IN ('pending','partial') AND e.due_date >= ? AND e.due_date <= ?""",
            (cid, start, end),
        ):
            add(
                "financial_entry",
                r["id"],
                r["due_date"],
                f"{r['number']} — {r['description'] or r['direction']}",
                r["party_name"] or r["direction"],
                r["status"],
            )
        for r in self.conn.execute(
            """SELECT c.*, p.name AS party_name FROM contracts c LEFT JOIN parties p ON p.id=c.party_id
               WHERE c.company_id=? AND c.status='active' AND c.end_date >= ? AND c.end_date <= ?""",
            (cid, start, end),
        ):
            add("contract", r["id"], r["end_date"], f"{r['number']} — {r['title']}", r["party_name"] or "contrato", r["status"])
        ticket_filter = " AND t.assignee_user_id=?" if assigned_user_id else ""
        for r in self.conn.execute(
            f"""SELECT t.*, p.name AS party_name FROM support_tickets t LEFT JOIN parties p ON p.id=t.party_id
                WHERE t.company_id=? AND t.due_date >= ? AND t.due_date <= ?
                  AND t.status NOT IN ('resolved','closed','cancelled'){ticket_filter}""",  # nosec B608
            (cid, start, end, *([assigned_user_id] if assigned_user_id else [])),
        ):
            add("ticket", r["id"], r["due_date"], f"{r['number']} — {r['subject']}", r["party_name"] or r["category"], r["status"])
        items.sort(key=lambda x: (x["date"], x["type"], x["title"]))
        return items
