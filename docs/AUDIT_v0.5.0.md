# Auditoria integral — v0.5.0 (2026-12-17)

Escopo: `app/` (interface Kivy), `core/` (domínio, serviços, persistência, exportação),
`api/` (FastAPI local), `libraries/` (21 templates + 12 kits), `spreadsheet/`, `scripts/`,
empacotamento e workflows. Método: leitura integral do código, reprodução de defeitos com testes
que falharam antes da correção (TDD), suíte automatizada, auditoria real de layout (telas e
popups) em display X11, teste funcional de interface com ações reais, recálculo da planilha no
LibreOffice, instalação limpa de wheel/sdist em venv separado, `pip-audit --strict` e SBOM.

## 1. Resultado executivo

- **Templates e kits**: 33 itens (21 + 12) auditados linha a linha; defeitos de conteúdo,
  busca, pré-visualização e filtros corrigidos; bibliotecas oficiais permanecem somente leitura
  e as cópias editáveis em `user_templates` (esquema v4, backup incluído).
- **Segurança**: injeção de fórmulas em exportação CSV/XLSX neutralizada; XML com
  DOCTYPE/ENTITY bloqueado inclusive em UTF-16/32; permissões `0600` para banco, WAL/SHM,
  backups e temporários; restauração valida manifesto e chaves estrangeiras; API local rejeita
  clientes remotos por padrão e responde 422 para entradas inválidas.
- **Integridade**: datas ISO validadas em todos os fluxos; dinheiro/calculadoras rejeitam
  NaN/infinito/overflow; operações de update/baixa/transferência/cancelamento validam
  existência e vínculo; compra e venda têm cancelamento consistente com estoque e financeiro.
- **Experiência**: produto 100% pt-BR na interface (rótulos de enums, tema, importação),
  conteúdo alinhado ao topo, pré-visualização Markdown renderizada, botões de estorno e
  cancelamento, estoque mínimo com alerta.
- **Sem regressões**: 152 testes automatizados passam, `ruff` limpo, `pip-audit --strict` sem
  vulnerabilidades no fecho de runtime, auditoria de layout 0 problemas (18 telas × 5 tamanhos),
  auditoria de popups 0 problemas (4 diálogos × 5 tamanhos), teste funcional 91 verificações
  com 0 falhas, planilha ODS com 29 abas / 12 validações / 6 gráficos recalculada no LibreOffice
  sem erros.

## 2. Achados e correções

