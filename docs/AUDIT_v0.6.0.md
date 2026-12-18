# Auditoria integral — v0.6.0 (2026-12-18)

Escopo: revisão total do software partindo da v0.5.0 publicada. Método: reprodução do problema
relatado, testes que falham antes da correção (TDD), suíte automatizada, auditoria real de
layout/popups em display X11 (tema claro e escuro, densidade simulada), teste funcional de
interface com ações reais, recálculo e paridade da planilha no LibreOffice, instalação limpa do
wheel em venv separado, `pip-audit --strict` e SBOM.

## 1. Exportação Markdown de templates e kits (prioridade crítica)

**Investigação**: o fluxo individual desktop funcionava ponta a ponta (21 templates e 12 kits
exportados com conteúdo idêntico ao catálogo), mas a auditoria encontrou falhas reais no caminho
completo:

1. **Destino fixo e invisível**: os arquivos iam para `default_export_dir` (pasta de dados do app),
   sem escolha do usuário — no Android essa pasta é privada e o usuário não consegue recuperar o
   arquivo, o que equivale a “não foi possível exportar”.
2. **Sobrescrita silenciosa**: duas cópias com o mesmo nome (ou exportações repetidas) gravavam no
   mesmo arquivo; a segunda perdia o conteúdo da primeira.
3. **Nomes inválidos**: o “slug” mantinha acentos (`isalnum()` aceita `ó`) e não tratava nomes
   reservados do Windows (`CON`, `NUL`…) nem comprimentos extremos.
4. **Sem exportação em lote**: só existia item a item.
5. **Sem atomicidade**: falha de escrita podia deixar arquivo parcial; permissões herdadas do
   processo (0644).
6. **Corrida**: duas exportações simultâneas podiam escolher o mesmo nome.

**Correções** (`core/services/library_service.py`, `app/screens.py`):
- campo **Exportar para:** na tela da biblioteca;
- **Exportar TODOS os .md**: 21 templates + 12 kits + todas as cópias de “Meus”, com relatório de
  contagem na mensagem;
- `portable_filename` (ASCII, sem `<>:"/\\|?*`, sem reservados do Windows, limite de 120);
- nomes únicos por `os.link` atômico (`-2`, `-3`…), nunca sobrescrevendo;
- gravação UTF-8/LF em temporário `0600` + link atômico; falha remove o temporário;
- destino validado (`não é diretório` → mensagem clara) e erros exibidos com prefixo `Erro`.

**Prova** (`tests/test_library_export.py`, 9 testes): conteúdo byte a byte igual ao original para
todos os oficiais, cópias incluídas, UTF-8/LF, duplicados com sufixo, nomes portáteis, nome
reservado, nome longo, falha sem arquivo parcial, permissão `0600` e 8 exportações simultâneas
gerando 8 arquivos íntegros distintos. O teste funcional de UI exporta o lote completo e repete
para comprovar que nada é sobrescrito.

## 2. Benchmarking MIT

Ver `docs/TEMPLATE_REFERENCES.md` (terceira pesquisa, 2026-12-18): 10 repositórios com licença
verificada pela API do GitHub; `NOASSERTION`/não-MIT excluídos. Nenhum material copiado; as
melhorias são implementações originais (README das bibliotecas, tabelas de itens/totais,
pipes escapados no parser). KivyMD foi avaliado e recusado para manter a instalação mínima.

## 3. Auditoria funcional

- 18 seções exercitadas pelo teste funcional de UI com operações reais: CRM, produtos (com
  estoque mínimo), vendas (criar/confirmar/cancelar), financeiro (baixa parcial, cancelamento),
  atividades, contratos, projetos/tarefas, inventário, extrato (conciliação, estorno, OFX),
  compras (criar/confirmar/cancelar), oportunidades, contas/transferências, 11 calculadoras,
  biblioteca (popups, favoritos, lote, cópias do usuário), configurações (CSV, backup, importação,
  restauração), exportação em 6 formatos, tema e teclado/voltar. Resultado: **0 falhas**.
- API local: todos os endpoints cobertos por `tests/test_api.py` (incluindo concorrência,
  validação 422, loopback/token, biblioteca, inventário, encargos).
- Cada funcionalidade também é coberta por testes de domínio/serviço (normal, inválido, vazio,
  duplicado, extremo, persistência e integridade).

## 4. Auditoria de integridade

- Migrações 1→4, 2→4 e 3→4 com dados preservados; falha de migração restaurada por snapshot.
- Processo morto com SIGKILL: dados confirmados sobrevivem, não confirmados somem, banco íntegro.
- Backup → mutações → restauração devolve exatamente o mesmo conteúdo (comparação tabela a tabela).
- Backup antigo (esquema 3) restaura e migra para o atual.
- Ida e volta JSON/ODS/XLSX/CSV da exportação validada na importação.
- Valores extremos: overflow monetário recusado, quantidade negativa, descontos, parcelas exatas
  em centavos.
- Transações atômicas em venda/compra/inventário/importação/backup (testes existentes mantidos).

## 5. Auditoria de segurança

Ver `docs/SECURITY_REVIEW_2026-12.md` (quarta rodada) e `tests/test_security_v060.py`:
SQLi em campos e buscas, CSV malicioso, HTML/markup no preview, zip slip, traversal de nomes,
backup adulterado, ausência de segredos versionados, permissões 0600, dependências limpas.

## 6. Interface

- Layout: 18 telas × 360×640, 768×1024, 1366×768, 1920×1080, 2560×1440 → **0 problemas**.
- Mesma auditoria em tema escuro e com densidade 1,5 → **0 problemas**.
- Popups (prévia oficial, editor, prévia de exportação, menu) × 5 tamanhos, claro e escuro →
  **0 problemas**.
- Teclado: Esc fecha popup; no Android (simulado) voltar navega para o painel e encerra nele.

## 7. Planilha e calculadoras

- ODS recalculado no LibreOffice: **nenhuma célula de erro**; as 10 linhas da aba Calculadoras
  conferem com `core.calculations` no arredondamento exibido (paridade planilha ↔ app ↔ API,
  que compartilham as mesmas funções no app/API).
- 29 abas, 12 validações, 6 gráficos; aba `Templates_Kits` com 33 obras.

## 8. Resultado

- `pytest`: **186 testes** passando; `ruff check .` limpo.
- `pip-audit --strict` (fecho de runtime do wheel em venv limpo): sem vulnerabilidades.
- Wheel 0.6.0 instalado em venv limpo: `--check` e entry point OK.
- Nenhuma falha conhecida em aberto no código; pendências externas (iOS instalável, Google Play,
  dispositivos físicos) documentadas com procedimento.
