# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Este projeto usa versionamento semântico; releases públicas somente em tags `vX.Y.Z` do proprietário.

## [0.8.0] - 2026-12-24 (publicado)

### Adicionado
- **Esquema 11** (`011_enterprise_expansion.sql`, aditivo): campos personalizados
  (`custom_field_definitions`, `custom_field_values`), atendimento (`support_tickets`,
  `ticket_interactions`), automações locais (`automation_rules`, `automation_runs`),
  notificações offline (`notifications`) e orçamento financeiro gerencial (`financial_budgets`).
- **Campos personalizados** (`CustomFieldService`): definições por empresa/entidade com tipos
  `text`, `number`, `date`, `boolean` e `select`, opções, obrigatoriedade, valores validados,
  exclusão protegida e permissões `customfields:read/write`.
- **Atendimento** (`SupportService`): chamados numerados (`SUP-####`), prioridades, prazos,
  responsável, interações, ciclo de status, avaliação de satisfação e indicadores reais.
- **Automações locais** (`AutomationService`): gatilhos para títulos vencidos, atividades
  próximas, contratos expirando, estoque baixo e chamados atrasados; ações de notificação
  ou criação de tarefa; deduplicação, histórico de execução e isolamento de falhas.
- **Notificações e agenda integrada**: central local de notificações com leitura individual/
  em lote e agenda consolidando atividades, tarefas, títulos, contratos e chamados.
- **Orçamento financeiro gerencial**: `set_budget`, `list_budgets`, `delete_budget` e
  `budget_vs_actual` (planejado × realizado por período, centro de custo e categoria).
- **API local**: endpoints para campos personalizados, chamados, automações, notificações,
  agenda e orçamentos; serviços reutilizados sem duplicar regras.
- **Interface**: tela “Atendimento, automações e agenda” com operações reais; logo oficial com
  tipografia aplicada ao login, barra lateral e rodapé (fallback textual se o asset faltar).
- **Exportação**: conjuntos `support_tickets`, `custom_fields`, `notifications`,
  `automation_runs` e `financial_budgets` no exportador universal.
- **Documentação e identidade**: matriz de capacidades autônoma (`CAPABILITY_MATRIX.md`),
  remoção de referências promocionais a produto proprietário em documentação e website.
- **Testes**: `tests/test_v080_expansion.py` cobre migração 10→11, campos personalizados,
  atendimento, automações/deduplicação, agenda, orçamento, API e uso da marca.

### Publicação e distribuição
- Tag anotada `v0.8.0` no commit `0da9be4`; 31 assets publicados em
  https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.8.0
  (Linux x86_64/ARM64, Windows x64/ARM64, macOS ARM64/Intel/Universal2, Android, iOS não
  assinado, wheel/sdist, planilhas, SBOM CycloneDX v0.8.0 e `SHA256SUMS.txt`).
- Workflows: Release `51615558286`, Linux `51615558239`, Windows `51615558335`,
  Windows ARM64 `51615558357`, Android `51615558169`, macOS final `51632198971`,
  iOS final `51639262662`, Verify release `51642721731` — todos `success`.
- Website publicado com downloads reais da v0.8.0 e 31 links verificados
  (deploy `51643283314`).

## [0.7.0] - 2026-12-24 (publicado)

### Adicionado
- **Esquema 5** (migração aditiva `005_crm_erp_expansion.sql`): histórico de etapas do pipeline,
  lotes de estoque com validade/localização, documentos anexos no SQLite, metas de vendas,
  fechamento financeiro, conversão única de orçamento/pedido, prioridade/subtarefas em tarefas,
  campos de produto (máximo, localização, código de barras) e índices de desempenho.
- **CRM**: histórico auditável de movimentação de oportunidades e previsão ponderada do pipeline.
- **Estoque**: lotes com entrada/consumo transacionais, alertas de vencimento, estoque máximo,
  localização, código de barras e valor gerencial do estoque.
