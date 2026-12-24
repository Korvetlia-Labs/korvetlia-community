# Matriz de paridade — Korvetlia Suite × Korvetlia Community

## Limitação de acesso (registrada em 2026-12-24)

O **código-fonte, binário, documentação funcional e histórico do Korvetlia Suite não estão
disponíveis neste ambiente**. Os únicos registros no repositório são declarações de que o
Suite é um produto separado, proprietário e privado (`docs/LICENSING.md`, `NOTICE`).

Por isso:

- nada do Suite foi alegado como incorporado;
- as células da coluna **Suite** estão como **Pendente** (sem evidência acessível);
- a coluna **Community** reflete apenas o que foi verificado por código + testes neste
  repositório (ver `docs/AUDIT_v0.7.0.md`).

## Acesso solicitado ao proprietário do Suite

Para completar a comparação e incorporar funcionalidades com licença adequada, é necessário:

1. Repositório/branch ou build executável do Suite, com autorização escrita de uso/adaptação.
2. Inventário funcional oficial (módulos, telas e regras de negócio) ou documentação de produto.
3. Esquema de dados/API, se houver, e políticas de migração.
4. Lista priorizada de recursos que diferenciam o Suite e critérios de aceitação.
5. Esclarecimento de licença/terceiros para qualquer código ou ativo reaproveitado.

## Matriz (capacidades conhecidas do briefing × estado verificado no Community)

| Capacidade | Suíte (evidência) | Community (evidência) | Gap / próximo passo |
|---|---|---|---|
| Clientes, fornecedores, leads, contatos | Pendente | Implementado (`parties`, `contacts`, testes) | Validar paridade quando houver acesso |
| Oportunidades, funil, histórico e previsão | Pendente | Implementado (`opportunities`, `opportunity_history`, previsão ponderada) | Etapas personalizadas e campos customizados no roadmap |
| Atividades, follow-ups, agenda | Pendente | Parcial (`activities`, vencidos; sem lembretes de sistema) | Lembretes locais e calendário |
| Orçamentos, pedidos, vendas e OS | Pendente | Implementado com conversão única (`convert_sale`) | Tabelas de preço e propostas PDF dedicadas |
| Comissões e metas | Pendente | Implementado (`commission_pct_x100`, `sales_goals`, progresso) | Metas por equipe/filial |
| Compras e fornecedores | Pendente | Parcial (pedido + confirmação + estoque + pagável) | Cotações, comparação e aprovação |
| Estoque, inventário, lotes e validade | Pendente | Implementado (movimentos, inventário, lotes, validade, localização, barcode, valorização) | Múltiplos depósitos e números de série |
| Financeiro (AP/AR, caixa, parcelas, recorrências, baixas) | Pendente | Implementado com invariantes testadas | Desconto/juros na baixa |
| DRE gerencial e fechamento | Pendente | Implementado (`income_statement`, `financial_closings`) | DRE por centro de custo/filial |
| Projetos, tarefas e subtarefas | Pendente | Implementado (prioridade, subtarefas, vencidas) | Calendário, checklists, processos |
| Documentos e anexos | Pendente | Implementado (`DocumentService`, 25 MB, SHA-256, exportação segura) | Geração de PDF de documentos comerciais |
| Relatórios e dashboards | Pendente | Implementado (painel, DRE, pipeline, estoque, exportação universal) | Relatórios customizados salvos |
| Calculadoras e ferramentas | Pendente | Implementado (calculadoras, biblioteca, planilha ODS/XLSX independente) | — |
| Importação/exportação/backup | Pendente | Implementado (CSV/JSON/ODS/XLSX/XML/OFX; backup ZIP+SHA-256) | — |
| Usuários, perfis e permissões | Pendente | **Ausente** | Sprint 2 do roadmap |
| Empresas, filiais, departamentos | Pendente | **Ausente** (centros de custo básicos) | Sprint 2 do roadmap |
| API e integrações | Pendente | API REST local opcional; Connector Hub vazio | Integrações opcionais com testes |
| Multiplataforma | Pendente | Evidências v0.6.0 para Linux/Windows/macOS/Android; iOS não assinado | Revalidar builds após mudanças |

## Regra de atualização

Cada linha só pode receber status **Incorporado/Equivalente** quando houver: (a) acesso
licenciado à referência do Suite; (b) implementação no Community; (c) teste automatizado e
documentação correspondente.
