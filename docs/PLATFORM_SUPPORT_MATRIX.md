# Matriz de suporte multiplataforma — Korvetlia Community 0.8.0

Classificação independente por etapa: **BUILD** (compilação/empacotamento real) · **INSTALL**
(instalação/extração) · **STARTUP** (inicialização e criação do banco) · **GUI** (interface
gráfica renderizada) · **FUNCTIONAL** (operações de negócio/recursos) · **SIGNING** (assinatura
verificada) · **DISTRIBUTION** (artefato público com hash). Atualizada em 2026-12-17.

Evidências da tag **v0.6.0** (commit `021ec58`): Packaging Linux `50314215191` (x86_64 + ARM64),
Packaging Windows `50314215362`, Packaging macOS `50314215791` (universal2 aprovado na 2ª tentativa),
Android `50314215170` (build + emulador com o APK release), Windows ARM64 `50314215422`, iOS
`50324836729` (workflow corrigido a partir de `main`; IPA não assinado). O workflow **Release**
`50314215212` falhou na etapa de testes por ambiente headless (um teste de unidade importava Kivy
sem display); a release v0.6.0 foi montada manualmente com os artefatos dos workflows da tag e
locais, e o teste foi corrigido em `main` junto com o ambiente Kivy mock no CI/Release. Evidências
da v0.5.0 (mantidas como histórico): Release `50183653634`, Packaging Linux
`50183653574`, Packaging Windows `50183653630`, Packaging macOS `50183653671`, Android
`50183653594` (build + emulador), Windows ARM64 `50183653936`, Verify release `50188271053`
(29 assets + `SHA256SUMS.txt` conferidos), site deploy `50188602345` (30 links HTTP 200/302).
Validação prévia em `main` (mesmo código):

- Android: run **50177669663** — job `android` (22:54–23:17 UTC, sucesso): APK debug + **APK
  release assinado** + **AAB assinado**, `apksigner verify --print-certs` com SHA-256
  `dea08af1…27ed` = certificado do keystore do proprietário e `jarsigner -verify` no AAB; job
  `emulator` (23:17–23:20 UTC, sucesso): instalou o **APK release**, abriu, testou rotação
  retrato/paisagem, processo vivo, sem `FATAL EXCEPTION`, banco `/data/data/.../korvetlia.db`.
- Windows ARM64: run **50180959632** (sucesso) no runner nativo `windows-11-arm`: vcpkg
  SDL2/GLEW ARM64, Kivy 2.3.2 compilado com MSVC ARM64, extensões `_window_sdl2`/`_text_sdl2`/
  `_img_sdl2` carregadas, `--check` nativo `CHECK OK schema=4 integrity=ok`, ZIP com 348 arquivos
  (26 MB) incluindo `_internal/kivy/*.cp312-win_arm64.pyd` e DLLs SDL2/GLEW.
- Local (Linux x86_64, display X11 real): 155 testes, `ruff` limpo, 91 verificações funcionais
  de UI sem falhas, 0 problemas de layout em 18 telas × 5 tamanhos e em 4 popups × 5 tamanhos,
  planilha ODS (29 abas/12 validações/6 gráficos) recalculada no LibreOffice sem erros, wheel e
  sdist 0.5.0 instalados em venv limpo (`--check` e entry point OK; 21 templates/12 kits),
  `pip-audit --strict` sem vulnerabilidades no fecho de runtime.