- **Documentos**: `DocumentService` com anexos por entidade (limite 25 MB, SHA-256, exportação
  sem sobrescrita e permissão `0600`, exclusão auditada), tela própria e endpoints na API.
- **Comercial/Financeiro**: metas de vendas por período/equipe/vendedor com progresso; DRE
  gerencial por competência com quebra por categoria; fechamento/reabertura de período com
  bloqueio efetivo de mutações e auditoria; conversão orçamento → pedido → venda/OS.
- **Projetos**: prioridade, subtarefas em cascata, conclusão/reabertura com data, exclusão e
  tarefas vencidas.
- **API local**: vendas, compras, conversão/confirmação, oportunidades/histórico, lotes,
  documentos (base64), metas, DRE, fechamento e atualização/conclusão/exclusão de tarefas.
- **Exportação**: conjuntos `documents`, `stock_lots` e `sales_goals`.
- **Interface**: tokens de design (espaçamento, tipografia, cores semânticas), componentes
  `SectionHeader`, `KpiCard`, `Badge`, `Divider`, `EmptyState`, cartões com superfície/borda,
  KPI cards no painel e telas de Relatórios gerenciais e Documentos.
- **Qualidade**: `Database` com proxy thread-safe (`_LockedConnection`/`_LockedCursor` +
  `RLock`) resolvendo a corrida de exportação concorrente; Ruff limpo, mypy sem erros,
  Bandit sem achados e `pip-audit` sem vulnerabilidades conhecidas (evidências na sessão).

### Sprint 2 — Administração, governança e permissões
- **Esquema 6** (`006_admin_governance.sql`): empresas, filiais, departamentos, unidades
  organizacionais, configurações por empresa, perfis/permissões, usuários, sessões; `company_id`
  nas tabelas de negócio; centros de custo/metas/fechamentos por empresa; auditoria com ator,
  empresa, hash encadeado e triggers de somente inserção; índices de isolamento.
- **Segurança local:** PBKDF2-HMAC-SHA256 com salt e comparação em tempo constante, bloqueio
  após 5 tentativas (15 min), sessões com token hash e expiração, troca de senha, reset
  administrativo, ativação/desativação, revogação de sessões e proteção do último admin.
- **Autorização:** catálogo de permissões `módulo:operação`, perfis Administrador/Gestor/
  Operador/Leitura, perfis personalizados, verificação nos serviços (`@requires`) e na API
  (401/403); modo compatibilidade enquanto não houver usuários.
- **Multiempresa:** isolamento por `company_id` em CRM, estoque, vendas/compras, financeiro,
  projetos, contratos, documentos, dashboard, importação/exportação; validações cruzadas;
  troca de empresa ativa auditada.
- **Auditoria:** consulta com filtros e verificação de cadeia de hashes (`AuditService`).
- **API local:** `/auth/*` (bootstrap, login, me, logout, switch-company, change-password) e
  `/admin/*` (empresas, estrutura, configurações, usuários, papéis, sessões, auditoria).
- **Interface:** tela de login local, tela Administração no menu Sistema, tratamento de
  permissões no painel/shell e navegação pt-BR (`nav.admin`).
- **Testes:** 16 novos (serviços, migração 5→6, API, isolamento, permissões, auditoria),
  suíte total **226 passed**.

### Sprint 3 — Compras avançadas e múltiplos depósitos
- **Esquema 7** (`007_purchasing_warehouses.sql`): `warehouses`, `warehouse_stock` (backfill
  do estoque existente), `stock_transfers`, `purchase_requests/items`,
  `purchase_quotes/items`, `goods_receipts/items`.
- **Múltiplos depósitos:** CRUD por empresa, saldo por depósito, transferências internas
  neutras auditadas, consumo principal-primeiro sem negativo e custo médio ponderado em
  entradas.
