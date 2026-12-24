# Registro de progresso do desenvolvimento

Atualizado em: **2026-12-24** — **v0.8.0 publicada e verificada**; próximo ciclo: v0.9.0.
Este arquivo é o ponto de retomada: leia-o antes de continuar.

## Estado dos repositórios

- `korvetlia-community`: `main` sincronizado com `origin`; tag anotada **`v0.8.0`** no commit
  `0da9be4`; release publicada em
  https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.8.0 com **31 assets**
  (30 artefatos + `SHA256SUMS.txt`).
- `korvetlia-community-website`: `main` em `96e0f4e`, sincronizado; site publicado em
  https://korvetlia-labs.github.io/korvetlia-community-website/ com downloads reais da v0.8.0.
- Identidade Git local: `Jonathan de Brito <258506052+JonaDeBritoLabs@users.noreply.github.com>`.
- Documentação final da release commitada em `main` após a tag (não altera a tag existente).

## v0.8.0 — resumo do ciclo

### Implementação (schema 11)
- Migração aditiva `011_enterprise_expansion.sql`: campos personalizados, chamados/interações,
  regras/execuções de automação, notificações e orçamentos financeiros; permissões
  `support:*`, `automation:*`, `customfields:*`. Schema 11.
- Serviços `CustomFieldService`, `SupportService`, `AutomationService` e extensões de
  `FinanceService` (`set_budget`, `list_budgets`, `delete_budget`, `budget_vs_actual`).
- API local 0.8.0 com endpoints para todos os novos módulos; regras nos serviços.
- Tela Kivy `SupportAutomationScreen` (`support`), logo oficial com tipografia (`BrandLogo`),
  exportações novas e documentação completa (`CAPABILITY_MATRIX.md`, API, arquitetura, modelo
  de dados, guia do usuário, notas/checklist).
- Remoção de referências promocionais a produto proprietário em docs/site; avisos de licença
  e terceiros preservados.

### Validação local (pré-release)
- `pytest -q`: **272 testes passando**.
- Ruff check/format: limpos (191 arquivos formatados).
- mypy `core app api`: **sem erros em 61 arquivos**.
- Bandit: **0 issues**; pip-audit: **sem vulnerabilidades conhecidas**.
- `python -m app.main --check`: `CHECK OK app=korvetlia-community schema=11 integrity=ok icon=True`.
- `scripts/ui_functional_check.py`: **109 verificações ok / 0 falhas** (inclui a nova tela).
- `scripts/ui_layout_audit.py` e `scripts/ui_popup_audit.py`: **0 problemas**.
- Capturas reais regeneradas: 26 telas em `docs/screenshots/` e `support.png` no site.

### Release engineering — workflows e incidentes
- Tag `v0.8.0` publicada em `0da9be4`; disparou Release, Packaging Linux, Packaging Windows,
  Packaging macOS, Windows ARM64 e Android. iOS é `workflow_dispatch`.
- **Release `51615558286`** — success: testes, executável Linux x86_64, wheel/sdist,
  planilhas, SBOM CycloneDX e criação da release (assets iniciais).
- **Packaging Linux `51615558239`** — success (x86_64 e ARM64).
- **Packaging Windows `51615558335`** — success (x64).
- **Windows ARM64 `51615558357`** — success (build nativo ARM64).
- **Android `51615558169`** — success (`android` + `emulator`): APK release e AAB assinados
  (certificado SHA-256 `dea08af1…27ed`), `jar verified.`, instalação/smoke no emulador API 33
  com banco schema 11, rotação e sem `FATAL EXCEPTION`.
- **macOS**: tentativas da tag/manuais (`51615558101`, `51623840849`, `51626743109`,
  `51629387958`) falharam porque o runner arm64 ficou ~15 min na fila e foi cancelado sem
  iniciar (indisponibilidade de capacidade do GitHub Actions; `macos-14` também indisponível).
  Workflows atualizados para gravar versão/bundle id no `Info.plist` (`44653e1`).
  Execução final **`51632198971`** (main `acae99a`, `macos-15`) — success nos 3 jobs:
  x86_64 (`macos-15-intel`), arm64 (`macos-15`) e `universal2`.
