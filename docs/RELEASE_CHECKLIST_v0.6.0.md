# Checklist persistente de lançamento — v0.6.0

Atualize este arquivo conforme cada item for comprovado. Nenhuma plataforma é marcada como
aprovada apenas por compilar; cada coluna de classificação (BUILD / INSTALL / STARTUP / GUI /
FUNCTIONAL / SIGNING / DISTRIBUTION) tem evidência própria na matriz e no relatório de auditoria.

## Código, templates/kits e auditoria

- [x] Releases v0.1.0–v0.5.0 preservadas (tags, releases e assets intactos; sem force push)
- [x] Versão 0.6.0 em `pyproject.toml`, `api/app.py`, `buildozer.spec` (versionCode 600) e changelog
- [x] Templates/kits: 21 + 12 obras revisadas; tabelas válidas, sem aspas quebradas, referências
      cruzadas/abas reais, metadados MIT, aritmética dos exemplos, busca por conteúdo sem acento
- [x] Biblioteca oficial somente leitura + cópias editáveis (conteúdo obrigatório) em backups
- [x] Pré-visualização Markdown renderizada; filtro de categoria em “Meus templates/kits”
- [x] Estoque mínimo com campo/validação/alerta no Painel/lista no Inventário
- [x] Calculadoras com paridade app/planilha/API (11 cálculos; parse decimal pt-BR)
- [x] Cancelar venda/compra, estornar movimento, proteção de lançamentos vinculados
- [x] Rótulos pt-BR na interface (enums, tema, importação)
- [x] Suíte completa: 186 testes passando; `ruff check .` limpo
- [x] Teste funcional de UI (display real): 0 falhas (inclui tema, Esc, voltar do Android e lote de exportação)
- [x] Auditoria de layout: 18 telas × 5 tamanhos = 0 problemas (também tema escuro e densidade 1,5)
- [x] Auditoria de popups: 4 diálogos × 5 tamanhos = 0 problemas (claro e escuro)
- [x] Planilha ODS: 29 abas, 12 validações, 6 gráficos; recálculo LibreOffice sem erros
- [x] Exportação/importação: 6 formatos, ida e volta, injeção de fórmulas neutralizada (CSV/XLSX)
- [x] Segurança: XML UTF-16/DOCTYPE/ENTITY bloqueado, ZIP/planilha malformados → ValueError,
      backup/manifesto/FK/0600, API 422/loopback/token
- [x] `pip-audit --strict` no fecho de runtime: sem vulnerabilidades
- [x] SBOM CycloneDX 1.5 com licenças completas; avisos de terceiros atualizados
- [x] Wheel/sdist 0.6.0 em venv limpo: `--check` e entry point OK, 21/12 bibliotecas, ícone
- [x] Documentação: INSTALL, USER_GUIDE, AUDIT_v0.6.0, TEMPLATE_REFERENCES (benchmarking MIT), libraries/README,
      ANDROID_BUILD, IOS_BUILD, WINDOWS/MACOS/LINUX, BUILD_GUIDE, RELEASE_GUIDE, SECURITY_REVIEW, GITHUB_COMPLIANCE,
      ROADMAP, CHANGELOG

## Plataformas (preencher com runs/evidências da tag)

- [x] Linux x86_64: BUILD / INSTALL / STARTUP / GUI(Xvfb) / FUNCTIONAL / DISTRIBUTION (run 50314215191)
- [x] Linux ARM64: BUILD / INSTALL / STARTUP / GUI(Xvfb) / FUNCTIONAL / DISTRIBUTION (run 50314215191)
- [x] Windows x64: BUILD / INSTALL(smoke) / STARTUP(`--check`) / GUI(física pendente) / DISTRIBUTION (run 50314215362)
- [x] Windows ARM64 nativo (`windows-11-arm`): BUILD / STARTUP(`--check` nativo) / DISTRIBUTION (run 50314215422)
- [x] macOS ARM64 / Intel / Universal2: BUILD / STARTUP(`--check`) / GUI(física pendente) / DISTRIBUTION (run 50314215791)
- [x] Android APK release + AAB: BUILD / SIGNING(apksigner+jarsigner, SHA-256 confere com keystore) /
      INSTALL(emulador) / STARTUP / GUI(emulador, rotação) / FUNCTIONAL(banco/logcat) / DISTRIBUTION
      (run 50314215170)
- [x] iOS: IPA **não assinado** gerado pelo workflow (run 50342024176), validado estruturalmente (Payload/*.app, Mach-O arm64, Info.plist, sem _CodeSignature/mobileprovision) e publicado na release; instalação real documentada como dependente de assinatura Apple

## Release e site

- [x] Tag `v0.6.0` criada e enviada em `021ec58` (tags v0.1.0–v0.5.0 intactas; nenhum force push)
- [x] Release publicada com 31 arquivos (30 artefatos + `SHA256SUMS.txt` relativo), incl. IPA iOS não assinado, Android APK/AAB e Windows ARM64
- [x] `verify-release.yml` verde para a v0.6.0 (run 50351360567: `OK: 30 assets, todos conferidos contra SHA256SUMS.txt`)
- [x] Site atualizado (`releases.js` v0.6.0 com IPA iOS, download, documentação) e deploy verde
- [x] Links de download do site v0.6.0 verificados (31 links, todos HTTP 200/302)

## Pendências externas (procedimento exato)

1. **Google Play**: o `.aab` assinado já é gerado; publicar exige conta de desenvolvedor do
   proprietário no Play Console (upload do AAB, ficha, política de privacidade, revisão Google).
   Passo a passo em `docs/ANDROID_BUILD.md`.
2. **iOS instalável**: configurar segredos `IOS_CERT_P12_BASE64`, `IOS_CERT_PASSWORD`,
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

## Registro da automação (2026-12-18)

- Workflow **Release** `50314215212` falhou na etapa de testes por ambiente headless (teste de
  unidade importava Kivy sem display). Correção em `main`: teste sem Kivy + `KIVY_WINDOW=mock`
  no CI/Release. A release v0.6.0 foi montada manualmente com os artefatos dos workflows da tag
  e builds locais equivalentes (mesmo commit da tag para wheel/sdist/onefile; o IPA veio de
  `main` após a correção do workflow iOS, com a mesma versão 0.6.0 e diferença apenas de dica de
  UI/testes/docs em relação à tag).
- iOS `50342024176`: toolchain kivy-ios compilada, projeto criado, `xcodebuild` ARM64 device
  sem assinatura com `BUILD SUCCEEDED`, IPA empacotado e validado.
- Erros corrigidos no caminho: dependências do kivy-ios em venv; template `create` atual;
  execução no diretório do toolchain; `-derivedDataPath` para localizar o `.app`.
