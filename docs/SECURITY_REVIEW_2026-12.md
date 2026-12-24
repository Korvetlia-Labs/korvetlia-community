# Revisão de funcionalidade e segurança — 2026-12-17

Escopo: `app/` (interface Kivy), `core/` (domínio, serviços, persistência), `api/` (FastAPI
local), `spreadsheet/` e empacotamento. Método: leitura integral do código, auditoria
independente por subagente, cenários executados em bancos `:memory:`, suíte automatizada
(`pytest`), auditoria real de layout e teste funcional de interface em display, recálculo da
planilha no LibreOffice e auditoria de dependências (`pip-audit --strict`).

## Correções aplicadas nesta revisão

| # | Severidade | Arquivo | Problema | Correção |
|---|---|---|---|---|
| 1 | Alta | `app/main.py` | Troca de tema reatribuía `App.root`; o Kivy não remove a árvore antiga nem adiciona a nova → UI não mudava e vazava árvore | Contêiner raiz estável; troca o filho (shell) e preserva a tela atual |
| 2 | Média | `app/screens.py` | Baixa financeira usava sempre a 1ª conta, ignorando a escolha do usuário | Seletor de conta explícito na tela Financeiro |
| 3 | Média | `core/services/catalog_service.py` | `update_product` aceitava preço/custo negativos e nome/SKU vazios | Mesmas validações da criação |
| 4 | Média | `core/domain/money.py` | `"1.234"` era lido como 1,234 → contagem de inventário errada em pt-BR | Normalização pt-BR (milhar com ponto; decimal com vírgula); `"0.500"` permanece decimal |
| 5 | Média | `api/app.py` | Conexão SQLite única compartilhada por threads do FastAPI intercalava transações | Requisições serializadas por lock por event loop |
| 6 | Média | `catalog/sales_service` | `adjust_stock` abria transação aninhada e confirmava parte de venda/compra/inventário | `commit=False` para compor a transação do chamador |
| 7 | Média | `dashboard_service.py` | Recebido/pago do mês ignoravam estornos (painel divergia do gráfico) | Soma líquida de `reversal_*` |
| 8 | Média | `import_export_service.py` | Restauração descompactava antes de checar limites (zip bomb) | Checagem por `ZipInfo.file_size` + manifesto antes da leitura |
| 9 | Média | `api/app.py` | `IntegrityError` virava HTTP 500 sem mensagem | Handler mapeia para 422 |
| 10 | Baixa | `app/crm_screens.py` | Rótulos de partes podiam colidir após sufixo (parte oculta no seletor) | Unicidade garantida em laço |
| 11 | Baixa | `import_export_service.py` | Reimportar OFX duplicava movimentos e inflava saldo | Deduplicação por conta/data/valor/descrição/tipo |
| 12 | Baixa | `sales_service.py` | `unit_price_cents=None` causava `TypeError` e anulava o fallback de preço | Valor bruto tratado antes da conversão |
| 13 | Baixa | `sales_service.py` | Desconto negativo aumentava o total | Validação `0 <= desconto <= total dos itens` |
| 14 | Baixa | `repositories/database.py` | Migração parcial deixava o banco meio aplicado e inutilizável | Snapshot em memória + restauração em falha |
| 15 | Baixa | `app/ui.py` | Rótulo de campo com 2+ linhas era cortado | Altura da linha considera o texto quebrado |

Outras correções da mesma rodada: cancelamento de venda confirmada devolve estoque e cancela o
recebível sem baixas; validação de `update_party`; `create_product`/`create_account`/
`create_opportunity` validam entradas; limites de tamanho/linhas na importação; token opcional
na API; contraste WCAG AA dos textos e botões; entry point `main()` restaurado (regressão
coberta por teste que não importa Kivy).

## Verificações executadas

- 114 testes automatizados (domínio, financeiro, vendas/estoque/CRM, contratos, projetos,
  importação/backup, API, planilha, biblioteca, revisão) — todos passando.
- `ruff check .` limpo; `pip-audit --strict` sem vulnerabilidades nas dependências.
- Auditoria de layout: 17 telas × 6 tamanhos (640×480 até 1280×800), 0 problemas de corte/estouro.
- Teste funcional de interface: 15 seções com ações reais, 0 falhas.
- ODS: 29 abas, 12 validações, 6 gráficos, recálculo no LibreOffice sem nenhuma célula de erro.
- Wheel e sdist instalados em ambiente limpo fora do repositório: marca, bibliotecas e esquema
  resolvidos; entrada `korvetlia-community` inicia e cria o banco.

## Segunda rodada (pós-v0.3.0)

- **AppImage**: diagnóstico por bisectagem de bibliotecas empacotadas → `libtinfo.so.6` (via
  `readline`) quebrava o GLX com `No matching FB config found`. Correção no empacotamento
  (`--exclude-module readline`), guarda no bundle Linux e validação do AppImage final com
  janela real.
