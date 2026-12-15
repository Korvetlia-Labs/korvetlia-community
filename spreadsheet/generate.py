# SPDX-License-Identifier: MIT
"""Gera a planilha independente do Korvetlia Community (ODS principal + XLSX).

Uso autônomo no LibreOffice Calc: sem macros, sem scripts, sem servidor.
Mesmas abas/fórmulas nos dois formatos; valores monetários em reais na planilha
(no aplicativo/SQLite são centavos inteiros — ver schema/data_dictionary.json).
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCHEMA_VERSION = 1

# (nome da aba, cabeçalhos, linhas de exemplo, larguras)
SHEETS: list[tuple[str, list[str], list[list], list[int]]] = [
    (
        "Painel",
        ["Indicador", "Valor (R$)", "Observação"],
        [
            ["Saldo em caixa (Fluxo_Caixa)", "=Fluxo_Caixa!E1000", "Saldo da última linha movimentada"],
            [
                "Total de entradas",
                '=SUMIF(Fluxo_Caixa!C2:C1000,"Entrada",Fluxo_Caixa!D2:D1000)',
                "Soma de entradas",
            ],
            [
                "Total de saídas",
                '=SUMIF(Fluxo_Caixa!C2:C1000,"Saída",Fluxo_Caixa!D2:D1000)',
                "Soma de saídas",
            ],
            ["Resultado (entradas − saídas)", "=B3-B4", ""],
            [
                "Total a receber (em aberto)",
                '=SUMIF(Contas_Receber!H2:H1000,"Pendente",Contas_Receber!E2:E1000)+SUMIF(Contas_Receber!H2:H1000,"Parcial",Contas_Receber!G2:G1000)',
                "Ver aba Contas_Receber",
            ],
            [
                "Total a pagar (em aberto)",
                '=SUMIF(Contas_Pagar!H2:H1000,"Pendente",Contas_Pagar!E2:E1000)+SUMIF(Contas_Pagar!H2:H1000,"Parcial",Contas_Pagar!G2:G1000)',
                "Ver aba Contas_Pagar",
            ],
        ],
        [38, 18, 44],
    ),
    (
        "Configuracoes",
        ["Chave", "Valor", "Observação"],
        [
            ["empresa", "", "Nome da sua empresa/negócio"],
            ["moeda", "BRL", "A planilha usa reais (BRL)"],
            ["schema_version", SCHEMA_VERSION, "Versão do esquema canônico (schema/)"],
            ["data_base", "", "Ex.: 2026-01-01 (AAAA-MM-DD)"],
        ],
        [24, 24, 52],
    ),
    (
        "Cadastros",
        ["ID", "Tipo", "Nome", "Documento", "E-mail", "Telefone", "Cidade/UF", "Observações"],
        [
            [
                "CLI-0001",
                "Cliente",
                "Empresa Exemplo LTDA",
                "",
                "contato@empresa.exemplo",
                "",
                "São Paulo/SP",
                "",
            ],
        ],
        [12, 12, 30, 18, 28, 16, 18, 30],
    ),
    (
        "CRM",
        [
            "ID",
            "Cliente",
            "Oportunidade",
            "Etapa",
            "Valor est. (R$)",
            "Prob. (%)",
            "Próxima ação",
            "Data follow-up",
        ],
        [
            [
                "OP-0001",
                "Empresa Exemplo",
                "Contrato anual",
                "Proposta",
                12000.00,
                60,
                "Ligar na quinta",
                "2026-01-15",
            ],
        ],
        [12, 24, 28, 14, 16, 12, 26, 16],
    ),
    (
        "Produtos_Servicos",
        [
            "SKU",
            "Nome",
            "Tipo",
            "Unidade",
            "Custo (R$)",
            "Preço (R$)",
            "Margem %",
            "Markup %",
            "Estoque",
            "Estoque mín.",
        ],
        [
            [
                "EX-001",
                "Produto exemplo",
                "Produto",
                "un",
                60.00,
                100.00,
                '=IF(F2>0,(F2-E2)/F2,"")',
                '=IF(E2>0,(F2-E2)/E2,"")',
                10,
                2,
            ],
        ],
        [12, 30, 12, 10, 14, 14, 12, 12, 12, 14],
    ),
    (
        "Vendas",
        [
            "Número",
            "Data",
            "Cliente",
            "Tipo",
            "Item",
            "Qtd",
            "Preço unit. (R$)",
            "Desconto (R$)",
            "Total linha (R$)",
        ],
        [
            [
                "SAL-0001",
                "2026-01-05",
                "Empresa Exemplo",
                "Venda",
                "Serviço exemplo",
                1,
                500.00,
                0,
                "=F2*G2-H2",
            ],
        ],
        [12, 12, 24, 14, 28, 8, 16, 14, 16],
    ),
    (
        "Compras",
        ["Número", "Data", "Fornecedor", "Item", "Qtd", "Custo unit. (R$)", "Total linha (R$)"],
        [
            ["COM-0001", "2026-01-03", "Fornecedor Exemplo", "Insumo exemplo", 2, 25.00, "=E2*F2"],
        ],
        [12, 12, 24, 28, 8, 16, 16],
    ),
    (
        "Estoque",
        ["Data", "SKU", "Produto", "Tipo mov.", "Quantidade", "Saldo após mov."],
        [
            ["2026-01-03", "EX-001", "Produto exemplo", "Entrada", 10, "=E2"],
            ["2026-01-05", "EX-001", "Produto exemplo", "Saída", -2, "=F2+E3"],
        ],
        [12, 12, 28, 14, 14, 18],
    ),
    (
        "Financeiro",
        ["Data caixa", "Conta", "Descrição", "Categoria", "Centro de custo", "Entrada (R$)", "Saída (R$)"],
        [
            ["2026-01-05", "Caixa", "Saldo inicial", "Abertura", "", 1000.00, ""],
        ],
        [12, 16, 32, 18, 18, 14, 14],
    ),
    (
        "Contas_Receber",
        ["Número", "Cliente", "Emissão", "Vencimento", "Valor (R$)", "Recebido (R$)", "Saldo (R$)", "Status"],
        [
            ["REC-0001", "Empresa Exemplo", "2026-01-05", "2026-01-12", 1000.00, 400.00, "=E2-F2", "Parcial"],
            ["REC-0002", "Cliente B", "2026-01-05", "2026-02-01", 500.00, 0, "=E3-F3", "Pendente"],
        ],
        [12, 26, 12, 12, 14, 14, 14, 12],
    ),
    (
        "Contas_Pagar",
        ["Número", "Fornecedor", "Emissão", "Vencimento", "Valor (R$)", "Pago (R$)", "Saldo (R$)", "Status"],
        [
            [
                "PAG-0001",
                "Fornecedor Exemplo",
                "2026-01-03",
                "2026-01-10",
                800.00,
                800.00,
                "=E2-F2",
                "Pendente",
            ],
        ],
        [12, 26, 12, 12, 14, 14, 14, 12],
    ),
    (
        "Fluxo_Caixa",
        ["Data", "Descrição", "Tipo", "Valor (R$)", "Saldo (R$)"],
        [
            ["2026-01-05", "Saldo inicial", "Entrada", 1000.00, "=D2"],
            ["2026-01-06", "Venda cliente A", "Entrada", 500.00, '=E2+IF(C3="Entrada",D3,-D3)'],
            ["2026-01-06", "Aluguel", "Saída", 800.00, '=E3+IF(C4="Entrada",D4,-D4)'],
        ],
        [12, 34, 12, 14, 14],
    ),
    (
        "Calculadoras",
        ["Cálculo", "Entrada A", "Entrada B", "Entrada C", "Resultado", "Fórmula / observação"],
        [
            [
                "Margem sobre preço (%)",
                100.00,
                60.00,
                "",
                '=IF(B2>0,(B2-C2)/B2,"")',
                "(preço − custo) / preço. A=preço, B=custo",
            ],
            [
                "Markup sobre custo (%)",
                100.00,
                60.00,
                "",
                '=IF(C3>0,(B3-C3)/C3,"")',
                "(preço − custo) / custo — DIFERENTE da margem. A=preço, B=custo",
            ],
            [
                "Preço por markup (R$)",
                60.00,
                66.67,
                "",
                "=B4*(1+C4/100)",
                "custo × (1 + markup%). A=custo, B=markup%",
            ],
            [
                "Preço por margem (R$)",
                60.00,
                40,
                "",
                '=IF(C5<100,B5/(1-C5/100),"margem < 100%")',
                "custo / (1 − margem%). A=custo, B=margem%",
            ],
            [
                "Valor com desconto (R$)",
                100.00,
                10,
                "",
                "=B6*(1-C6/100)",
                "valor × (1 − desconto%). A=valor, B=desconto%",
            ],
            [
                "Juros simples (R$)",
                1000.00,
                2,
                12,
                "=B7*C7/100*D7",
                "principal × taxa% × períodos. A=principal, B=taxa%/período, C=períodos",
            ],
            [
                "Juros compostos (R$)",
                1000.00,
                2,
                12,
                "=B8*((1+C8/100)^D8-1)",
                "principal × ((1+taxa)^períodos − 1)",
            ],
            [
                "Ponto de equilíbrio (unid.)",
                5000.00,
                100.00,
                60.00,
                '=IF((C9-D9)>0,B9/(C9-D9),"margem unitária <= 0")',
                "fixos / (preço − variável). A=fixos, B=preço, C=custo variável",
            ],
            ["Preço com acréscimo (R$)", 100.00, 5, "", "=B10*(1+C10/100)", "valor × (1 + acréscimo%)"],
            ["Comissão (R$)", 10000.00, 3, "", "=B11*C11/100", "base × alíquota%. A=base, B=alíquota%"],
        ],
        [36, 16, 16, 16, 22, 52],
    ),
    (
        "Templates_Kits",
        ["Biblioteca", "ID", "Nome", "Categoria", "Onde obter no aplicativo"],
        [
            [
                "Templates",
                "tpl-fluxo-caixa",
                "Fluxo de caixa semanal",
                "Financeiro",
                "Biblioteca → Templates",
            ],
            ["Kits", "kit-mei", "Kit MEI — abertura e rotina", "MEI", "Biblioteca → Kits"],
        ],
        [14, 22, 38, 18, 38],
    ),
    (
        "Dicionario",
        ["Aba", "Campo", "Significado / regra"],
        [
            ["Todas", "ID", "Identificador humano (ex.: REC-0001) ou UUID no aplicativo"],
            ["Financeiro", "Transferência", "Entre contas próprias: NÃO é receita nem despesa"],
            ["Contas_*", "Status", "Pendente | Parcial | Recebido/Pago | Cancelado"],
            ["Fluxo_Caixa", "Tipo", "Entrada | Saída (transferências devem ser anotadas à parte)"],
            ["Produtos_Servicos", "Margem % x Markup %", "Margem é sobre o preço; markup é sobre o custo"],
        ],
        [22, 26, 64],
    ),
]

INSTRUCOES_EXTRA = [
    (
        "Calculadoras — nota sobre PMT",
        "A função PMT existe no LibreOffice Calc e no Excel com sintaxe equivalente "
        "(=PMT(taxa;nper;vp)). Ex.: financiamento de R$ 12.000 em 12 meses a 2% a.m.: =PMT(2%;12;-12000).",
    ),
    (
        "Como usar esta planilha",
        "1) Comece em Configuracoes e Cadastros. 2) Lance vendas/compras e reflita em Contas a Receber/Pagar. 3)"
        "Registre cada movimentação de caixa em Fluxo_Caixa (Tipo Entrada/Saída) — o Painel é calculado a partir"
        "dessas abas. 4) Não renomeie abas nem insira colunas antes das tabelas, para não quebrar fórmulas.",
    ),
]


def _to_xlsx(path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    wb.remove(wb.active)
    hdr_fill = PatternFill("solid", fgColor="008F65")
    hdr_font = Font(color="FFFFFF", bold=True)
    for name, headers, rows, widths in SHEETS:
        ws = wb.create_sheet(name)
        for j, h in enumerate(headers, start=1):
            c = ws.cell(row=1, column=j, value=h)
            c.fill = hdr_fill
            c.font = hdr_font
            c.alignment = Alignment(horizontal="center")
        for i, row in enumerate(rows, start=2):
            for j, v in enumerate(row, start=1):
                ws.cell(row=i, column=j, value=v)
        for j, w in enumerate(widths, start=1):
            ws.column_dimensions[ws.cell(row=1, column=j).column_letter].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    # validações de lista (XLSX)
    def add_list(sheet, rng, options):
        dv = DataValidation(type="list", formula1='"' + options + '"', allow_blank=True)
        wb[sheet].add_data_validation(dv)
        dv.add(rng)

    add_list("Fluxo_Caixa", "C2:C1000", "Entrada,Saída")
    add_list("Produtos_Servicos", "C2:C1000", "Produto,Serviço")
    add_list("Contas_Receber", "H2:H1000", "Pendente,Parcial,Recebido,Cancelado")
    add_list("Contas_Pagar", "H2:H1000", "Pendente,Pago,Cancelado")
    add_list("Estoque", "D2:D1000", "Entrada,Saída,Ajuste")
    # pré-preenche a fórmula de saldo do Fluxo_Caixa até a linha 1000 (Painel referencia E1000)
    ws_fc = wb["Fluxo_Caixa"]
    for r in range(5, 1001):
        ws_fc.cell(row=r, column=5, value=f'=E{r - 1}+IF(C{r}="Entrada",IF(D{r}="",0,D{r}),-IF(D{r}="",0,D{r}))')
    # formatação condicional simples: saldo negativo em Fluxo_Caixa
    wb["Fluxo_Caixa"].conditional_formatting.add(
        "E2:E1000",
        CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", fgColor="F8D7DA")),
    )
    # instruções como linhas finais da aba Calculadoras (a partir da linha 12)
    ws = wb["Calculadoras"]
    r = 12
    for title, text in INSTRUCOES_EXTRA:
        ws.cell(row=r, column=1, value=title).font = Font(bold=True)
        r += 1
        ws.cell(row=r, column=1, value=text)
        r += 2
    wb.active = wb["Painel"]
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def _ods_formula(expr: str) -> str:
    """Converte fórmula estilo Excel (,) p/ sintaxe ODF (; e Sheet.A1)."""
    import re

    expr = re.sub(r"([A-Za-z_][A-Za-z0-9_]*)!", r"\1.", expr)
    out, in_str = [], False
    for ch in expr:
        if ch == '"':
            in_str = not in_str
            out.append(ch)
        elif ch == "," and not in_str:
            out.append(";")
        else:
            out.append(ch)
    return "".join(out)


def _to_ods(path: Path) -> Path:
    from odf.style import TableColumnProperties
    from odf.table import Table, TableCell, TableColumn
    from odf.text import P

    doc = OpenDocumentSpreadsheetCompat()

    def cell(value, formula=False):
        if formula:
            c = TableCell(valuetype="float")
            c.setAttribute("formula", f"of:={_ods_formula(value)}")
            c.addElement(P(text=""))
            return c
        if isinstance(value, (int, float)):
            c = TableCell(valuetype="float", value=str(value))
            c.addElement(P(text=str(value)))
            return c
        c = TableCell(valuetype="string")
        c.addElement(P(text="" if value is None else str(value)))
        return c

    for name, headers, rows, widths in SHEETS:
        table = Table(name=name)
        for w in widths:
            table.addElement(TableColumn(stylename=TableColumnProperties(columnwidth=f"{w * 0.22}cm")))
        tr = doc._row(headers, cell)
        table.addElement(tr)
        for row in rows:
            table.addElement(doc._row(row, cell))
        if name == "Fluxo_Caixa":
            for r in range(5, 1001):
                table.addElement(
                    doc._row(
                        [
                            "",
                            "",
                            "",
                            "",
                            f'=E{r - 1}+IF(C{r}="Entrada",IF(D{r}="",0,D{r}),-IF(D{r}="",0,D{r}))',
                        ],
                        cell,
                    )
                )
        # linhas de instrução ao fim de Calculadoras
        if name == "Calculadoras":
            for title, text in INSTRUCOES_EXTRA:
                table.addElement(doc._row([title], cell))
                table.addElement(doc._row([text], cell))
        doc.spreadsheet.addElement(table)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    return path


class OpenDocumentSpreadsheetCompat:
    """Pequeno invólucro sobre odfpy para manter _to_ods legível."""

    def __init__(self):
        from odf.opendocument import OpenDocumentSpreadsheet

        self._doc = OpenDocumentSpreadsheet()
        self.spreadsheet = self._doc.spreadsheet

    def _row(self, values, cellfn):
        from odf.table import TableRow

        row = TableRow()
        for v in values:
            is_formula = isinstance(v, str) and v.startswith("=")
            row.addElement(cellfn(v[1:] if is_formula else v, formula=is_formula))
        return row

    def save(self, path):
        self._doc.save(path)


def generate(out_dir: str | Path | None = None) -> dict[str, Path]:
    out_dir = Path(out_dir) if out_dir else ROOT
    ods = _to_ods(out_dir / "ods" / "korvetlia-community.ods")
    xlsx = _to_xlsx(out_dir / "xlsx" / "korvetlia-community.xlsx")
    return {"ods": ods, "xlsx": xlsx}


if __name__ == "__main__":
    print(generate())
