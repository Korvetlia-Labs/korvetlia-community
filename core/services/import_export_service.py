# SPDX-License-Identifier: MIT
"""Importação/exportação/backup — arquivos importados são conteúdo NÃO confiável.

- CSV: proteção contra injeção de fórmulas (= + - @ \\t \\r).
- Importação: pré-visualização + validação + duplicados; aplicação transacional.
- Backup: cópia SQLite validada + manifesto SHA-256 em ZIP.
"""

from __future__ import annotations

import csv
import hashlib
import json
import zipfile
from pathlib import Path

from core.repositories.database import Database, new_id

# entidade -> (tabela, colunas exportáveis/importáveis, chave de duplicidade)
ENTITIES = {
    "parties": (
        ["name", "kind", "document", "email", "phone", "city", "state", "origin", "tags", "notes"],
        "document",
    ),
    "products": (
        ["sku", "name", "kind", "unit", "price_cents", "cost_cents", "stock_milli", "description"],
        "sku",
    ),
    "categories": (["kind", "name"], None),
}
ALIASES = {
    "nome": "name",
    "email": "email",
    "telefone": "phone",
    "documento": "document",
    "cpf_cnpj": "document",
    "codigo": "sku",
    "preco_centavos": "price_cents",
    "custo_centavos": "cost_cents",
}


def csv_safe(value):
    """Neutraliza injeção de fórmula em CSV (OWASP: prefixar com ')."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class ImportExportService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    # -- exportação ----------------------------------------------------------
    def export_csv(self, entity: str, dest: str | Path) -> Path:
        if entity not in ENTITIES:
            raise ValueError(f"entidade não exportável: {entity}")
        cols, _ = ENTITIES[entity]
        rows = [dict(r) for r in self.conn.execute(f"SELECT {','.join(cols)} FROM {entity} ORDER BY 1")]
        dest = Path(dest)
        with dest.open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({k: csv_safe(r.get(k, "")) for k in cols})
        return dest

    def export_json(self, entity: str, dest: str | Path) -> Path:
        if entity not in ENTITIES:
            raise ValueError(f"entidade não exportável: {entity}")
        cols, _ = ENTITIES[entity]
        rows = [dict(r) for r in self.conn.execute(f"SELECT {','.join(cols)} FROM {entity}")]
        Path(dest).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        return Path(dest)

    def export_backup_zip(self, dest: str | Path) -> Path:
        """ZIP com o SQLite + manifesto (versão do esquema e SHA-256)."""
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp.sqlite3")
        self.db.backup(tmp)
        try:
            data = tmp.read_bytes()
            manifest = {
                "app": "korvetlia-community",
                "schema_version": self.db.schema_version(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
            }
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("korvetlia-backup.sqlite3", data)
                z.writestr("manifest.json", json.dumps(manifest, indent=2))
        finally:
            tmp.unlink(missing_ok=True)
        return dest

    def restore_backup_zip(self, source: str | Path) -> dict:
        """Restaura de ZIP validando manifesto+hash; nunca extrai caminhos livres."""
        source = Path(source)
        with zipfile.ZipFile(source) as z:
            names = z.namelist()
            if "manifest.json" not in names or "korvetlia-backup.sqlite3" not in names:
                raise ValueError("ZIP de backup inválido (manifesto ou banco ausente)")
            manifest = json.loads(z.read("manifest.json"))
            data = z.read("korvetlia-backup.sqlite3")
        if hashlib.sha256(data).hexdigest() != manifest.get("sha256"):
            raise ValueError("SHA-256 do backup não confere com o manifesto")
        tmp = Path(str(source) + ".restore.sqlite3")
        tmp.write_bytes(data)
        try:
            self.db.restore(tmp)
        finally:
            tmp.unlink(missing_ok=True)
        return manifest

    # -- importação ------------------------------------------------------------
    def _parse(self, path: Path) -> list[dict]:
        suffix = path.suffix.lower()
        if suffix == ".json":
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(raw, list):
                raise ValueError("JSON deve ser uma lista de registros")
            return [self._normalize(r) for r in raw]
        if suffix == ".csv":
            with path.open(newline="", encoding="utf-8-sig") as fh:
                return [self._normalize(r) for r in csv.DictReader(fh)]
        raise ValueError(f"formato não suportado para importação direta: {suffix} (use ODS/XLSX via planilha)")

    @staticmethod
    def _normalize(row: dict) -> dict:
        out = {}
        for k, v in row.items():
            key = ALIASES.get(str(k).strip().lower(), str(k).strip().lower())
            out[key] = v.strip() if isinstance(v, str) else v
        return out

    def preview_import(self, entity: str, path: str | Path) -> dict:
        """Pré-visualização: valida obrigatórios e detecta duplicados sem gravar."""
        if entity not in ENTITIES:
            raise ValueError(f"entidade não importável: {entity}")
        cols, dup_key = ENTITIES[entity]
        rows = self._parse(Path(path))
        required = ["name"] if entity != "products" else ["sku", "name"]
        errors, duplicates, valid = [], [], 0
        existing = set()
        if dup_key:
            existing = {str(r[0]) for r in self.conn.execute(f"SELECT {dup_key} FROM {entity} WHERE {dup_key} != ''")}
        seen = set()
        for i, r in enumerate(rows, start=1):
            missing = [f for f in required if not str(r.get(f, "")).strip()]
            if missing:
                errors.append({"row": i, "message": f"campos obrigatórios ausentes: {missing}"})
                continue
            if dup_key:
                val = str(r.get(dup_key, "")).strip()
                if val and (val in existing or val in seen):
                    duplicates.append({"row": i, "key": dup_key, "value": val})
                    continue
                seen.add(val)
            valid += 1
        return {
            "entity": entity,
            "total": len(rows),
            "valid": valid,
            "errors": errors,
            "duplicates": duplicates,
            "rows_preview": rows[:5],
        }

    def apply_import(self, entity: str, path: str | Path, skip_duplicates: bool = True) -> dict:
        """Aplica em UMA transação; qualquer erro de validação aborta tudo."""
        report = self.preview_import(entity, path)
        if report["errors"]:
            raise ValueError(f"importação abortada: {len(report['errors'])} erro(s) de validação")
        cols, dup_key = ENTITIES[entity]
        rows = self._parse(Path(path))
        dup_rows = {d["row"] for d in report["duplicates"]}
        if dup_rows and not skip_duplicates:
            raise ValueError(f"importação abortada: {len(dup_rows)} duplicado(s)")
        inserted = 0
        with self.conn:
            for i, r in enumerate(rows, start=1):
                if i in dup_rows:
                    continue
                vals = []
                for c in cols:
                    v = r.get(c, "")
                    if c in ("price_cents", "cost_cents", "stock_milli"):
                        v = int(v) if str(v).strip() not in ("", None) else 0
                    vals.append(v)
                self.conn.execute(
                    f"INSERT INTO {entity}(id,{','.join(cols)}) VALUES({','.join('?' * (len(cols) + 1))})",
                    (new_id(), *vals),
                )
                inserted += 1
            self.db.audit(entity, "import", "import", {"inserted": inserted})
        return {"inserted": inserted, "skipped_duplicates": len(dup_rows)}