- **Compras:** requisição (`PRQ-####`), cotações (`PCQ-####`), comparação por total/prazo
  com melhores/vencidas, aprovação/seleção gerando pedido, recebimento parcial/total
  (`GR-####`), progresso, estoque/depósito/custo médio e pagável único na conclusão.
- **API local:** endpoints de depósitos, estoque por depósito, transferências e fluxo
  completo de compras avançadas.
- **Testes:** 10 novos; suíte total **236 passed**. UI dedicada de depósitos/compras
  avançadas permanece no backlog (serviços e API funcionais).

### Sprints 3–7 (em desenvolvimento, não publicado)
- **Sprint 3:** múltiplos depósitos/transferências, custo médio ponderado, requisições,
  cotações, comparação, aprovação, recebimento parcial/total e API; UI de depósitos e compras
  avançadas; testes headless.
- **Pendências Sprints 2/3:** troca obrigatória de senha (serviço/API/UI), unicidade por
  empresa de SKU/conta/categoria (migração 8), auditoria/isolamento de compras e admin.
- **Sprint 4:** pipeline configurável, responsáveis/motivos de perda, timeline, tabelas de
  preço, propostas versionadas com PDF e conversão em venda, relatórios comerciais, API e UI
  Comercial (migração 9).
- **Sprint 5:** baixas com desconto/juros/multa e estorno do principal, rateios por centro de
  custo, DRE por centro, fluxo realizado/projetado, checklist de fechamento, API e UI
  Financeiro avançado (migração 10).
- **Sprint 6:** tokens/componentes globais, BaseScreen com cabeçalho/divisória, contraste AA
  testado, telas novas no design system.
- **Sprint 7:** site atualizado, CI com formatação/mypy/bandit, wheel local validada;
  **release 0.7.0 não publicada** (builds multiplataforma e auditoria visual fina pendentes).

### Corrigido
- `test_export_is_race_free_under_concurrency`: causa raiz era o compartilhamento da conexão
  SQLite entre threads sem serialização; agora todos os acessos são serializados e
  `backup`/`restauração`/migração usam a conexão bruta sob o mesmo lock.

## [0.6.0] - 2026-12-18

### Corrigido
- **Exportação .md de templates e kits**: causa raiz dos relatos era o destino fixo na pasta de
  dados do aplicativo (inacessível no Android), a sobrescrita silenciosa de arquivos com o mesmo
  nome, nomes com acentos/caracteres inválidos e a ausência de exportação em lote. Agora há pasta
  de destino escolhida na tela, **Exportar TODOS os .md** (21 templates + 12 kits + todas as
  cópias do usuário), nomes portáveis e únicos (sufixos `-2`, `-3`…), gravação atômica em UTF-8/LF
  com permissão `0600`, sem corrida entre exportações simultâneas, e mensagens de erro claras.
- Célula monetária vazia não quebra mais a exportação em Markdown/PDF.
- Pré-visualização de tabelas Markdown respeita pipes escapados (`\|`), como no CommonMark.

### Adicionado
- `libraries/README.md` com organização, uso e guia de contribuição das bibliotecas.
- Tabelas de itens e totais em `tpl-proposta-comercial` e `tpl-ordem-compra`.
- Testes de integridade: migração dos esquemas 1, 2 e 3 para o atual com dados preservados,
  recuperação após encerramento abrupto (SIGKILL), restauração idêntica ao backup, restauração
  de backup antigo com migração e valores extremos.
- Testes de segurança: injeção SQL em campos e buscas, CSV malicioso, HTML/markup no Markdown,
  zip slip, traversal em nomes de exportação, backup adulterado, ausência de material privado
  versionado, permissões `0600`.
- Auditoria de layout e de popups também em **tema escuro** e com densidade simulada 1,5.
- Teste funcional de interface cobre troca de tema, fechamento de popup com Esc e botão voltar do
  Android (tela → painel → sair).
- Paridade calculadora a calculadora entre a planilha ODS recalculada no LibreOffice e
  `core.calculations`.

