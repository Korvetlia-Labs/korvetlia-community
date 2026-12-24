# Korvetlia Community v0.8.0 — notas de lançamento

**Publicada em 24/12/2026** — https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.8.0
(tag anotada `v0.8.0` no commit `0da9be4`; árvore do software limpa e sincronizada).

## Destaques

- **Campos personalizados por empresa e entidade** com tipos texto, número, data, booleano e
  seleção; opções, obrigatoriedade, valores validados e proteção contra exclusão de campos em uso.
- **Atendimento empresarial local:** chamados numerados (`SUP-####`), prioridades, prazos,
  responsável, interações, ciclo de status, satisfação e indicadores reais.
- **Automações locais e notificações offline:** títulos vencidos, atividades próximas,
  contratos expirando, estoque baixo e chamados atrasados; ações de notificação ou criação de
  tarefa; deduplicação e histórico de execução.
- **Agenda integrada:** consolidação por período de atividades, tarefas, títulos financeiros,
  contratos e chamados.
- **Orçamento financeiro gerencial:** planejado × realizado por período, centro de custo e
  categoria, com rótulo gerencial explícito.
- **Integração completa:** migração aditiva 11 (schema 11), serviços com permissões
  (`support:*`, `automation:*`, `customfields:*`), endpoints REST locais, tela Kivy funcional,
  exportações (`support_tickets`, `custom_fields`, `notifications`, `automation_runs`,
  `financial_budgets`) e testes.
- **Identidade:** logo oficial com tipografia no login, barra lateral e rodapé; documentação e
  website autônomos, sem referências promocionais a outros produtos.

## Distribuição (31 assets)

- **Linux x86_64:** `korvetlia-community-linux-x86_64`, AppImage, DEB, RPM e TAR.GZ.
- **Linux ARM64:** `korvetlia-community-linux-arm64`, AppImage, DEB, RPM e TAR.GZ.
- **Windows x64:** instalador EXE (Inno Setup) e ZIP portátil.
- **Windows ARM64:** ZIP nativo (SDL2/GLEW/Kivy compilados ARM64).
- **macOS Apple Silicon, Intel e Universal2:** DMG, PKG e ZIP (assinatura ad-hoc, sem
  notarização; Info.plist com versão 0.8.0 / build 800).
- **Android:** APK release assinado e AAB assinado (chave própria do projeto).
- **iOS:** IPA ARM64 **não assinado** (evidência de build, não instalável; instalação exige
  certificado/perfil Apple).
- **Planilhas:** `korvetlia-community.ods` (principal) e `korvetlia-community.xlsx`.
- **Python:** `korvetlia_community-0.8.0-py3-none-any.whl` e sdist `.tar.gz`.
- **Integridade:** `SHA256SUMS.txt` (30 arquivos; hash do próprio arquivo
  `db651804900addf0177ac29591e133ca2d1189d53816a2667623819d063c6b03`) e
  `sbom.cdx.json` CycloneDX 1.5 da aplicação 0.8.0 (14 componentes).

## Evidências de workflows

- Release `51615558286` — success (testes, executável Linux, wheel/sdist, planilhas, SBOM).
- Packaging Linux `51615558239` — success (x86_64 e ARM64).
- Packaging Windows `51615558335` — success (x64).
- Windows ARM64 `51615558357` — success (build nativo ARM64).
- Android `51615558169` — success (android + emulator; APK/AAB assinados, SHA-256 do
  certificado `dea08af1…27ed`, instalação e smoke no emulador API 33, banco schema 11).
- Packaging macOS final `51632198971` (main `acae99a`, apenas workflow diferente da tag) —
  success nos jobs arm64, x86_64 e universal2; versão 0.8.0 nos Info.plist.
- iOS final `51639262662` (main `a56f458`, apenas workflow diferente da tag) — success;
  IPA ARM64 sem `_CodeSignature`, bundles com versão 0.8.0/build 800.
- Verify release `51642721731` — success (todos os assets baixados e conferidos).
- Deploy do website `51643283314` — success; 31 links de download verificados (HTTP 200/206).

## Migração e compatibilidade

- Banco: schema 10 → 11 automático na abertura, sem perda de dados (testado).
- Backup/restauração e exportações existentes preservados.
- API local continua opcional, restrita a loopback e com RBAC por sessão quando há usuários.

## Limitações conhecidas

- Windows/macOS/desktops móveis: smoke automatizado no CI; interface gráfica não foi
  reexecutada em desktop físico/ARM64 físico nesta rodada.
- Sem Authenticode (Windows) e sem Developer ID/notarização (macOS): avisos do sistema podem
  ocorrer; conferir SHA-256.
- iOS: IPA não assinado, não instalável; sem segredos Apple não há distribuição direta.
- GitHub Actions: runners arm64 de macOS apresentaram filas longas em parte da janela; os
  artefatos finais de macOS/iOS foram gerados em execuções manuais de `main` com código
  idêntico à tag (apenas workflows ajustados para versão de bundle e resiliência de runner).
