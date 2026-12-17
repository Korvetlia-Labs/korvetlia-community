# Conformidade com os Termos de Serviço do GitHub — Korvetlia Community

Este documento registra os produtos do GitHub utilizados, os workflows existentes, suas finalidades e
os limites de conformidade. Revisado sempre que automações forem adicionadas ou alteradas.

## Produtos GitHub utilizados

| Produto | Uso | Finalidade |
|---|---|---|
| Repositório público (software) | Código-fonte, issues, PRs, releases | Hospedar o software open source (MIT) |
| Repositório público (website) | Site estático, Pages | Hospedar e publicar o website via GitHub Pages |
| GitHub Actions | CI/CD, empacotamento, Pages | Testes, lint, auditoria, builds e publicação de artefatos |
| GitHub Pages | Hospedagem estática | Website público do projeto |
| GitHub Releases | Distribuição | Artefatos oficiais com hashes e notas de versão |

## Workflows do software

| Workflow | Arquivo | Eventos | Finalidade | Relação com o projeto |
|---|---|---|---|---|
| CI | `ci.yml` | push/PR/main, dispatch | lint, testes, planilha, auditoria, build-distribution condicional | Validação da qualidade do código |
| Release | `release.yml` | push de tags `v*.*.*` | testes, build PyInstaller, wheel/sdist, planilhas, publicação de release | Publicação oficial de versões |
| Packaging Linux | `packaging-linux.yml` | dispatch, tags | TAR/DEB/RPM/AppImage para x86_64 e ARM64 | Artefatos Linux por arquitetura |
| Packaging Windows | `packaging-windows.yml` | dispatch, tags | ZIP + instalador Inno para x64 | Artefatos Windows x64 |
| Windows ARM64 (experimental) | `windows-arm64.yml` | dispatch | compila SDL2/GLEW/Kivy nativos ARM64 (vcpkg + MSVC) e empacota ZIP com smoke nativo | Artefato Windows ARM64 quando o build passa |
| Packaging macOS | `packaging-macos.yml` | dispatch, tags | .app/DMG/PKG/ZIP + Universal2 | Artefatos macOS |
| Android | `android.yml` | dispatch, tags | APK debug + APK release e AAB assinados (keystore do proprietário em segredos) + emulador | Artefatos Android de produção |
| iOS | `ios.yml` | dispatch | build não-assinado (evidência) ou IPA assinado com segredos Apple do proprietário | Evidência de compilação / distribuição com credenciais |

## Workflow do website

| Workflow | Arquivo | Eventos | Finalidade |
|---|---|---|---|
| Deploy Pages | `deploy.yml` | push/main, dispatch | Build Astro + publicação GitHub Pages |

## Conformidade

- **Actions fixadas por SHA completo** em todos os workflows (verificado).
- **Permissões mínimas**: `contents: read` por padrão; `contents: write` apenas no job de release; `pages: write`/`id-token: write` apenas no job de deploy do Pages.
- **Nenhum segredo no repositório**: credenciais, tokens e keystores não são versionados.
- **Sem computação genérica**: todos os jobs estão diretamente relacionados ao build, teste ou publicação do projeto.
- **Sem contas alternativas** para contornar limites ou suspensões.
- **Sem mineração, hospedagem genérica ou execução de serviços** nos runners.
- **Cache por arquitetura** para evitar mistura de dependências incompatíveis.
- **Cancelamento de jobs obsoletos** via `concurrency` quando aplicável.

## Consumo estimado

- CI rápido: ~2 min por push/PR.
- Release: ~3 min (inclui build PyInstaller).
- Packaging Linux: ~15 min por arquitetura.
- Packaging Windows/macOS: ~20–45 min por matriz.
- Android: ~60–90 min (Buildozer baixa SDK/NDK).
- iOS: ~60–120 min (kivy-ios compila toolchain).

## Dependências externas

- Nenhuma infraestrutura paga utilizada.
- Runners padrão hospedados pelo GitHub.
- Keystore Android de release próprio configurado apenas nos **segredos do GitHub** (nunca versionado; artefatos não contêm a chave).
- Certificados Apple Developer **não configurados** (bloqueio documentado); assinatura comercial desktop não é usada por decisão do proprietário.

## Limitações e riscos

- Conta foi suspensa temporariamente (2026-12-15) e reestabelecida (2026-12-16); causa não documentada.
- iOS não pode ser distribuído sem certificados/perfis do proprietário.
- Windows/macOS ARM64 usam runners preview (podem mudar de disponibilidade).
- Runner Intel macOS (`macos-15-intel`) está disponível até ~2027 (última imagem x86_64 do GitHub Actions).

## Revisão

Última revisão: 2026-12-16. Revisar ao adicionar/modificar workflows ou alterar políticas do GitHub.
