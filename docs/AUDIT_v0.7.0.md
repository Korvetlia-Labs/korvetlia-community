# Auditoria técnica e plano de evolução — v0.7.0 (2026-12-24)

> Escopo: Sprint 0 (estabilização, auditoria e planejamento) + primeira onda de
> implementação contínua (esquema 5, CRM/ERP, documentos, relatórios, API e UI).
> Nada aqui é declarado concluído sem comando executado e saída verificada.

## 1. Falha SQLite investigada e resultado

**Falha original:** `tests/test_library_export.py::test_export_is_race_free_under_concurrency`
falhava com `sqlite3.InterfaceError: bad parameter or other API misuse` (185 passed, 1 failed).

**Investigação (systematic-debugging):**

1. Reprodução consistente com 8 threads chamando `LibraryService.export_item` no mesmo
   `Database(":memory:")`. O trace apontava para `sqlite3.Connection.execute` dentro de
   `LibraryService.favorite_ids`.
2. A conexão era única, criada com `sqlite3.connect(..., check_same_thread=False)` e
   compartilhada sem lock entre threads. O `os.link` da exportação já era livre de corrida;
   a origem do erro era o acesso concorrente à **mesma** conexão SQLite (cursor/statement
   compartilhados), não o sistema de arquivos nem o teste.
3. **Hipótese confirmada** por correção mínima: serializar toda operação da conexão.

**Correção aplicada (`core/repositories/database.py`):**

- `_LockedConnection` / `_LockedCursor` com `threading.RLock`; `Database.conn` é o proxy.
- `__enter__/__exit__` mantêm o lock durante a transação; iteração de cursor usa `__next__`
  bloqueado; erros liberam o lock.
- Operações que o módulo `sqlite3` exige em conexão nativa (`backup`, `executescript`,
  `row_factory`) usam `_conn` **sob o mesmo lock**.
- `audit()` aceita detalhes em dict ou lista (tipagem corrigida).

**Evidência:** `pytest -q` → **210 passed** (186 originais + 24 novos), incluindo o teste de
concorrência original sem alteração de critério.

**Limitação de versões:** só há Python **3.14.4** instalado neste ambiente (`python3.11/12/13`
ausentes; `python3 -m venv` falha por falta de `python3.14-venv`). O projeto declara `>=3.11`;
os testes foram executados em 3.14.4 com reutilização de venv existente. A matriz 3.11–3.13
permanece dependente de CI.

## 2. Testes e verificações executadas

| Verificação | Comando | Resultado |
|---|---|---|
| Pytest | `python -m pytest -q` | **210 passed** (4,6 s) |
| Ruff lint | `ruff check .` | **All checks passed!** |
| Ruff format | `ruff format --check .` | **149 files already formatted** |
| Mypy | `mypy core app api --ignore-missing-imports` | **sem erros** (1 nota em `app/screens.py`) |
| Bandit | `bandit -r core api app` | **0 achados** (comentários `nosec` justificados para SQL dinâmico com whitelist e fallbacks opcionais) |
| pip-audit | `pip-audit --skip-editable` | **No known vulnerabilities found** |
| Autoverificação do app | `python -m app.main --check` | `CHECK OK app=korvetlia-community schema=5 integrity=ok icon=True` |
| Wheel local | `pip wheel . --no-deps` + `--check` fora do repo | wheel 0.7.0 (111 arquivos), `schema=5 integrity=ok` |
| Website | `npm run build` | **OK**: 6 páginas Astro geradas (Node v22.11.0 baixado localmente em `/tmp/opencode`; `npm ci` + build) |
| UI com display | `python scripts/ui_functional_check.py` | não executado sem display X11/Wayland; requer Xvfb/desktop |

Correções de qualidade aplicadas: `ruff format` em 21 arquivos; tipagem corrigida em
`Database.audit`, `FinanceService`, `SalesService`, `ImportExportService`, `LibraryService`,
`api/app.py`; achados Bandit documentados/mitigados (XML com DOCTYPE/ENTITY já recusado antes
do parse, SQL dinâmico com colunas de whitelist, fallbacks opcionais).

## 3. Diagnóstico arquitetural

- **Camadas mantidas:** `app/` (Kivy, sem regra de negócio) → `core/services/` (casos de uso)
  → `core/domain/` + `core/calculations/` (regras puras, `Decimal`/centavos) →
  `core/repositories/` (SQLite, migrações, backup, auditoria). `core/exports/` centraliza
  datasets e formatos; `api/` expõe REST local opcional; `spreadsheet/` é independente.
- **Novos serviços:** `DocumentService`; ampliações em `CrmService`, `CatalogService`,
  `SalesService`, `FinanceService`, `ProjectService` e `DashboardService`.