- **Permissões**: banco SQLite e backups agora são criados com `0600` (dados locais privados).
- **Templates**: catálogo oficial permanece somente leitura; cópias editáveis vão para
  `user_templates` (esquema v4) com SQL parametrizado e inclusão automática em backups.
- **Exportação universal**: escritores ODS/XLSX/CSV/PDF/Markdown/JSON; o gerador de PDF escapa
  `(`, `)` e `\` (testado com `pdftotext`), e a importação mantém limites de tamanho e validação.
- **Concorrência da API**: teste com 20 escritas simultâneas na mesma conexão (numeração única).
- **Versionamento**: `.gitignore` ignorava `core/exports/` (padrão `exports/`); corrigido para
  `/exports/` e o pacote foi versionado. `--check` usa `SCHEMA_VERSION` em vez de valor fixo.

## Riscos residuais (aceitos e documentados)

- Instaladores Windows/macOS não assinados por certificado comercial (SmartScreen/Gatekeeper).
- Sem validação em dispositivos físicos (Android/iOS/ARM64) nesta etapa.
- A senha do keystore Android e os certificados Apple pertencem ao proprietário; nunca são
  versionados.

## Terceira rodada — auditoria integral v0.5.0

Revisão completa de `app/`, `core/`, `api/`, `libraries/`, `spreadsheet/`, `scripts/` e
workflows antes da v0.5.0; detalhes e tabela completa em `docs/AUDIT_v0.5.0.md`. Destaques:

- Exportação CSV/XLSX neutraliza injeção de fórmulas (OWASP) e força texto no XLSX.
- Importação XML bloqueia DOCTYPE/ENTITY também em UTF-16/32; JSON/planilhas/ZIP malformados
  retornam `ValueError`; preview e aplicação coerentes para `kind`/`unit`.
- Banco recusa esquema mais novo; restauração valida chaves estrangeiras e manifesto objeto;
  banco, WAL/SHM, backups e temporários com `0600`; backup atômico.
- Dinheiro/calculadoras rejeitam NaN/infinito/overflow/taxa negativa; API devolve 422.
- Datas ISO validadas em todos os serviços; validações de existência e vínculo em updates,
  baixas, transferências, compras/vendas e lançamentos financeiros.
- Templates/kits corrigidos (tabela DRE, aspas, referências reais, busca por conteúdo sem acento,
  filtro em “Meus”, pré-visualização renderizada); estoque mínimo com alerta no app.
- Interface 100% pt-BR nos enums e `BodyScroll` alinhado ao topo.
- Rótulos/estorno/cancelamentos cobertos por teste funcional de UI (86 verificações, 0 falhas)
  e auditoria de layout de telas e popups (0 problemas).
- `pip-audit --strict` sem vulnerabilidades no fecho de runtime; SBOM com licenças completas.

## Quarta rodada — auditoria de segurança v0.6.0

- Injeção SQL: campos e buscas com metacaracteres (`' OR 1=1 --`, `%`, `_`, UNION) permanecem dados;
  nenhuma tabela é alterada (teste automatizado em CRM, catálogo, financeiro e biblioteca).
- Injeção de fórmulas: CSV neutralizado (OWASP) e XLSX forçado a texto; teste inspeciona o XML.
- XSS/markup: a pré-visualização de Markdown usa Labels sem `markup`; `<script>`/`[b]` aparecem
  como texto.
- XML: DOCTYPE/ENTITY recusados inclusive UTF-16; JSON sem desserialização insegura
  (teste verifica ausência de pickle/marshal/eval/exec/yaml.load no core).
- ZIP: entradas maliciosas (`../../escape.txt`, caminho absoluto) nunca são extraídas; backup
  adulterado (hash) é recusado.
- Nomes de arquivo exportados são sanitizados (ASCII, sem `..`/barras, sem nomes reservados).
- Segredos: teste garante que nenhum keystore/certificado/chave privada está versionado.
- Banco: permissões `0600` aplicadas mesmo quando o arquivo existente era `0666`; WAL/SHM e
  temporários privados.
- Dependências: `pip-audit --strict` sem vulnerabilidades no fecho de runtime do wheel.


## Quinta rodada — estabilização e expansão v0.7.0 (2026-12-24)

- **Concorrência SQLite:** conexão compartilhada entre threads passou a ser serializada por
  `RLock` com proxy `_LockedConnection`/`_LockedCursor`; backup/restauração/migração usam a
  conexão bruta sob o mesmo lock. Teste de 8 threads concorrentes passa sem `InterfaceError`.
- **Ferramentas executadas:** `bandit -r core api app` sem achados (SQL dinâmico usa colunas
  de whitelist com `# nosec B608` justificado; parsing XML recusa `DOCTYPE`/`ENTITY` antes do
  `ElementTree`; fallbacks opcionais documentados); `pip-audit` sem vulnerabilidades conhecidas.
