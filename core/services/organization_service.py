# SPDX-License-Identifier: MIT
"""Estrutura organizacional: empresas, filiais, departamentos, unidades e configurações."""

from __future__ import annotations

from core.domain.security import require_permission
from core.repositories.database import Database, new_id

UNIT_KINDS = ("unit", "department", "team", "division")


class OrganizationService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    # -- empresas --------------------------------------------------------------
    def create_company(
        self,
        name: str,
        legal_name: str = "",
        document: str = "",
        email: str = "",
        phone: str = "",
        address: str = "",
        city: str = "",
        state: str = "",
        zip_code: str = "",
        country: str = "BR",
        active: int = 1,
    ) -> str:
        require_permission(self.db, "admin:companies")
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome da empresa é obrigatório")
        cid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO companies(id, name, legal_name, document, email, phone, address, city, state,
                   zip_code, country, active) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    cid,
                    clean,
                    str(legal_name or "").strip(),
                    str(document or "").strip(),
                    str(email or "").strip(),
                    str(phone or "").strip(),
                    str(address or "").strip(),
                    str(city or "").strip(),
                    str(state or "").strip(),
                    str(zip_code or "").strip(),
                    str(country or "BR").strip() or "BR",
                    1 if active else 0,
                ),
            )
            # depósito principal da nova empresa (multi-depósito)
            self.conn.execute(
                "INSERT INTO warehouses(id, company_id, name, code) VALUES(?,?,?,?)",
                (new_id(), cid, "Depósito Principal", "PRINCIPAL"),
            )
            from core.services.crm_service import ensure_default_stages

            ensure_default_stages(self.conn, cid)
            self.db.audit("company", cid, "create", {"name": clean})
        return cid

    def get_company(self, company_id: str) -> dict | None:
        require_permission(self.db, "admin:companies")
        r = self.conn.execute("SELECT * FROM companies WHERE id=?", (company_id,)).fetchone()
        return dict(r) if r else None

    def list_companies(self, include_inactive: bool = False) -> list[dict]:
        require_permission(self.db, "admin:companies")
        sql = "SELECT * FROM companies WHERE 1=1"
        args: list = []
        if not include_inactive:
            sql += " AND active=1"
        sql += " ORDER BY name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def update_company(self, company_id: str, **kw) -> None:
        require_permission(self.db, "admin:companies")
        current = self.conn.execute("SELECT * FROM companies WHERE id=?", (company_id,)).fetchone()
        if not current:
            raise ValueError("empresa não encontrada")
        allowed = {
            "name",
            "legal_name",
            "document",
            "email",
            "phone",
            "address",
            "city",
            "state",
            "zip_code",
            "country",
            "active",
        }
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        if "name" in kw:
            kw["name"] = str(kw["name"]).strip()
            if not kw["name"]:
                raise ValueError("nome da empresa é obrigatório")
        if "active" in kw:
            kw["active"] = 1 if kw["active"] else 0
            if not kw["active"] and current["active"]:
                other = self.conn.execute("SELECT COUNT(*) FROM companies WHERE active=1 AND id!=?", (company_id,)).fetchone()[0]
                if other == 0:
                    raise ValueError("não é possível desativar a última empresa ativa")
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(  # nosec B608 - colunas filtradas por whitelist
                f"UPDATE companies SET {sets} WHERE id=?",  # nosec B608
                (*kw.values(), company_id),
            )
            self.db.audit("company", company_id, "update", {"fields": list(kw)})

    # -- configurações por empresa ---------------------------------------------
    def set_company_setting(self, company_id: str, key: str, value: str) -> None:
        require_permission(self.db, "admin:settings")
        if not self.conn.execute("SELECT 1 FROM companies WHERE id=?", (company_id,)).fetchone():
            raise ValueError("empresa não encontrada")
        clean_key = str(key or "").strip()
        if not clean_key:
            raise ValueError("chave de configuração é obrigatória")
        with self.conn:
            self.conn.execute(
                """INSERT INTO company_settings(company_id, key, value) VALUES(?,?,?)
                   ON CONFLICT(company_id, key) DO UPDATE SET value=excluded.value""",
                (company_id, clean_key, str(value if value is not None else "")),
            )
            self.db.audit("company_setting", f"{company_id}:{clean_key}", "set", {"company_id": company_id, "key": clean_key})

    def get_company_setting(self, company_id: str, key: str, default: str = "") -> str:
        require_permission(self.db, "admin:settings")
        row = self.conn.execute("SELECT value FROM company_settings WHERE company_id=? AND key=?", (company_id, str(key))).fetchone()
        return row["value"] if row else default

    def list_company_settings(self, company_id: str) -> list[dict]:
        require_permission(self.db, "admin:settings")
        return [
            {"key": r["key"], "value": r["value"]}
            for r in self.conn.execute("SELECT key, value FROM company_settings WHERE company_id=? ORDER BY key", (company_id,))
        ]

    # -- filiais ---------------------------------------------------------------
    def _require_company(self, company_id: str) -> dict:
        row = self.conn.execute("SELECT * FROM companies WHERE id=?", (company_id,)).fetchone()
        if not row:
            raise ValueError("empresa não encontrada")
        return dict(row)

    def create_branch(
        self,
        company_id: str,
        name: str,
        code: str = "",
        address: str = "",
        city: str = "",
        state: str = "",
        active: int = 1,
    ) -> str:
        require_permission(self.db, "admin:branches")
        self._require_company(company_id)
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome da filial é obrigatório")
        clean_code = str(code or "").strip()
        if clean_code and self.conn.execute("SELECT 1 FROM branches WHERE company_id=? AND code=?", (company_id, clean_code)).fetchone():
            raise ValueError("já existe filial com este código nesta empresa")
        bid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO branches(id, company_id, name, code, address, city, state, active)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (
                    bid,
                    company_id,
                    clean,
                    clean_code,
                    str(address or "").strip(),
                    str(city or "").strip(),
                    str(state or "").strip(),
                    1 if active else 0,
                ),
            )
            self.db.audit("branch", bid, "create", {"company_id": company_id, "name": clean, "code": clean_code})
        return bid

    def list_branches(self, company_id: str | None = None, include_inactive: bool = False) -> list[dict]:
        require_permission(self.db, "admin:branches")
        target = company_id or self.db.company_id()
        sql = "SELECT b.*, c.name AS company_name FROM branches b JOIN companies c ON c.id=b.company_id WHERE b.company_id=?"
        args: list = [target]
        if not include_inactive:
            sql += " AND b.active=1"
        sql += " ORDER BY b.name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def get_branch(self, branch_id: str) -> dict | None:
        require_permission(self.db, "admin:branches")
        r = self.conn.execute(
            "SELECT b.*, c.name AS company_name FROM branches b JOIN companies c ON c.id=b.company_id WHERE b.id=?",
            (branch_id,),
        ).fetchone()
        return dict(r) if r else None

    def update_branch(self, branch_id: str, **kw) -> None:
        require_permission(self.db, "admin:branches")
        current = self.conn.execute("SELECT * FROM branches WHERE id=?", (branch_id,)).fetchone()
        if not current:
            raise ValueError("filial não encontrada")
        allowed = {"name", "code", "address", "city", "state", "active"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        if "name" in kw:
            kw["name"] = str(kw["name"]).strip()
            if not kw["name"]:
                raise ValueError("nome da filial é obrigatório")
        if "code" in kw:
            kw["code"] = str(kw["code"] or "").strip()
            if (
                kw["code"]
                and self.conn.execute(
                    "SELECT 1 FROM branches WHERE company_id=? AND code=? AND id!=?",
                    (current["company_id"], kw["code"], branch_id),
                ).fetchone()
            ):
                raise ValueError("já existe filial com este código nesta empresa")
        if "active" in kw:
            kw["active"] = 1 if kw["active"] else 0
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(  # nosec B608 - whitelist
                f"UPDATE branches SET {sets} WHERE id=?",  # nosec B608
                (*kw.values(), branch_id),
            )
            self.db.audit("branch", branch_id, "update", {"fields": list(kw)})

    # -- departamentos ---------------------------------------------------------
    def create_department(self, company_id: str, name: str, branch_id: str | None = None, manager: str = "", active: int = 1) -> str:
        require_permission(self.db, "admin:departments")
        self._require_company(company_id)
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome do departamento é obrigatório")
        branch = str(branch_id).strip() if branch_id else None
        if branch:
            row = self.conn.execute("SELECT company_id FROM branches WHERE id=?", (branch,)).fetchone()
            if not row:
                raise ValueError("filial não encontrada")
            if row["company_id"] != company_id:
                raise ValueError("filial pertence a outra empresa")
        if self.conn.execute("SELECT 1 FROM departments WHERE company_id=? AND name=?", (company_id, clean)).fetchone():
            raise ValueError("já existe departamento com este nome nesta empresa")
        did = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO departments(id, company_id, branch_id, name, manager, active)
                   VALUES(?,?,?,?,?,?)""",
                (did, company_id, branch, clean, str(manager or "").strip(), 1 if active else 0),
            )
            self.db.audit("department", did, "create", {"company_id": company_id, "name": clean, "branch_id": branch})
        return did

    def list_departments(self, company_id: str | None = None, branch_id: str | None = None, include_inactive: bool = False) -> list[dict]:
        require_permission(self.db, "admin:departments")
        target = company_id or self.db.company_id()
        sql = """SELECT d.*, b.name AS branch_name FROM departments d
                 LEFT JOIN branches b ON b.id=d.branch_id WHERE d.company_id=?"""
        args: list = [target]
        if branch_id:
            sql += " AND d.branch_id=?"
            args.append(branch_id)
        if not include_inactive:
            sql += " AND d.active=1"
        sql += " ORDER BY d.name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    # -- unidades organizacionais ----------------------------------------------
    def create_org_unit(
        self,
        company_id: str,
        name: str,
        kind: str = "unit",
        branch_id: str | None = None,
        parent_id: str | None = None,
        code: str = "",
        active: int = 1,
    ) -> str:
        require_permission(self.db, "admin:units")
        self._require_company(company_id)
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome da unidade é obrigatório")
        if kind not in UNIT_KINDS:
            raise ValueError(f"tipo de unidade inválido (use {'|'.join(UNIT_KINDS)})")
        branch = str(branch_id).strip() if branch_id else None
        if branch:
            row = self.conn.execute("SELECT company_id FROM branches WHERE id=?", (branch,)).fetchone()
            if not row:
                raise ValueError("filial não encontrada")
            if row["company_id"] != company_id:
                raise ValueError("filial pertence a outra empresa")
        parent = str(parent_id).strip() if parent_id else None
        if parent:
            row = self.conn.execute("SELECT company_id FROM org_units WHERE id=?", (parent,)).fetchone()
            if not row:
                raise ValueError("unidade-mãe não encontrada")
            if row["company_id"] != company_id:
                raise ValueError("unidade-mãe pertence a outra empresa")
        uid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO org_units(id, company_id, branch_id, parent_id, name, kind, code, active)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (uid, company_id, branch, parent, clean, kind, str(code or "").strip(), 1 if active else 0),
            )
            self.db.audit("org_unit", uid, "create", {"company_id": company_id, "name": clean, "kind": kind, "parent_id": parent})
        return uid

    def list_org_units(self, company_id: str | None = None, branch_id: str | None = None, include_inactive: bool = False) -> list[dict]:
        require_permission(self.db, "admin:units")
        target = company_id or self.db.company_id()
        sql = """SELECT u.*, b.name AS branch_name, p.name AS parent_name
                 FROM org_units u
                 LEFT JOIN branches b ON b.id=u.branch_id
                 LEFT JOIN org_units p ON p.id=u.parent_id
                 WHERE u.company_id=?"""
        args: list = [target]
        if branch_id:
            sql += " AND u.branch_id=?"
            args.append(branch_id)
        if not include_inactive:
            sql += " AND u.active=1"
        sql += " ORDER BY u.name"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def update_org_unit(self, unit_id: str, **kw) -> None:
        require_permission(self.db, "admin:units")
        current = self.conn.execute("SELECT * FROM org_units WHERE id=?", (unit_id,)).fetchone()
        if not current:
            raise ValueError("unidade organizacional não encontrada")
        allowed = {"name", "kind", "branch_id", "parent_id", "code", "active"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        if "name" in kw:
            kw["name"] = str(kw["name"]).strip()
            if not kw["name"]:
                raise ValueError("nome da unidade é obrigatório")
        if "kind" in kw and kw["kind"] not in UNIT_KINDS:
            raise ValueError(f"tipo de unidade inválido (use {'|'.join(UNIT_KINDS)})")
        if "branch_id" in kw and kw["branch_id"]:
            row = self.conn.execute("SELECT company_id FROM branches WHERE id=?", (kw["branch_id"],)).fetchone()
            if not row:
                raise ValueError("filial não encontrada")
            if row["company_id"] != current["company_id"]:
                raise ValueError("filial pertence a outra empresa")
        if "parent_id" in kw and kw["parent_id"]:
            parent_id = kw["parent_id"]
            if parent_id == unit_id:
                raise ValueError("unidade não pode ser pai de si mesma")
            node = parent_id
            seen = set()
            while node:
                if node == unit_id:
                    raise ValueError("hierarquia cíclica não permitida")
                if node in seen:
                    break
                seen.add(node)
                row = self.conn.execute("SELECT company_id, parent_id FROM org_units WHERE id=?", (node,)).fetchone()
                if not row:
                    raise ValueError("unidade-mãe não encontrada")
                if row["company_id"] != current["company_id"]:
                    raise ValueError("unidade-mãe pertence a outra empresa")
                node = row["parent_id"]
        if "active" in kw:
            kw["active"] = 1 if kw["active"] else 0
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(  # nosec B608 - whitelist
                f"UPDATE org_units SET {sets} WHERE id=?",  # nosec B608
                (*kw.values(), unit_id),
            )
            self.db.audit("org_unit", unit_id, "update", {"fields": list(kw)})
