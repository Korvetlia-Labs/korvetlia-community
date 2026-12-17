# SPDX-License-Identifier: MIT
"""Testes do sistema universal de exportação (ODS/XLSX/CSV/PDF/Markdown/JSON)."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess

import pytest

from core.exports import Dataset, available_datasets, build_dataset, export_dataset


@pytest.fixture()
def dataset():
    return Dataset(
        title="Cadastro de teste",
        columns=["Nome", "Documento", "Valor (R$)"],
        rows=[
            ["Cliente Ação", "12.345.678/0001-90", "1.234,56"],
            ["Fornecedor B", "", "0,00"],
        ],
    )


def test_csv_roundtrip(dataset, tmp_path):
    path = export_dataset(dataset, tmp_path, "csv")["csv"]
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == dataset.columns
    assert rows[1] == dataset.rows[0]
    assert len(rows) == 3


def test_json_roundtrip(dataset, tmp_path):
    path = export_dataset(dataset, tmp_path, "json")["json"]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["title"] == dataset.title
    assert data["columns"] == dataset.columns
    assert data["rows"] == dataset.rows


def test_markdown_table(dataset, tmp_path):
    path = export_dataset(dataset, tmp_path, "md")["md"]
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# Cadastro de teste")
    assert "| Nome | Documento | Valor (R$) |" in text
    assert "| Cliente Ação |" in text


def test_xlsx_and_ods_are_readable(dataset, tmp_path):
    from odf.opendocument import load
    from odf.table import Table, TableCell
    from openpyxl import load_workbook

    paths = export_dataset(dataset, tmp_path, ["xlsx", "ods"])
    wb = load_workbook(paths["xlsx"], data_only=True)
    ws = wb.active
    assert [c.value for c in ws[1]] == dataset.columns
    assert ws["A2"].value == "Cliente Ação"

    doc = load(str(paths["ods"]))
    table = doc.spreadsheet.getElementsByType(Table)[0]
    cells = table.getElementsByType(TableCell)
    texts = [c.firstChild and c.firstChild.firstChild and c.firstChild.firstChild.data for c in cells[:4]]
    assert dataset.columns[0] in [t for t in texts if t]


def test_pdf_is_structurally_valid(dataset, tmp_path):
    path = export_dataset(dataset, tmp_path, "pdf")["pdf"]
    data = path.read_bytes()
    assert data.startswith(b"%PDF-")
    assert data.rstrip().endswith(b"%%EOF")
    assert b"/Type /Catalog" in data and b"xref" in data
    if shutil.which("pdfinfo"):
        out = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        assert "Pages:" in out.stdout
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True)
        assert out.returncode == 0
        assert "Cliente Ação" in out.stdout  # acentuação preservada


def test_unknown_format_is_rejected(dataset, tmp_path):
    with pytest.raises(ValueError):
        export_dataset(dataset, tmp_path, "exe")


def test_all_registered_datasets_build_and_export(env, tmp_path):
    # popula cada área para os datasets não ficarem vazios
    env.crm.create_party("Cliente Export", kind="customer")
    prod_id = env.catalog.create_product("EXP-1", "Produto Export", price_cents=1000, stock_milli=2000)
    env.sales.create_sale("sale", None, [{"product_id": prod_id, "qty_milli": 1000}])
    env.sales.create_purchase(None, [{"product_id": prod_id, "qty_milli": 1000, "unit_cost_cents": 500}])
    entry = env.finance.create_entry("receivable", 5000, description="Conta Export")
    env.finance.settle(entry, env.account, 1000)
    env.contracts.create_contract("Contrato Export")
    env.projects.create_project("Projeto Export")
    env.crm.log_activity("Atividade Export")
    env.crm.create_opportunity("Oportunidade Export", value_cents=1000)
    env.library.use_item("templates", "tpl-fluxo-caixa")
    names = available_datasets()
    assert {"parties", "products", "financial_entries", "user_templates"} <= set(names)
    for name in names:
        ds = build_dataset(name, env)
        assert ds.title and ds.columns, name
        paths = export_dataset(ds, tmp_path / name, ["csv", "md", "json", "xlsx", "ods"])
        assert all(p.exists() and p.stat().st_size > 0 for p in paths.values()), name


def test_export_preserves_brazilian_characters(env, tmp_path):
    env.crm.create_party("João da Conceição Ação", kind="customer")
    ds = build_dataset("parties", env)
    path = export_dataset(ds, tmp_path, "csv")["csv"]
    assert "João da Conceição Ação" in path.read_text(encoding="utf-8-sig")


@pytest.mark.parametrize("fmt", ["csv", "json", "ods", "xlsx"])
def test_export_can_be_reimported(env, tmp_path, fmt):
    """Exportar -> importar num banco novo preserva os registros (ida e volta)."""
    from core.repositories.database import Database
    from core.services import ImportExportService

    env.crm.create_party("Cliente Ida e Volta", kind="customer", document="987654")
    env.crm.create_party("Outro Cliente", kind="supplier", document="123")
    ds = build_dataset("parties", env)
    path = export_dataset(ds, tmp_path, fmt)[fmt]
    db2 = Database(":memory:")
    svc = ImportExportService(db2)
    report = svc.apply_import("parties", path)
    assert report["inserted"] == 2, report
    names = {r["name"] for r in db2.conn.execute("SELECT name FROM parties")}
    assert names == {"Cliente Ida e Volta", "Outro Cliente"}


def test_pdf_escapes_special_characters(tmp_path):
    """Parênteses/barra invertida não quebram a sintaxe do PDF."""
    ds = Dataset("Título (com) parênteses", ["Texto"], [["Valor (1) \\ fim"]])
    path = export_dataset(ds, tmp_path, "pdf")["pdf"]
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True)
        assert out.returncode == 0
        assert "Valor (1) \\ fim" in out.stdout