- **Documentos:** nomes de arquivo reduzidos a basename ASCII/portátil (sem traversal), limite
  de 25 MB, conteúdo binário validado, SHA-256 registrado, exportação sem sobrescrita e com
  permissão `0600` em POSIX, operações auditadas.
- **Fechamento financeiro:** bloqueio aplicado no serviço para criação por competência e
  baixas/estornos/transferências/conciliação por data de caixa; reabertura auditada.
- **API local:** novos endpoints mantêm a serialização por lock, validação de entrada (Pydantic)
  e erros 422 sem vazar stack trace; documentos trafegam em base64 validado.
- **Riscos residuais:** autorização/permissões por usuário ainda ausentes (Sprint 2);
  anexos em BLOB aumentam o tamanho do banco; API sem TLS por ser loopback (expor remotamente
  exige proxy/TLS e token).


## Sexta rodada — Sprint 2: governança, senhas, sessões e isolamento (2026-12-24)

- **Senhas:** PBKDF2-HMAC-SHA256 (210.000 iterações), salt aleatório de 16 bytes, comparação
  em tempo constante, política mínima de 8 caracteres; hash nunca exposto em APIs/listagens.
- **Força bruta:** bloqueio temporário após 5 falhas por 15 minutos, contagem por usuário,
  mensagens genéricas e tempo nivelado para usuário inexistente/inativo.
- **Sessões:** token aleatório de 256 bits devolvido uma vez; banco guarda só SHA-256;
  expiração de 12 horas; desativação/reset/troca de senha revogam sessões; contexto de
  ator/empresa em `ContextVar`; autorização verificada no serviço (`@requires`), não só em
  UI/API; último administrador ativo protegido.
- **Auditoria:** somente inserção via triggers SQLite; ator, empresa, data/hora e hash
  encadeado; `verify_chain` detecta adulteração/remoção externa.
- **Multiempresa:** `company_id` em tabelas de negócio, validações cruzadas em CRM, estoque,
  vendas/compras, financeiro, projetos, contratos e documentos; importações/exportações
  filtradas; troca de empresa ativa restrita a `*`/`admin:companies`.
- **API:** Bearer de sessão obrigatório quando há usuários; 401/403/422; rotas públicas
  mínimas (`/health`, login, bootstrap inicial, docs); token estático existente mantido como
  bypass administrativo explícito.
- **Riscos residuais:** `must_change_password` ainda não força tela dedicada na UI; dados no
  SQLite não são cifrados pela aplicação (depende do SO); unicidade global remanescente de
  SKU/conta/categoria; modo compatibilidade é intencional até o primeiro usuário.


## Sétima rodada — Sprint 3: compras e depósitos (2026-12-24)

- Novos fluxos protegidos por permissões `purchases:read/write` e `catalog:read/write`;
  isolamento por `company_id` em depósitos, saldos, transferências, requisições, cotações,
  notas de recebimento e produtos (validação de fornecedor/produto/depósito da empresa ativa).
- Recebimento exige item pertencente ao pedido e bloqueia quantidade acima do pedido;
  compra com recebimentos não pode ser cancelada e o fluxo legado de confirmação é bloqueado
  enquanto houver recebimento parcial; pagável é criado uma única vez na conclusão.
- Transferências internas validam origem/destino diferentes, ambos da mesma empresa e saldo
  suficiente; todo estoque negativo é rejeitado na camada de serviço e no banco
  (`CHECK(qty_milli >= 0)` em `warehouse_stock`).
- `bandit` sem achados; `mypy` sem erros; 236 testes passando, incluindo isolamento e
  autorização de leitura.


## Oitava rodada — Sprints 3–5: compras, CRM comercial e financeiro avançado (2026-12-24)

- **Senha obrigatória:** `must_change_password` bloqueia autorização nos serviços/API (403)
  até a troca; UI dedicada impede acesso ao shell.
- **Unicidade multiempresa:** SKU/conta/categoria únicos por empresa via migração 8,
  preservando dados/FKs; validações de duplicidade nos serviços.
- **Compras/CRM/Financeiro:** novos fluxos protegidos por permissões de módulo/operação e
  isolados por `company_id`; validações cruzadas de fornecedor/cliente/produto/centro de custo;
  propostas versionadas com snapshots; baixas com ajustes separam principal do caixa e
  estornam o principal; rateios exigem soma igual ao lançamento.
- **Auditoria:** novas operações (etapas, propostas, tabelas de preço, rateios, baixas com
  ajustes, compras) registram ator/empresa/hash; testes de API verificam cadeia íntegra.
- **Qualidade:** Ruff (lint/format), mypy, Bandit e pip-audit limpos; 265 testes passando;
  CI atualizado para executar também formatação, tipagem e análise estática de segurança.