| Alvo | BUILD | INSTALL | STARTUP | GUI | FUNCTIONAL | SIGNING | DISTRIBUTION |
|---|---|---|---|---|---|---|---|
| **Linux x86_64** | OK: PyInstaller onedir/onefile, AppImage, DEB, RPM, TAR.GZ (runs 50183653634/50183653574) | OK: AppImage, DEB/RPM instaláveis, TAR.GZ; smoke do bundle no CI | OK: loop principal + SQLite via Xvfb; AppImage local X11 real criou banco (schema 4) | OK: janela real (Xvfb CI e display local; layout 18 telas + 4 popups) | OK: 91 verificações de UI + exportação/importação/backup no local; `--check` no TAR.GZ | N/A (sem certificado comercial por decisão; hashes SHA-256) | OK: publicado na v0.5.0 (verify 50188271053; v0.4.0 preservada) |
| **Linux ARM64** | OK: PyInstaller + AppImage/DEB/RPM/TAR.GZ no runner `ubuntu-24.04-arm` (run 50183653574) | OK: pacotes gerados; smoke do bundle no CI | OK: janela real no Xvfb no runner ARM | OK no runner headless (Xvfb); desktop físico ARM não testado | OK: `--check`/boot + suíte compartilhada; GUI ARM não testada manualmente | N/A (hashes SHA-256) | OK: publicado na v0.5.0 (executável ARM aarch64 + 4 pacotes) |
| **Windows x64** | OK: PyInstaller onedir + ZIP + instalador EXE Inno (run 50183653630) | OK: smoke do bundle extraído (CI) | OK: `--check` (módulos, SQLite, recursos) | Não validada em desktop físico (runner headless) | OK no `--check`; funcionalidades cobertas pela suíte compartilhada | N/A (sem Authenticode; avisos SmartScreen documentados) | OK: ZIP + EXE publicados na v0.5.0 |
| **Windows ARM64** | OK: runs 50180959632 e 50183653936 nativos (`windows-11-arm`) — vcpkg SDL2/GLEW ARM64 + Kivy 2.3.2 MSVC ARM64 + PyInstaller | OK: ZIP extraível (348 arquivos, 26 MB) verificado localmente | OK: `--check` nativo `schema=4 integrity=ok` no runner ARM64 | Não validada (runner sem sessão gráfica; SDL/GLEW compilados e extensões carregadas) | Parcial: `--check` + suíte compartilhada; sem teste funcional GUI em ARM64 físico | N/A (sem Authenticode) | OK: `windows-arm64-v0.5.0.zip` publicado na v0.5.0 |
| **macOS Apple Silicon (arm64)** | OK: PyInstaller `.app` + DMG/PKG/ZIP, ad-hoc, runner `macos-15` (run 50183653671) | OK: smoke do `.app` (binário interno) | OK: `--check` no bundle | Não validada em desktop físico (runner headless) | OK no `--check`; suíte compartilhada | Ad-hoc (`codesign -s -`); sem Developer ID/notarização (decisão do projeto) | OK: DMG/PKG/ZIP publicados na v0.5.0 |
| **macOS Intel (x86_64)** | OK: runner `macos-15-intel`, `.app` + DMG/PKG/ZIP (run 50183653671) | OK: smoke do `.app` | OK: `--check` | Não validada em desktop físico | OK no `--check`; suíte compartilhada | Ad-hoc; sem Developer ID/notarização | OK: DMG/PKG/ZIP publicados na v0.5.0 |
| **macOS Universal2** | OK: `universal2_merge.py` (lipo) a partir dos dois bundles reais (run 50183653671) | OK: bundle universal assinado/verificado | OK: fatias e `--check` dos bundles arm64/x86_64 | Não validada em desktop físico | Fatias Mach-O universal2 verificadas com `lipo -archs` no artefato final | Ad-hoc (`codesign --verify --strict`) | OK: DMG/PKG/ZIP publicados na v0.5.0 |
| **Android (APK release)** | OK: `buildozer android release` (arm64-v8a, armeabi-v7a, x86_64; minSdk 21/target 33; runs 50177669663/50183653594) | OK: `adb install -r` do APK release no emulador API 33 | OK: abre, processo vivo, cria `korvetlia.db` | OK emulador: renderiza e rotaciona retrato/paisagem (capturas de tela no artifact) | OK emulador: banco/logcat sem FATAL; funcionalidades cobertas pela suíte compartilhada (sem dispositivo físico) | OK: APK V2 assinado com chave de release do proprietário (`apksigner verify --print-certs`; SHA-256 `dea08af1…27ed` confere com keystore) | OK: distribuição independente (sideload) publicada na v0.5.0 |
| **Android (AAB)** | OK: build Gradle bundle release (runs 50177669663/50183653594) | N/A (formato de upload) | N/A | N/A | N/A | OK: `jarsigner -verify` (`jar verified.`; certificado self-signed próprio) | OK: publicado na v0.5.0 para upload na Google Play (conta/revisão do proprietário) |
| **iOS (IPA)** | OK: workflow `ios.yml` (kivy-ios 2026 + Xcode device ARM64, run 50342024176) | Bloqueado para instalação: exige assinatura Apple | Não executável (IPA não assinado) | Não instalável | Não executável sem assinatura | Bloqueado: certificado/perfil/Team ID do proprietário (`IOS_*`) | **IPA não assinado publicado** na v0.6.0 (estrutura `Payload/*.app`, Mach-O arm64, Info.plist; sem `_CodeSignature`); instalação real exige assinatura Apple; alternativas gratuitas (Xcode Personal Team 7 dias/AltStore) em `docs/IOS_BUILD.md` |

## Formatos e notas

- **Linux**: AppImage, DEB, RPM, TAR.GZ e executável onefile por arquitetura. Guarda de
  empacotamento impede `libtinfo`/`libreadline` no bundle (regressão do AppImage).