### Notas
- Benchmarking MIT (10 projetos verificados pela API do GitHub) documentado em
  `docs/TEMPLATE_REFERENCES.md`; nenhum material de terceiros foi incorporado.

## [0.5.0] - 2026-12-17

### Adicionado
- **Android de produção**: workflow assina **APK release** e **AAB** com keystore próprio
  (segredos do GitHub), verifica as assinaturas com `apksigner`/`jarsigner` e testa o APK de
  produção no emulador; orientação livre (`fullSensor` + todas as orientações), teclado virtual
  (`softinput_mode`) e sem mínimo de janela de desktop no mobile.
- **Windows ARM64**: workflow experimental compila SDL2/GLEW ARM64 via vcpkg e Kivy 2.3.2 do
  código-fonte, empacota com PyInstaller e executa o `--check` nativo no runner ARM64.
- Navegação mobile: botão voltar do Android (fecha popup → volta ao Painel → sai) e atalhos de
  teclado no desktop (Esc fecha popup, Ctrl+Q sai, F11 tela cheia).
- Biblioteca: pré-visualização renderizada (títulos, listas, checklists e tabelas em cartões,
  sem Markdown cru), busca por conteúdo **sem diferenciar acentos** no catálogo e em “Meus”,
  filtro de categoria também nas cópias, editor com cores do tema e conteúdo obrigatório.
- Produtos: campo **estoque mínimo** com validação; alerta de estoque baixo no Painel e lista na
  tela Inventário (somente produtos com mínimo > 0).
- Vendas/Compras/Extrato: botões para **cancelar venda**, **cancelar compra** (estorna estoque e
  cancela o pagável sem baixas) e **estornar movimento** pela interface.
- Rótulos em português para todos os códigos internos exibidos (tipos, estágios, status, tema,
  entidade de importação); a entrada aceita o rótulo ou o código.
- Calculadoras com paridade app/planilha/API: desconto, acréscimo, comissão, juros simples e
  compostos somam-se às 6 existentes (11 no total), com entrada decimal pt-BR (`1.234,56`, `40%`).
- Dataset “Meus templates e kits” na exportação universal agora inclui o conteúdo das cópias.

### Corrigido
- **Templates e kits**: corrigida a tabela do DRE simplificado, aspas quebradas e referências a
  abas/funcionalidades reais (`Painel geral`, `Modelo_DRE`, `Modelo_Orcamento`, `Comissoes`,
  Vendas/Comissão); textos de locações e estoque mínimo alinhados ao comportamento real.
  Testes automáticos cobrem estrutura das tabelas, metadados MIT, referências cruzadas, abas da
  planilha, aritmética dos exemplos e conteúdo pesquisável.
- **Segurança de exportação**: CSV neutraliza injeção de fórmulas (OWASP) e XLSX grava strings
  como texto (nunca fórmula); ODS permanece texto.
- **Importação**: XML rejeita DOCTYPE/ENTITY também em UTF-16/32 e entidades isoladas; JSON
  exige objetos; pré-visualização e aplicação ficam coerentes (defaults de `kind`/`unit`);
  manifesto de backup precisa ser objeto JSON válido; OFX ignora valores inválidos e valida datas.
- **Banco e backups**: recusa abrir banco de esquema mais novo; `restore` valida chaves
  estrangeiras; banco, WAL/SHM, ZIP de backup e temporários de restauração com permissão `0600`;
  backup gravado em arquivo temporário privado + troca atômica.
- **Dinheiro e calculadoras**: rejeitam NaN/infinito/overflow e taxa negativa; API responde 422
  em vez de 500 para essas entradas.
- **Datas**: validação ISO (AAAA-MM-DD) em vencimentos, competência, baixas, transferências,
  contratos, projetos, atividades e oportunidades; `add_months` recusa datas inválidas.
