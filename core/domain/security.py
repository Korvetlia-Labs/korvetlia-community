# SPDX-License-Identifier: MIT
"""Segurança local: hash de senhas, contexto de sessão e autorização por permissão.

Modo de compatibilidade: enquanto não existir nenhum usuário cadastrado, os
serviços continuam liberados (instalações antigas não são bloqueadas). A partir
do primeiro usuário, toda operação protegida exige contexto autenticado e a
permissão específica do módulo/operação.
"""

from __future__ import annotations

import contextvars
import functools
import hashlib
import hmac
import re
import secrets
from collections.abc import Callable
from typing import Any

PASSWORD_SCHEME = "pbkdf2_sha256"  # nosec B105
PASSWORD_ITERATIONS = 210_000
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 256
USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{3,40}$")

# Catálogo de permissões por módulo/operação (validadas ao criar/editar papéis).
ALL_PERMISSIONS: frozenset[str] = frozenset(
    {
        "crm:read",
        "crm:write",
        "catalog:read",
        "catalog:write",
        "sales:read",
        "sales:write",
        "purchases:read",
        "purchases:write",
        "finance:read",
        "finance:write",
        "finance:close",
        "projects:read",
        "projects:write",
        "contracts:read",
        "contracts:write",
        "documents:read",
        "documents:write",
        "library:read",
        "library:write",
        "reports:read",
        "data:export",
        "data:import",
        "data:backup",
        "audit:read",
        "support:read",
        "support:write",
        "automation:read",
        "automation:write",
        "customfields:read",
        "customfields:write",
        "admin:companies",
        "admin:branches",
        "admin:departments",
        "admin:units",
        "admin:users",
        "admin:roles",
        "admin:settings",
    }
)
PERMISSION_MODULES = frozenset(p.split(":", 1)[0] for p in ALL_PERMISSIONS)


class AuthenticationError(Exception):
    """Falha de autenticação (credenciais, sessão expirada/inativa ou bloqueio)."""


class AuthorizationError(Exception):
    """Usuário autenticado sem permissão para a operação solicitada."""


def is_valid_permission(permission: str) -> bool:
    if permission == "*":
        return True
    if permission in ALL_PERMISSIONS:
        return True
    if permission.endswith(":*") and permission[:-2] in PERMISSION_MODULES:
        return True
    return False


def validate_username(username: str) -> str:
    clean = str(username or "").strip()
    if not USERNAME_RE.match(clean):
        raise ValueError("usuário inválido: use 3 a 40 caracteres (letras, números, . _ -)")
    return clean


def validate_password(password: str) -> str:
    text = str(password or "")
    if len(text) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"senha deve ter ao menos {PASSWORD_MIN_LENGTH} caracteres")
    if len(text) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"senha excede o limite de {PASSWORD_MAX_LENGTH} caracteres")
    if not text.strip():
        raise ValueError("senha inválida")
    return text


def hash_password(password: str, iterations: int = PASSWORD_ITERATIONS) -> str:
    """PBKDF2-HMAC-SHA256 com salt aleatório; formato autodescritivo."""
    text = str(password or "")
    if not text:
        raise ValueError("senha não pode ser vazia")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", text.encode("utf-8"), salt, int(iterations), dklen=32)
    return f"{PASSWORD_SCHEME}${int(iterations)}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Compara em tempo constante; formato inválido nunca autentica."""
    try:
        scheme, iterations_text, salt_hex, digest_hex = str(stored).split("$")
        if scheme != PASSWORD_SCHEME:
            return False
        iterations = int(iterations_text)
        if iterations < 1:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, AttributeError):
        return False
    text = str(password or "")
    if not text:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", text.encode("utf-8"), salt, iterations, dklen=len(expected) or 32)
    return hmac.compare_digest(actual, expected)


# -- contexto de execução (thread/task-local) -----------------------------------
current_actor: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar("korvetlia_actor", default=None)
current_company: contextvars.ContextVar[str | None] = contextvars.ContextVar("korvetlia_company", default=None)
auth_bypass: contextvars.ContextVar[bool] = contextvars.ContextVar("korvetlia_auth_bypass", default=False)


def current_company_id(default: str = "default") -> str:
    return current_company.get() or default


def actor_context(actor: dict[str, Any], company_id: str):
    """Define ator/empresa no contexto atual; retorna tokens para restauração."""
    return current_actor.set(actor), current_company.set(company_id)


def reset_actor_context(tokens: tuple) -> None:
    actor_token, company_token = tokens
    current_actor.reset(actor_token)
    current_company.reset(company_token)


def require_permission(db: Any, permission: str) -> dict[str, Any] | None:
    """Verifica autorização no serviço (não apenas na UI/API).

    - sem usuários cadastrados: modo compatibilidade (tudo liberado);
    - bypass explícito (token estático de API): liberado;
    - caso contrário: exige contexto autenticado, usuário ativo e permissão no papel.
    """
    conn = db.conn
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'").fetchone() is None:
        return None  # banco legado ainda sem o esquema administrativo
    if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None:
        return None
    if auth_bypass.get():
        return {"username": "system", "role_id": "", "is_system": True}
    actor = current_actor.get()
    if not actor or not actor.get("id"):
        raise AuthenticationError("autenticação necessária")
    row = conn.execute(
        """SELECT u.id, u.username, u.name, u.role_id, u.active, u.company_id, u.must_change_password
           FROM users u WHERE u.id=?""",
        (actor["id"],),
    ).fetchone()
    if not row or not row["active"]:
        raise AuthenticationError("sessão inválida ou usuário inativo")
    if row["must_change_password"]:
        raise AuthorizationError("troca de senha obrigatória antes de continuar")
    permissions = {r[0] for r in conn.execute("SELECT permission FROM role_permissions WHERE role_id=?", (row["role_id"],))}
    module = permission.split(":", 1)[0]
    if "*" in permissions or permission in permissions or f"{module}:*" in permissions:
        return {
            "id": row["id"],
            "username": row["username"],
            "name": row["name"],
            "role_id": row["role_id"],
            "company_id": row["company_id"],
        }
    raise AuthorizationError(f"permissão negada: {permission}")


def audit_hash(
    prev_hash: str,
    entry_id: str,
    entity: str,
    entity_id: str,
    action: str,
    details: str,
    actor_user_id: str,
    actor_username: str,
    company_id: str,
    created_at: str,
) -> str:
    """Hash canônico encadeado de uma entrada de auditoria (detecta adulteração)."""
    payload = "\x1f".join(
        [str(x) for x in (prev_hash, entry_id, entity, entity_id, action, details, actor_user_id, actor_username, company_id, created_at)]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def requires(permission: str) -> Callable:
    """Decorador para métodos de serviço: verifica a permissão antes de executar."""

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(self, *args, **kwargs):
            require_permission(self.db, permission)
            return fn(self, *args, **kwargs)

        return wrapper

    return decorator
