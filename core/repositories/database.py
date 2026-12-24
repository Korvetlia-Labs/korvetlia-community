# SPDX-License-Identifier: MIT
"""Persistência SQLite local: migrações versionadas, backup e integridade."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import uuid
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.domain.security import audit_hash, current_actor, current_company_id
from core.paths import data_path


class _LockedCursor:
    """Cursor cujas operações são serializadas pelo lock da conexão de origem."""

    def __init__(self, cursor: sqlite3.Cursor, lock: threading.RLock):
        self._cursor = cursor
        self._lock = lock

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._cursor, name)
        if callable(attr):

            def wrapper(*args: Any, **kwargs: Any) -> Any:
                with self._lock:
                    return attr(*args, **kwargs)

            return wrapper
        return attr

    def __iter__(self) -> Iterator[sqlite3.Row | tuple]:
        return self

    def __next__(self) -> sqlite3.Row | tuple:
        with self._lock:
            return next(self._cursor)


class _LockedConnection:
    """Serializa o acesso a uma conexão SQLite compartilhada entre threads.

    O proxy mantém a conexão bruta em ``_conn`` apenas para operações que o
    módulo ``sqlite3`` exige nativamente (``backup`` e ``row_factory``).
    """

    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock):
        self._conn = conn
        self._lock = lock

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._conn, name)
        if callable(attr):

            def wrapper(*args: Any, **kwargs: Any) -> Any:
                with self._lock:
                    result = attr(*args, **kwargs)
                    if isinstance(result, sqlite3.Cursor):
                        return _LockedCursor(result, self._lock)
                    return result

            return wrapper
        return attr

    def __enter__(self) -> sqlite3.Connection:
        self._lock.acquire()
        try:
            return self._conn.__enter__()
        except BaseException:
            self._lock.release()
            raise

    def __exit__(self, *exc: Any) -> Any:
        try:
            return self._conn.__exit__(*exc)
        finally:
            self._lock.release()


MIGRATIONS_DIR = data_path("schema", "migrations")
SCHEMA_VERSION = 11


def new_id() -> str:
    return str(uuid.uuid4())


def _private_file(path: str | Path, mode: int = 0o600) -> None:
    """Cria o arquivo com permissão privada (se novo) e restringe existente em POSIX."""
    if os.name != "posix" or str(path) == ":memory:":
        return
    p = Path(path)
    try:
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(p), os.O_CREAT | os.O_WRONLY, mode)
            os.close(fd)
        os.chmod(p, mode)
    except OSError:
        pass


class Database:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        if self.path != ":memory:":
            _private_file(self.path)
        self._lock = threading.RLock()
        self.lock = self._lock
        raw = sqlite3.connect(self.path, check_same_thread=False)
        self.conn = _LockedConnection(raw, self._lock)
        self.conn._conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        try:
            self.migrate()
        except Exception:
            self.conn.close()
            raise
        self._harden_files()

    def _harden_files(self) -> None:
        """Banco e arquivos auxiliares WAL/SHM existentes são dados locais privados (0600)."""
        if self.path == ":memory:" or os.name != "posix":
            return
        _private_file(self.path)
        for suffix in ("-wal", "-shm"):
            aux = Path(self.path + suffix)
            if aux.exists():
                try:
                    os.chmod(aux, 0o600)
                except OSError:
                    pass

    # -- migrações ---------------------------------------------------------
    def migrate(self) -> None:
        cur = self.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='meta'")
        if cur.fetchone() is None:
            applied = 0
        else:
            row = self.conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
            applied = int(row[0]) if row else 0
        if applied > SCHEMA_VERSION:
            raise ValueError(
                f"banco criado por versão mais nova do aplicativo (esquema {applied} > {SCHEMA_VERSION}); atualize o Korvetlia"
            )
        if applied == SCHEMA_VERSION:
            return
        files = sorted(MIGRATIONS_DIR.glob("*.sql")) if MIGRATIONS_DIR else []
        if files:
            for mig in files:
                num = int(mig.name.split("_", 1)[0])
                if num > applied:
                    self._apply_migration(mig.read_text(encoding="utf-8"))
        else:  # pacote instalado sem a pasta schema/: usa SQL embutido (mesma fonte)
            from core.embedded_data import MIGRATIONS

            for num in sorted(MIGRATIONS):
                if num > applied:
                    self._apply_migration(MIGRATIONS[num])
        self.conn.commit()

    def _apply_migration(self, script: str) -> None:
        """Aplica uma migração com snapshot: falha parcial nunca deixa o banco quebrado.

        `executescript` faz commit das instruções anteriores mesmo se uma falhar;
        o snapshot em memória é restaurado nesse caso, preservando o esquema antigo.
        """
        snapshot = sqlite3.connect(":memory:")
        try:
            self.conn._conn.backup(snapshot)
            try:
                self.conn.executescript(script)
            except Exception:
                snapshot.backup(self.conn._conn)
                raise
        finally:
            snapshot.close()

    def schema_version(self) -> int:
        row = self.conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        return int(row[0]) if row else 0

    def company_id(self) -> str:
        """Empresa ativa no contexto atual ('' legado -> empresa padrão)."""
        return current_company_id()

    # -- utilidades --------------------------------------------------------
    def audit(self, entity: str, entity_id: str, action: str, details: dict | list | None = None) -> None:
        """Registra auditoria com ator/empresa e hash encadeado (somente inserção)."""
        payload = details if details is not None else {}
        details_text = json.dumps(payload, ensure_ascii=False, default=str)
        aid = new_id()
        actor = current_actor.get() or {}
        actor_id = str(actor.get("id") or "")
        actor_username = str(actor.get("username") or "")
        company = current_company_id()
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            last = self.conn.execute("SELECT entry_hash FROM audit_log ORDER BY rowid DESC LIMIT 1").fetchone()
            prev = str(last["entry_hash"] or "") if last and last["entry_hash"] else ""
            entry_hash = audit_hash(prev, aid, entity, entity_id, action, details_text, actor_id, actor_username, company, created_at)
            self.conn.execute(
                """INSERT INTO audit_log(id, entity, entity_id, action, details, actor_user_id, actor_username,
                   company_id, entry_hash, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (aid, entity, entity_id, action, details_text, actor_id, actor_username, company, entry_hash, created_at),
            )

    def next_number(self, prefix: str, table: str, column: str = "number") -> str:
        """ID humano secundário sequencial (ex.: REC-0001), dentro da transação do chamador."""
        key = f"counter:{table}:{prefix}"
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        n = (int(row[0]) + 1) if row else 1
        if row:
            self.conn.execute("UPDATE settings SET value=? WHERE key=?", (str(n), key))
        else:
            self.conn.execute("INSERT INTO settings(key, value) VALUES (?,?)", (key, str(n)))
        return f"{prefix}-{n:04d}"

    def get_setting(self, key: str, default: str = "") -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value)),
            )

    def integrity_check(self) -> str:
        row = self.conn.execute("PRAGMA integrity_check").fetchone()
        fk = self.conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk:
            return f"foreign_key_check: {len(fk)} violação(ões)"
        return str(row[0]) if row else "unknown"

    # -- backup / restauração ------------------------------------------------
    def backup(self, dest: str | Path) -> Path:
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        _private_file(dest)
        target = sqlite3.connect(str(dest))
        try:
            with self.conn:
                with target:
                    self.conn._conn.backup(target)
        finally:
            target.close()
        _private_file(dest)
        return dest

    def restore(self, source: str | Path) -> None:
        """Valida integridade/versão antes de substituir os dados (via backup API)."""
        source = Path(source)
        if not source.exists():
            raise FileNotFoundError(source)
        tmp = sqlite3.connect(str(source))
        try:
            ok = tmp.execute("PRAGMA integrity_check").fetchone()[0]
            if ok != "ok":
                raise ValueError(f"backup inválido: integrity_check={ok}")
            fk = tmp.execute("PRAGMA foreign_key_check").fetchall()
            if fk:
                raise ValueError(f"backup inválido: foreign_key_check com {len(fk)} violação(ões)")
            has_meta = tmp.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='meta'").fetchone()
            if not has_meta:
                raise ValueError("backup sem tabela meta")
            ver = tmp.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
            if not ver or not (1 <= int(ver[0]) <= SCHEMA_VERSION):
                raise ValueError(f"versão de esquema incompatível: {ver}")
        finally:
            tmp.close()
        target = sqlite3.connect(self.path) if self.path != ":memory:" else None
        src = sqlite3.connect(str(source))
        try:
            if target is not None:
                with self.conn:
                    with target:
                        src.backup(target)
                    target.close()
            else:
                with self.conn:
                    src.backup(self.conn._conn)
        finally:
            src.close()
        self.migrate()  # backup de versão anterior: aplica migrações pendentes

    def file_sha256(self, path: str | Path) -> str:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    def close(self) -> None:
        self.conn.close()