| # | Severidade | Área | Problema encontrado | Correção |
|---|---|---|---|---|
| 1 | Alta | Templates | `tpl-dre-simplificado` com linhas de 3 colunas em tabela de 2 (Markdown quebrado) | Tabela corrigida; teste garante colunas consistentes em todas as tabelas das 33 obras |
| 2 | Média | Templates/kits | `''pular''` e `''ajuste''` (aspas duplas simples) em `tpl-crm-pipeline`/`tpl-conciliacao` | Substituídas por aspas tipográficas; teste bloqueia `''` |
| 3 | Média | Templates/kits | Referências a recursos inexistentes: “calculadora de comissões”, “Dashboard”, vínculo de proposta a oportunidade, recebível em pedido/OS, relatório de estoque baixo | Conteúdo alinhado ao app/planilha (`Painel geral`, `Modelo_DRE`, `Modelo_Orcamento`, `Comissoes`, Vendas); estoque mínimo implementado no app; teste cruza referências com abas reais |
| 4 | Média | Biblioteca | Busca “por conteúdo” não pesquisava o conteúdo e diferenciava acentos | `LibraryService` normaliza acentos/minúsculas e inclui o conteúdo na busca oficial e nas cópias |
| 5 | Média | Biblioteca | Filtro de categoria não valia para “Meus templates/kits”; cópia podia ser salva vazia | Filtro aplicado aos dois catálogos; conteúdo obrigatório; rótulos “Meus templates/Meus kits” |
| 6 | Média | Biblioteca (UI) | Pré-visualização exibia Markdown cru com tabelas `|` quebradas e conteúdo afundado no popup | Parser `app/markdown_doc.py` + render `app/markdown_view.py` (títulos, listas, checklists, tabelas em cartões); `TopBoxLayout` alinha conteúdo ao topo |
| 7 | Alta | Exportação | CSV de `core/exports` não neutralizava injeção de fórmulas e XLSX interpretava `=...` como fórmula | `csv_safe` (OWASP) no CSV; XLSX grava strings como texto (`data_type="s"`); ODS como texto; testes inspecionam XML |
| 8 | Alta | Importação XML | Guarda `<!DOCTYPE` era sensível a caixa/bytes e não pegava UTF-16 | Detecta DOCTYPE/ENTITY removendo NULos e em maiúsculas; teste com UTF-16 e entidade isolada |
| 9 | Média | Importação | Preview considerava válido registro sem `kind`/`unit` mas o INSERT falhava por CHECK; JSON com não-objetos gerava erro genérico | Defaults coerentes (`customer`/`product`/`un`), `categories` exige `kind`, JSON validado; ZIP/planilha corrompidos viram `ValueError` |
| 10 | Média | Backup/banco | Restauração não validava FK; banco de esquema mais novo abria silenciosamente; WAL/SHM/ZIP de backup/temporários podiam ficar legíveis | `foreign_key_check` no restore; recusa esquema > atual; `0600` em db/WAL/SHM/backup/temp; backup atômico e manifesto obrigatoriamente objeto JSON |
| 11 | Média | Dinheiro/calculadoras/API | `NaN`/`Infinity`/overflow e taxa negativa causavam exceções não tratadas (500 na API) | `to_decimal`/parsers/calculadoras validam finitude e limites; API devolve 422 |
| 12 | Média | Datas | `add_months` normalizava datas inválidas (ex.: 30/02) e serviços aceitavam datas fora do formato | Validador ISO comum em finanças, vendas, compras, contratos, projetos, atividades, oportunidades e OFX |
| 13 | Média | Serviços | Updates/conclusões em id inexistente auditavam sem efeito; baixa/transferência aceitavam conta/forma inexistente; categoria/centro sem validação; `create_opportunity` aceitava status contraditório | Validação de existência e enums com mensagens claras; testes cobrem cada rota |
| 14 | Média | Financeiro/vendas/compras | Sem cancelamento de compra; `cancel_entry` podia cancelar lançamento de venda/compra deixando estado inconsistente; sem botão de estorno na UI | `cancel_purchase` (estoque + pagável sem baixas), bloqueio de cancelamento genérico vinculado, botões de cancelar venda/compra e estornar movimento |
| 15 | Baixa | Produtos | Estoque mínimo sem campo na UI, sem validação de negativo e alerta não exibido | Campo + validação; alerta no Painel; lista no Inventário; mínimo 0 não alerta; conversão produto→serviço exige estoque zero |
| 16 | Baixa | Interface | Códigos internos em inglês exibidos ao usuário (tipos, status, etapas, tema, importação) | Rótulos pt-BR em `core/i18n.py`, aceitando rótulo ou código na entrada; testes de completude dos enums |
| 17 | Baixa | Financeiro | `settle`/`transfer`/`reverse` não validavam formato de data; `add_months` divergia em datas inválidas | Validação ISO antes de qualquer mutação (transação preservada) |
| 18 | Baixa | SBOM | `odfpy` e `docutils` sem licença declarada no CycloneDX | Overrides verificados no gerador; avisos de terceiros completos com todo o fecho de runtime |
| 19 | Média | Calculadoras | App tinha 6 cálculos, planilha tinha 10 (faltavam desconto, acréscimo, comissão, juros simples/compostos); entrada com vírgula/milhar pt-BR falhava | 11 cálculos na tela e 9 kinds na API; `parse_decimal` pt-BR; testes de paridade e UI |
| 20 | Baixa | Exportação | Dataset “Meus templates e kits” omitia o conteúdo das cópias | Coluna `content` incluída; teste garante que o conteúdo é exportado |