- **Serviços**: validação de existência antes de atualizar/arquivar/concluir; contas e formas de
  pagamento validadas em baixa/transferência; categoria/centro de custo validados; conversão de
  produto em serviço exige estoque zero; lançamentos vinculados a venda/compra não podem ser
  cancelados pela rota genérica.
- **Interface**: `BodyScroll` agora alinha o conteúdo ao topo (TopBoxLayout) em telas curtas.

### Notas
- macOS/Windows continuam sem certificado comercial de assinatura (diretriz do proprietário);
  hashes SHA-256, SBOM CycloneDX e instruções de abertura seguem documentados.
- iOS depende de conta/certificado Apple do proprietário para IPA instalável; alternativas
  gratuitas e limites estão em `docs/IOS_BUILD.md`.

## [0.4.0] - 2026-12-17

### Adicionado
- Sistema de templates completo: catálogo oficial + **cópias editáveis** (“Meus templates”),
  com usar, duplicar, editar, excluir, favoritar, buscar por conteúdo e exportar Markdown
  (esquema v4, tabela `user_templates`, incluída nos backups).
- Exportação universal `core/exports`: um `Dataset` e escritores **ODS, XLSX, CSV, PDF,
  Markdown e JSON**, com tela “Exportar dados” (conjunto × formato × destino e prévia).
- Gerador de PDF próprio (A4, tabela paginada, acentuação WinAnsi) sem dependência extra.
- Importação aceita exportações planas (ODS/XLSX de uma aba e envelope JSON) para ida e volta.
- `python -m app.main --check`: autoverificação headless (esquema, integridade, recursos).
- SBOM CycloneDX agora lista apenas o fecho de runtime do projeto.
- Documento de licenciamento (regime MIT atual e decisões comerciais
  ainda não definidas) e segunda pesquisa de referências open source com licenças MIT verificadas.

### Corrigido
- **AppImage**: a libtinfo empacotada pelo PyInstaller quebrava o GLX (`No matching FB config found`).
  `readline` é excluído do empacotamento; AppImage reconstruído e validado com janela real.
- Aviso de `Window.minimum_width/minimum_height` eliminado (limite aplicado direto no storage).
- Banco e backups criados com permissão `0600`.
- Migração v3→v4 testada preservando dados; falha de migração continua revertida por snapshot.

### Notas
- `xclip`/`xsel` e acesso a `/dev/input` são opcionais e agora documentados (a área de
  transferência normal usa SDL2).

## [0.3.0] - 2026-12-17

### Adicionado
- Interface responsiva: barra lateral rolável e agrupada, menu popup em janelas estreitas,
  barra superior com alternância de tema, tamanho inicial de janela e mínimo utilizável.
- Componentes de UI adaptativos (texto quebrado com altura automática, botões que viram
  coluna, seletores com elipse, mensagens com cor semântica, contraste WCAG AA).
- A instalação via `pip` agora inclui marca, bibliotecas e esquema (resolvidos por `core/paths.py`).
- macOS Intel (`macos-15-intel`) e Universal2 com verificação de todas as fatias Mach-O.
- iOS: caminho assinado por segredos (certificado/perfil) e caminho não-assinado explicitamente
  não distribuível.
- Planilha: aba `Templates_Kits` lista os 21 templates e 12 kits reais.
- API local: bloqueio de clientes remotos por padrão e token opcional; limites de importação.

### Alterado
- Pasta de dados por sistema: XDG no Linux, `%APPDATA%` no Windows, Application Support no macOS.
- Parcelas com vencimentos mensais e recorrências reutilizando a mesma regra de datas.

### Corrigido
- Cancelamento de venda confirmada devolve o estoque e cancela o recebível sem baixas.
- Validação ao editar cadastros; estoque editado na tela de produtos vira ajuste auditado.
- Entry point `main()` restaurado e coberto por teste de regressão.
- Contraste de texto e preenchimento de botões primários.