- **iOS**: execuções `51622244554`, `51624912235`, `51627637495`, `51630224241` canceladas
  na fila do runner; `51633392685` falhou porque o `Info.plist` do template kivy-ios se chama
  `korvetliacommunity-Info.plist` (busca corrigida para `*Info.plist` em `a56f458`).
  Execução final **`51639262662`** (main `a56f458`, `macos-15`) — success; IPA ARM64 **não
  assinado** com `Info.plist` 0.8.0/build 800 e sem `_CodeSignature`.
- Artefatos finais de macOS/iOS gerados em `main` com código idêntico a `0da9be4`; diferença
  exclusiva em `.github/workflows/` (`git diff --stat v0.8.0..acae99a`).

### Publicação e verificação independente
- Todos os 31 assets disponíveis na release (GitHub Release não rascunho, não pré-release);
  `SHA256SUMS.txt` com 30 entradas e hash do próprio arquivo
  `db651804900addf0177ac29591e133ca2d1189d53816a2667623819d063c6b03`.
- **Verify release `51642721731`** — success: baixou todos os assets e conferiu
  `SHA256SUMS.txt` + cobertura completa sem arquivo fora dos checksums.
- Verificação local independente: download completo da release em diretório limpo, 31 arquivos,
  `sha256sum -c` com 30 OK, sem assets fora dos checksums; SBOM CycloneDX 1.5 versão 0.8.0
  (14 componentes); wheel/sdist 0.8.0 com migração 11; AppImage/onefile/TAR.GZ com
  `--check` schema 11; arquiteturas ELF x86_64/aarch64, PE32+ x86-64/ARM64, Mach-O arm64,
  x86_64 e universal2; planilhas ODS/XLSX íntegras.
- Limitações declaradas: sem Authenticode/Developer ID/notarização; macOS/Windows validados por
  smoke no CI (sem desktop físico); iOS não assinado e não instalável; filas de runner macOS.

### Website
- `releases.js` e páginas inicial, download, funcionalidades, FAQ e documentação atualizados
  para a v0.8.0 publicada; captura real `support.png` na galeria; links diretos para os assets.
- Build Astro: 6 páginas.
- Commit `96e0f4e` enviado; **Deploy website `51643283314`** — success.
- Verificação pública: páginas `/`, `/download/`, `/funcionalidades/`, `/documentacao/`, `/faq/`
  HTTP 200; 31 links de download da release v0.8.0 verificados sem falhas; página pública
  exibe v0.8.0 e não contém “em desenvolvimento”.

## Testes finais (pós-documentação)

- `pytest -q`: 272 passed; `ruff check .`/`ruff format --check .`: limpos; mypy: sem erros;
  Bandit: sem achados; `python -m app.main --check`: schema 11 integrity ok.

## Próximos passos — v0.9.0 (roadmap)

1. Formulários/filtros dinâmicos para campos personalizados e pesquisa global.
2. Comissões configuráveis com estorno; PDV local; ordens de serviço completas.
3. Patrimônio com depreciação gerencial; relatórios/painéis configuráveis por perfil.
4. Criptografia opcional de backups e mesclagem controlada de duplicados.
5. Usar runners arm64 de macOS com retry automático no CI; manter verificação de versão do
   `Info.plist` como teste de gate de release.

## Bloqueios / decisões permanentes

- Builds dependem de runners do GitHub Actions; indisponibilidade temporária de runner é
  tratada com retry/execução manual documentada, sem inventar suporte.
- iOS instalável continua bloqueado sem certificado/perfil Apple do proprietário (IPA não
  assinado é evidência de build, não distribuição).
- Apenas Python 3.14.4 local; versões 3.11–3.13 validadas via CI.
