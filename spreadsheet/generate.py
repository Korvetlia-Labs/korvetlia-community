# SPDX-License-Identifier: MIT
"""Gera a planilha independente do Korvetlia Community (ODS principal + XLSX).

Uso autônomo no LibreOffice Calc: sem macros, sem scripts, sem servidor.
Mesmas abas/fórmulas nos dois formatos; valores monetários em reais na planilha
(no aplicativo/SQLite são centavos inteiros — ver schema/data_dictionary.json).
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIB_ROOT = ROOT.parent / "libraries"
SCHEMA_VERSION = 1


def library_rows() -> list[list]:
    """Todos os templates e kits reais (cai para exemplos se a pasta não existir)."""
    try:  # wheel instalado guarda as bibliotecas em share/korvetlia-community
        from core.paths import data_path

        lib_root = data_path("libraries") or LIB_ROOT
    except Exception:
        lib_root = LIB_ROOT
    rows: list[list] = []
    for kind, label in (("templates", "Templates"), ("kits", "Kits")):
        catalog = lib_root / kind / "catalog.json"
        if not catalog.exists():
            continue
        for item in sorted(json.loads(catalog.read_text(encoding="utf-8")), key=lambda x: x["name"]):
            rows.append([label, item["id"], item["name"], item.get("category", ""), f"Biblioteca → {label}"])
    return rows or [
        ["Templates", "tpl-fluxo-caixa", "Fluxo de caixa semanal", "Financeiro", "Biblioteca → Templates"],
        ["Kits", "kit-mei", "Kit MEI — abertura e rotina", "MEI", "Biblioteca → Kits"],
    ]

# (nome da aba, cabeçalhos, linhas de exemplo, larguras)
SHEETS: list[tuple[str, list[str], list[list], list[int]]] = [
    (
        "Painel",
        ["Indicador", "Valor", "Unidade", "Observação"],
        [
            ["Saldo em caixa (Fluxo_Caixa)", "=Fluxo_Caixa!E1000", "R$", "Saldo da última linha movimentada"],
            [
                "Total de entradas",
                '=SUMIF(Fluxo_Caixa!C2:C1000,"Entrada",Fluxo_Caixa!D2:D1000)',
                "R$",
                "Soma de entradas",
            ],
            [
                "Total de saídas",
                '=SUMIF(Fluxo_Caixa!C2:C1000,"Saída",Fluxo_Caixa!D2:D1000)',
                "R$",
                "Soma de saídas",
            ],
            ["Resultado (entradas − saídas)", "=B3-B4", "R$", ""],
            [
                "Total a receber (em aberto)",
                '=SUMIF(Contas_Receber!H2:H1000,"Pendente",Contas_Receber!E2:E1000)+SUMIF(Contas_Receber!H2:H1000,"Parcial",Contas_Receber!G2:G1000)',
                "R$",
                "Ver aba Contas_Receber",
            ],
            [
                "Total a pagar (em aberto)",
                '=SUMIF(Contas_Pagar!H2:H1000,"Pendente",Contas_Pagar!E2:E1000)+SUMIF(Contas_Pagar!H2:H1000,"Parcial",Contas_Pagar!G2:G1000)',
                "R$",
                "Ver aba Contas_Pagar",
            ],
            ["Comissões sobre vendas", "=SUM(Comissoes!G2:G1000)", "R$", "Aba Comissoes (base × alíquota)"],
            ["Atividades pendentes", '=COUNTIF(Atividades!F2:F1000,"Pendente")', "qtd", "Aba Atividades"],
            ["Projetos ativos", '=COUNTIF(Projetos!D2:D1000,"Ativo")', "qtd", "Aba Projetos"],
        ],
        [38, 18, 10, 40],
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
                '=IF(F2>0,(F2-E2)/F2*100,"")',
                '=IF(E2>0,(F2-E2)/E2*100,"")',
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
                '=IF(B2>0,(B2-C2)/B2*100,"")',
                "(preço − custo) / preço × 100. A=preço, B=custo",
            ],
            [
                "Markup sobre custo (%)",
                100.00,
                60.00,
                "",
                '=IF(C3>0,(B3-C3)/C3*100,"")',
                "(preço − custo) / custo × 100 — DIFERENTE da margem. A=preço, B=custo",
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
        library_rows(),
        [14, 22, 44, 22, 30],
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
    (
        "Inicio",
        ["Área", "Aba", "O que fazer"],
        [
            ["Visão geral", "Painel", "Comece aqui: saldos e indicadores calculados das demais abas"],
            ["Cadastros e CRM", "Cadastros / CRM / Atividades", "Clientes, leads, contatos, empresas, fornecedores e follow-ups"],
            ["Comercial", "Produtos_Servicos / Vendas / Compras / Contratos", "Catálogo, orçamentos, pedidos, OS, compras e contratos"],
            ["Operações", "Estoque / Projetos / Tarefas / Comissoes", "Movimentações, inventário, projetos, tarefas e comissões"],
            [
                "Financeiro",
                "Fluxo_Caixa / Extrato / Contas_Pagar / Contas_Receber",
                "Caixa diário, extrato conciliado, pagar/receber e parcelamentos",
            ],
            ["Planejamento", "Metas / Relatorios / Modelo_Orcamento", "Metas, relatórios gerenciais e projeção mensal"],
            ["Modelos", "Modelo_DRE / Modelo_Funil", "Exemplos estruturados prontos para copiar e adaptar"],
            ["Células", "Amarelo = entrada", "Verde-claro = fórmula calculada (não sobrescreva)"],
        ],
        [24, 38, 62],
    ),
    (
        "Atividades",
        ["ID", "Tipo", "Cliente", "Título", "Vencimento", "Status"],
        [
            ["AT-0001", "Follow-up", "Empresa Exemplo", "Retorno da proposta", "2026-01-15", "Pendente"],
        ],
        [12, 14, 26, 34, 14, 13],
    ),
    (
        "Contratos",
        ["Número", "Cliente", "Título", "Valor (R$)", "Início", "Fim", "Status"],
        [
            ["CTR-0001", "Empresa Exemplo", "Contrato anual de serviços", 12000.00, "2026-01-01", "2026-12-31", "Ativo"],
        ],
        [12, 26, 36, 14, 12, 12, 12],
    ),
    (
        "Projetos",
        ["Número", "Nome", "Cliente", "Status", "Orçamento (R$)", "Início", "Fim", "Tarefas concluídas", "Tarefas totais", "Progresso %"],
        [
            [
                "PRJ-0001",
                "Implantação",
                "Empresa Exemplo",
                "Ativo",
                50000.00,
                "2026-01-01",
                "2026-06-30",
                '=COUNTIFS(Tarefas!A2:A1000,A2,Tarefas!E2:E1000,"Concluída")',
                "=COUNTIF(Tarefas!A2:A1000,A2)",
                '=IF(I2=0,"",H2/I2*100)',
            ],
        ],
        [12, 26, 26, 12, 16, 12, 12, 16, 14, 12],
    ),
    (
        "Tarefas",
        ["Projeto", "Título", "Responsável", "Vencimento", "Status"],
        [
            ["PRJ-0001", "Kickoff", "Maria", "2026-01-10", "Concluída"],
            ["PRJ-0001", "Entrega final", "João", "2026-06-20", "Pendente"],
        ],
        [12, 36, 18, 14, 13],
    ),
    (
        "Comissoes",
        ["Data", "Venda", "Vendedor", "Cliente", "Base (R$)", "Alíquota %", "Comissão (R$)"],
        [
            ["2026-01-05", "SAL-0001", "Vendedor Exemplo", "Empresa Exemplo", 10000.00, 3, "=E2*F2/100"],
        ],
        [12, 12, 24, 26, 14, 12, 16],
    ),
    (
        "Categorias",
        ["Tipo", "Nome"],
        [
            ["Financeiro", "Receitas"],
            ["Financeiro", "Despesas operacionais"],
            ["Produto", "Insumos"],
            ["Cliente", "Ativo"],
        ],
        [18, 34],
    ),
    (
        "Centros_Custo",
        ["Centro de custo", "Orçamento mensal (R$)", "Realizado (R$)", "Saldo (R$)"],
        [
            ["Operacional", 5000.00, 3200.00, "=B2-C2"],
            ["Comercial", 2000.00, 2600.00, "=B3-C3"],
        ],
        [26, 22, 18, 16],
    ),
    (
        "Metas",
        ["Indicador", "Meta", "Realizado", "Desvio %"],
        [
            ["Receita mensal (R$)", 20000.00, 15000.00, '=IF(B2=0,"",(C2-B2)/B2*100)'],
            ["Conversão de propostas (%)", 50, 40, '=IF(B3=0,"",(C3-B3)/B3*100)'],
        ],
        [34, 16, 16, 14],
    ),
    (
        "Extrato",
        ["Data", "Conta", "Descrição", "Tipo", "Valor (R$)", "Conciliado"],
        [
            ["2026-01-05", "Caixa", "Saldo inicial", "Entrada", 1000.00, "Sim"],
            ["2026-01-06", "Caixa", "Venda cliente A", "Entrada", 500.00, "Não"],
            ["2026-01-06", "Caixa", "Aluguel", "Saída", 800.00, "Não"],
        ],
        [12, 16, 34, 12, 14, 13],
    ),
    (
        "Relatorios",
        ["Relatório", "Valor", "Unidade", "Fonte"],
        [
            ["Receitas realizadas", '=SUMIF(Fluxo_Caixa!C2:C1000,"Entrada",Fluxo_Caixa!D2:D1000)', "R$", "Fluxo_Caixa"],
            ["Despesas realizadas", '=SUMIF(Fluxo_Caixa!C2:C1000,"Saída",Fluxo_Caixa!D2:D1000)', "R$", "Fluxo_Caixa"],
            [
                "Resultado de caixa",
                '=SUMIF(Fluxo_Caixa!C2:C1000,"Entrada",Fluxo_Caixa!D2:D1000)-SUMIF(Fluxo_Caixa!C2:C1000,"Saída",Fluxo_Caixa!D2:D1000)',
                "R$",
                "Fluxo_Caixa",
            ],
            ["Comissões de vendas", "=SUM(Comissoes!G2:G1000)", "R$", "Comissoes"],
            ["Atividades pendentes", '=COUNTIF(Atividades!F2:F1000,"Pendente")', "qtd", "Atividades"],
            ["Projetos ativos", '=COUNTIF(Projetos!D2:D1000,"Ativo")', "qtd", "Projetos"],
        ],
        [34, 18, 10, 28],
    ),
    (
        "Modelo_DRE",
        ["Linha (gerencial — não substitui demonstrações contábeis)", "Valor (R$)"],
        [
            ["Receita", 100000.00],
            ["(-) Custos", 60000.00],
            ["(=) Lucro bruto", "=B2-B3"],
            ["(-) Despesas operacionais", 15000.00],
            ["(-) Impostos", 3000.00],
            ["(=) Lucro líquido", "=B4-B5-B6"],
        ],
        [52, 18],
    ),
    (
        "Modelo_Orcamento",
        ["Mês", "Receitas previstas (R$)", "Despesas previstas (R$)", "Saldo do mês (R$)", "Saldo acumulado (R$)"],
        [
            ["2026-01", 10000.00, 7000.00, '=IF(AND(B2="",C2=""),"",B2-C2)', '=IF(D2="","",D2)'],
            ["2026-02", 10500.00, 7200.00, '=IF(AND(B3="",C3=""),"",B3-C3)', '=IF(D3="","",E2+D3)'],
            ["2026-03", 11000.00, 7400.00, '=IF(AND(B4="",C4=""),"",B4-C4)', '=IF(D4="","",E3+D4)'],
            ["2026-04", "", "", '=IF(AND(B5="",C5=""),"",B5-C5)', '=IF(D5="","",E4+D5)'],
        ],
        [14, 24, 24, 20, 22],
    ),
    (
        "Modelo_Funil",
        ["Etapa", "Quantidade", "Valor potencial (R$)"],
        [
            ["Qualificação", 20, 100000.00],
            ["Proposta", 8, 60000.00],
            ["Negociação", 3, 30000.00],
            ["Ganhos", 2, 20000.00],
            ["Conversão qualificação→proposta", '=IF(B2=0,"",B3/B2*100)', ""],
            ["Conversão proposta→ganho", '=IF(B3=0,"",B5/B3*100)', ""],
        ],
        [38, 18, 24],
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


NUMBER_BRL = '"R$" #,##0.00'
NUMBER_PCT = '0.00"%"'

# (aba, coluna 1-based, opções) — mesmas listas no XLSX (intervalo) e no ODS (por célula)
LIST_VALIDATIONS = [
    ("Fluxo_Caixa", 3, "Entrada,Saída"),
    ("Produtos_Servicos", 3, "Produto,Serviço"),
    ("Contas_Receber", 8, "Pendente,Parcial,Recebido,Cancelado"),
    ("Contas_Pagar", 8, "Pendente,Pago,Cancelado"),
    ("Estoque", 4, "Entrada,Saída,Ajuste"),
    ("Atividades", 6, "Pendente,Concluída"),
    ("Atividades", 2, "Ligação,E-mail,Reunião,Tarefa,Nota,Follow-up"),
    ("Contratos", 7, "Ativo,Encerrado,Cancelado"),
    ("Projetos", 4, "Ativo,Pausado,Concluído,Cancelado"),
    ("Tarefas", 5, "Pendente,Concluída"),
    ("Extrato", 4, "Entrada,Saída"),
    ("Extrato", 6, "Sim,Não"),
]


def col_letter(index: int) -> str:
    """1 -> A, 27 -> AA (índice 1-based)."""
    out = ""
    while index:
        index, rem = divmod(index - 1, 26)
        out = chr(ord("A") + rem) + out
    return out


def _to_xlsx(path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.worksheet.properties import PageSetupProperties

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
        input_fill = PatternFill("solid", fgColor="FFF8DC")
        calc_fill = PatternFill("solid", fgColor="E8F5EE")
        for i, row in enumerate(rows, start=2):
            kinds = _row_kinds(headers, row)
            for j, v in enumerate(row, start=1):
                c = ws.cell(row=i, column=j, value=v)
                c.fill = calc_fill if (isinstance(v, str) and v.startswith("=")) else input_fill
                kind = kinds[j - 1] if j - 1 < len(kinds) else "plain"
                if kind == "brl":
                    c.number_format = NUMBER_BRL
                elif kind == "pct":
                    c.number_format = NUMBER_PCT
        for j, w in enumerate(widths, start=1):
            ws.column_dimensions[ws.cell(row=1, column=j).column_letter].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        ws.sheet_properties.tabColor = "008F65"
        ws.row_dimensions[1].height = 28
        if name in ("Painel", "Relatorios", "Inicio", "Modelo_DRE", "Dicionario", "Configuracoes"):
            ws.sheet_view.showGridLines = False
            ws.column_dimensions["A"].font = Font(bold=True)
            for r in range(2, ws.max_row + 1):
                ws.cell(row=r, column=1).font = Font(bold=True)
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        ws.print_title_rows = "1:1"
        ws.print_area = _print_area(name, headers, rows)

    # validações de lista (XLSX)
    def add_list(sheet, rng, options):
        dv = DataValidation(type="list", formula1='"' + options + '"', allow_blank=True)
        wb[sheet].add_data_validation(dv)
        dv.add(rng)

    for sheet, col, options in LIST_VALIDATIONS:
        letter = col_letter(col)
        add_list(sheet, f"{letter}2:{letter}1000", options)
    # pré-preenche a fórmula de saldo do Fluxo_Caixa até a linha 1000 (Painel referencia E1000)
    ws_fc = wb["Fluxo_Caixa"]
    for r in range(5, 1001):
        ws_fc.cell(row=r, column=4).number_format = NUMBER_BRL
        saldo = ws_fc.cell(row=r, column=5, value=f'=E{r - 1}+IF(C{r}="Entrada",IF(D{r}="",0,D{r}),-IF(D{r}="",0,D{r}))')
        saldo.number_format = NUMBER_BRL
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
    # gráficos nativos (XLSX)
    from openpyxl.chart import BarChart, PieChart, Reference

    ws_p = wb["Painel"]
    bar = BarChart()
    bar.type = "col"
    bar.title = "Indicadores em R$ (Painel)"
    bar.y_axis.title = "R$"
    data = Reference(ws_p, min_col=2, min_row=1, max_row=8)
    cats = Reference(ws_p, min_col=1, min_row=2, max_row=8)
    bar.add_data(data, titles_from_data=True)
    bar.set_categories(cats)
    bar.height, bar.width = 8, 20
    ws_p.add_chart(bar, "F2")

    ws_fc = wb["Fluxo_Caixa"]
    bar2 = BarChart()
    bar2.type = "col"
    bar2.title = "Fluxo de caixa (valor e saldo)"
    data2 = Reference(ws_fc, min_col=4, max_col=5, min_row=1, max_row=30)
    bar2.add_data(data2, titles_from_data=True)
    bar2.height, bar2.width = 8, 20
    ws_fc.add_chart(bar2, "G2")

    ws_cc = wb["Centros_Custo"]
    pie = PieChart()
    pie.title = "Orçamento por centro de custo"
    data3 = Reference(ws_cc, min_col=2, min_row=1, max_row=max(ws_cc.max_row, 2))
    cats3 = Reference(ws_cc, min_col=1, min_row=2, max_row=max(ws_cc.max_row, 2))
    pie.add_data(data3, titles_from_data=True)
    pie.set_categories(cats3)
    pie.height, pie.width = 8, 14
    ws_cc.add_chart(pie, "F2")

    wb.properties.title = "Korvetlia Community"
    wb.properties.creator = "Korvetlia Community contributors"
    wb.properties.description = "Planilha independente de gestão empresarial (MIT)"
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


def _fmt_br(value) -> str:
    """Formata número no padrão brasileiro (milhar '.', decimal ',')."""
    txt = f"{float(value):,.2f}"
    return txt.replace(",", "X").replace(".", ",").replace("X", ".")


def _print_area(name, headers, rows) -> str:
    """Intervalo impresso por aba: dados usados (Fluxo_Caixa não imprime 1000 linhas vazias)."""
    from openpyxl.utils import get_column_letter

    last_col = get_column_letter(max(len(headers), 1))
    if name == "Fluxo_Caixa":
        last_row = 60
    else:
        last_row = len(rows) + 1 + (2 * len(INSTRUCOES_EXTRA) if name == "Calculadoras" else 0)
    return f"A1:{last_col}{max(last_row, 2)}"


def _col_kind(header) -> str:
    h = str(header)
    if "(R$" in h:
        return "brl"
    if "%" in h:
        return "pct"
    return "plain"


def _row_kinds(headers, row) -> list[str]:
    """Tipo por célula; a coluna Unidade (quando existe) define o formato do valor à esquerda."""
    kinds = [_col_kind(h) for h in headers]
    if "Unidade" in headers:
        u = headers.index("Unidade")
        if 0 < u < len(row):
            unit = str(row[u]).strip()
            kinds[u - 1] = "brl" if unit == "R$" else "pct" if unit == "%" else "plain"
    return kinds


def _to_ods(path: Path) -> Path:
    from odf.number import CurrencyStyle, CurrencySymbol, Number, NumberStyle
    from odf.number import Text as NumText
    from odf.style import (
        MasterPage,
        PageLayout,
        PageLayoutProperties,
        Style,
        TableCellProperties,
        TableColumnProperties,
        TableProperties,
        TextProperties,
    )
    from odf.table import (
        TABLENS,
        ContentValidation,
        ContentValidations,
        Table,
        TableCell,
        TableColumn,
        TableHeaderRows,
        TableRow,
    )
    from odf.text import P

    doc = OpenDocumentSpreadsheetCompat()
    auto = doc._doc.automaticstyles

    def _style(name, family, element, **attrs):
        s = Style(name=name, family=family, **attrs)
        s.addElement(element)
        auto.addElement(s)
        return name

    # formatos numéricos: R$ 1.234,56 e 12,34%
    cur = CurrencyStyle(name="kc-brl")
    cur.addElement(CurrencySymbol(text="R$ "))
    cur.addElement(Number(decimalplaces="2", grouping="true", minintegerdigits="1"))
    doc._doc.styles.addElement(cur)
    pct = NumberStyle(name="kc-pct")
    pct.addElement(Number(decimalplaces="2", minintegerdigits="1"))
    pct.addElement(NumText(text="%"))
    doc._doc.styles.addElement(pct)

    def _cell_style(name, background, number=None):
        s = Style(name=name, family="table-cell", datastylename=number)
        s.addElement(TableCellProperties(attributes={"backgroundcolor": background, "padding": "0.08cm"}))
        auto.addElement(s)
        return name

    _cell_style("kc-header", "#008F65")
    _cell_style("kc-input", "#FFF8DC")
    _cell_style("kc-calc", "#E8F5EE")
    _cell_style("kc-input-brl", "#FFF8DC", "kc-brl")
    _cell_style("kc-calc-brl", "#E8F5EE", "kc-brl")
    _cell_style("kc-input-pct", "#FFF8DC", "kc-pct")
    _cell_style("kc-calc-pct", "#E8F5EE", "kc-pct")

    htext = Style(name="kc-header-text", family="text")
    htext.addElement(TextProperties(attributes={"color": "#FFFFFF", "fontweight": "bold"}))
    auto.addElement(htext)
    bold = Style(name="kc-bold", family="text")
    bold.addElement(TextProperties(attributes={"fontweight": "bold"}))
    auto.addElement(bold)

    READ_SHEETS = ("Painel", "Relatorios", "Inicio", "Modelo_DRE", "Configuracoes", "Dicionario")

    col_styles: dict = {}

    def _col_style(cm):
        key = f"kc-col-{str(cm).replace('.', '_')}"
        if key not in col_styles:
            _style(key, "table-column", TableColumnProperties(columnwidth=f"{cm}cm"))
            col_styles[key] = key
        return key

    # página A4 paisagem com margens de 1 cm (legível ao abrir/imprimir no LibreOffice)
    page = PageLayout(name="kc-page")
    page.addElement(PageLayoutProperties(printorientation="landscape", margin="1cm", pagewidth="29.7cm", pageheight="21cm"))
    auto.addElement(page)
    doc._doc.masterstyles.addElement(MasterPage(name="kc-master", pagelayoutname="kc-page"))
    _style("ta-kc", "table", TableProperties(), masterpagename="kc-master")

    def _cell(value, kind="plain", formula=False, bold=False, validation=None):
        suffix = {"brl": "-brl", "pct": "-pct"}.get(kind, "")
        style = ("kc-calc" if formula else "kc-input") + suffix
        if formula:
            c = TableCell(valuetype="float", stylename=style)
            c.setAttribute("formula", f"of:={_ods_formula(value)}")
            c.addElement(P(text=""))
            if validation:
                c.attributes[(TABLENS, "content-validation-name")] = validation
            return c
        if isinstance(value, (int, float)):
            c = TableCell(valuetype="float", value=str(value), stylename=style)
            if kind == "brl":
                shown = f"R$ {_fmt_br(value)}"
            elif kind == "pct":
                shown = f"{_fmt_br(value)}%"
            else:
                shown = str(int(value)) if float(value).is_integer() else _fmt_br(value)
            c.addElement(P(stylename="kc-bold", text=shown) if bold else P(text=shown))
            if validation:
                c.attributes[(TABLENS, "content-validation-name")] = validation
            return c
        c = TableCell(valuetype="string", stylename="kc-input")
        txt = "" if value is None else str(value)
        c.addElement(P(stylename="kc-bold", text=txt) if bold else P(text=txt))
        if validation:
            c.attributes[(TABLENS, "content-validation-name")] = validation
        return c

    def _header_row(headers):
        row = TableRow()
        for h in headers:
            c = TableCell(valuetype="string", stylename="kc-header")
            c.addElement(P(stylename="kc-header-text", text=str(h)))
            row.addElement(c)
        return row

    def _data_row(values, kinds, bold_first=False, validations=None):
        row = TableRow()
        for j, v in enumerate(values):
            kind = kinds[j] if j < len(kinds) else "plain"
            is_formula = isinstance(v, str) and v.startswith("=")
            dv = (validations or {}).get(j + 1)
            row.addElement(
                _cell(v[1:] if is_formula else v, kind=kind, formula=is_formula, bold=bold_first and j == 0, validation=dv)
            )
        return row

    # validações de lista por célula (ODS 1.3: content-validation-name no próprio cell)
    dv_names: dict[tuple[str, int], str] = {}
    cvs = ContentValidations()
    for sheet, col, options in LIST_VALIDATIONS:
        name_dv = f"kc-dv-{sheet}-{col_letter(col)}"
        dv_names[(sheet, col)] = name_dv
        opts = ";".join(f'"{o}"' for o in options.split(","))
        cv = ContentValidation(name=name_dv, condition=f"of:cell-content-is-in-list({opts})", displaylist="unsorted")
        cv.attributes[(TABLENS, "allow-empty-cell")] = "true"
        cv.attributes[(TABLENS, "base-cell-address")] = f"{sheet}.{col_letter(col)}2"
        cvs.addElement(cv)
    doc.spreadsheet.addElement(cvs)

    for name, headers, rows, widths in SHEETS:
        table = Table(name=name, stylename="ta-kc", printranges=_print_area(name, headers, rows))
        sheet_validations = {col: dv for (sheet, col), dv in dv_names.items() if sheet == name}
        for w in widths:
            table.addElement(TableColumn(stylename=_col_style(round(w * 0.22, 2))))
        header_rows = TableHeaderRows()
        header_rows.addElement(_header_row(headers))
        table.addElement(header_rows)
        for row in rows:
            table.addElement(
                _data_row(row, _row_kinds(headers, row), bold_first=name in READ_SHEETS, validations=sheet_validations)
            )
        if name == "Fluxo_Caixa":
            kinds = [_col_kind(h) for h in headers]
            for r in range(5, 1001):
                f = f'=E{r - 1}+IF(C{r}="Entrada",IF(D{r}="",0,D{r}),-IF(D{r}="",0,D{r}))'
                table.addElement(_data_row(["", "", "", "", f], kinds, validations=sheet_validations))
        elif sheet_validations:
            # linha vazia repetida: mantém a validação disponível ao usuário nas próximas 100 linhas
            rows_extra = TableRow(numberrowsrepeated=100)
            for col in range(1, max(sheet_validations) + 1):
                cell = TableCell()
                if col in sheet_validations:
                    cell.attributes[(TABLENS, "content-validation-name")] = sheet_validations[col]
                rows_extra.addElement(cell)
            table.addElement(rows_extra)
        if name == "Calculadoras":
            for title, text in INSTRUCOES_EXTRA:
                table.addElement(_data_row([title], ["plain"]))
                table.addElement(_data_row([text], ["plain"]))
        doc.spreadsheet.addElement(table)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    _inject_ods_charts(path)
    return path


# (aba, célula de ancoragem, nome do gráfico, título, [(rótulos, valores)], tipo, largura, altura)
ODS_CHARTS = [
    ("Painel", "Painel.F2", "grafico-painel", "Indicadores em R$ (Painel)", [("Painel.A2:A8", "Painel.B2:B8")], "chart:bar", "16cm", "7cm"),
    (
        "Fluxo_Caixa",
        "Fluxo_Caixa.G2",
        "grafico-fluxo",
        "Fluxo de caixa (valor e saldo)",
        [("Fluxo_Caixa.A2:A30", "Fluxo_Caixa.D2:D30"), ("Fluxo_Caixa.A2:A30", "Fluxo_Caixa.E2:E30")],
        "chart:bar",
        "16cm",
        "7cm",
    ),
    (
        "Centros_Custo",
        "Centros_Custo.F2",
        "grafico-centros",
        "Orçamento por centro de custo",
        [("Centros_Custo.A2:A3", "Centros_Custo.B2:B3")],
        "chart:pie",
        "12cm",
        "7cm",
    ),
]


def _chart_frame(spec) -> str:
    (sheet, anchor, name, title, series, kind, width, height) = spec
    series_xml = "".join(
        f'<chart:series chart:class="{kind}" chart:values-cell-range-address="{values}" chart:label-cell-address="{labels.split(":")[0]}"/>'
        for labels, values in series
    )
    data_range = series[0][0].split(":")[0].rsplit(".", 1)[0] + f".A1:{series[0][1].split(':')[1]}"
    return (
        f'<draw:frame xmlns:chart="urn:oasis:names:tc:opendocument:xmlns:chart:1.0" '
        f'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
        f'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
        f'draw:name="{name}" svg:width="{width}" svg:height="{height}" '
        f'table:end-cell-address="{anchor}" table:end-x="{width}" table:end-y="{height}">'
        f'<chart:chart chart:class="{kind}" svg:width="{width}" svg:height="{height}">'
        f"<chart:title><text:p>{title}</text:p></chart:title>"
        f'<chart:plot-area table:cell-range-address="{data_range}" chart:data-source="{data_range}">'
        f"{series_xml}</chart:plot-area></chart:chart></draw:frame>"
    )


def _inject_ods_charts(path: Path) -> None:
    """Ancora gráficos nativos nas abas indicadas (LibreOffice renderiza; validado em teste)."""
    import re
    import zipfile

    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        content = z.read("content.xml").decode("utf-8")
        payload = {n: z.read(n) for n in names if n != "content.xml"}

    for spec in ODS_CHARTS:
        sheet = spec[0]
        m = re.search(r'(<table:table table:name="' + re.escape(sheet) + r'"[^>]*>.*?)(</table:table>)', content, re.S)
        if not m:
            continue
        ncols = spec[5] and len(re.findall(r"<table:table-column", m.group(1))) or 4
        cell = (
            "<table:table-row>"
            f'<table:table-cell table:number-columns-repeated="{max(ncols, 4)}">'
            f"<text:p>{_chart_frame(spec)}</text:p></table:table-cell></table:table-row>"
        )
        content = content[: m.end(1)] + cell + content[m.start(2) :]

    tmp = path.with_suffix(".tmp.ods")
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr("mimetype", payload.pop("mimetype"), compress_type=zipfile.ZIP_STORED)
        for name, data in payload.items():
            z.writestr(name, data)
        z.writestr("content.xml", content)
    tmp.replace(path)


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
