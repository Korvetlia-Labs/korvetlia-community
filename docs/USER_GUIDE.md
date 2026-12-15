# Guia do usuário — Korvetlia Community

## Primeiros passos

1. Abra o aplicativo (ou a planilha ODS no LibreOffice Calc).
2. Em **CRM**, cadastre seus clientes/fornecedores (nome, tipo, documento, contatos).
3. Em **Produtos**, cadastre produtos (com estoque) e serviços (sem estoque).
4. Em **Vendas**, crie o rascunho (venda, orçamento ou ordem de serviço) e **confirme**:
   o estoque baixa e a conta a receber é gerada automaticamente (somente para vendas).
5. Em **Financeiro**, baixe recebimentos/pagamentos (totais ou parciais), transfira entre
   contas e estorne quando necessário — o histórico nunca é apagado.
6. Acompanhe tudo no **Painel**: saldos, vencidos, projeção de caixa e fluxo mensal.

## Conceitos importantes

- **Competência × caixa**: a data do fato (venda/compra) é separada da data do pagamento.
  Relatórios mensais de caixa usam a data do pagamento; projeções usam o vencimento.
- **Transferências** entre suas contas (ex.: Caixa → Banco) **não são receita nem despesa**:
  elas apenas movem saldo. Use a ação de transferência, não um pagamento + recebimento.
- **Estorno** cria um movimento inverso e preserva o original. Cancelamentos nunca apagam
  movimentações; um lançamento com baixas só pode ser cancelado após estornar as baixas.
- **Margem ≠ markup**: margem é sobre o preço de venda; markup é sobre o custo.
  Ex.: custo R$ 60 e preço R$ 100 ⇒ margem 40%, markup 66,67%.
- **Estoque**: serviços não têm estoque. Ajustes de inventário são movimentos registrados
  (motivo no campo de observações), nunca edição silenciosa do saldo.

## Backup e segurança dos dados

- Em **Configurações → Backup ZIP completo**, o app gera um arquivo com o banco e um
  manifesto SHA-256 para conferência.
- **Não** sincronize a pasta do banco por Dropbox/Google Drive/OneDrive: serviços de
  sincronização podem corromper o SQLite. Sincronize **backups ZIP** ou a planilha exportada.
- Exporte CSV/JSON em Configurações para abrir no LibreOffice/Excel.

## Planilha independente

Mesmas abas e mesma lógica, sem instalar o app: comece por `Configuracoes`, lance em
`Fluxo_Caixa` (Entrada/Saída) e veja o `Painel` calcular. Não renomeie abas nem insira
colunas antes das tabelas (quebra fórmulas). Não há macros.

## Problemas comuns

| Sintoma | O que verificar |
|---|---|
| "estoque insuficiente" ao confirmar venda | Saldo do produto em Produtos; lance entrada por compra ou ajuste de inventário |
| Baixa maior que o saldo | O valor não pode passar do restante do lançamento (parciais são somados) |
| Não cancela lançamento | Estorne as baixas primeiro (o histórico é preservado de propósito) |
| Saldo do Painel ≠ minha conta | Confira `opening` da conta e se transferências foram lançadas como transferência (não como pagamento+recebimento) |