## 3. Evidências de testes (ambiente local, 2026-12-17)

- `pytest -q`: **155 testes** passando (inclui biblioteca, markdown, i18n, auditoria v0.5.0,
  exportação/importação, backup, API, planilha com recálculo LibreOffice, migrações).
- `ruff check .`: **All checks passed**.
- `pip-audit --strict -r runtime-requirements.txt` (fecho de runtime do wheel em venv limpo):
  **No known vulnerabilities found**.
- Wheel e sdist 0.5.0 construídos; wheel instalado em venv limpo: `--check` e entry point
  `korvetlia-community --check` retornam `CHECK OK ... schema=4 integrity=ok icon=True`,
  versão instalada 0.5.0, 21 templates + 12 kits resolvidos sem a pasta do repositório.
- Teste funcional de interface (`scripts/ui_functional_check.py`, display X11 real):
  **91 verificações, 0 falhas** — CRM, produtos/estoque mínimo, vendas/cancelamento, financeiro,
  extrato/conciliação/estorno/OFX, compras/cancelamento, biblioteca com popups reais, exportação
  6 formatos, backup/restauração, importação.
- Auditoria de layout (`scripts/ui_layout_audit.py`): **0 problemas** em 18 telas ×
  360×640, 768×1024, 1366×768, 1920×1080, 2560×1440.
- Auditoria de popups (`scripts/ui_popup_audit.py`): **0 problemas** em prévia oficial, editor
  de cópia, prévia de exportação e menu de navegação × 5 tamanhos (360×640 a 1920×1080).
- Planilha independente: 29 abas, 12 validações, 6 gráficos; `Templates_Kits` lista 33 obras;
  recálculo real no LibreOffice sem células de erro.
- PDF: `pdfinfo`/`pdftotext` validam estrutura e acentuação; parênteses/barra invertida escapados.
- Templates/kits: testes de tabelas, metadados MIT, referências cruzadas, abas da planilha,
  aritmética dos exemplos, busca por conteúdo sem acento e ausência de promessas inexistentes.

## 4. Plataformas (evidências desta release)

Detalhamento por etapa (BUILD/INSTALL/STARTUP/GUI/FUNCTIONAL/SIGNING/DISTRIBUTION) em
`docs/PLATFORM_SUPPORT_MATRIX.md`; o resumo verificado é:

- **Android (produção)**: runs `50177669663` (main) e `50183653594` (tag v0.5.0) — job `android` compilou APK debug, APK
  release assinado e AAB assinado; `apksigner verify --print-certs` apresentou SHA-256
  `dea08af1…27ed`, idêntico ao certificado do keystore do proprietário; `jarsigner -verify`
  validou o AAB (avisos esperados de certificado próprio self-signed). O job `emulator` instalou
  o **APK release**, abriu o app, testou rotação retrato/paisagem, confirmou processo vivo, banco
  `/data/data/org.korvetlia.community/files/korvetlia.db` e ausência de `FATAL EXCEPTION`.
- **Windows ARM64 (nativo)**: runs `50180959632` (main) e `50183653936` (tag v0.5.0) no runner `windows-11-arm` — vcpkg compilou
  SDL2/GLEW ARM64, Kivy 2.3.2 foi compilado com MSVC ARM64 e suas extensões `_window_sdl2`,
  `_text_sdl2`, `_img_sdl2` carregaram; `--check` nativo retornou
  `CHECK OK app=korvetlia-community schema=4 integrity=ok icon=True`; o ZIP (26 MB, 348 arquivos)
  contém `_internal/kivy/...cp312-win_arm64.pyd` e DLLs SDL2/GLEW. GUI em desktop ARM64 físico
  ainda não foi validada manualmente.
