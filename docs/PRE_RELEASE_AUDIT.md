> **Documento histórico**: reflete a auditoria na data/commit indicados e é mantido
> como registro. O estado atual está em `docs/PLATFORM_SUPPORT_MATRIX.md`, `CHANGELOG.md`
> e `docs/SECURITY_REVIEW_2026-12.md`.

# Auditoria pré-release — Korvetlia Community (software)

Data: 2026-12-15 · Ambiente: máquina do proprietário (Linux x86_64, Python 3.12.3, LibreOffice 24.2)
Escopo: auditoria funcional profunda sobre o commit `bc3d463`, com correções implementadas
**sem commit e sem push** (alterações preservadas na working tree para revisão do proprietário).

## 1. Estado inicial verificado

| Item | Verificado |
|---|---|
| `git rev-parse --show-toplevel` | cada subdiretório é seu próprio repositório; o pai **não** é repo Git |
| Software | branch `main`, commit `bc3d463`, 100 arquivos, árvore limpa, remote oficial configurado |
| Website | branch `main`, commit `e37b29d`, 18 arquivos, árvore limpa, remote oficial configurado |
| Baseline reconfirmada | 39 testes, `ruff` limpo, `pip-audit` sem vulnerabilidades, binário anterior idêntico (SHA-256 `68484c1a…`) |
| **Logos oficiais** | **ausentes como arquivos** — `assets/brand/original/` contém apenas `.gitkeep`. As imagens anexadas à conversa não existem no disco; nenhum substituto foi inventado (ver §11) |

## 2. Matriz de implementação (classificação honesta)

Legenda: **T** = implementada e testada · **P** = parcial · **NT** = existe, não testada · **A** = ausente · **B** = bloqueada por dependência externa

| Área | Item | Classe | Evidência |
|---|---|---|---|
| CRM | Clientes/leads/empresas/pessoas/fornecedores (tabela única), contatos, pesquisa, filtros, etiquetas, origem, categorias (serviço), pipeline/etapas, conversão | T | `CrmService` + testes de CRM/pipeline |
| CRM | Atividades/follow-ups/histórico (ligação, e-mail, reunião, tarefa, nota) | T (novo) | migração 2 + `log_activity/list/complete/overdue` + tela Atividades + `test_audit_fixes.py` |
| ERP | Produtos/serviços/SKU/categorias/unidades, compras, vendas, orçamentos, pedidos, OS, estoque/movimentos/ajustes, custos/preços | T | serviços + fluxo compra/venda testados (estoque, recebível único, idempotência) |
| ERP | Inventário | P | ajuste de estoque + template; sem sessão de contagem dedicada |
| ERP | Comissões | P | calculadora de comissão; sem campo de comissão por venda/vendedor |
| ERP | Projetos | P | template de planejamento + oportunidades; sem módulo de projetos dedicado |
| ERP | Contratos | T (novo) | tabela/serviço/UI `CTR-####`, vigência, status, vencendo em até N dias + testes |
| Financeiro | Pagar/receber, receitas/despesas, contas, categorias/centros (serviço), parcelamentos, parciais, transferências neutras, competência×caixa, fluxo/projeção, vencidos, estornos, cancelamentos, auditoria | T | `FinanceService` + suíte financeira |
| Financeiro | Recorrências | T (novo) | `create_recurring` mensal com clamp de dia (31/jan→28/fev→31/mar) + teste; geração é explícita/manual (sem agendador) |
| Financeiro | Formas de pagamento | T (novo) | tabela semeada (Pix, boleto, cartões, dinheiro, transferência), baixa com método + testes |
| Financeiro | Conciliação | T (serviço) / P (UI) | `reconcile_movement`/`unreconciled_*` + testes; sem tela de importação de extrato |
| Financeiro | Juros/multas por atraso | P | `late_charges` informativo testado; não lança encargos automaticamente |
| Calculadoras | Margem, markup, preços, descontos, acréscimo, comissão, juros simples/compostos, Price, ponto de equilíbrio, lucro bruto/líquido, projeção de caixa, parcelamento em centavos | T | `core/calculations` + testes (incl. lucro/projeção adicionados nesta auditoria) |
| Dashboards | KPIs reais, fluxo mensal, vendas/cliente, despesas/categoria, melhores produtos, projeção; **gráfico** de barras do líquido mensal | T / P (gráfico) | agregações testadas; gráfico novo verificado em captura offscreen |
| Templates/Kits | 18 + 12 originais (MIT), busca, filtros, categorias, favoritos, exportação `.md` | T | conteúdo/persistência testados; exportação agora também na UI |
| Templates/Kits | Duplicação para biblioteca do usuário / importação de templates externos | P/A | exportação existe; cadastro de templates próprios do usuário: ausente |
| Planilha | ODS principal + XLSX, 15 abas, fórmulas, validações, sem macros | T | recálculo no LibreOffice + ciclo ODS→XLSX→ODS sem células de erro (ver §5) |
| Planilha | Abas dedicadas Categorias/Centros de Custo/Metas/Relatórios | P | campos existem (Financeiro/Painel); sem abas próprias |
| Importação | CSV/JSON com preview/validação/duplicados/transação única; anti-injeção CSV | T | suíte de importação (preview agora valida enums/números) |
| Importação | ODS/XLSX direto para o banco; OFX/XML | A | planilha é autônoma; importação direta via CSV/JSON (roadmap) |
| Backup | ZIP + manifesto SHA-256, restauração validada, migração v1→v2 ao restaurar | T | testes de roundtrip/adulteração + migração testada |
| API | REST local `127.0.0.1`, OpenAPI, mesmos serviços | T | TestClient: health, CRUD básico, calculadoras 422, contratos/atividades/recorrências, `/openapi.json` |
| Connector Hub | — | B (por design) | registro vazio; nenhuma integração anunciada |
| i18n | Estrutura/locales BCP 47 previstos | P | UI permanece pt-BR; regras BR (CPF/CNPJ/CEP/BRL/Pix) como dados configuráveis |
| Distribuição | Linux x86_64 (PyInstaller onefile) | T (local) | build + smoke nesta auditoria (ver §8) |
| Distribuição | Windows/macOS/Android/iOS/AppImage/DEB/RPM | B | workflows prontos; sem evidência de build nestas plataformas |

