# SPDX-License-Identifier: MIT
import shutil
import subprocess
import zipfile

import pytest

from spreadsheet.generate import generate


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    out = tmp_path_factory.mktemp("sheet")
    return generate(out)


def test_xlsx_sheets_and_formulas(generated):
    from openpyxl import load_workbook

    wb = load_workbook(generated["xlsx"])
    for sheet in (
        "Painel",
        "Cadastros",
        "CRM",
        "Produtos_Servicos",
        "Vendas",
        "Compras",
        "Estoque",
        "Financeiro",
        "Contas_Pagar",
        "Contas_Receber",
        "Fluxo_Caixa",
        "Calculadoras",
        "Templates_Kits",
        "Dicionario",
    ):
        assert sheet in wb.sheetnames
    # nenhuma macro: xlsx (não xlsm) e sem vbaProject
    assert not any("vba" in n.lower() for n in zipfile.ZipFile(generated["xlsx"]).namelist())
    fc = wb["Fluxo_Caixa"]
    assert str(fc["E3"].value).startswith("=")
    calc = wb["Calculadoras"]
    assert "B2-C2" in str(calc["E2"].value)  # margem
    assert wb["Painel"]["B3"].value.startswith("=SUMIF")


def test_ods_structure(generated):
    names = zipfile.ZipFile(generated["ods"]).namelist()
    assert "content.xml" in names and "META-INF/manifest.xml" in names
    content = zipfile.ZipFile(generated["ods"]).read("content.xml").decode("utf-8")
    for sheet in ("Painel", "Fluxo_Caixa", "Calculadoras"):
        assert sheet in content
    # ODS (formato principal) tem os mesmos gráficos e validações do XLSX
    assert content.count("table:content-validation ") == 12
    assert content.count("table:content-validation-name") > 100
    assert content.count("chart:chart") >= 4


def test_libraries_fully_listed_in_spreadsheet(generated):
    from openpyxl import load_workbook

    wb = load_workbook(generated["xlsx"])
    rows = list(wb["Templates_Kits"].iter_rows(values_only=True))[1:]
    assert len(rows) == 33  # 21 templates + 12 kits
    assert {r[0] for r in rows} == {"Templates", "Kits"}


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice não instalado neste ambiente")
def test_ods_recalculates_in_libreoffice(generated, tmp_path):
    subprocess.run(
        [
            "soffice",
            "--headless",
            "--calc",
            "--convert-to",
            "xlsx",
            "--outdir",
            str(tmp_path),
            str(generated["ods"]),
        ],
        check=True,
        capture_output=True,
        timeout=240,
    )
    from openpyxl import load_workbook

    wb = load_workbook(tmp_path / "korvetlia-community.xlsx", data_only=True)
    assert wb["Painel"]["B2"].value == 700  # saldo: 1000 + 500 − 800
    assert wb["Calculadoras"]["E2"].value == pytest.approx(40.0)  # margem em pontos percentuais (0-100), como no app
    errors = [
        (ws.title, c.coordinate, c.value)
        for ws in wb.worksheets
        for row in ws.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith("#")
    ]
    assert errors == []  # nenhuma célula de erro após o recálculo real
