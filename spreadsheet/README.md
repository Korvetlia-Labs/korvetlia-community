# Planilha independente — Korvetlia Community

Versão completa do sistema **em planilha**, para usar sem instalar o aplicativo.
Compatível prioritariamente com **LibreOffice Calc**; sem macros, scripts ou servidor.

## Arquivos

- `ods/korvetlia-community.ods` — formato principal (recomendado)
- `xlsx/korvetlia-community.xlsx` — intercâmbio (Excel e outras planilhas)

Gerados por `spreadsheet/generate.py` (`python scripts/generate_spreadsheet.py`),
fiel ao esquema canônico em `../schema/`. Valores monetários na planilha em **reais**
(no aplicativo/SQLite: centavos inteiros).

## Como usar

1. Abra o ODS no LibreOffice Calc.
2. Preencha `Configuracoes` (empresa, moeda, data-base) e `Cadastros`.
3. Lance vendas/compras; reflita em `Contas_Receber`/`Contas_Pagar` (status e saldos calculados).
4. Registre cada movimentação de caixa em `Fluxo_Caixa` (Tipo = Entrada/Saída; o saldo é acumulado por fórmula). O `Painel` resume tudo.
5. Não renomeie abas nem insira colunas antes das tabelas — isso quebra referências de fórmulas.

## Abas

Painel · Configurações · Cadastros · CRM · Produtos/Serviços · Vendas · Compras · Estoque ·
Financeiro · Contas a Pagar/Receber · Fluxo de Caixa · Calculadoras · Templates/Kits · Dicionário.

## Qualidade verificada

- Fórmulas auditáveis (margem × markup separados, SUMIF no Painel, saldo acumulado com guarda para linhas vazias).
- Validação por listas no XLSX (status, tipo de movimento) e formatação condicional de saldo negativo.
- Teste automatizado abre o ODS no LibreOffice, recalcula e confere valores do Painel e das Calculadoras (`tests/test_spreadsheet.py`); sem LibreOffice instalado, esse teste específico é pulado e os demais (estrutura/fórmulas) continuam valendo.
