# SPDX-License-Identifier: MIT
"""Consulta e verificação da trilha de auditoria (somente inserção)."""

from __future__ import annotations

from core.domain.security import audit_hash, require_permission
from core.repositories.database import Database


class AuditService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def list_entries(
        self,
        entity: str = "",
        entity_id: str = "",
        action: str = "",
        actor: str = "",
        search: str = "",
        start_date: str = "",
        end_date: str = "",
        company_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict]:
        """Lista entradas filtradas; por padrão restringe à empresa ativa."""
        require_permission(self.db, "audit:read")
        sql = "SELECT * FROM audit_log WHERE 1=1"
        args: list = []
        target_company = company_id or self.db.company_id()
        if target_company:
            sql += " AND company_id=?"
            args.append(target_company)
        if entity:
            sql += " AND entity=?"
            args.append(entity)
        if entity_id:
            sql += " AND entity_id=?"
            args.append(entity_id)
        if action:
            sql += " AND action=?"
            args.append(action)
        if actor:
            sql += " AND actor_username=?"
            args.append(actor)
        if search:
            sql += " AND (entity LIKE ? OR entity_id LIKE ? OR action LIKE ? OR actor_username LIKE ? OR details LIKE ?)"
            args += [f"%{search}%"] * 5
        if start_date:
            sql += " AND created_at >= ?"
            args.append(start_date)
        if end_date:
            sql += " AND created_at <= ?"
            args.append(end_date + (" 23:59:59" if len(end_date) == 10 else ""))
        limit = max(1, min(int(limit), 1000))
        sql += " ORDER BY rowid DESC LIMIT ? OFFSET ?"
        args += [limit, max(0, int(offset))]
        return [dict(r) for r in self.conn.execute(sql, args)]

    def verify_chain(self) -> dict:
        """Verifica a cadeia de hashes das entradas (detecta adulteração/remoção externa)."""
        require_permission(self.db, "audit:read")
        rows = self.conn.execute("SELECT * FROM audit_log ORDER BY rowid").fetchall()
        last_hash = ""
        hashed = 0
        for row in rows:
            stored_hash = row["entry_hash"] or ""
            if not stored_hash:
                continue  # entradas legadas anteriores à cadeia
            expected = audit_hash(
                last_hash,
                row["id"],
                row["entity"],
                row["entity_id"],
                row["action"],
                row["details"],
                row["actor_user_id"] or "",
                row["actor_username"] or "",
                row["company_id"] or "",
                row["created_at"],
            )
            if stored_hash != expected:
                return {"ok": False, "entries": len(rows), "hashed": hashed, "broken_at": row["id"]}
            last_hash = stored_hash
            hashed += 1
        return {"ok": True, "entries": len(rows), "hashed": hashed, "broken_at": None}