- **Windows**: ZIP portátil e instalador EXE (Inno Setup). Sem Authenticode; abra com
  “Mais informações → Executar assim mesmo” após conferir SHA-256. Desinstalação padrão.
- **macOS**: `.app`/DMG/PKG/ZIP ad-hoc (Intel, Apple Silicon e Universal2). Gatekeeper: clique
  direito → Abrir ou Ajustes → Privacidade e Segurança → Abrir mesmo assim; nunca desativar o
  Gatekeeper globalmente. `xattr` apenas no app se necessário.
- **Android**: permissões perigosas: nenhuma; orientação livre `fullSensor`; armazenamento
  privado; APK release e AAB assinados com o mesmo keystore (atualizações preservam dados).
  Limitação conhecida: sem seletor SAF/share sheet nativo; exportação/backup usam caminhos/pasta
  privada do app.
- **iOS**: não há distribuição gratuita legal de IPA instalável em dispositivos com iOS de
  fábrica sem assinatura Apple; o proprietário precisa fornecer conta/certificado/perfil.
- **Planilha independente**: ODS (principal) + XLSX em qualquer sistema com LibreOffice/Excel.
- **Assinatura comercial desktop**: Authenticode/Developer ID/notarização não são requisitos
  desta release por decisão do proprietário; integridade garantida por SHA-256 e SBOM.

---

## Matriz v0.8.0 (2026-12-24) — release publicada

Evidências: tag anotada `v0.8.0` no commit `0da9be4`; release
https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.8.0 com **31 assets**;
Verify release `51642721731` **success** (todos os assets baixados e conferidos contra
`SHA256SUMS.txt`; 30 entradas de hash). `SHA256SUMS.txt` SHA-256:
`db651804900addf0177ac29591e133ca2d1189d53816a2667623819d063c6b03`.

| Alvo | Workflow / run | Artefatos e arquitetura | Validação | Limitações |
|---|---|---|---|---|
| **Linux x86_64** | Release `51615558286`; Packaging Linux `51615558239` (job x86_64) — success | onefile `korvetlia-community-linux-x86_64`; AppImage, DEB, RPM, TAR.GZ | Smoke Xvfb e schema 11 no CI; localmente AppImage (extraído), onefile e TAR.GZ rodaram `--check` com `schema=11 integrity=ok`; `.deb` amd64 versão 0.8.0 | GUI física desktop não reexecutada |
| **Linux ARM64** | Packaging Linux `51615558239` (job arm64, `ubuntu-24.04-arm`) — success | onefile `korvetlia-community-linux-arm64` ELF aarch64; AppImage, DEB arm64, RPM, TAR.GZ | Smoke Xvfb no runner ARM64; `dpkg-deb` arm64/0.8.0; ELF aarch64 verificado localmente | Sem desktop físico ARM |
| **Windows x64** | Packaging Windows `51615558335` — success | ZIP portátil e instalador EXE (Inno Setup) | Smoke `--check` no runner Windows (schema 11); ZIP x64 verificado localmente (PE32+ x86-64, 395 arquivos) | Sem Authenticode; GUI física não validada |
| **Windows ARM64** | Windows ARM64 `51615558357` (`windows-11-arm`) — success | ZIP nativo ARM64 | Build nativo SDL2/GLEW/Kivy ARM64; smoke `--check` nativo; PE32+ ARM64 e `.pyd` `win_arm64` verificados localmente | Sem Authenticode; GUI física não validada |
| **macOS ARM64** | Packaging macOS `51632198971` (job arm64, `macos-15`, main `acae99a`) — success | DMG, PKG, ZIP; Mach-O arm64 | Smoke `--check` do `.app`; Info.plist `org.korvetlia.community` versão `0.8.0` build `800`; ZIP íntegro | Assinatura ad-hoc; sem desktop físico/notarização |
| **macOS Intel x86_64** | Packaging macOS `51632198971` (job x86_64, `macos-15-intel`) — success | DMG, PKG, ZIP; Mach-O x86_64 | Smoke `--check`; Info.plist 0.8.0; ZIP íntegro | Assinatura ad-hoc; sem desktop físico/notarização |
| **macOS Universal2** | Packaging macOS `51632198971` (job `universal2`) — success | DMG, PKG, ZIP; binário universal x86_64 + arm64 | `codesign --verify --strict` no CI; Info.plist 0.8.0; `file` confirma duas arquiteturas | Assinatura ad-hoc; sem notarização |
| **Android** | Android `51615558169` — success (jobs `android` e `emulator`) | APK release assinado e AAB assinado | `apksigner` certificado SHA-256 `dea08af1…27ed`; `jar verified.`; instalação e smoke no emulador API 33 (banco schema 11, rotação, sem `FATAL EXCEPTION`) | Sem dispositivo físico; APK debug não publicado |
| **iOS ARM64** | iOS `51639262662` (`macos-15`, main `a56f458`) — success | IPA ARM64 **não assinado** | Build Xcode device ARM64; `Info.plist` versão 0.8.0/build 800, bundle `org.korvetlia.community`; Mach-O arm64; sem `_CodeSignature` | **Não instalável**: exige certificado/perfil Apple do proprietário |

