# SPDX-License-Identifier: MIT
"""Gestão documental local: anexos vinculados a entidades, armazenados no SQLite.

O conteúdo fica no próprio banco (BLOB) para que backup/restauração e
criptografia de disco do sistema operacional cubram os documentos sem
depender de pastas externas. Limites e nomes de arquivo são saneados.
"""

from __future__ import annotations

import hashlib
import mimetypes
import os
import re
import tempfile
from pathlib import Path

from core.domain.security import requires
from core.repositories.database import Database, new_id
from core.services.library_service import portable_filename

ENTITY_TABLES = {
    "party": "parties",
    "contract": "contracts",
    "sale": "sales",
    "purchase": "purchases",
    "project": "projects",
    "product": "products",
    "proposal": "proposals",
}
ENTITY_TYPES = (*ENTITY_TABLES, "other")
MAX_DOCUMENT_BYTES = 25 * 1024 * 1024  # 25 MB por anexo
_SUFFIX_RE = re.compile(r"^\.[A-Za-z0-9]{1,10}$")
_META_COLS = "id, entity_type, entity_id, title, filename, mime, sha256, size_bytes, notes, created_at, updated_at"


def safe_document_filename(raw: str, fallback: str = "documento") -> str:
    """Reduz qualquer caminho a um nome de arquivo simples e portátil."""
    name = Path(str(raw or "").replace("\\", "/")).name
    suffix = Path(name).suffix
    if not _SUFFIX_RE.match(suffix):
        suffix = ""
    stem = Path(name).stem if name else ""
    return f"{portable_filename(stem, fallback=fallback)}{suffix}"


