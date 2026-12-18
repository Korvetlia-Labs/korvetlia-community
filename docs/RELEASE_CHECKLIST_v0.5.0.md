# Checklist persistente de lançamento — v0.5.0

Atualize este arquivo conforme cada item for comprovado. Nenhuma plataforma é marcada como
aprovada apenas por compilar; cada coluna de classificação (BUILD / INSTALL / STARTUP / GUI /
FUNCTIONAL / SIGNING / DISTRIBUTION) tem evidência própria na matriz e no relatório de auditoria.

## Código, templates/kits e auditoria

- [x] v0.4.0 preservada (tag `v0.4.0`, release e 27 assets intactos; nenhum force push/histórico reescrito)
- [x] Versão 0.5.0 em `pyproject.toml`, `api/app.py`, `buildozer.spec` (versionCode 500) e changelog
- [x] Templates/kits: 21 + 12 obras revisadas; tabelas válidas, sem aspas quebradas, referências
      cruzadas/abas reais, metadados MIT, aritmética dos exemplos, busca por conteúdo sem acento
- [x] Biblioteca oficial somente leitura + cópias editáveis (conteúdo obrigatório) em backups
- [x] Pré-visualização Markdown renderizada; filtro de categoria em “Meus templates/kits”
- [x] Estoque mínimo com campo/validação/alerta no Painel/lista no Inventário
- [x] Calculadoras com paridade app/planilha/API (11 cálculos; parse decimal pt-BR)
- [x] Cancelar venda/compra, estornar movimento, proteção de lançamentos vinculados
- [x] Rótulos pt-BR na interface (enums, tema, importação)
- [x] Suíte completa: 155 testes passando; `ruff check .` limpo
- [x] Teste funcional de UI (display real): 0 falhas (86+ verificações)
- [x] Auditoria de layout: 18 telas × 5 tamanhos = 0 problemas
- [x] Auditoria de popups: 4 diálogos × 5 tamanhos = 0 problemas
- [x] Planilha ODS: 29 abas, 12 validações, 6 gráficos; recálculo LibreOffice sem erros
- [x] Exportação/importação: 6 formatos, ida e volta, injeção de fórmulas neutralizada (CSV/XLSX)
- [x] Segurança: XML UTF-16/DOCTYPE/ENTITY bloqueado, ZIP/planilha malformados → ValueError,
      backup/manifesto/FK/0600, API 422/loopback/token
- [x] `pip-audit --strict` no fecho de runtime: sem vulnerabilidades
- [x] SBOM CycloneDX 1.5 com licenças completas; avisos de terceiros atualizados
- [x] Wheel/sdist 0.5.0 em venv limpo: `--check` e entry point OK, 21/12 bibliotecas, ícone
- [x] Documentação: INSTALL, USER_GUIDE, AUDIT_v0.5.0, ANDROID_BUILD, IOS_BUILD, WINDOWS/MACOS/LINUX,
      BUILD_GUIDE, RELEASE_GUIDE, SECURITY_REVIEW, GITHUB_COMPLIANCE, ROADMAP, CHANGELOG

## Plataformas (preencher com runs/evidências da tag)

- [x] Linux x86_64: BUILD / INSTALL / STARTUP / GUI(Xvfb + AppImage real local) / FUNCTIONAL / DISTRIBUTION (runs 50183653574/50183653634; verify 50188271053)
- [x] Linux ARM64: BUILD / INSTALL / STARTUP / GUI(Xvfb) / FUNCTIONAL / DISTRIBUTION (run 50183653574)
- [x] Windows x64: BUILD / INSTALL(smoke) / STARTUP(`--check`) / GUI(física pendente) / DISTRIBUTION (run 50183653630)
- [x] Windows ARM64 nativo (`windows-11-arm`): BUILD / STARTUP(`--check` nativo) / ZIP verificado (runs 50180959632 e 50183653936); DISTRIBUTION na v0.5.0
- [x] macOS ARM64 / Intel / Universal2: BUILD / STARTUP(`--check`) / GUI(física pendente) / DISTRIBUTION (run 50183653671)
- [x] Android APK release + AAB: BUILD / SIGNING(apksigner+jarsigner, SHA-256 confere com keystore) /
      INSTALL(emulador) / STARTUP / GUI(emulador, rotação) / FUNCTIONAL(banco/logcat) — runs 50177669663 e 50183653594;
      DISTRIBUTION (APK release + AAB publicados na v0.5.0)
- [x] iOS: declarado bloqueado por credenciais Apple (sem IPA fictício); alternativas gratuitas documentadas

## Release e site

- [x] Tag `v0.5.0` criada e enviada (commit `79c25d8`; tags antigas intactas; v0.4.0 com 27 assets preservada)
- [x] Release publicada com 30 arquivos (29 artefatos + `SHA256SUMS.txt` relativo), incl. Android APK/AAB e Windows ARM64
- [x] `verify-release.yml` verde (run 50188271053: `OK: 29 assets, todos conferidos contra SHA256SUMS.txt`)
- [x] Site atualizado (`releases.js` v0.5.0, download, documentação) e deploy verde (run 50188602345)
- [x] 30 links de download do site verificados (todos HTTP 200/302) e 30 arquivos na release

## Pendências externas (procedimento exato)

1. **Google Play**: o `.aab` assinado já é gerado; publicar exige conta de desenvolvedor do
   proprietário no Play Console (upload do AAB, ficha, política de privacidade, revisão Google).
   Passo a passo em `docs/ANDROID_BUILD.md`.
2. **iOS**: configurar segredos `IOS_CERT_P12_BASE64`, `IOS_CERT_PASSWORD`,
   `IOS_PROVISIONING_PROFILE_BASE64`, `IOS_TEAM_ID`, `IOS_SIGN_IDENTITY`, `IOS_PROFILE_NAME`,
   `IOS_BUNDLE_ID` (conta Apple Developer do proprietário) e rodar `ios.yml`. Alternativas
   gratuitas (Xcode Personal Team 7 dias, AltStore) e limites legais em `docs/IOS_BUILD.md`.
3. **Dispositivos físicos**: validar manualmente APK Android em aparelho real, bundles
   Windows/macOS em desktops reais e ZIP ARM64 em Windows 11 ARM64 físico (procedimento em
   `docs/INSTALL.md`; o CI cobre emulador/runner nativo/headless).
4. **Assinatura comercial desktop (opcional)**: não exigida por decisão do proprietário;
   Authenticode/Developer ID/notarização ficam documentados como opcionais caso mudem de decisão.
5. **Android SAF/share sheet**: seletor nativo de arquivos/compartilhamento não implementado
   nesta versão; exportação/backup usam pasta privada/caminhos. Documentado em `ANDROID_BUILD.md`.