## 3. Problemas encontrados e correções realizadas

| # | Problema (evidência) | Correção |
|---|---|---|
| 1 | `kind` de parte inválido vazava `IntegrityError` do SQLite (API retornaria 500) | Validação `PARTY_KINDS` em `CrmService.create_party` → `ValueError` → API 422 (testado) |
| 2 | Pré-visualização de importação aprovava `kind` inválido e preço não numérico; o erro só aparecia na aplicação | `_validate_row` na pré-visualização (enums + inteiros ≥ 0) + testes; aplicação continua transacional |
| 3 | Rótulo “Vencidos (a receber)” exibia contador de **todos** os vencidos | Texto corrigido para “Vencidos a receber: R$ X · vencidos no total: N” |
| 4 | Botão de excluir repetido por linha, com texto enganoso (“selecionado da linha acima”) | Ação única na barra: “Arquivar/Excluir selecionado”, exigindo seleção |
| 5 | Modelos Pydantic novos dentro da factory quebravam a API (422 espúrio) — mesmo defeito já corrigido antes | Modelos movidos ao nível do módulo + testes de endpoint |
| 6 | Ausências vs escopo: atividades, contratos, formas de pagamento, recorrências, conciliação, encargos | Migração 2 + serviços + telas Atividades/Contratos + testes (9 novos) |
| 7 | Sem gráfico no painel; biblioteca sem exportação na UI; baixa sem forma de pagamento | Gráfico de barras do líquido mensal; botão “Exportar .md”; spinner de forma de pagamento no Financeiro |
| 8 | Restaurar backup v1 era rejeitado (versão ≠ atual) | Restauração aceita v1 e **migra** para a versão corrente após copiar (testado) |
| 9 | Cobertura: lucro bruto/líquido/projeção sem teste direto; OpenAPI sem verificação | Testes adicionados |

Nenhuma funcionalidade existente foi removida; nenhuma dependência nova de runtime foi adicionada.

## 4. Testes executados nesta auditoria

