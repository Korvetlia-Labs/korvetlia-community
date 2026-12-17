# SPDX-License-Identifier: MIT
"""Escritores de Dataset: CSV, JSON, Markdown, ODS, XLSX e PDF."""

from __future__ import annotations

import csv
import json
import unicodedata
from pathlib import Path

from core.domain.sanitize import csv_safe

from .dataset import Dataset
from .pdf import render_pdf

EXTENSIONS = {".csv": "csv", ".json": "json", ".md": "md", ".pdf": "pdf", ".ods": "ods", ".xlsx": "xlsx"}


def slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    out = "".join(c if c.isalnum() else "-" for c in norm.lower())
    return "-".join(part for part in out.split("-") if part) or "exportacao"


def write_csv(dataset: Dataset, path: Path) -> Path:
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow([csv_safe(c) for c in dataset.columns])
        for row in dataset.rows:
            writer.writerow([csv_safe(v) for v in row])
    return path


def write_json(dataset: Dataset, path: Path) -> Path:
    payload = {
        "title": dataset.title,
        "columns": dataset.columns,
        "rows": dataset.rows,
        "kinds": dataset.kinds,
        "meta": dataset.meta,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def write_markdown(dataset: Dataset, path: Path) -> Path:
    def cell(value, column):
        return dataset.display(value, column).replace("|", "\\|").replace("\n", " ")

    lines = [f"# {dataset.title}", ""]
    if dataset.meta.get("subtitle"):
        lines += [str(dataset.meta["subtitle"]), ""]
    lines.append("| " + " | ".join(dataset.columns) + " |")
    lines.append("| " + " | ".join("---" for _ in dataset.columns) + " |")
    for row in dataset.rows:
        lines.append("| " + " | ".join(cell(v, c) for v, c in zip(row, dataset.columns)) + " |")
    if not dataset.rows:
        lines.append("")
        lines.append("_Nenhum registro._")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_pdf(dataset: Dataset, path: Path) -> Path:
    path.write_bytes(render_pdf(dataset, subtitle=str(dataset.meta.get("subtitle", ""))))
    return path


def write_xlsx(dataset: Dataset, path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = (slugify(dataset.title)[:31] or "Dados").replace("-", "_")
    header_fill = PatternFill("solid", fgColor="008F65")
    for j, name in enumerate(dataset.columns, start=1):
        c = ws.cell(row=1, column=j, value=name)
        c.fill = header_fill
        c.font = Font(color="FFFFFF", bold=True)
        c.alignment = Alignment(horizontal="center")
    for i, row in enumerate(dataset.rows, start=2):
        for j, value in enumerate(row, start=1):
            cell = ws.cell(row=i, column=j)
            cell.value = value
            if isinstance(value, str):
                # openpyxl trataria "=..." como fórmula; força célula de texto
                # (injeção de fórmula em dados importados de terceiros).
                cell.data_type = "s"
    for j, name in enumerate(dataset.columns, start=1):
        longest = max([len(str(name))] + [len(str(r[j - 1])) for r in dataset.rows[:500]])
        ws.column_dimensions[get_column_letter(j)].width = min(max(longest + 2, 8), 44)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(path)
    return path


def write_ods(dataset: Dataset, path: Path) -> Path:
    from odf.opendocument import OpenDocumentSpreadsheet
    from odf.style import Style, TableCellProperties, TableColumnProperties, TextProperties
    from odf.table import Table, TableCell, TableColumn, TableRow
    from odf.text import P

    doc = OpenDocumentSpreadsheet()
    head_cell = Style(name="kc-head", family="table-cell")
    head_cell.addElement(TableCellProperties(backgroundcolor="#008F65", padding="0.08cm"))
    doc.automaticstyles.addElement(head_cell)
    head_text = Style(name="kc-head-text", family="text")
    head_text.addElement(TextProperties(color="#FFFFFF", fontweight="bold"))
    doc.automaticstyles.addElement(head_text)

    table = Table(name=(slugify(dataset.title)[:31] or "Dados").replace("-", "_"))
    widths = []
    for j, name in enumerate(dataset.columns):
        longest = max([len(str(name))] + [len(str(r[j])) for r in dataset.rows[:500]])
        widths.append(round(min(max(longest * 0.22, 2.2), 8.0), 2))
    for w in widths:
        col_style = Style(name=f"kc-col-{str(w).replace('.', '_')}", family="table-column")
        col_style.addElement(TableColumnProperties(columnwidth=f"{w}cm"))
        doc.automaticstyles.addElement(col_style)
        table.addElement(TableColumn(stylename=col_style.getAttribute("name")))
    header = TableRow()
    for name in dataset.columns:
        cell = TableCell(valuetype="string", stylename="kc-head")
        cell.addElement(P(stylename="kc-head-text", text=str(name)))
        header.addElement(cell)
    table.addElement(header)
    for row in dataset.rows:
        tr = TableRow()
        for value in row:
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                cell = TableCell(valuetype="float", value=str(value))
            else:
                cell = TableCell(valuetype="string")
            cell.addElement(P(text=str(value)))
            tr.addElement(cell)
        table.addElement(tr)
    doc.spreadsheet.addElement(table)
    doc.save(str(path))
    return path


WRITERS = {
    "csv": (".csv", write_csv),
    "json": (".json", write_json),
    "md": (".md", write_markdown),
    "pdf": (".pdf", write_pdf),
    "ods": (".ods", write_ods),
    "xlsx": (".xlsx", write_xlsx),
}