- **Pontos fortes:** esquema canônico único; invariantes financeiras testadas; backup validado
  por SHA-256 e integridade; exportação atômica; API restrita a loopback; licença MIT preservada.
- **Riscos estruturais:** `Database` com lock global serializa leituras e escritas (correto,
  porém limita paralelismo); serviços ainda concentram SQL direto (sem repositórios por
  agregado); ausência de camada de permissões/usuários; migrations sem versão de rollback
  automática (dependem de snapshot em memória e backup); UI sem suíte visual automatizada
  neste ambiente.

## 4. Diagnóstico do banco

- **Versão atual:** esquema **5** (`SCHEMA_VERSION = 5`), migrações `001`–`005` aplicadas em
  cadeia; `core/embedded_data.py` regenerado e verificado por teste de drift.
- **Migração 005 (aditiva):** tabelas `opportunity_history`, `stock_lots`, `documents`,
  `sales_goals`, `financial_closings`; colunas `products.max_stock_milli/location/barcode`,
  `project_tasks.priority/parent_task_id/completed_at/notes`, `sales.converted_to_id`;
  14 índices de desempenho adicionais (itens de venda/compra, competência, caixa, entidades).
- **Integridade:** `PRAGMA foreign_keys=ON`; `integrity_check()` verifica `integrity_check` e
  `foreign_key_check`; lotes e histórico usam `ON DELETE CASCADE`; subtarefas em cascata;
  `documents.entity_id` é polimórfico e validado no serviço.
- **Transações:** vendas/compras/inventário/consumo de lote usam a transação do chamador com
  `commit=False`; fechamento financeiro bloqueia mutações de competência/caixa; rollback de
  migração por snapshot em memória; restauração valida integridade, versão e hash.
- **Riscos e melhorias:** lock global pode ser gargalo em grandes volumes (avaliar pool
  read-only/WAL ou repositórios com conexão por thread); `documents` com BLOB aumenta o
  tamanho do banco/backup (limite de 25 MB por anexo); `financial_entries` vinculadas a
  venda/compra usam ausência de `ON DELETE` (proteção contra exclusão, sem exclusão física);
  fechamento não bloqueia baixa de lançamento de competência fechada com caixa em mês aberto
  (decisão intencional: competência ≠ caixa; documentada); próxima evolução: políticas de
  retenção, integridade de anexos com verificação de hash na exportação e testes de carga.

## 5. Matriz funcional CRM + ERP

Legenda de status: **Completo** = serviço + persistência + testes automatizados; **Parcial** =
funciona com limitações objetivas; **Ausente** = não implementado.