- `pytest`: **52 testes aprovados** (39 anteriores + 9 de correções/incrementos + lucro/projeção + API/OpenAPI), incluindo recálculo da planilha no LibreOffice.
- `ruff check .`: **limpo**. `pip-audit --strict`: **sem vulnerabilidades conhecidas**.
- Smoke de UI headless (SDL offscreen): build completo com 11 telas, criação de contrato/atividade **pelas telas**, calculadora e cadastro exercitados; captura real atualizada em `docs/screenshots/dashboard.png`.
- Persistência: banco criado, fechado e reaberto com dados íntegros (`integrity_check = ok`).

## 5. Planilha (auditoria específica)

- Arquivos entregues: `spreadsheet/ods/korvetlia-community.ods` (32 KB) e `spreadsheet/xlsx/korvetlia-community.xlsx` (48 KB), 15 abas, sem macros (`vbaProject` ausente no XLSX; ODS sem scripts).
- Ciclo real no LibreOffice 24.2: ODS → XLSX → ODS **sem nenhuma célula de erro**; Painel confere (saldo 700, entradas 1500, margem 0,4, markup 0,6667 — iguais aos `Decimal` do Python).
- Fórmulas com sintaxe ODF (`;`, `Planilha.A1`) geradas com guarda para linhas vazias; formatação condicional e validações por lista apenas no XLSX (limitação do formato, documentada).
- Compatibilidade com Excel/Microsoft 365 **não** foi testada neste ambiente — não é afirmada.

## 6. Segurança e privacidade

- Sem telemetria/rastreadores/DRM/licença/ativação: buscas por padrões de rede, analytics e segredos no código do produto **sem resultados** (exceto o parâmetro `password` padrão do Kivy).
- CSV anti-injeção, importação como conteúdo não confiável (nunca executa macros/scripts), backup com SHA-256, API apenas em `127.0.0.1` por padrão e sem credenciais de terceiros; workflows com menor privilégio e Actions por SHA.
- `pip-audit` limpo sobre o ambiente com dependências diretas e transitivas.

## 7. Licenciamento

- `LICENSE` (software e website): texto MIT íntegro verificado item a item (concessão, limitação, garantia, “IN NO EVENT SHALL”), sem cláusulas extras, copyright de contribuidores do projeto.
- `THIRD_PARTY_NOTICES.md` confere com as dependências reais (Kivy MIT, openpyxl MIT, odfpy Apache-2.0, transitivas PSF/MIT, FastAPI MIT/BSD, PyInstaller apenas em build). Nenhum ativo de terceiro novo foi incluído.

## 8. Distribuição Linux

- Artefato anterior conferido e **reconstruído com o código pós-auditoria**: PyInstaller onefile Linux x86_64, 37 MB, SHA-256 `87a9248a147257519a848ee285f5bbc4443c82a668455c8ec4f348602db64ac7` (arquivo em `/tmp/opencode/kc-build/dist-audit/`, fora do repositório).
- Smoke do binário congelado (offscreen): loop principal ativo; banco novo criado na **versão 2** com 21 tabelas, 6 formas de pagamento semeadas e integridade ok; **banco v1** criado pelo executável anterior foi migrado para v2 pelo binário novo, preservando dados.
- AppImage/DEB/RPM: **não produzidos** — não há suporte oficial declarado para eles.

## 9. CI/CD

- YAML dos 3 workflows válido; **todas** as Actions fixadas por SHA-256 completo verificado como commits reais; permissões mínimas (topo `contents: read`; escrita só nos jobs de release/Pages — este último também foi restringido ao job de deploy nesta auditoria).
- Separação mantida: CI rápido em PR/push; builds de distribuição só em tags/manualmente.
- **Nunca executados no GitHub** (sem push): qualquer afirmação sobre runners é configuração, não evidência.

## 10. Pendências

- **Logos oficiais ausentes no disco** (ver §11) — bloqueia derivados/ícones reais e a identidade definitiva no app/site.
- Builds Windows/macOS/Android/iOS e pacotes Linux (AppImage/DEB/RPM): pendentes de CI/dispositivos (workflows prontos).
- Parciais assumidos: projetos dedicados, comissões por vendedor, inventário guiado, encargos automáticos, importação ODS/XLSX direta, OFX/XML, i18n de UI, duxplicação de templates do usuário, abas dedicadas da planilha.
- Tema escuro: alterna fundo/cores de texto via tema; superfícies de botões mantêm cinza claro (legível, refinamento visual possível).

