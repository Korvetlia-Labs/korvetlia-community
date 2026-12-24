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
import os
import tempfile
import zipfile
from pathlib import Path

from core.domain.dates import validate_date_opt
from core.domain.sanitize import csv_safe
from core.domain.security import requires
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
# Limites defensivos: arquivos importados são conteúdo NÃO confiável.
MAX_IMPORT_BYTES = 50 * 1024 * 1024  # 50 MB de arquivo
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # 200 MB após descompactar (zip bomb)
MAX_IMPORT_ROWS = 100_000
MAX_BACKUP_BYTES = 1024 * 1024 * 1024  # 1 GB de banco restaurado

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


class ImportExportService:
    def __init__(self, db: Database):
        self.db = db
        self.conn = db.conn

    def _cid(self) -> str:
        return self.db.company_id()

    # -- exportação ----------------------------------------------------------
    @requires("data:export")
    def export_csv(self, entity: str, dest: str | Path) -> Path:
        if entity not in ENTITIES:
            raise ValueError(f"entidade não exportável: {entity}")
        cols, _ = ENTITIES[entity]
        sql = f"SELECT {','.join(cols)} FROM {entity} WHERE company_id=? ORDER BY 1"  # nosec B608
        rows = [dict(r) for r in self.conn.execute(sql, (self._cid(),))]
        dest = Path(dest)
        with dest.open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({k: csv_safe(r.get(k, "")) for k in cols})
        return dest

    @requires("data:export")
    def export_json(self, entity: str, dest: str | Path) -> Path:
        if entity not in ENTITIES:
            raise ValueError(f"entidade não exportável: {entity}")
        cols, _ = ENTITIES[entity]
        sql = f"SELECT {','.join(cols)} FROM {entity} WHERE company_id=?"  # nosec B608
        rows = [dict(r) for r in self.conn.execute(sql, (self._cid(),))]
        Path(dest).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        return Path(dest)

    @requires("data:backup")
    def export_backup_zip(self, dest: str | Path) -> Path:
        """ZIP com o SQLite + manifesto (versão do esquema e SHA-256).

        Arquivos temporários privados (0600) no diretório de destino e troca
        atômica (os.replace) para nunca deixar um backup parcial/corrompido.
        """
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_db = tempfile.mkstemp(prefix=".korvetlia-db-", suffix=".sqlite3", dir=str(dest.parent))
        os.close(fd)
        fd2, tmp_zip = tempfile.mkstemp(prefix=".korvetlia-bkp-", suffix=".zip", dir=str(dest.parent))
        os.close(fd2)
        try:
            self.db.backup(tmp_db)
            data = Path(tmp_db).read_bytes()
            manifest = {
                "app": "korvetlia-community",
                "schema_version": self.db.schema_version(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
            }
            with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("korvetlia-backup.sqlite3", data)
                z.writestr("manifest.json", json.dumps(manifest, indent=2))
            if os.name == "posix":
                try:
                    os.chmod(tmp_zip, 0o600)
                except OSError:
                    pass
            os.replace(tmp_zip, dest)
        finally:
            Path(tmp_db).unlink(missing_ok=True)
            Path(tmp_zip).unlink(missing_ok=True)
        return dest

    @requires("data:backup")
    def restore_backup_zip(self, source: str | Path) -> dict:
        """Restaura de ZIP validando manifesto+hash; nunca extrai caminhos livres."""
        source = Path(source)
        if source.stat().st_size > MAX_BACKUP_BYTES:
            raise ValueError("arquivo de backup excede o limite de tamanho")
        try:
            z = zipfile.ZipFile(source)
        except zipfile.BadZipFile as exc:
            raise ValueError("arquivo de backup não é um ZIP válido") from exc
        with z:
            names = z.namelist()
            if "manifest.json" not in names or "korvetlia-backup.sqlite3" not in names:
                raise ValueError("ZIP de backup inválido (manifesto ou banco ausente)")
            info = z.getinfo("korvetlia-backup.sqlite3")
            if info.file_size > MAX_BACKUP_BYTES:
                raise ValueError("banco do backup excede o limite de tamanho")
            manifest_raw = z.read("manifest.json")
            if len(manifest_raw) > 1024 * 1024:
                raise ValueError("manifesto do backup maior que o esperado")
            try:
                manifest = json.loads(manifest_raw)
            except (ValueError, UnicodeDecodeError) as exc:
                raise ValueError("manifesto do backup não é JSON válido") from exc
            if not isinstance(manifest, dict):
                raise ValueError("manifesto do backup inválido (esperado objeto JSON)")
            try:
                declared_bytes = int(manifest.get("bytes") or 0)
            except (TypeError, ValueError) as exc:
                raise ValueError("manifesto do backup inválido (campo bytes)") from exc
            if declared_bytes != info.file_size:
                raise ValueError("manifesto não confere com o tamanho do banco no ZIP")
            data = z.read(info)
        if hashlib.sha256(data).hexdigest() != manifest.get("sha256"):
            raise ValueError("SHA-256 do backup não confere com o manifesto")
        if len(data) > MAX_BACKUP_BYTES or declared_bytes != len(data):
            raise ValueError("backup excede o limite de tamanho ou o manifesto não confere com os bytes")
        fd, tmp_name = tempfile.mkstemp(prefix=".korvetlia-restore-", suffix=".sqlite3", dir=str(source.parent))
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            self.db.restore(tmp)
        finally:
            tmp.unlink(missing_ok=True)
        return manifest

    # -- importação ------------------------------------------------------------
    # aba da planilha por entidade importável
    SHEET_FOR_ENTITY = {"parties": "Cadastros", "products": "Produtos_Servicos"}

    @staticmethod
    def _guard_file(path: Path) -> None:
        if not path.is_file():
            raise ValueError(f"arquivo não encontrado: {path}")
        if path.stat().st_size > MAX_IMPORT_BYTES:
            raise ValueError(f"arquivo maior que o limite de {MAX_IMPORT_BYTES // (1024 * 1024)} MB")
        if path.suffix.lower() in (".xlsx", ".ods"):
            try:
                with zipfile.ZipFile(path) as z:
                    total = sum(i.file_size for i in z.infolist())
            except zipfile.BadZipFile as exc:
                raise ValueError("planilha inválida (não é um ZIP/XLSX/ODS legível)") from exc
            if total > MAX_UNCOMPRESSED_BYTES:
                raise ValueError("planilha descompactada excede o limite de segurança")

    def _parse(self, path: Path, entity: str | None = None) -> list[dict]:
        self._guard_file(path)
        suffix = path.suffix.lower()
        if suffix == ".json":
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict) and "columns" in raw and "rows" in raw:
                # envelope gerado por core.exports (exportação plana): volta a registros
                if not isinstance(raw["columns"], list) or not isinstance(raw["rows"], list):
                    raise ValueError("JSON envelope inválido (columns/rows devem ser listas)")
                normalized = []
                for row in raw["rows"]:
                    if not isinstance(row, list):
                        raise ValueError("JSON envelope inválido: linha não é uma lista")
                    normalized.append(dict(zip(raw["columns"], row)))
                raw = normalized
            if not isinstance(raw, list):
                raise ValueError("JSON deve ser uma lista de registros")
            if not all(isinstance(r, dict) for r in raw):
                raise ValueError("JSON deve ser uma lista de objetos (registros)")
            return [self._normalize(r) for r in raw]
        if suffix == ".csv":
            with path.open(newline="", encoding="utf-8-sig") as fh:
                return [self._normalize(r) for r in csv.DictReader(fh)]
        if suffix in (".xlsx", ".ods"):
            try:
                rows = self._sheet_rows(path, entity)
            except zipfile.BadZipFile as exc:
                raise ValueError("planilha inválida ou corrompida") from exc
            return [self._normalize(r) for r in rows]
        if suffix == ".xml":
            return [self._normalize(r) for r in self._xml_rows(path)]
        raise ValueError(f"formato não suportado para importação direta: {suffix} (use CSV, JSON, ODS, XLSX ou XML)")

    def _xml_rows(self, path: Path) -> list[dict]:
        """XML de registros (filhos da raiz = registros; netos = campos). DOCTYPE/ENTITY recusados (XXE)."""
        import xml.etree.ElementTree as ET  # nosec B405

        data = path.read_bytes()
        # remove NULs para detectar também XML em UTF-16/UTF-32; rejeita DTD/entidades
        probe = data.replace(b"\x00", b"").upper()
        if b"<!DOCTYPE" in probe or b"<!ENTITY" in probe:
            raise ValueError("XML com DOCTYPE/ENTITY recusado (proteção contra XXE)")
        try:
            root = ET.fromstring(data)  # nosec B314
        except ET.ParseError as exc:
            raise ValueError(f"XML inválido: {exc}") from exc
        rows = []
        for rec in root:
            row = {}
            for child in rec:
                row[child.tag] = (child.text or "").strip()
            if row:
                rows.append(row)
        return rows

    def _sheet_rows(self, path: Path, entity: str | None) -> list[dict]:
        """Lê a aba correspondente da planilha e converte cabeçalhos/valores (PT → modelo)."""
        if entity not in self.SHEET_FOR_ENTITY:
            raise ValueError("importação de planilha disponível para parties (Cadastros) e products (Produtos_Servicos)")
        sheet = self.SHEET_FOR_ENTITY[entity]
        if path.suffix.lower() == ".xlsx":
            return self._convert_sheet_rows(entity, self._xlsx_rows(path, sheet))
        return self._convert_sheet_rows(entity, self._ods_rows(path, sheet))

    @staticmethod
    def _xlsx_rows(path: Path, sheet: str) -> list[dict]:
        from openpyxl import load_workbook

        wb = load_workbook(path, read_only=True, data_only=True)
        if sheet not in wb.sheetnames:
            if len(wb.sheetnames) != 1:
                raise ValueError(f"aba {sheet!r} não encontrada na planilha")
            sheet = wb.sheetnames[0]  # exportação plana de uma tabela
        rows = list(wb[sheet].iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        out = []
        for values in rows[1:]:
            if all(v is None or (isinstance(v, str) and not v.strip()) for v in values):
                continue
            out.append({headers[i]: values[i] for i in range(min(len(headers), len(values))) if headers[i]})
        return out

    @staticmethod
    def _ods_rows(path: Path, sheet: str) -> list[dict]:
        from odf.opendocument import load
        from odf.table import Table, TableCell, TableRow
        from odf.text import P

        doc = load(str(path))
        table = None
        tables = doc.spreadsheet.getElementsByType(Table)
        for candidate in tables:
            if candidate.getAttribute("name") == sheet:
                table = candidate
                break
        if table is None:
            if len(tables) != 1:
                raise ValueError(f"aba {sheet!r} não encontrada na planilha")
            table = tables[0]  # exportação plana de uma tabela

        def attr(el, ns, name):
            attrs = getattr(el, "attributes", {}) or {}
            if (ns, name) in attrs:
                return attrs[(ns, name)]
            try:
                return el.getAttribute(name)
            except Exception:
                return None

        OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
        TABLE_NS = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
        raw_rows: list[list[str]] = []
        for row in table.getElementsByType(TableRow):
            repeated = int(attr(row, TABLE_NS, "number-rows-repeated") or 1)
            cells: list[str] = []
            for cell in row.getElementsByType(TableCell):
                crep = int(attr(cell, TABLE_NS, "number-columns-repeated") or 1)
                text = "".join(str(n) for n in cell.getElementsByType(P))
                value = attr(cell, OFFICE, "value")
                cells.extend([value if value is not None else text] * min(crep, 50))
            if repeated > 20:
                repeated = 20  # linhas vazias repetidas ao final não interessam
            for _ in range(repeated):
                raw_rows.append(list(cells))
        if not raw_rows:
            return []
        headers = [str(h).strip() for h in raw_rows[0]]
        out: list[dict] = []
        for values in raw_rows[1:]:
            if all(not str(v).strip() for v in values):
                continue
            out.append({headers[i]: values[i] for i in range(min(len(headers), len(values))) if headers[i]})
        return out

    @staticmethod
    def _convert_sheet_rows(entity: str, raw_rows: list[dict]) -> list[dict]:
        """Converte a planilha (cabeçalhos/valores PT, R$) para o modelo (centavos/milli, enums EN)."""
        from core.domain.money import parse_money_cents, parse_qty_milli

        kind_map = {
            "cliente": "customer",
            "fornecedor": "supplier",
            "lead": "lead",
            "empresa": "company",
            "pessoa": "person",
            "parceiro": "partner",
            "produto": "product",
            "serviço": "service",
            "servico": "service",
        }
        header_map = {
            "tipo": "kind",
            "nome": "name",
            "documento": "document",
            "e-mail": "email",
            "email": "email",
            "telefone": "phone",
            "sku": "sku",
            "unidade": "unit",
            "preço (r$)": "price_cents",
            "custo (r$)": "cost_cents",
            "estoque": "stock_milli",
            "observações": "notes",
            "origem": "origin",
            "etiquetas": "tags",
        }
        out = []
        for raw in raw_rows:
            row: dict = {}
            for header, value in raw.items():
                key = header_map.get(str(header).strip().lower(), str(header).strip().lower())
                if value is None or (isinstance(value, str) and value.strip() == ""):
                    continue
                if key == "kind" and isinstance(value, str):
                    row[key] = kind_map.get(value.strip().lower(), value.strip())
                elif key in ("price_cents", "cost_cents"):
                    row[key] = parse_money_cents(value)
                elif key == "stock_milli":
                    row[key] = parse_qty_milli(value)
                elif key == "city" and isinstance(value, str) and "/" in value:
                    city, _, state = value.partition("/")
                    row["city"] = city.strip()
                    row["state"] = state.strip()
                else:
                    row[key] = value
            # Cidade/UF vem como um cabeçalho só
            for header, value in raw.items():
                if str(header).strip().lower() == "cidade/uf" and isinstance(value, str) and "/" in value:
                    city, _, state = value.partition("/")
                    row.setdefault("city", city.strip())
                    row.setdefault("state", state.strip())
            out.append(row)
        return out

    @staticmethod
    def _normalize(row: dict) -> dict:
        if not isinstance(row, dict):
            raise ValueError("registro inválido: esperado objeto com campos")
        out = {}
        for k, v in row.items():
            key = ALIASES.get(str(k).strip().lower(), str(k).strip().lower())
            out[key] = v.strip() if isinstance(v, str) else v
        return out

    @staticmethod
    def _validate_row(entity: str, r: dict) -> str:
        """Valida enums e números antes de qualquer gravação (pré-visualização honesta)."""
        enums: dict[str, dict[str, tuple[str, ...]]] = {
            "parties": {"kind": ("customer", "supplier", "partner", "lead", "company", "person")},
            "products": {"kind": ("product", "service")},
            "categories": {"kind": ("party", "product", "financial")},
        }
        if entity == "categories" and not str(r.get("kind", "")).strip():
            return "kind é obrigatório para categories (party|product|financial)"
        for field, allowed in enums.get(entity, {}).items():
            value = str(r.get(field, "")).strip()
            if value and value not in allowed:
                return f"{field} inválido: {value!r} (use {'|'.join(allowed)})"
        for field in ("price_cents", "cost_cents", "stock_milli"):
            value = str(r.get(field, "")).strip()
            if value:
                try:
                    if int(value) < 0:
                        return f"{field} não pode ser negativo: {value!r}"
                except ValueError:
                    return f"{field} deve ser inteiro (centavos/milésimos): {value!r}"
        return ""

    @requires("data:import")
    def preview_import(self, entity: str, path: str | Path) -> dict:
        """Pré-visualização: valida obrigatórios e detecta duplicados sem gravar."""
        if entity not in ENTITIES:
            raise ValueError(f"entidade não importável: {entity}")
        cols, dup_key = ENTITIES[entity]
        rows = self._parse(Path(path), entity)
        if len(rows) > MAX_IMPORT_ROWS:
            raise ValueError(f"planilha/arquivo com mais de {MAX_IMPORT_ROWS} linhas")
        required = ["name"] if entity != "products" else ["sku", "name"]
        errors, duplicates, valid = [], [], 0
        existing = set()
        if dup_key:
            existing = {
                str(r[0])
                for r in self.conn.execute(  # nosec B608 - entity/colunas de ENTITIES
                    f"SELECT {dup_key} FROM {entity} WHERE {dup_key} != '' AND company_id=?",  # nosec B608
                    (self._cid(),),
                )
            }
        seen = set()
        for i, r in enumerate(rows, start=1):
            missing = [f for f in required if not str(r.get(f, "")).strip()]
            if missing:
                errors.append({"row": i, "message": f"campos obrigatórios ausentes: {missing}"})
                continue
            invalid = self._validate_row(entity, r)
            if invalid:
                errors.append({"row": i, "message": invalid})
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

    @requires("data:import")
    def apply_import(self, entity: str, path: str | Path, skip_duplicates: bool = True) -> dict:
        """Aplica em UMA transação; qualquer erro de validação aborta tudo."""
        report = self.preview_import(entity, path)
        if report["errors"]:
            raise ValueError(f"importação abortada: {len(report['errors'])} erro(s) de validação")
        cols, dup_key = ENTITIES[entity]
        rows = self._parse(Path(path), entity)
        dup_rows = {d["row"] for d in report["duplicates"]}
        if dup_rows and not skip_duplicates:
            raise ValueError(f"importação abortada: {len(dup_rows)} duplicado(s)")
        inserted = 0
        defaults = {
            "parties": {"kind": "customer"},
            "products": {"kind": "product", "unit": "un"},
            "categories": {},
        }[entity]
        with self.conn:
            for i, r in enumerate(rows, start=1):
                if i in dup_rows:
                    continue
                vals = []
                for c in cols:
                    v = r.get(c, "")
                    if c in ("price_cents", "cost_cents", "stock_milli"):
                        v = int(v) if str(v).strip() not in ("", None) else 0
                    elif c in defaults and str(v).strip() == "":
                        v = defaults[c]
                    vals.append(v)
                new_row_id = new_id()
                self.conn.execute(  # nosec B608 - entity/cols de ENTITIES
                    f"INSERT INTO {entity}(id,{','.join(cols)},company_id) VALUES({','.join('?' * (len(cols) + 2))})",  # nosec B608
                    (new_row_id, *vals, self._cid()),
                )
                if entity == "products":
                    kind_val = vals[cols.index("kind")] if "kind" in cols else "product"
                    stock_val = int(vals[cols.index("stock_milli")] or 0) if "stock_milli" in cols else 0
                    if kind_val == "product" and stock_val > 0:
                        from core.services.catalog_service import ensure_default_warehouse

                        wh_id = ensure_default_warehouse(self.conn, self._cid())
                        self.conn.execute(
                            """INSERT INTO warehouse_stock(warehouse_id, product_id, company_id, qty_milli)
                               VALUES(?,?,?,?) ON CONFLICT(warehouse_id, product_id)
                               DO UPDATE SET qty_milli=qty_milli+excluded.qty_milli""",
                            (wh_id, new_row_id, self._cid(), stock_val),
                        )
                inserted += 1
            self.db.audit(entity, "import", "import", {"inserted": inserted})
        return {"inserted": inserted, "skipped_duplicates": len(dup_rows)}

    # -- OFX (extrato bancário) ---------------------------------------------------
    def parse_ofx(self, path: str | Path) -> list[dict]:
        """Extrai transações OFX (DTPOSTED/TRNAMT/NAME|MEMO) sem executar nada do arquivo."""
        import re
        from decimal import ROUND_HALF_UP, Decimal

        path = Path(path)
        self._guard_file(path)
        text = path.read_text(encoding="utf-8", errors="ignore")
        rows = []
        for block in re.findall(r"<STMTTRN>(.*?)</STMTTRN>", text, re.S | re.I):

            def field(tag):
                m = re.search(rf"<{tag}>([^<]+)", block, re.I)
                return m.group(1).strip() if m else ""

            raw_date = field("DTPOSTED")[:8]
            raw_amt = field("TRNAMT").replace(",", ".")
            if len(raw_date) != 8 or not raw_amt:
                continue
            try:
                cents = int((Decimal(raw_amt) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            except Exception:  # nosec B112
                continue
            iso_date = validate_date_opt(f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}", "data do OFX")
            rows.append(
                {
                    "date": iso_date,
                    "amount_cents": cents,
                    "description": field("MEMO") or field("NAME") or field("PAYEE"),
                    "type": field("TRNTYPE"),
                }
            )
        return rows

    @requires("finance:read")
    def preview_ofx(self, path: str | Path) -> dict:
        rows = self.parse_ofx(path)
        return {
            "total": len(rows),
            "credits_cents": sum(r["amount_cents"] for r in rows if r["amount_cents"] > 0),
            "debits_cents": sum(-r["amount_cents"] for r in rows if r["amount_cents"] < 0),
            "rows_preview": rows[:5],
        }

    @requires("finance:write")
    def apply_ofx(self, path: str | Path, account_id: str) -> dict:
        """Lança cada transação OFX como movimento de caixa/entrada ou saída na conta."""
        acc = self.conn.execute("SELECT id FROM financial_accounts WHERE id=? AND company_id=?", (account_id, self._cid())).fetchone()
        if not acc:
            raise ValueError("conta financeira não encontrada")
        rows = self.parse_ofx(path)
        existing = {
            (r[0], r[1], r[2], r[3])
            for r in self.conn.execute(
                "SELECT occurred_date, amount_cents, COALESCE(description,''), kind FROM cash_movements "
                "WHERE account_id=? AND company_id=?",
                (account_id, self._cid()),
            )
        }
        inserted = skipped = 0
        with self.conn:
            for r in rows:
                if r["amount_cents"] == 0:
                    continue
                kind = "receipt" if r["amount_cents"] > 0 else "payment"
                desc = r["description"][:200]
                key = (r["date"], abs(r["amount_cents"]), desc, kind)
                if key in existing:  # extrato reimportado não duplica movimentos
                    skipped += 1
                    continue
                existing.add(key)
                self.conn.execute(
                    """INSERT INTO cash_movements(id,financial_entry_id,account_id,kind,amount_cents,occurred_date,description,company_id)
                       VALUES(?,NULL,?,?,?,?,?,?)""",
                    (new_id(), account_id, kind, abs(r["amount_cents"]), r["date"], desc, self._cid()),
                )
                inserted += 1
            self.db.audit("cash_movements", "ofx-import", "import", {"inserted": inserted, "skipped": skipped})
        return {"inserted": inserted, "skipped_duplicates": skipped}
