# SPDX-License-Identifier: MIT
"""CRM: partes (clientes/fornecedores/leads/empresas), contatos e oportunidades.

Todas as operações são isoladas pela empresa ativa (`db.company_id()`) e
protegidas por permissões (`crm:read` / `crm:write`).
"""

from __future__ import annotations

from core.domain.dates import validate_date_opt
from core.domain.security import requires
from core.repositories.database import Database, new_id

STAGES = ("qualification", "proposal", "negotiation", "won", "lost")
PARTY_KINDS = ("customer", "supplier", "partner", "lead", "company", "person")
ACTIVITY_KINDS = ("call", "email", "meeting", "task", "note", "follow_up")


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
        if stage not in STAGES:
            raise ValueError(f"etapa inválida: {stage}")
        if not title.strip():
            raise ValueError("título da oportunidade é obrigatório")
        if value_cents < 0:
            raise ValueError("valor da oportunidade não pode ser negativo")
        if not 0 <= probability <= 100:
            raise ValueError("probabilidade deve estar entre 0 e 100")
        if party_id and not self._get_party_row(party_id):
            raise ValueError("parte não encontrada")
        status = "won" if stage == "won" else "lost" if stage == "lost" else "open"
        provided_status = kw.pop("status", None)
        if provided_status is not None and provided_status != status:
            raise ValueError("status é derivado da etapa e não pode ser contraditório")
        expected_close = validate_date_opt(kw.get("expected_close_date", ""), "previsão de fechamento")
        oid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO opportunities(id,party_id,title,stage,value_cents,probability,
                   expected_close_date,source,status,notes,company_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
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
                ),
            )
            self.conn.execute(
                "INSERT INTO opportunity_history(id, opportunity_id, from_stage, to_stage) VALUES(?,?,?,?)",
                (new_id(), oid, "", stage),
            )
            self.db.audit("opportunity", oid, "create", {"stage": stage})
        return oid

    @requires("crm:write")
    def move_opportunity(self, opp_id: str, stage: str) -> None:
        if stage not in STAGES:
            raise ValueError(f"etapa inválida: {stage}")
        current = self.conn.execute("SELECT stage FROM opportunities WHERE id=? AND company_id=?", (opp_id, self._cid())).fetchone()
        if not current:
            raise ValueError("oportunidade não encontrada")
        if current["stage"] == stage:
            return  # idempotente: não polui o histórico
        status = "won" if stage == "won" else "lost" if stage == "lost" else "open"
        with self.conn:
            self.conn.execute(
                "UPDATE opportunities SET stage=?, status=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND company_id=?",
                (stage, status, opp_id, self._cid()),
            )
            self.conn.execute(
                "INSERT INTO opportunity_history(id, opportunity_id, from_stage, to_stage) VALUES(?,?,?,?)",
                (new_id(), opp_id, current["stage"], stage),
            )
            self.db.audit("opportunity", opp_id, "move", {"stage": stage, "from": current["stage"]})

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
    def list_opportunities(self, status: str | None = None, stage: str | None = None):
        sql = "SELECT o.*, p.name AS party_name FROM opportunities o LEFT JOIN parties p ON p.id=o.party_id WHERE o.company_id=?"
        args: list = [self._cid()]
        if status:
            sql += " AND o.status=?"
            args.append(status)
        if stage:
            sql += " AND o.stage=?"
            args.append(stage)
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
        return {
            "by_stage": by_stage,
            "open_value_cents": int(total_open),
            "weighted_expected_cents": (int(weighted_raw) + 50) // 100,  # centavos, ROUND_HALF_UP
            "win_rate_pct": round(won_n * 100 / decided, 2) if decided else 0.0,
            "won_count": won_n,
            "lost_count": lost_n,
            "won_value_cents": int(won_value),
            "lost_value_cents": int(lost_value),
        }

    # -- atividades / histórico / follow-ups -----------------------------------
    @requires("crm:write")
    def log_activity(self, title: str, party_id: str | None = None, kind: str = "note", description: str = "", due_date: str = "") -> str:
        if kind not in ACTIVITY_KINDS:
            raise ValueError(f"tipo de atividade inválido: {kind} (use {'|'.join(ACTIVITY_KINDS)})")
        if not title.strip():
            raise ValueError("título da atividade é obrigatório")
        if party_id and not self._get_party_row(party_id):
            raise ValueError("parte não encontrada")
        due_date = validate_date_opt(due_date, "vencimento")
        aid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO activities(id,party_id,kind,title,description,due_date,company_id) VALUES(?,?,?,?,?,?,?)",
                (aid, party_id, kind, title.strip(), description, due_date, self._cid()),
            )
            self.db.audit("activity", aid, "create", {"kind": kind, "party_id": party_id})
        return aid

    @requires("crm:read")
    def list_activities(self, party_id: str | None = None, only_open: bool = False):
        sql = "SELECT a.*, p.name AS party_name FROM activities a LEFT JOIN parties p ON p.id=a.party_id WHERE a.company_id=?"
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
            self.conn.execute("UPDATE activities SET done=1 WHERE id=? AND company_id=?", (activity_id, self._cid()))
            self.db.audit("activity", activity_id, "complete", {})

    @requires("crm:read")
    def overdue_activities(self, today: str):
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM activities WHERE done=0 AND due_date != '' AND due_date < ? AND company_id=? ORDER BY due_date",
                (today, self._cid()),
            )
        ]
