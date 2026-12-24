# SPDX-License-Identifier: MIT
"""CRM: partes (clientes/fornecedores/leads/empresas), contatos e oportunidades.

Todas as operações são isoladas pela empresa ativa (`db.company_id()`) e
protegidas por permissões (`crm:read` / `crm:write`).
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta

from core.domain.dates import validate_date_opt
from core.domain.security import requires
from core.repositories.database import Database, new_id

STAGES = ("qualification", "proposal", "negotiation", "won", "lost")
PARTY_KINDS = ("customer", "supplier", "partner", "lead", "company", "person")
ACTIVITY_KINDS = ("call", "email", "meeting", "task", "note", "follow_up")
ACTIVITY_PRIORITIES = ("low", "medium", "high", "urgent")
DEFAULT_STAGES = (
    ("qualification", "Qualificação", 20, 1, 0, 0),
    ("proposal", "Proposta", 40, 2, 0, 0),
    ("negotiation", "Negociação", 60, 3, 0, 0),
    ("won", "Ganho", 100, 4, 1, 0),
    ("lost", "Perdido", 0, 5, 0, 1),
)


def _slug_code(text: str) -> str:
    norm = unicodedata.normalize("NFKD", str(text or ""))
    ascii_text = "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()
    code = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    return code[:40]


def ensure_default_stages(conn, company_id: str) -> None:
    """Garante as etapas padrão do pipeline para a empresa (idempotente)."""
    if conn.execute("SELECT 1 FROM pipeline_stages WHERE company_id=? LIMIT 1", (company_id,)).fetchone():
        return
    for code, name, probability, position, is_won, is_lost in DEFAULT_STAGES:
        conn.execute(
            """INSERT OR IGNORE INTO pipeline_stages(id, company_id, code, name, probability, position, is_won, is_lost)
               VALUES(?,?,?,?,?,?,?,?)""",
            (f"stage-{company_id}-{code}", company_id, code, name, probability, position, is_won, is_lost),
        )


def _d(row):
    return dict(row) if row else None


class CrmService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def party_belongs(self, party_id: str | None) -> bool:
        if not party_id:
            return True
        return self.conn.execute("SELECT 1 FROM parties WHERE id=? AND company_id=?", (party_id, self._cid())).fetchone() is not None

    def _get_party_row(self, party_id: str):
        return self.conn.execute("SELECT * FROM parties WHERE id=? AND company_id=?", (party_id, self._cid())).fetchone()

    def _stage_row(self, code: str, active_only: bool = True):
        cid = self._cid()
        if not self.conn.execute("SELECT 1 FROM pipeline_stages WHERE company_id=? LIMIT 1", (cid,)).fetchone():
            ensure_default_stages(self.conn, cid)
        sql = "SELECT * FROM pipeline_stages WHERE company_id=? AND code=?"
        if active_only:
            sql += " AND active=1"
        return self.conn.execute(sql, (cid, code)).fetchone()

    def _user_belongs(self, user_id: str | None) -> bool:
        if not user_id:
            return True
        return (
            self.conn.execute("SELECT 1 FROM users WHERE id=? AND company_id=? AND active=1", (user_id, self._cid())).fetchone() is not None
        )

    # -- partes --------------------------------------------------------------
    @requires("crm:write")
    def create_party(self, name: str, kind: str = "customer", **kw) -> str:
        if kind not in PARTY_KINDS:
            raise ValueError(f"tipo de parte inválido: {kind} (use {'|'.join(PARTY_KINDS)})")
        if not name.strip():
            raise ValueError("nome é obrigatório")
        pid = new_id()
        fields = [
            "document",
            "email",
            "phone",
            "address",
            "city",
            "state",
            "zip_code",
            "country",
            "origin",
            "tags",
            "notes",
        ]
        vals = [kw.get(f, "") for f in fields]
        with self.conn:
            self.conn.execute(
                f"""INSERT INTO parties(id, kind, name, category_id, company_id, {",".join(fields)})
                    VALUES (?,?,?,?,?, {",".join("?" * len(fields))})""",  # nosec B608 - colunas fixas
                (pid, kind, name.strip(), kw.get("category_id"), self._cid(), *vals),
            )
            self.db.audit("party", pid, "create", {"kind": kind})
        return pid

    @requires("crm:write")
    def update_party(self, party_id: str, **kw) -> None:
        allowed = {
            "kind",
            "name",
            "document",
            "email",
            "phone",
            "address",
            "city",
            "state",
            "zip_code",
            "country",
            "origin",
            "category_id",
            "tags",
            "notes",
            "archived",
        }
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        if not self._get_party_row(party_id):
            raise ValueError("parte não encontrada")
        if "kind" in kw and kw["kind"] not in PARTY_KINDS:
            raise ValueError(f"tipo de parte inválido: {kw['kind']} (use {'|'.join(PARTY_KINDS)})")
        if "name" in kw:
            kw["name"] = str(kw["name"]).strip()
            if not kw["name"]:
                raise ValueError("nome é obrigatório")
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(  # nosec B608
                f"UPDATE parties SET {sets} WHERE id=? AND company_id=?",  # nosec B608
                (*kw.values(), party_id, self._cid()),
            )
            self.db.audit("party", party_id, "update", list(kw))

    @requires("crm:write")
    def archive_party(self, party_id: str) -> None:
        self.update_party(party_id, archived=1)

    @requires("crm:read")
    def get_party(self, party_id: str):
        return _d(self._get_party_row(party_id))

    @requires("crm:read")
    def list_parties(self, kind: str | None = None, search: str = "", include_archived: bool = False):
        sql = "SELECT * FROM parties WHERE company_id=?"
        args: list = [self._cid()]
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        if not include_archived:
            sql += " AND archived=0"
        if search:
            sql += " AND (name LIKE ? OR document LIKE ? OR email LIKE ?)"
            args += [f"%{search}%"] * 3
        sql += " ORDER BY name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    # -- contatos --------------------------------------------------------------
    @requires("crm:write")
    def add_contact(self, party_id: str, name: str, **kw) -> str:
        if not self._get_party_row(party_id):
            raise ValueError("contato/empresa não encontrado")
        clean = str(name).strip()
        if not clean:
            raise ValueError("nome do contato é obrigatório")
        cid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO contacts(id,party_id,name,role,email,phone,notes,company_id) VALUES(?,?,?,?,?,?,?,?)",
                (
                    cid,
                    party_id,
                    clean,
                    kw.get("role", ""),
                    kw.get("email", ""),
                    kw.get("phone", ""),
                    kw.get("notes", ""),
                    self._cid(),
                ),
            )
            self.db.audit("contact", cid, "create", {"party_id": party_id})
        return cid

    @requires("crm:read")
    def list_contacts(self, party_id: str):
        return [
            dict(r)
            for r in self.conn.execute(
                """SELECT c.* FROM contacts c JOIN parties p ON p.id=c.party_id
                   WHERE c.party_id=? AND p.company_id=? ORDER BY c.name""",
                (party_id, self._cid()),
            )
        ]

    # -- categorias --------------------------------------------------------------
    @requires("crm:write")
    def create_category(self, kind: str, name: str) -> str:
        if kind not in ("party", "product", "financial"):
            raise ValueError("tipo de categoria inválido (use party|product|financial)")
        clean = str(name).strip()
        if not clean:
            raise ValueError("nome da categoria é obrigatório")
        if self.conn.execute("SELECT 1 FROM categories WHERE kind=? AND name=? AND company_id=?", (kind, clean, self._cid())).fetchone():
            raise ValueError("já existe categoria com este nome")
        cid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO categories(id,kind,name,company_id) VALUES(?,?,?,?)",
                (cid, kind, clean, self._cid()),
            )
            self.db.audit("category", cid, "create", {"kind": kind, "name": clean})
        return cid

    @requires("crm:read")
    def list_categories(self, kind: str | None = None):
        sql = "SELECT * FROM categories WHERE active=1 AND company_id=?"
        args: list = [self._cid()]
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        sql += " ORDER BY kind,name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    # -- oportunidades / pipeline ------------------------------------------------
    @requires("crm:write")
    def create_opportunity(
        self,
        title: str,
        party_id: str | None = None,
        value_cents: int = 0,
        stage: str = "qualification",
        probability: int = 0,
        **kw,
    ) -> str:
        if not title.strip():
            raise ValueError("título da oportunidade é obrigatório")
        if value_cents < 0:
            raise ValueError("valor da oportunidade não pode ser negativo")
        if not 0 <= probability <= 100:
            raise ValueError("probabilidade deve estar entre 0 e 100")
        stage_row = self._stage_row(stage)
        if not stage_row:
            raise ValueError(f"etapa inválida: {stage}")
        if party_id and not self._get_party_row(party_id):
            raise ValueError("parte não encontrada")
        status = "won" if stage_row["is_won"] else "lost" if stage_row["is_lost"] else "open"
        provided_status = kw.pop("status", None)
        if provided_status is not None and provided_status != status:
            raise ValueError("status é derivado da etapa e não pode ser contraditório")
        owner_user_id = kw.get("owner_user_id")
        if owner_user_id and not self._user_belongs(owner_user_id):
            raise ValueError("responsável não encontrado ou inativo")
        expected_close = validate_date_opt(kw.get("expected_close_date", ""), "previsão de fechamento")
        oid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO opportunities(id,party_id,title,stage,value_cents,probability,
                   expected_close_date,source,status,notes,company_id,owner_user_id,owner_name,lost_reason)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    oid,
                    party_id,
                    title.strip(),
                    stage,
                    value_cents,
                    probability,
                    expected_close,
                    kw.get("source", ""),
                    status,
                    kw.get("notes", ""),
                    self._cid(),
                    owner_user_id,
                    str(kw.get("owner_name", "") or "").strip(),
                    str(kw.get("lost_reason", "") or "").strip() if status == "lost" else "",
                ),
            )
            self.conn.execute(
                "INSERT INTO opportunity_history(id, opportunity_id, from_stage, to_stage, reason) VALUES(?,?,?,?,?)",
                (new_id(), oid, "", stage, str(kw.get("lost_reason", "") or "").strip() if status == "lost" else ""),
            )
            self.db.audit("opportunity", oid, "create", {"stage": stage})
        return oid

    @requires("crm:write")
    def move_opportunity(self, opp_id: str, stage: str, lost_reason: str = "") -> None:
        stage_row = self._stage_row(stage)
        if not stage_row:
            raise ValueError(f"etapa inválida: {stage}")
        current = self.conn.execute("SELECT stage, status FROM opportunities WHERE id=? AND company_id=?", (opp_id, self._cid())).fetchone()
        if not current:
            raise ValueError("oportunidade não encontrada")
        if current["stage"] == stage:
            return  # idempotente: não polui o histórico
        status = "won" if stage_row["is_won"] else "lost" if stage_row["is_lost"] else "open"
        reason = str(lost_reason or "").strip() if status == "lost" else ""
        with self.conn:
            self.conn.execute(
                """UPDATE opportunities SET stage=?, status=?, lost_reason=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND company_id=?""",
                (stage, status, reason, opp_id, self._cid()),
            )
            self.conn.execute(
                "INSERT INTO opportunity_history(id, opportunity_id, from_stage, to_stage, reason) VALUES(?,?,?,?,?)",
                (new_id(), opp_id, current["stage"], stage, reason),
            )
            self.db.audit("opportunity", opp_id, "move", {"stage": stage, "from": current["stage"], "reason": reason})

    @requires("crm:write")
    def lose_opportunity(self, opp_id: str, reason: str) -> None:
        clean = str(reason or "").strip()
        if not clean:
            raise ValueError("motivo de perda é obrigatório")
        lost_stage = self.conn.execute(
            "SELECT code FROM pipeline_stages WHERE company_id=? AND is_lost=1 AND active=1 ORDER BY position LIMIT 1",
            (self._cid(),),
        ).fetchone()
        if not lost_stage:
            raise ValueError("nenhuma etapa de perda ativa configurada")
        self.move_opportunity(opp_id, lost_stage["code"], lost_reason=clean)

    @requires("crm:write")
    def assign_opportunity(self, opp_id: str, owner_user_id: str | None = None, owner_name: str = "") -> None:
        if not self.conn.execute("SELECT 1 FROM opportunities WHERE id=? AND company_id=?", (opp_id, self._cid())).fetchone():
            raise ValueError("oportunidade não encontrada")
        if owner_user_id and not self._user_belongs(owner_user_id):
            raise ValueError("responsável não encontrado ou inativo")
        with self.conn:
            self.conn.execute(
                """UPDATE opportunities SET owner_user_id=?, owner_name=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND company_id=?""",
                (owner_user_id, str(owner_name or "").strip(), opp_id, self._cid()),
            )
            self.db.audit("opportunity", opp_id, "assign", {"owner_user_id": owner_user_id, "owner_name": owner_name})

    @requires("crm:read")
    def opportunity_history(self, opp_id: str) -> list[dict]:
        """Linha do tempo de mudanças de etapa de uma oportunidade (mais antiga primeiro)."""
        if not str(opp_id).strip():
            raise ValueError("oportunidade inválida")
        if not self.conn.execute("SELECT 1 FROM opportunities WHERE id=? AND company_id=?", (opp_id, self._cid())).fetchone():
            return []
        return [
            dict(r)
            for r in self.conn.execute("SELECT * FROM opportunity_history WHERE opportunity_id=? ORDER BY changed_at, rowid", (opp_id,))
        ]

    @requires("crm:read")
    def list_opportunities(self, status: str | None = None, stage: str | None = None, owner_user_id: str | None = None):
        sql = (
            "SELECT o.*, p.name AS party_name, u.username AS owner_username FROM opportunities o "
            "LEFT JOIN parties p ON p.id=o.party_id LEFT JOIN users u ON u.id=o.owner_user_id WHERE o.company_id=?"
        )
        args: list = [self._cid()]
        if status:
            sql += " AND o.status=?"
            args.append(status)
        if stage:
            sql += " AND o.stage=?"
            args.append(stage)
        if owner_user_id:
            sql += " AND o.owner_user_id=?"
            args.append(owner_user_id)
        sql += " ORDER BY o.value_cents DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("crm:read")
    def pipeline_summary(self) -> dict:
        cid = self._cid()
        rows = self.conn.execute(
            "SELECT stage, COUNT(*) n, COALESCE(SUM(value_cents),0) total FROM opportunities "
            "WHERE status='open' AND company_id=? GROUP BY stage",
            (cid,),
        ).fetchall()
        by_stage = {r["stage"]: {"count": r["n"], "value_cents": r["total"]} for r in rows}
        total_open = self.conn.execute(
            "SELECT COALESCE(SUM(value_cents),0) FROM opportunities WHERE status='open' AND company_id=?", (cid,)
        ).fetchone()[0]
        weighted_raw = self.conn.execute(
            "SELECT COALESCE(SUM(value_cents * probability),0) FROM opportunities WHERE status='open' AND company_id=?",
            (cid,),
        ).fetchone()[0]
        won_n = self.conn.execute("SELECT COUNT(*) FROM opportunities WHERE status='won' AND company_id=?", (cid,)).fetchone()[0]
        lost_n = self.conn.execute("SELECT COUNT(*) FROM opportunities WHERE status='lost' AND company_id=?", (cid,)).fetchone()[0]
        won_value = self.conn.execute(
            "SELECT COALESCE(SUM(value_cents),0) FROM opportunities WHERE status='won' AND company_id=?", (cid,)
        ).fetchone()[0]
        lost_value = self.conn.execute(
            "SELECT COALESCE(SUM(value_cents),0) FROM opportunities WHERE status='lost' AND company_id=?", (cid,)
        ).fetchone()[0]
        decided = won_n + lost_n
        lost_rows = self.conn.execute(
            """SELECT COALESCE(NULLIF(lost_reason,''),'Não informado') AS reason, COUNT(*) n,
                      COALESCE(SUM(value_cents),0) total
               FROM opportunities WHERE company_id=? AND status='lost'
               GROUP BY COALESCE(NULLIF(lost_reason,''),'Não informado') ORDER BY n DESC, reason""",
            (cid,),
        ).fetchall()
        return {
            "by_stage": by_stage,
            "open_value_cents": int(total_open),
            "weighted_expected_cents": (int(weighted_raw) + 50) // 100,  # centavos, ROUND_HALF_UP
            "win_rate_pct": round(won_n * 100 / decided, 2) if decided else 0.0,
            "won_count": won_n,
            "lost_count": lost_n,
            "won_value_cents": int(won_value),
            "lost_value_cents": int(lost_value),
            "lost_reasons": [{"reason": r["reason"], "count": r["n"], "value_cents": int(r["total"] or 0)} for r in lost_rows],
        }

    # -- atividades / histórico / follow-ups -----------------------------------
    @requires("crm:write")
    def log_activity(
        self,
        title: str,
        party_id: str | None = None,
        kind: str = "note",
        description: str = "",
        due_date: str = "",
        assigned_user_id: str | None = None,
        priority: str = "medium",
        remind_at: str = "",
    ) -> str:
        if kind not in ACTIVITY_KINDS:
            raise ValueError(f"tipo de atividade inválido: {kind} (use {'|'.join(ACTIVITY_KINDS)})")
        if not title.strip():
            raise ValueError("título da atividade é obrigatório")
        if priority not in ACTIVITY_PRIORITIES:
            raise ValueError(f"prioridade inválida: {priority} (use {'|'.join(ACTIVITY_PRIORITIES)})")
        if party_id and not self._get_party_row(party_id):
            raise ValueError("parte não encontrada")
        if assigned_user_id and not self._user_belongs(assigned_user_id):
            raise ValueError("responsável não encontrado ou inativo")
        due_date = validate_date_opt(due_date, "vencimento")
        remind_at = validate_date_opt(remind_at, "lembrete")
        aid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO activities(id,party_id,kind,title,description,due_date,company_id,
                   assigned_user_id,priority,remind_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (
                    aid,
                    party_id,
                    kind,
                    title.strip(),
                    description,
                    due_date,
                    self._cid(),
                    assigned_user_id,
                    priority,
                    remind_at,
                ),
            )
            self.db.audit("activity", aid, "create", {"kind": kind, "party_id": party_id, "priority": priority})
        return aid

    @requires("crm:read")
    def list_activities(self, party_id: str | None = None, only_open: bool = False):
        sql = (
            "SELECT a.*, p.name AS party_name, u.username AS assigned_username FROM activities a "
            "LEFT JOIN parties p ON p.id=a.party_id LEFT JOIN users u ON u.id=a.assigned_user_id WHERE a.company_id=?"
        )
        args: list = [self._cid()]
        if party_id:
            sql += " AND a.party_id=?"
            args.append(party_id)
        if only_open:
            sql += " AND a.done=0"
        sql += " ORDER BY a.done, a.due_date, a.created_at DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("crm:write")
    def complete_activity(self, activity_id: str) -> None:
        if not self.conn.execute("SELECT 1 FROM activities WHERE id=? AND company_id=?", (activity_id, self._cid())).fetchone():
            raise ValueError("atividade não encontrada")
        with self.conn:
            self.conn.execute(
                "UPDATE activities SET done=1, completed_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (activity_id, self._cid()),
            )
            self.db.audit("activity", activity_id, "complete", {})

    @requires("crm:read")
    def upcoming_activities(self, today: str, days: int = 7):
        ref = validate_date_opt(today, "data de referência")
        if not ref:
            raise ValueError("data de referência é obrigatória")
        days = int(days)
        if days < 0:
            raise ValueError("janela de dias não pode ser negativa")
        end = (date.fromisoformat(ref) + timedelta(days=days)).isoformat()
        return [
            dict(r)
            for r in self.conn.execute(
                """SELECT a.*, p.name AS party_name, u.username AS assigned_username FROM activities a
                   LEFT JOIN parties p ON p.id=a.party_id LEFT JOIN users u ON u.id=a.assigned_user_id
                   WHERE a.company_id=? AND a.done=0 AND a.due_date != '' AND a.due_date >= ? AND a.due_date <= ?
                   ORDER BY a.due_date, a.priority""",
                (self._cid(), ref, end),
            )
        ]

    @requires("crm:read")
    def overdue_activities(self, today: str):
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM activities WHERE done=0 AND due_date != '' AND due_date < ? AND company_id=? ORDER BY due_date",
                (today, self._cid()),
            )
        ]

    # -- pipeline configurável ---------------------------------------------------
    @requires("crm:read")
    def list_stages(self, include_inactive: bool = False):
        cid = self._cid()
        if not self.conn.execute("SELECT 1 FROM pipeline_stages WHERE company_id=? LIMIT 1", (cid,)).fetchone():
            ensure_default_stages(self.conn, cid)
            self.conn.commit()
        sql = "SELECT * FROM pipeline_stages WHERE company_id=?"
        args: list = [cid]
        if not include_inactive:
            sql += " AND active=1"
        sql += " ORDER BY position, name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("crm:write")
    def create_stage(
        self,
        name: str,
        code: str = "",
        probability: int = 0,
        position: int | None = None,
        is_won: bool = False,
        is_lost: bool = False,
    ) -> str:
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome da etapa é obrigatório")
        if not 0 <= int(probability) <= 100:
            raise ValueError("probabilidade deve estar entre 0 e 100")
        if is_won and is_lost:
            raise ValueError("etapa não pode ser simultaneamente ganha e perdida")
        cid = self._cid()
        if not self.conn.execute("SELECT 1 FROM pipeline_stages WHERE company_id=? LIMIT 1", (cid,)).fetchone():
            ensure_default_stages(self.conn, cid)
        clean_code = _slug_code(code or clean)
        if not clean_code:
            raise ValueError("código da etapa inválido")
        if self.conn.execute(
            "SELECT 1 FROM pipeline_stages WHERE company_id=? AND (code=? OR name=?)", (cid, clean_code, clean)
        ).fetchone():
            raise ValueError("já existe etapa com este código ou nome")
        if position is None:
            row = self.conn.execute("SELECT COALESCE(MAX(position),0) FROM pipeline_stages WHERE company_id=?", (cid,)).fetchone()
            position = int(row[0]) + 1
        sid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO pipeline_stages(id,company_id,code,name,probability,position,is_won,is_lost,active)
                   VALUES(?,?,?,?,?,?,?,?,1)""",
                (sid, cid, clean_code, clean, int(probability), int(position), 1 if is_won else 0, 1 if is_lost else 0),
            )
            self.db.audit("pipeline_stage", sid, "create", {"code": clean_code, "name": clean})
        return sid

    @requires("crm:write")
    def update_stage(self, stage_id: str, **kw) -> None:
        allowed = {"name", "probability", "position", "is_won", "is_lost", "active"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        row = self.conn.execute("SELECT * FROM pipeline_stages WHERE id=? AND company_id=?", (stage_id, self._cid())).fetchone()
        if not row:
            raise ValueError("etapa não encontrada")
        if "name" in kw:
            kw["name"] = str(kw["name"]).strip()
            if not kw["name"]:
                raise ValueError("nome da etapa é obrigatório")
            if self.conn.execute(
                "SELECT 1 FROM pipeline_stages WHERE company_id=? AND name=? AND id!=?", (self._cid(), kw["name"], stage_id)
            ).fetchone():
                raise ValueError("já existe etapa com este nome")
        if "probability" in kw:
            kw["probability"] = int(kw["probability"])
            if not 0 <= kw["probability"] <= 100:
                raise ValueError("probabilidade deve estar entre 0 e 100")
        if "position" in kw:
            kw["position"] = int(kw["position"])
        won = bool(kw.get("is_won", row["is_won"]))
        lost = bool(kw.get("is_lost", row["is_lost"]))
        if won and lost:
            raise ValueError("etapa não pode ser simultaneamente ganha e perdida")
        for flag in ("is_won", "is_lost", "active"):
            if flag in kw:
                kw[flag] = 1 if kw[flag] else 0
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(
                f"UPDATE pipeline_stages SET {sets} WHERE id=? AND company_id=?",  # nosec B608
                (*kw.values(), stage_id, self._cid()),
            )
            self.db.audit("pipeline_stage", stage_id, "update", {"fields": list(kw)})

    @requires("crm:write")
    def delete_stage(self, stage_id: str) -> None:
        row = self.conn.execute("SELECT * FROM pipeline_stages WHERE id=? AND company_id=?", (stage_id, self._cid())).fetchone()
        if not row:
            raise ValueError("etapa não encontrada")
        in_use = self.conn.execute(
            "SELECT 1 FROM opportunities WHERE company_id=? AND stage=? LIMIT 1", (self._cid(), row["code"])
        ).fetchone()
        if not in_use:
            in_use = self.conn.execute(
                """SELECT 1 FROM opportunity_history h JOIN opportunities o ON o.id=h.opportunity_id
                   WHERE o.company_id=? AND (h.from_stage=? OR h.to_stage=?) LIMIT 1""",
                (self._cid(), row["code"], row["code"]),
            ).fetchone()
        if in_use:
            raise ValueError("etapa em uso por oportunidades/histórico; desative-a em vez de excluir")
        with self.conn:
            self.conn.execute("DELETE FROM pipeline_stages WHERE id=? AND company_id=?", (stage_id, self._cid()))
            self.db.audit("pipeline_stage", stage_id, "delete", {"code": row["code"]})

    # -- leads, timeline e relatórios comerciais ---------------------------------
    @requires("crm:write")
    def convert_lead(self, party_id: str) -> None:
        row = self._get_party_row(party_id)
        if not row:
            raise ValueError("parte não encontrada")
        if row["kind"] != "lead":
            raise ValueError("somente registros do tipo lead podem ser convertidos")
        with self.conn:
            self.conn.execute(
                "UPDATE parties SET kind='customer', updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (party_id, self._cid()),
            )
            self.db.audit("party", party_id, "convert_lead", {"to": "customer"})

    @requires("crm:read")
    def relationship_timeline(self, party_id: str) -> list[dict]:
        if not self._get_party_row(party_id):
            raise ValueError("parte não encontrada")
        cid = self._cid()
        items: list[dict] = []

        def add(kind: str, row_id: str, when: str, title: str, detail: str = "", amount: int | None = None):
            item: dict[str, object] = {"type": kind, "id": row_id, "date": when or "", "title": title, "detail": detail}
            if amount is not None:
                item["amount_cents"] = int(amount)
            items.append(item)

        for r in self.conn.execute(
            "SELECT id, created_at, kind, title, description, due_date FROM activities WHERE company_id=? AND party_id=?",
            (cid, party_id),
        ):
            add("activity", r["id"], r["created_at"], r["title"], f"{r['kind']} · {r['description']}".strip(" ·"))
        for r in self.conn.execute(
            "SELECT id, created_at, title, stage, value_cents FROM opportunities WHERE company_id=? AND party_id=?",
            (cid, party_id),
        ):
            add("opportunity", r["id"], r["created_at"], r["title"], f"etapa {r['stage']}", r["value_cents"])
        for r in self.conn.execute(
            "SELECT id, created_at, number, kind, status, total_cents FROM sales WHERE company_id=? AND party_id=?",
            (cid, party_id),
        ):
            add("sale", r["id"], r["created_at"], f"{r['number']} ({r['kind']})", r["status"], r["total_cents"])
        for r in self.conn.execute(
            "SELECT id, created_at, number, title, status, amount_cents FROM contracts WHERE company_id=? AND party_id=?",
            (cid, party_id),
        ):
            add("contract", r["id"], r["created_at"], f"{r['number']} — {r['title']}", r["status"], r["amount_cents"])
        for r in self.conn.execute(
            "SELECT id, created_at, number, name, status FROM projects WHERE company_id=? AND party_id=?",
            (cid, party_id),
        ):
            add("project", r["id"], r["created_at"], f"{r['number']} — {r['name']}", r["status"])
        for r in self.conn.execute(
            "SELECT id, created_at, title, filename FROM documents WHERE company_id=? AND entity_type='party' AND entity_id=?",
            (cid, party_id),
        ):
            add("document", r["id"], r["created_at"], r["title"], r["filename"])
        for r in self.conn.execute(
            "SELECT id, created_at, number, direction, status, amount_cents FROM financial_entries WHERE company_id=? AND party_id=?",
            (cid, party_id),
        ):
            add("financial_entry", r["id"], r["created_at"], f"{r['number']} ({r['direction']})", r["status"], r["amount_cents"])
        for r in self.conn.execute(
            "SELECT id, created_at, number, title, status, total_cents FROM proposals WHERE company_id=? AND party_id=?",
            (cid, party_id),
        ):
            add("proposal", r["id"], r["created_at"], f"{r['number']} — {r['title']}", r["status"], r["total_cents"])
        items.sort(key=lambda x: (x["date"], x["type"], x["id"]), reverse=True)
        return items

    @requires("crm:read")
    def conversion_report(self) -> dict:
        cid = self._cid()
        rows = self.conn.execute(
            "SELECT status, COUNT(*) n, COALESCE(SUM(value_cents),0) total FROM opportunities WHERE company_id=? GROUP BY status",
            (cid,),
        ).fetchall()
        counts = {r["status"]: {"count": int(r["n"]), "value_cents": int(r["total"])} for r in rows}
        open_data = counts.get("open", {"count": 0, "value_cents": 0})
        won_data = counts.get("won", {"count": 0, "value_cents": 0})
        lost_data = counts.get("lost", {"count": 0, "value_cents": 0})
        decided = won_data["count"] + lost_data["count"]
        summary = self.pipeline_summary()
        return {
            "open_count": open_data["count"],
            "open_value_cents": open_data["value_cents"],
            "won_count": won_data["count"],
            "won_value_cents": won_data["value_cents"],
            "lost_count": lost_data["count"],
            "lost_value_cents": lost_data["value_cents"],
            "win_rate_pct": round(won_data["count"] * 100 / decided, 2) if decided else 0.0,
            "weighted_expected_cents": summary["weighted_expected_cents"],
            "lost_reasons": summary["lost_reasons"],
        }

    @requires("crm:read")
    def forecast_by_month(self) -> list[dict]:
        rows = self.conn.execute(
            """SELECT substr(expected_close_date,1,7) AS month, COUNT(*) n,
                      COALESCE(SUM(value_cents),0) total,
                      COALESCE(SUM(value_cents * probability),0) weighted
               FROM opportunities
               WHERE company_id=? AND status='open' AND expected_close_date != ''
               GROUP BY substr(expected_close_date,1,7) ORDER BY month""",
            (self._cid(),),
        ).fetchall()
        return [
            {
                "month": r["month"],
                "count": int(r["n"]),
                "value_cents": int(r["total"]),
                "weighted_cents": (int(r["weighted"]) + 50) // 100,
            }
            for r in rows
        ]

    @requires("crm:read")
    def owner_performance(self) -> list[dict]:
        rows = self.conn.execute(
            """SELECT COALESCE(NULLIF(o.owner_name,''), u.username, 'Sem responsável') AS owner,
                      COUNT(*) total,
                      SUM(CASE WHEN o.status='open' THEN 1 ELSE 0 END) open_count,
                      COALESCE(SUM(CASE WHEN o.status='open' THEN o.value_cents ELSE 0 END),0) open_value_cents,
                      SUM(CASE WHEN o.status='won' THEN 1 ELSE 0 END) won_count,
                      COALESCE(SUM(CASE WHEN o.status='won' THEN o.value_cents ELSE 0 END),0) won_value_cents,
                      SUM(CASE WHEN o.status='lost' THEN 1 ELSE 0 END) lost_count
               FROM opportunities o LEFT JOIN users u ON u.id=o.owner_user_id
               WHERE o.company_id=? GROUP BY owner ORDER BY won_value_cents DESC, owner""",
            (self._cid(),),
        ).fetchall()
        return [
            {
                "owner": r["owner"],
                "total": int(r["total"]),
                "open_count": int(r["open_count"] or 0),
                "open_value_cents": int(r["open_value_cents"] or 0),
                "won_count": int(r["won_count"] or 0),
                "won_value_cents": int(r["won_value_cents"] or 0),
                "lost_count": int(r["lost_count"] or 0),
            }
            for r in rows
        ]