class DocumentService:
    MAX_DOCUMENT_BYTES = MAX_DOCUMENT_BYTES

    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    def _ensure_entity(self, entity_type: str, entity_id: str) -> None:
        if entity_type not in ENTITY_TYPES:
            raise ValueError(f"tipo de entidade inválido: {entity_type} (use {'|'.join(ENTITY_TYPES)})")
        table = ENTITY_TABLES.get(entity_type)
        if table is None:
            return
        if not str(entity_id).strip():
            raise ValueError(f"entity_id é obrigatório para {entity_type}")
        if not self.conn.execute(  # nosec B608 - tabela da whitelist ENTITY_TABLES
            f"SELECT 1 FROM {table} WHERE id=? AND company_id=?",  # nosec B608
            (entity_id, self._cid()),  # nosec B608
        ).fetchone():
            raise ValueError(f"{entity_type} não encontrado: {entity_id}")

    @requires("documents:write")
    def add_document(
        self,
        entity_type: str,
        entity_id: str,
        title: str,
        filename: str,
        content: bytes,
        mime: str = "",
        notes: str = "",
    ) -> str:
        self._ensure_entity(entity_type, entity_id)
        clean_title = str(title or "").strip()
        if not clean_title:
            raise ValueError("título do documento é obrigatório")
        if not isinstance(content, (bytes, bytearray, memoryview)):
            raise ValueError("conteúdo do documento deve ser binário")
        data = bytes(content)
        if not data:
            raise ValueError("documento vazio não é permitido")
        if len(data) > MAX_DOCUMENT_BYTES:
            raise ValueError(f"documento excede o limite de {MAX_DOCUMENT_BYTES // (1024 * 1024)} MB")
        safe_name = safe_document_filename(filename)
        mime_type = str(mime or "").strip() or mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
        digest = hashlib.sha256(data).hexdigest()
        did = new_id()
        with self.conn:
            self.conn.execute(
                """INSERT INTO documents(id, entity_type, entity_id, title, filename, mime, sha256, size_bytes,
                   content, notes, company_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    did,
                    entity_type,
                    str(entity_id or ""),
                    clean_title,
                    safe_name,
                    mime_type,
                    digest,
                    len(data),
                    data,
                    notes,
                    self._cid(),
                ),
            )
            self.db.audit(
                "document",
                did,
                "create",
                {"entity_type": entity_type, "entity_id": entity_id, "filename": safe_name, "size_bytes": len(data)},
            )
        return did

    @requires("documents:write")
    def add_document_from_file(
        self,
        entity_type: str,
        entity_id: str,
        source: str | Path,
        title: str = "",
        notes: str = "",
    ) -> str:
        src = Path(source)
        if not src.is_file():
            raise ValueError(f"arquivo não encontrado: {src}")
        size = src.stat().st_size
        if size > MAX_DOCUMENT_BYTES:
            raise ValueError(f"documento excede o limite de {MAX_DOCUMENT_BYTES // (1024 * 1024)} MB")
        return self.add_document(
            entity_type,
            entity_id,
            title or src.stem,
            src.name,
            src.read_bytes(),
            notes=notes,
        )

    @requires("documents:read")
    def list_documents(self, entity_type: str | None = None, entity_id: str | None = None, search: str = "") -> list[dict]:
        """Lista metadados (sem o conteúdo binário) em ordem cronológica reversa."""
        sql = "SELECT " + _META_COLS + " FROM documents WHERE company_id=?"  # nosec B608
        args: list = [self._cid()]
        if entity_type:
            sql += " AND entity_type=?"
            args.append(entity_type)
        if entity_id:
            sql += " AND entity_id=?"
            args.append(entity_id)
        if search:
            sql += " AND (title LIKE ? OR filename LIKE ? OR notes LIKE ?)"
            args += [f"%{search}%"] * 3
        sql += " ORDER BY created_at DESC, rowid DESC"
        return [dict(r) for r in self.conn.execute(sql, args)]

    @requires("documents:read")
    def get_document(self, doc_id: str, include_content: bool = False) -> dict | None:
        cols = "*" if include_content else _META_COLS
        r = self.conn.execute(  # nosec B608 - cols é constante interna
            f"SELECT {cols} FROM documents WHERE id=? AND company_id=?",  # nosec B608
            (doc_id, self._cid()),  # nosec B608
        ).fetchone()
        return dict(r) if r else None

    @requires("documents:read")
    def export_document(self, doc_id: str, dest_dir: str | Path) -> Path:
        """Exporta o anexo para dest_dir sem sobrescrever (sufixo -2, -3...) e com modo 0600."""
        doc = self.get_document(doc_id, include_content=True)
        if not doc:
            raise ValueError("documento não encontrado")
        dest = Path(dest_dir)
        if dest.exists() and not dest.is_dir():
            raise ValueError(f"destino não é um diretório: {dest}")
        dest.mkdir(parents=True, exist_ok=True)
        safe_name = safe_document_filename(doc["filename"], fallback="documento")
        stem = Path(safe_name).stem
        suffix = Path(safe_name).suffix
        fd, tmp_name = tempfile.mkstemp(prefix=".doc-", suffix=".tmp", dir=str(dest))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(doc["content"])
            if os.name == "posix":
                os.chmod(tmp_name, 0o600)
            n = 1
            while True:
                candidate = dest / (f"{stem}{suffix}" if n == 1 else f"{stem}-{n}{suffix}")
                try:
                    if os.name == "posix":
                        os.link(tmp_name, candidate)
                    else:
                        with candidate.open("xb") as out:
                            out.write(doc["content"])
                    return candidate
                except FileExistsError:
                    n += 1
        finally:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass

    @requires("documents:write")
    def delete_document(self, doc_id: str) -> None:
        if not self.conn.execute("SELECT 1 FROM documents WHERE id=? AND company_id=?", (doc_id, self._cid())).fetchone():
            raise ValueError("documento não encontrado")
        with self.conn:
            self.conn.execute("DELETE FROM documents WHERE id=? AND company_id=?", (doc_id, self._cid()))
            self.db.audit("document", doc_id, "delete", {})