### Correções e incidentes da janela de release

- **Fila de runners macOS ARM64**: tentativas da tag (`51615558101`) e manuais
  (`51623840849`, `51626743109`, `51629387958`) tiveram o job arm64 cancelado após ~15 min
  na fila, sem iniciar. Causa: indisponibilidade/capacidade do runner hospedado, não do build.
  Alternativa aplicada: nova execução manual em `main` (`51632198971`) com `macos-15`, concluída
  com sucesso em arm64/x86_64/universal2. `macos-14` foi testado e está indisponível
  (job cancelado sem steps).
- **Metadados Apple**: `Info.plist` gerado pelo PyInstaller/kivy-ios não trazia a versão do
  produto (macOS `0.0.0`; iOS `1.1`). Workflows atualizados em `main` para gravar bundle id
  `org.korvetlia.community`, versão `0.8.0` e build `800`; artefatos finais reconstruídos e
  verificados.
- **iOS**: primeira tentativa com a etapa de versão falhou (`51633392685`) porque o arquivo
  do template é `korvetliacommunity-Info.plist`; busca corrigida para `*Info.plist` e build
  final `51639262662` aprovado.
- **Relação com a tag**: os artefatos finais de macOS/iOS foram gerados em `main` com código
  idêntico a `0da9be4`; a diferença é exclusivamente de workflows (`.github/workflows/`),
  registrada nos commits `acae99a` e `a56f458`.

---

## Matriz v0.7.0 (2026-12-24) — evidências dos workflows em `main`

| Alvo | Runner / build | Artefato e arquitetura | Validação | Limitação |
|---|---|---|---|---|
| Linux x86_64 | `ubuntu-latest` — Packaging Linux `51597404346` | AppImage, DEB, RPM, TAR.GZ; onefile local x86-64 | Smoke Xvfb no CI; TAR.GZ/AppImage/onefile `--check` schema 10; migração v9→v10 e backup/restore locais | GUI física desktop não reexecutada nesta rodada |
| Linux ARM64 | `ubuntu-24.04-arm` — Packaging Linux `51597404346` | AppImage, DEB, RPM, TAR.GZ, onefile ELF aarch64 | Smoke Xvfb no runner ARM; arquitetura ELF aarch64 verificada | Sem desktop físico ARM |
| Windows x64 | `windows-latest` — Packaging Windows `51597409261` | ZIP + instalador EXE; PE x86-64 | Smoke `--check` no runner Windows; arquitetura PE x86-64 | GUI física não validada; sem Authenticode |
| Windows ARM64 | `windows-11-arm` — Windows ARM64 `51597418333` | ZIP nativo; PE ARM64 | `--check` nativo no runner ARM64; arquitetura PE ARM64 | GUI física não validada; sem Authenticode |
| macOS ARM64 | `macos-15` — Packaging macOS `51597413759` | DMG/PKG/ZIP; Mach-O arm64 | `--check` no bundle; arquitetura Mach-O arm64 | Sem desktop físico; assinatura ad-hoc |
| macOS Intel | `macos-15-intel` — Packaging macOS `51597413759` | DMG/PKG/ZIP; Mach-O x86_64 | `--check` no bundle; arquitetura Mach-O x86_64 | Sem desktop físico; assinatura ad-hoc |
| macOS Universal2 | `macos-15` — Packaging macOS `51597413759` | DMG/PKG/ZIP; Mach-O universal2 (x86_64+arm64) | `codesign --verify --strict`; arquitetura universal2 verificada | Sem desktop físico; assinatura ad-hoc |
| Android | `ubuntu-22.04` — Android `51597422853` | APK release assinado + AAB assinado (arm64-v8a/armeabi-v7a/x86_64) | Build + assinatura + instalação/smoke no emulador API 33 (job `emulator` success; logcat/capturas) | Sem dispositivo físico; sem seletor SAF nativo |
| iOS | `macos-latest` — iOS `51597427474` | IPA ARM64 não assinado (23,7 MB) | Build Xcode device ARM64 sem assinatura; Mach-O arm64; sem `_CodeSignature`; IPA empacotado | Instalação exige assinatura Apple (sem segredos Apple) |
