# SPDX-License-Identifier: MIT
"""Autenticação local, sessões, usuários, papéis e permissões.

Senhas usam PBKDF2-HMAC-SHA256 com salt aleatório; sessões guardam apenas o
hash SHA-256 do token. Não há dependência de rede. O primeiro administrador é
criado por `bootstrap_admin` somente quando ainda não existe nenhum usuário;
instalações antigas sem usuários permanecem em modo compatibilidade.
"""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from core.domain.security import (
    ALL_PERMISSIONS,
    AuthenticationError,
    AuthorizationError,
    actor_context,
    hash_password,
    is_valid_permission,
    require_permission,
    reset_actor_context,
    validate_password,
    validate_username,
    verify_password,
)
from core.repositories.database import Database, new_id

_DUMMY_HASH = hash_password("korvetlia-timing-dummy")
PUBLIC_USER_COLS = (
    "u.id, u.username, u.name, u.email, u.role_id, r.name AS role_name, u.company_id, "
    "u.active, u.must_change_password, u.failed_attempts, u.locked_until, u.last_login_at, "
    "u.created_at, u.updated_at"
)


def _parse_dt(value: str) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _token_hash(token: str) -> str:
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


class AuthService:
    MAX_FAILED_ATTEMPTS = 5
    LOCK_MINUTES = 15
    SESSION_HOURS = 12
    RESET_TOKEN_MINUTES = 15

    def __init__(self, db: Database, clock: Callable[[], datetime] | None = None):
        self.db = db
        self.conn = db.conn
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    # -- utilidades ------------------------------------------------------------
    def _now(self) -> datetime:
        dt = self._clock()
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    def has_users(self) -> bool:
        return self.conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None

    def _public(self, user_id: str) -> dict | None:
        row = self.conn.execute(
            f"SELECT {PUBLIC_USER_COLS} FROM users u JOIN roles r ON r.id=u.role_id WHERE u.id=?",  # nosec B608
            (user_id,),  # nosec B608
        ).fetchone()
        return dict(row) if row else None

    def _role_perms(self, role_id: str) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT permission FROM role_permissions WHERE role_id=?", (role_id,))}

    def _is_admin_role(self, role_id: str) -> bool:
        perms = self._role_perms(role_id)
        return "*" in perms or "admin:*" in perms or "admin:users" in perms

    def _active_admin_count(self, exclude_user_id: str | None = None) -> int:
        rows = self.conn.execute("""SELECT u.id, u.role_id FROM users u WHERE u.active=1""").fetchall()
        count = 0
        for row in rows:
            if row["id"] == exclude_user_id:
                continue
            if self._is_admin_role(row["role_id"]):
                count += 1
        return count

    def _validate_company(self, company_id: str, require_active: bool = True) -> str:
        clean = str(company_id or "").strip() or "default"
        row = self.conn.execute("SELECT id, active FROM companies WHERE id=?", (clean,)).fetchone()
        if not row:
            raise ValueError("empresa não encontrada")
        if require_active and not row["active"]:
            raise ValueError("empresa inativa")
        return clean

    def _role_exists(self, role_id: str) -> bool:
        return self.conn.execute("SELECT 1 FROM roles WHERE id=?", (role_id,)).fetchone() is not None

    # -- bootstrap -------------------------------------------------------------
    def bootstrap_admin(self, username: str, name: str, password: str, company_id: str = "default", email: str = "") -> str:
        """Cria o primeiro administrador. Permitido somente se ainda não há usuários."""
        if self.has_users():
            raise ValueError("já existem usuários cadastrados; use um administrador para criar novos usuários")
        username = validate_username(username)
        clean_name = str(name or "").strip()
        if not clean_name:
            raise ValueError("nome do usuário é obrigatório")
        validate_password(password)
        company = self._validate_company(company_id)
        uid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO users(id, username, name, email, password_hash, role_id, company_id, active)
                   VALUES(?,?,?,?,?,?,?,1)""",
                (uid, username, clean_name, str(email or "").strip(), hash_password(password), "role-admin", company),
            )
            self.db.audit("user", uid, "bootstrap_admin", {"username": username, "company_id": company})
        return uid

    # -- usuários --------------------------------------------------------------
    def create_user(
        self,
        username: str,
        name: str,
        password: str,
        role_id: str = "role-operator",
        email: str = "",
        company_id: str = "default",
        must_change_password: bool = False,
    ) -> str:
        require_permission(self.db, "admin:users")
        username = validate_username(username)
        clean_name = str(name or "").strip()
        if not clean_name:
            raise ValueError("nome do usuário é obrigatório")
        validate_password(password)
        if not self._role_exists(role_id):
            raise ValueError("perfil de acesso não encontrado")
        company = self._validate_company(company_id)
        if self.conn.execute("SELECT 1 FROM users WHERE username=? COLLATE NOCASE", (username,)).fetchone():
            raise ValueError("nome de usuário já está em uso")
        uid = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO users(id, username, name, email, password_hash, role_id, company_id, active, must_change_password)
                   VALUES(?,?,?,?,?,?,?,1,?)""",
                (
                    uid,
                    username,
                    clean_name,
                    str(email or "").strip(),
                    hash_password(password),
                    role_id,
                    company,
                    1 if must_change_password else 0,
                ),
            )
            self.db.audit("user", uid, "create", {"username": username, "role_id": role_id, "company_id": company})
        return uid

    def list_users(self) -> list[dict]:
        require_permission(self.db, "admin:users")
        rows = self.conn.execute(  # nosec B608
            f"SELECT {PUBLIC_USER_COLS} FROM users u JOIN roles r ON r.id=u.role_id ORDER BY u.username"  # nosec B608
        ).fetchall()
        return [dict(r) for r in rows]

    def get_user(self, user_id: str) -> dict | None:
        require_permission(self.db, "admin:users")
        return self._public(user_id)

    def update_user(self, user_id: str, **kw) -> None:
        require_permission(self.db, "admin:users")
        current = self.conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not current:
            raise ValueError("usuário não encontrado")
        allowed = {"name", "email", "role_id", "company_id"}
        kw = {k: v for k, v in kw.items() if k in allowed}
        if not kw:
            return
        if "name" in kw:
            kw["name"] = str(kw["name"]).strip()
            if not kw["name"]:
                raise ValueError("nome do usuário é obrigatório")
        if "role_id" in kw:
            if not self._role_exists(kw["role_id"]):
                raise ValueError("perfil de acesso não encontrado")
            if self._is_admin_role(current["role_id"]) and not self._is_admin_role(kw["role_id"]):
                if current["active"] and self._active_admin_count(exclude_user_id=user_id) == 0:
                    raise ValueError("não é possível remover o último administrador ativo")
        if "company_id" in kw:
            kw["company_id"] = self._validate_company(kw["company_id"])
        sets = ", ".join(f"{k}=?" for k in kw) + ", updated_at=CURRENT_TIMESTAMP"
        with self.conn:
            self.conn.execute(  # nosec B608 - colunas filtradas por whitelist `allowed`
                f"UPDATE users SET {sets} WHERE id=?",  # nosec B608
                (*kw.values(), user_id),
            )
            self.db.audit("user", user_id, "update", {"fields": list(kw)})

    def set_user_active(self, user_id: str, active: bool) -> None:
        require_permission(self.db, "admin:users")
        row = self.conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row:
            raise ValueError("usuário não encontrado")
        flag = 1 if active else 0
        if not active and row["active"] and self._is_admin_role(row["role_id"]):
            if self._active_admin_count(exclude_user_id=user_id) == 0:
                raise ValueError("não é possível desativar o último administrador ativo")
        with self.conn:
            self.conn.execute("UPDATE users SET active=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (flag, user_id))
            if not active:
                self.conn.execute("UPDATE user_sessions SET active=0 WHERE user_id=? AND active=1", (user_id,))
            self.db.audit("user", user_id, "activate" if active else "deactivate", {})

    def reset_password(self, user_id: str, new_password: str, require_change: bool = True) -> None:
        """Recuperação administrativa: nova senha, desbloqueio e revogação de sessões."""
        require_permission(self.db, "admin:users")
        if not self.conn.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone():
            raise ValueError("usuário não encontrado")
        validate_password(new_password)
        with self.conn:
            self.conn.execute(
                """UPDATE users SET password_hash=?, failed_attempts=0, locked_until='', must_change_password=?,
                   updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (hash_password(new_password), 1 if require_change else 0, user_id),
            )
            self.conn.execute("UPDATE user_sessions SET active=0 WHERE user_id=? AND active=1", (user_id,))
            self.db.audit("user", user_id, "reset_password", {})

    def change_password(self, user_id: str, current_password: str, new_password: str) -> None:
        """Troca da própria senha; exige a senha atual e revoga as sessões."""
        from core.domain.security import current_actor

        actor = current_actor.get()
        if not actor or actor.get("id") != user_id:
            raise AuthenticationError("autenticação necessária")
        row = self.conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not row or not row["active"]:
            raise AuthenticationError("usuário inválido")
        if not verify_password(current_password, row["password_hash"]):
            raise AuthenticationError("senha atual inválida")
        validate_password(new_password)
        with self.conn:
            self.conn.execute(
                """UPDATE users SET password_hash=?, must_change_password=0, failed_attempts=0, locked_until='',
                   updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (hash_password(new_password), user_id),
            )
            self.conn.execute("UPDATE user_sessions SET active=0 WHERE user_id=? AND active=1", (user_id,))
            self.db.audit("user", user_id, "change_password", {})

    # -- sessões ---------------------------------------------------------------
    def login(self, username: str, password: str) -> dict:
        now = self._now()
        clean = str(username or "").strip()
        row = self.conn.execute("SELECT * FROM users WHERE username=? COLLATE NOCASE", (clean,)).fetchone()
        if not row:
            verify_password(password, _DUMMY_HASH)  # reduz diferença de tempo
            with self.conn:
                self.db.audit("user", "", "login_failed", {"username": clean, "reason": "credenciais"})
            raise AuthenticationError("credenciais inválidas")
        if not row["active"]:
            verify_password(password, _DUMMY_HASH)
            with self.conn:
                self.db.audit("user", row["id"], "login_failed", {"username": row["username"], "reason": "inativo"})
            raise AuthenticationError("credenciais inválidas")
        locked_until = _parse_dt(row["locked_until"])
        if locked_until and locked_until > now:
            with self.conn:
                self.db.audit("user", row["id"], "login_failed", {"username": row["username"], "reason": "bloqueado"})
            raise AuthenticationError("conta temporariamente bloqueada; tente novamente mais tarde")
        attempts = int(row["failed_attempts"] or 0)
        if locked_until and locked_until <= now:
            attempts = 0  # bloqueio expirado: recomeça a contagem
        if not verify_password(password, row["password_hash"]):
            attempts += 1
            locked = ""
            if attempts >= self.MAX_FAILED_ATTEMPTS:
                locked = (now + timedelta(minutes=self.LOCK_MINUTES)).isoformat()
            with self.conn:
                self.conn.execute(
                    "UPDATE users SET failed_attempts=?, locked_until=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (attempts, locked, row["id"]),
                )
                self.db.audit(
                    "user",
                    row["id"],
                    "login_failed",
                    {"username": row["username"], "reason": "credenciais", "attempts": attempts},
                )
            raise AuthenticationError("credenciais inválidas")
        token = secrets.token_urlsafe(32)
        session_id = new_id()
        expires_at = (now + timedelta(hours=self.SESSION_HOURS)).isoformat()
        company = self._validate_company(row["company_id"])
        actor = {"id": row["id"], "username": row["username"], "role_id": row["role_id"]}
        with self.conn:
            self.conn.execute(
                """UPDATE users SET failed_attempts=0, locked_until='', last_login_at=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=?""",
                (now.isoformat(), row["id"]),
            )
            self.conn.execute(
                """INSERT INTO user_sessions(id, user_id, token_hash, company_id, active, expires_at, created_at, last_seen_at)
                   VALUES(?,?,?,?,1,?,?,?)""",
                (
                    session_id,
                    row["id"],
                    _token_hash(token),
                    company,
                    expires_at,
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
            tokens = actor_context(actor, company)
            try:
                self.db.audit("user", row["id"], "login", {"session_id": session_id})
            finally:
                reset_actor_context(tokens)
        return {
            "token": token,
            "session_id": session_id,
            "company_id": company,
            "expires_at": expires_at,
            "user": self._public(row["id"]),
        }

    def authenticate(self, token: str) -> dict:
        if not token or not isinstance(token, str):
            raise AuthenticationError("sessão inválida ou expirada")
        now = self._now()
        row = self.conn.execute(
            """SELECT s.id AS session_id, s.active AS session_active, s.expires_at, s.company_id AS session_company,
                      s.user_id, u.active AS user_active, u.username, u.name, u.role_id, u.company_id AS user_company
               FROM user_sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?""",
            (_token_hash(token),),
        ).fetchone()
        if not row or not row["session_active"] or not row["user_active"]:
            raise AuthenticationError("sessão inválida ou expirada")
        expires = _parse_dt(row["expires_at"])
        if not expires or expires <= now:
            raise AuthenticationError("sessão expirada")
        with self.conn:
            self.conn.execute("UPDATE user_sessions SET last_seen_at=? WHERE id=?", (now.isoformat(), row["session_id"]))
        user = self._public(row["user_id"])
        if not user:
            raise AuthenticationError("usuário inválido")
        user["session_id"] = row["session_id"]
        user["company_id"] = row["session_company"] or row["user_company"] or "default"
        user["permissions"] = sorted(self._role_perms(row["role_id"]))
        return user

    @contextmanager
    def session_scope(self, token: str):
        """Abre o contexto de segurança (ator + empresa ativa) para o bloco."""
        user = self.authenticate(token)
        tokens = actor_context(
            {"id": user["id"], "username": user["username"], "role_id": user["role_id"]},
            user["company_id"],
        )
        try:
            yield user
        finally:
            reset_actor_context(tokens)

    def activate_session(self, token: str) -> tuple[tuple, dict]:
        """Para UI de thread única: ativa o contexto e devolve tokens para restauração."""
        user = self.authenticate(token)
        tokens = actor_context(
            {"id": user["id"], "username": user["username"], "role_id": user["role_id"]},
            user["company_id"],
        )
        return tokens, user

    def logout(self, token: str) -> None:
        if not token:
            raise AuthenticationError("sessão inválida")
        row = self.conn.execute(
            """SELECT s.id, s.user_id, s.active, s.company_id, u.username, u.role_id
               FROM user_sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?""",
            (_token_hash(token),),
        ).fetchone()
        if not row:
            raise AuthenticationError("sessão inválida")
        if not row["active"]:
            return
        with self.conn:
            self.conn.execute("UPDATE user_sessions SET active=0 WHERE id=?", (row["id"],))
            actor = {"id": row["user_id"], "username": row["username"], "role_id": row["role_id"]}
            tokens = actor_context(actor, row["company_id"])
            try:
                self.db.audit("user", row["user_id"], "logout", {"session_id": row["id"]})
            finally:
                reset_actor_context(tokens)

    def list_sessions(self, user_id: str | None = None) -> list[dict]:
        require_permission(self.db, "admin:users")
        sql = """SELECT s.id, s.user_id, u.username, s.company_id, s.active, s.expires_at,
                        s.created_at, s.last_seen_at
                 FROM user_sessions s JOIN users u ON u.id=s.user_id WHERE 1=1"""
        args: list = []
        if user_id:
            sql += " AND s.user_id=?"
            args.append(user_id)
        sql += " ORDER BY s.created_at DESC, s.rowid DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def revoke_session(self, session_id: str) -> None:
        require_permission(self.db, "admin:users")
        if not self.conn.execute("SELECT 1 FROM user_sessions WHERE id=?", (session_id,)).fetchone():
            raise ValueError("sessão não encontrada")
        with self.conn:
            self.conn.execute("UPDATE user_sessions SET active=0 WHERE id=?", (session_id,))
            self.db.audit("user_session", session_id, "revoke", {})

    def revoke_all_sessions(self, user_id: str) -> int:
        require_permission(self.db, "admin:users")
        if not self.conn.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone():
            raise ValueError("usuário não encontrado")
        with self.conn:
            cur = self.conn.execute("UPDATE user_sessions SET active=0 WHERE user_id=? AND active=1", (user_id,))
            self.db.audit("user", user_id, "revoke_sessions", {"revoked": cur.rowcount})
        return int(cur.rowcount)

    def switch_company(self, token: str, company_id: str) -> str:
        """Troca a empresa ativa da sessão (admin/gestor de empresas)."""
        user = self.authenticate(token)
        target = self._validate_company(company_id)
        perms = self._role_perms(user["role_id"])
        if "*" not in perms and "admin:companies" not in perms:
            _forbidden_switch()
        if target == user["company_id"]:
            return target
        with self.conn:
            self.conn.execute(
                "UPDATE user_sessions SET company_id=? WHERE token_hash=? AND active=1",
                (target, _token_hash(token)),
            )
            actor = {"id": user["id"], "username": user["username"], "role_id": user["role_id"]}
            tokens = actor_context(actor, target)
            try:
                self.db.audit("user_session", user["session_id"], "switch_company", {"from": user["company_id"], "to": target})
            finally:
                reset_actor_context(tokens)
        return target

    # -- papéis e permissões ---------------------------------------------------
    def list_permissions(self) -> list[str]:
        require_permission(self.db, "admin:roles")
        return sorted(ALL_PERMISSIONS)

    def list_roles(self) -> list[dict]:
        require_permission(self.db, "admin:roles")
        rows = self.conn.execute("SELECT * FROM roles ORDER BY is_system DESC, name").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["permissions"] = sorted(self._role_perms(r["id"]))
            out.append(d)
        return out

    def get_role_permissions(self, role_id: str) -> list[str]:
        require_permission(self.db, "admin:roles")
        if not self._role_exists(role_id):
            raise ValueError("perfil de acesso não encontrado")
        return sorted(self._role_perms(role_id))

    def _validate_permissions(self, permissions: list[str] | None) -> list[str]:
        perms = sorted({str(p).strip() for p in (permissions or []) if str(p).strip()})
        for p in perms:
            if not is_valid_permission(p):
                raise ValueError(f"permissão inválida: {p}")
        return perms

    def create_role(self, name: str, description: str = "", permissions: list[str] | None = None) -> str:
        require_permission(self.db, "admin:roles")
        clean = str(name or "").strip()
        if not clean:
            raise ValueError("nome do perfil é obrigatório")
        if self.conn.execute("SELECT 1 FROM roles WHERE name=?", (clean,)).fetchone():
            raise ValueError("já existe um perfil com este nome")
        perms = self._validate_permissions(permissions)
        rid = new_id()
        with self.conn:
            self.conn.execute(
                "INSERT INTO roles(id, name, description, is_system) VALUES(?,?,?,0)",
                (rid, clean, str(description or "").strip()),
            )
            for p in perms:
                self.conn.execute("INSERT INTO role_permissions(role_id, permission) VALUES(?,?)", (rid, p))
            self.db.audit("role", rid, "create", {"name": clean, "permissions": perms})
        return rid

    def set_role_permissions(self, role_id: str, permissions: list[str]) -> None:
        require_permission(self.db, "admin:roles")
        if not self._role_exists(role_id):
            raise ValueError("perfil de acesso não encontrado")
        perms = self._validate_permissions(permissions)
        if role_id == "role-admin" and "*" not in perms:
            raise ValueError("o perfil Administrador deve manter a permissão '*'")
        with self.conn:
            self.conn.execute("DELETE FROM role_permissions WHERE role_id=?", (role_id,))
            for p in perms:
                self.conn.execute("INSERT INTO role_permissions(role_id, permission) VALUES(?,?)", (role_id, p))
            self.db.audit("role", role_id, "set_permissions", {"permissions": perms})

    def delete_role(self, role_id: str) -> None:
        require_permission(self.db, "admin:roles")
        row = self.conn.execute("SELECT * FROM roles WHERE id=?", (role_id,)).fetchone()
        if not row:
            raise ValueError("perfil de acesso não encontrado")
        if row["is_system"]:
            raise ValueError("perfis de sistema não podem ser excluídos")
        if self.conn.execute("SELECT 1 FROM users WHERE role_id=?", (role_id,)).fetchone():
            raise ValueError("perfil possui usuários vinculados; reatribua-os antes de excluir")
        with self.conn:
            self.conn.execute("DELETE FROM roles WHERE id=?", (role_id,))
            self.db.audit("role", role_id, "delete", {"name": row["name"]})


def _forbidden_switch():
    raise AuthorizationError("permissão negada para trocar de empresa")