- **Linux x86_64/ARM64**: AppImage, DEB, RPM, TAR.GZ e onefile; smoke com janela real no Xvfb e
  guarda `libtinfo`/`readline`; validação local de display real/UI/exportação/backup.
- **Windows x64**: ZIP + instalador EXE Inno, smoke `--check` no bundle; sem Authenticode
  (avisos do SmartScreen documentados).
- **macOS Intel/Apple Silicon/Universal2**: DMG/PKG/ZIP ad-hoc; sem Developer ID/notarização;
  orientação de abertura do Gatekeeper sem desativar proteções em `docs/INSTALL.md`.
- **iOS**: workflow gated; IPA instalável depende de credenciais Apple do proprietário; nenhum
  IPA fictício é gerado; alternativas gratuitas e limites legais em `docs/IOS_BUILD.md`.

### Publicação e verificação independente

- Release **v0.5.0** publicada em 2026-12-17 com **30 arquivos** (29 artefatos + `SHA256SUMS.txt`):
  Linux x86_64/ARM64 (AppImage, DEB, RPM, TAR.GZ + executáveis onefile), Windows x64 (ZIP + EXE),
  Windows ARM64 (ZIP nativo), macOS ARM64/Intel/Universal2 (DMG, PKG, ZIP), Android (APK release
  assinado + AAB assinado), planilhas ODS/XLSX, wheel/sdist 0.5.0, `sbom.cdx.json` e
  `SHA256SUMS.txt`. A v0.4.0 permanece com seus 27 assets e tags antigas intactas.
- `verify-release.yml` (run `50188271053`) baixou todos os assets e conferiu
  `OK: 29 assets, todos conferidos contra SHA256SUMS.txt`.
- Site atualizado e publicado (deploy `50188602345`): página de download com 30 links
  verificados (todos HTTP 200/302), documentação com INSTALL/AUDIT/BUILD e matriz v0.5.0.
- Runs da tag (todos verdes): Release `50183653634`, Linux `50183653574`, Windows
  x64 `50183653630`, macOS `50183653671`, Android `50183653594`, Windows ARM64 `50183653936`.
- Validação local dos assets publicados: AppImage x86_64 abriu janela real e criou banco schema 4;
  TAR.GZ `--check` OK; 0 arquivos `libtinfo`/`libreadline` no AppImage; DEB amd64/arm64 com
  versão 0.5.0; executável ARM64 ELF aarch64; ZIP ARM64 com 348 arquivos e pyds
  `cp312-win_arm64`; APK release com bibliotecas nativas `libSDL2*.so`; certificado do APK
  confere com o keystore (`dea08af1…27ed`) e AAB `jar verified.`.

## 5. Pendências externas (com procedimento)

1. **Apple Developer (iOS)**: certificado `.p12`, perfil `.mobileprovision`, Team ID, identidade
   e bundle id nos segredos `IOS_*` — procedimento em `docs/IOS_BUILD.md`. Sem isso não há IPA
   instalável; nenhum IPA fictício é gerado.
2. **Google Play**: publicar o `.aab` assinado no Play Console exige conta de desenvolvedor e
   revisão do Google — passo a passo em `docs/ANDROID_BUILD.md`.
3. **Dispositivos físicos**: validação manual recomendada em Android físico, Windows/macOS
   reais e placa ARM64 física; os artefatos e smokes de CI não substituem essa etapa.
4. **Assinatura comercial desktop**: não é requisito desta release por decisão do proprietário;
   SHA-256, SBOM e orientações de abertura (SmartScreen/Gatekeeper) estão documentados.
5. **Android SAF/compartilhamento**: nesta versão a importação/exportação usa caminhos e a pasta
   privada do app; seletor SAF/share sheet nativo não está implementado (documentado em
   `docs/ANDROID_BUILD.md`).