| Área | Capacidade | Status | Evidência / lacuna |
|---|---|---|---|
| CRM | Clientes, fornecedores, parceiros, leads, empresas, pessoas | Completo | `parties`, `CrmService`, testes |
| CRM | Contatos vinculados | Completo | `contacts`, `add_contact`; sem edição/remoção ainda |
| CRM | Oportunidades, etapas e status | Completo | `opportunities`, wins/losses, previsão ponderada |
| CRM | Histórico de movimentação do pipeline | Completo (novo) | `opportunity_history`, `opportunity_history()` |
| CRM | Atividades, follow-ups e vencidos | Completo | `activities`, `overdue_activities`; sem lembretes de SO |
| CRM | Tags, origem, notas, arquivamento | Parcial | campos texto em `parties`; sem segmentação/filtros avançados |
| CRM | Campos personalizados | Ausente | requer modelagem de metadados |
| CRM | Documentos por cliente/contrato | Completo (novo) | `DocumentService`, tela e API |
| CRM | Propostas/orçamentos vinculados à oportunidade | Parcial | orçamento existe em vendas; vínculo direto com oportunidade ausente |
| Comercial | Orçamento → pedido → venda/OS | Completo (novo) | `convert_sale`, conversão única; sem status próprio de "convertido" no CHECK |
| Comercial | Comissão por vendedor | Completo | pontos-base, cálculo testado |
| Comercial | Metas de vendas e progresso | Completo (novo) | `sales_goals`, `goal_progress` |
| Comercial | Tabelas de preços/descontos por cliente | Ausente | desconto por item/documento existe |
| Compras | Pedido de compra, confirmação, entrada de estoque e pagável | Completo | `SalesService.create/confirm_purchase` |
| Compras | Cotações, comparação de preços e aprovações | Ausente | backlog priorizado |
| Estoque | Produtos/serviços, entradas, saídas, ajustes e inventário | Completo | `CatalogService`, auditoria |
| Estoque | Estoque mínimo/máximo, localização, código de barras | Completo (novo) | colunas + `overstock` + `get_by_barcode` |
| Estoque | Lotes, validade e alertas | Completo (novo) | `stock_lots`, `receive_lot`, `consume_lot`, `expiring_lots` |
| Estoque | Valorização gerencial do estoque | Completo (novo) | `stock_valuation_cents` |
| Estoque | Múltiplos depósitos / números de série | Ausente | localização textual por produto/lote |
| Financeiro | Contas a pagar/receber, parciais, parcelas, recorrências | Completo | `FinanceService`, testes |
| Financeiro | Transferências neutras, estornos, conciliação, cancelamento | Completo | regras e testes |
| Financeiro | Encargos de atraso (cálculo e lançamento idempotente) | Completo | `late_charges`, `apply_late_charges` |
| Financeiro | Fluxo de caixa e projeção por vencimento | Completo | `cashflow_projection`, dashboard |
| Financeiro | DRE gerencial por competência | Completo (novo) | `income_statement`, categoria, margem |
| Financeiro | Fechamento/reabertura de período | Completo (novo) | `financial_closings`, bloqueios e auditoria |
| Financeiro | Descontos/juros explícitos na baixa | Parcial | baixa aceita apenas valor; encargos em lançamento separado |
| Financeiro | Demonstrações contábeis oficiais / fiscal | Ausente (fora do escopo) | não prometido |
| Projetos | Projetos, tarefas, progresso | Completo | `ProjectService` |
| Projetos | Prioridade, subtarefas, conclusão/reabertura, vencidas | Completo (novo) | colunas + métodos + testes |
| Projetos | Calendário, checklists, processos | Ausente | backlog |
| Documentos | Anexos locais, SHA-256, exportação segura, exclusão auditada | Completo (novo) | `DocumentService`, testes de traversal/limite |
| Documentos | Geração de PDF a partir de registros | Parcial | exportadores PDF de datasets existem; documentos comerciais dedicados ausentes |
| Relatórios | Dashboard, vendas por cliente, despesas, melhores produtos, fluxo mensal | Completo | `DashboardService`, testes |
| Relatórios | Relatórios exportáveis (ODS/XLSX/CSV/PDF/MD/JSON) | Completo | 15 datasets, inclui `documents`, `stock_lots`, `sales_goals` |
| Ferramentas | Calculadoras financeiras/comerciais | Completo | `core/calculations`, testes e planilha |
| Ferramentas | Biblioteca de templates/kits e cópias editáveis | Completo | `LibraryService`, 33 itens |
| Ferramentas | Planilha ODS/XLSX independente | Completo | `spreadsheet/generate.py`, testes |
| Administração | Auditoria (`audit_log`), configurações, licença MIT | Parcial | auditoria em operações-chave; sem tela de log |
| Administração | Usuários, perfis, permissões, empresas/filiais/departamentos | Ausente | próxima fundação de arquitetura |
| Integração | API REST local opcional, token opcional, loopback | Completo | `api/app.py`, 5 grupos novos de endpoints |
| Dados | Backup/restauração ZIP+SHA-256, migrações, importação CSV/JSON/ODS/XLSX/XML/OFX | Completo | testes de integridade e segurança |

## 6. Problemas encontrados (e tratamento)

1. **Concorrência SQLite** — corrigido com proxy serializado (item 1).
2. **Formatação/tipagem/segurança estática** — normalizados e limpos (item 2).
3. **Ausência de histórico de pipeline** — criado `opportunity_history`.
4. **Ausência de lotes/validade no estoque** — criada tabela e fluxo transacional.
5. **Ausência de gestão documental** — criado `DocumentService` com limites e nomes seguros.
6. **Ausência de DRE/fechamento** — implementados com bloqueio de período e auditoria.
7. **Órfãos aparentes em `project_tasks`** — resolvidos com prioridade/subtarefas em cascata.
8. **`api/app.py`** não expunha vendas/compras/oportunidades — adicionados endpoints testados.
9. **Site desatualizado** — atualizado com funcionalidades reais do `main` (sem prometer
   artefatos 0.7.0) e build Astro validado localmente (6 páginas).
10. **Riscos remanescentes** — permissões/usuários, cotações de compra, tabelas de preço,
    múltiplos depósitos e cobertura 3.11–3.13 em CI.

## 7. Proposta de design system

**Implementado nesta sessão:**

- Tokens em `app/theme.py`: escala de espaçamento (`SPACE`), tipografia (`TYPE`), raios
  (`RADIUS`), paleta semântica claro/escuro (`success/warning/danger/info/focus/overlay`)
  com contraste AA sobre superfícies; tema claro/escuro existente preservado.