## 11. Identidade visual

Arquivos esperados e **não encontrados** como arquivos no workspace:
`assets/brand/original/logo com tipografia.png` e `assets/brand/original/logo sem tipografia.png`
(somente `.gitkeep` presente). Portanto: nenhum logo foi incorporado, redesenhado ou simulado;
hashes/dimensões não puderam ser registrados; a identidade provisória (paleta esmeralda
`#008F65/#20C997/#A5E6C9` + assinatura textual “K”) permanece, documentada em
`assets/brand/README.md`. Ao receber os arquivos: preservar byte a byte, registrar hash/dimensões,
gerar derivados em `optimized/` e aplicar símbolo (ícones/compactos) e assinatura completa
(apresentações) no app e no site.

## 12. Evidências desta auditoria

- Testes: 52 passed · lint limpo · pip-audit limpo (comandos no histórico da sessão).
- Planilha: conversão LibreOffice ODS→XLSX→ODS sem erros; valores conferidos.
- Executável: build 37 MB + smoke (banco v2 novo e migração v1→v2).
- Captura real do Painel com gráfico: `docs/screenshots/dashboard.png`.
- Website: ver `PRE_RELEASE_AUDIT.md` no repositório do site.

## Adendo — continuidade autônoma (2026-12-15, após autorização expressa)

Implementado e testado após este relatório (migração 3 + serviços + telas):

- **Projetos** dedicados (`PRJ-####`) com tarefas, progresso e status; tela **Projetos**.
- **Comissão por vendedor** em vendas (`seller_party_id` + pontos-base; cálculo só sobre venda confirmada).
- **Inventário guiado**: contagem física em lote com ajustes auditáveis; tela **Inventário**.
- **Encargos postáveis**: `apply_late_charges` lança multa+juros em novo lançamento, idempotente por dia.
- **Importação direta**: ODS/XLSX (abas Cadastros/Produtos_Servicos da nossa planilha, com conversão
  R$→centavos), **OFX** (extrato → movimentos na conta) e **XML** de registros (DOCTYPE/XXE recusado).
- **Tela Extrato** com conciliação por conta; **i18n** de navegação (pt-BR/en-US/es-419) persistido.
- Total de testes após o adendo: **60 aprovados**; lint limpo; pip-audit limpo.
- **Logos oficiais**: nova busca nos locais relacionados (workspace, Downloads, Documentos do projeto)
  **não encontrou** os arquivos do Korvetlia Community; a pendência permanece documentada e não bloqueou código/CI/publicação.


## Adendo — marca oficial incorporada, pt-BR exclusivo e planilha ampliada

- **Logos**: arquivos oficiais localizados (anexo da conversa + pasta Community em Documentos,
  hashes idênticos) e incorporados byte a byte em `assets/brand/original/`
  (1254×1254 RGBA; SHA-256 em `assets/brand/MANIFEST.md`). Derivados em `optimized/`
  (logo completo, símbolo, ícones 512–32, favicon.ico) por `scripts/generate_brand_assets.py`.
  Aplicados na barra lateral e no ícone do app (sem “K” genérico), no README do software e no
  cabeçalho/favicon do website.
- **pt-BR exclusivo**: removidos locales en-US/es-419 e o seletor de idioma; navegação fica
  integralmente em português brasileiro (`core/i18n.py` somente pt-BR, teste de regressão).
- **Planilha como segunda experiência completa**: 29 abas (Início, Atividades, Contratos,
  Projetos, Tarefas, Comissões, Categorias, Centros de Custo, Metas, Extrato, Relatórios e
  modelos DRE/Orçamento/Funil), cabeçalhos esmeralda, entrada × fórmula distinguidas por cor,
  validações e gráficos via Painel/Relatórios; recálculo no LibreOffice com zero células de erro
  e conferência com o Python (comissões, progresso de projetos, DRE, funil).
- **Templates**: 3 novos originais inspirados em referências MIT verificadas
  (`docs/TEMPLATE_REFERENCES.md`): orçamento empresarial, metas de vendas e funil de conversão.