### Limitado / bloqueado (não declarado como suportado)
- Windows ARM64: Kivy upstream não publica dependências nativas ARM64 para Windows.
- Android: cadeia p4a/NDK/CPython em investigação (ver `docs/ANDROID_BUILD.md`).
- iOS assinado: depende dos certificados/perfil Apple do proprietário.

## [0.1.0] - 2026-12-15

Primeira release pública.

## [0.2.0] - 2026-12-16

### Adicionado
- Identidade visual oficial (Verde Esmeralda Metálico) no aplicativo, README, website,
  favicon e ícones; originais preservados em `assets/brand/original/` com hashes.
- Planilha ampliada: 29 abas (Início, Atividades, Contratos, Projetos, Tarefas, Comissões,
  Categorias, Centros de Custo, Metas, Extrato, Relatórios, modelos DRE/Orçamento/Funil),
  gráficos nativos no XLSX, cabeçalhos esmeralda, formatos R$ e %, coluna Unidade.
- 3 templates novos (orçamento empresarial, metas de vendas, funil de conversão) — 21 no total.
- Workflows de empacotamento multiplataforma (Linux x86_64/ARM64, Windows x64/ARM64,
  macOS ARM64/Intel/Universal2, Android, iOS) e documentação de build/distribuição.
- `docs/GITHUB_COMPLIANCE.md`, `docs/PLATFORM_SUPPORT_MATRIX.md` e `docs/TEMPLATE_REFERENCES.md`.

### Alterado
- Produto exclusivamente pt-BR nesta fase (sem seletor de idiomas).
- Percentuais da planilha em pontos (0-100), como no aplicativo.
- Remotes migrados para a organização Korvetlia-Labs.

### Corrigido
- Estrutura do ODS: larguras de coluna reais, A4 paisagem, área de impressão e cabeçalho fixo
  (PDF de 66 para 37 páginas legíveis); zero células de erro no LibreOffice.
- Projeções com guarda para linhas vazias.

### Limitado / bloqueado (não declarado como suportado)
- Windows ARM64 (dependência upstream `kivy_deps.gstreamer_dev` sem wheel ARM64).
- macOS Intel/Universal2 (runner Intel indisponível) e assinatura/notarização Apple
  (requer certificados do proprietário).
- Android/iOS: Android em validação no CI; iOS exige certificados Apple (IPA não assinado possível).
- Sem dispositivos físicos validados; sem MSI/Flatpak/Snap nesta versão.


### Adicionado
- Fundação completa do Korvetlia Community (MIT): arquitetura em camadas (Kivy + serviços de domínio + SQLite).
- CRM (partes, contatos, pipeline), catálogo com estoque auditável, vendas/orçamentos/OS e compras integrados.
- Financeiro: contas a pagar/receber, baixas parciais, parcelamentos, transferências neutras, estornos com histórico, cancelamento com regra, projeção de caixa e dashboard sobre dados reais.
- Calculadoras profissionais com `Decimal` (margem × markup, preços, juros, financiamento Price, ponto de equilíbrio, comissões).
- Bibliotecas originais de templates e kits operacionais com pesquisa, filtros e favoritos.
- Planilha independente ODS/XLSX (sem macros) fiel ao esquema canônico, validada por recálculo no LibreOffice.
- Importação CSV/JSON com pré-visualização e duplicidades; exportação com proteção anti-injeção; backup ZIP com SHA-256 e restauração validada.
- API REST local opcional (`127.0.0.1`) com OpenAPI; CI/release no GitHub Actions com Actions fixadas por SHA.
- Documentação completa: guia do usuário, arquitetura, modelo de dados, segurança/privacidade, auditoria da Fase 0.

### Pendente (não publicado como concluído)
- Arquivos oficiais de marca em `assets/brand/original/` (aguardando colocação pelo proprietário) e derivados otimizados.
- Builds de distribuição por plataforma validados em CI (Linux/Windows/macOS) e mobile — nenhum é declarado suportado sem evidência.