- Componentes em `app/ui.py`: `Card` com superfície e borda; `SectionHeader`; `KpiCard`;
  `Badge`; `Divider`; `EmptyState`; `MessageLabel`; `ResponsiveButton`; `ButtonRow` adaptativo;
  `FieldRow`; `Selector`; `BodyScroll` com alinhamento ao topo.
- Aplicação: painel com KPIs e seções; novas telas `ReportsScreen` e `DocumentsScreen`.
- Enum labels pt-BR para prioridade de tarefa e tipo de entidade documental.

**Diretrizes para o redesign integral (próximas sprints):**

- Hierarquia: um `BaseScreen` com cabeçalho de página, seções (`SectionHeader`), cartões e
  ações primárias únicas; ações destrutivas com confirmação e cor `danger`.
- Navegação: grupos atuais mantidos; ícones leves e estado ativo por contraste (não só cor);
  atalhos de teclado documentados.
- Formulários: labels persistentes (não só placeholder), validação inline com mensagens
  semânticas, foco visível com `focus`.
- Tabelas/listas: cabeçalho fixo, ordenação, estados vazios (`EmptyState`), paginação para
  grandes volumes; valores alinhados à direita com `format_brl`.
- Acessibilidade: contraste AA verificado nos dois temas, alvos de toque ≥ 44 dp em mobile,
  não depender exclusivamente de cor, textos quebrados sem corte.
- Responsividade: breakpoints existentes `NARROW/MEDIUM/WIDE`; `ButtonRow`/grades adaptativas.
- Feedback: mensagens de sucesso/erro com `MessageLabel`, estados de carregamento e
  confirmação de operações destrutivas.

## 8. Comparação com o Korvetlia Suite — limitação explícita

**Não há código-fonte, binário, documentação funcional oficial nem histórico do Korvetlia
Suite disponível neste ambiente.** O repositório declara apenas que o Suite é produto separado,
proprietário e privado (`docs/LICENSING.md`, `NOTICE`). Portanto:

- nenhuma funcionalidade do Suite foi declarada como incorporada;
- a matriz de paridade está em [`docs/SUITE_PARITY.md`](SUITE_PARITY.md) com colunas de
  evidência marcadas como **Pendente**;
- **acesso solicitado ao proprietário:** repositório/branch (ou build e documentação
  funcional), inventário de funcionalidades, regras de negócio, esquema de dados, licença/
  autorização de incorporação e critérios de aceitação por módulo;
- o trabalho continua no Community sem depender desse acesso.

## 9. Roadmap priorizado

Detalhamento executável em [`docs/ROADMAP.md`](ROADMAP.md). Resumo:

1. **Sprint 1 (concluído nesta sessão)** — estabilização SQLite, qualidade estática, esquema 5
   com histórico de pipeline/lotes/documentos/metas/fechamento/DRE/conversão, API e UI base.
2. **Sprint 2 — Fundação administrativa e permissões:** empresas/filiais/departamentos/centros
   de custo ampliados, usuários locais com hash seguro, perfis/permissões por ação, tela de
   auditoria, testes de autorização e imutabilidade. Sem dependência externa.
3. **Sprint 3 — Compras e estoque avançado:** cotações, comparação, aprovação, recebimento
   parcial; múltiplos depósitos e transferências entre locais; testes de custo médio.
4. **Sprint 4 — CRM comercial completo:** vínculo oportunidade ↔ orçamento, tabelas de preço,
   propostas com PDF dedicado, lembretes locais, campos personalizados, segmentação.
5. **Sprint 5 — Financeiro avançado:** baixa com desconto/juros/multa conciliados, previsão
   financeira, conciliação assistida, relatórios DRE por centro de custo e fechamento anual.
6. **Sprint 6 — UX/UI integral e acessibilidade:** redesign de todas as telas com design system,
   testes de layout em temas/densidades, capturas e documentação de uso.
7. **Sprint 7 — Distribuição:** build web (site) atualizado, empacotamento multiplataforma em CI,
   SBOM/segurança, release notes e publicação estável.

## 10. Primeiro sprint recomendado (e já executado)

**Sprint 1 — Estabilização e expansão estrutural** (executado): correção thread-safe do
SQLite; Ruff/mypy/Bandit/pip-audit limpos; migração aditiva 5; serviços e testes de histórico
de pipeline, lotes/validade, documentos, metas, DRE, fechamento financeiro, conversão de
orçamento e tarefas com prioridade/subtarefas; endpoints e datasets; tokens/componentes de UI
e telas de Relatórios e Documentos. **Próximo passo imediato:** Sprint 2 (fundação
administrativa e permissões), sem aguardar acesso ao Suite.
