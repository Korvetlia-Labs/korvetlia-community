# Matriz de suporte multiplataforma — Korvetlia Community 0.5.0

Classificação independente por etapa: **BUILD** (compilação/empacotamento real) · **INSTALL**
(instalação/extração) · **STARTUP** (inicialização e criação do banco) · **GUI** (interface
gráfica renderizada) · **FUNCTIONAL** (operações de negócio/recursos) · **SIGNING** (assinatura
verificada) · **DISTRIBUTION** (artefato público com hash). Atualizada em 2026-12-17.

Evidências de validação em `main` (mesmo código da tag v0.5.0):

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
| **Linux x86_64** | OK: PyInstaller onedir/onefile, AppImage, DEB, RPM, TAR.GZ (CI; runs v0.4.0 + tag v0.5.0) | OK: AppImage executável, DEB/RPM instaláveis, TAR.GZ; smoke do bundle no CI | OK: loop principal + SQLite via Xvfb; local X11 real | OK: janela real (Xvfb CI e display local; layout 18 telas + popups) | OK: 91 verificações de UI + exportação/importação/backup no local; recursos no bundle | N/A (sem certificado comercial por decisão; hashes SHA-256) | OK: release v0.4.0 preservada; v0.5.0 publicada com SHA256SUMS/SBOM |
| **Linux ARM64** | OK: PyInstaller + AppImage/DEB/RPM/TAR.GZ no runner `ubuntu-24.04-arm` | OK: pacotes gerados; smoke do bundle no CI | OK: janela real no Xvfb no runner ARM | OK no runner headless (Xvfb); desktop físico ARM não testado | OK: `--check`/boot + suíte compartilhada; GUI ARM não testada manualmente | N/A (hashes SHA-256) | OK: artifact da tag anexado à release v0.5.0 |
| **Windows x64** | OK: PyInstaller onedir + ZIP + instalador EXE Inno (CI) | OK: smoke do bundle extraído/instalado (CI) | OK: `--check` (módulos, SQLite, recursos) | Não validada em desktop físico (runner headless) | OK no `--check`; funcionalidades cobertas pela suíte compartilhada | N/A (sem Authenticode; avisos SmartScreen documentados) | OK: ZIP + EXE na release v0.5.0 |
| **Windows ARM64** | OK: run 50180959632 nativo (`windows-11-arm`) — vcpkg SDL2/GLEW ARM64 + Kivy 2.3.2 MSVC ARM64 + PyInstaller | OK: ZIP extraível (348 arquivos, 26 MB) verificado localmente | OK: `--check` nativo `schema=4 integrity=ok` no runner ARM64 | Não validada (runner sem sessão gráfica; SDL/GLEW compilados e extensões carregadas) | Parcial: `--check` + suíte compartilhada; sem teste funcional GUI em ARM64 físico | N/A (sem Authenticode) | OK: `windows-arm64-v0.5.0` na release v0.5.0 |
| **macOS Apple Silicon (arm64)** | OK: PyInstaller `.app` + DMG/PKG/ZIP, ad-hoc, runner `macos-15` | OK: smoke do `.app` (binário interno) | OK: `--check` no bundle | Não validada em desktop físico (runner headless) | OK no `--check`; suíte compartilhada | Ad-hoc (`codesign -s -`); sem Developer ID/notarização (decisão do projeto) | OK: DMG/PKG/ZIP na release v0.5.0 |
| **macOS Intel (x86_64)** | OK: runner `macos-15-intel`, `.app` + DMG/PKG/ZIP | OK: smoke do `.app` | OK: `--check` | Não validada em desktop físico | OK no `--check`; suíte compartilhada | Ad-hoc; sem Developer ID/notarização | OK: DMG/PKG/ZIP na release v0.5.0 |
| **macOS Universal2** | OK: `universal2_merge.py` (lipo) a partir dos dois bundles reais | OK: smoke do `.app` universal | OK: `--check` | Não validada em desktop físico | Fatias Mach-O universal2 verificadas no artefato final | Ad-hoc | OK: DMG/PKG/ZIP na release v0.5.0 |
| **Android (APK release)** | OK: `buildozer android release` (arm64-v8a, armeabi-v7a, x86_64; minSdk 21/target 33) | OK: `adb install -r` no emulador API 33 | OK: abre, processo vivo, cria `korvetlia.db` | OK emulador: renderiza e rotaciona retrato/paisagem (capturas de tela no artifact) | OK emulador: banco/logcat sem FATAL; funcionalidades cobertas pela suíte compartilhada (sem dispositivo físico) | OK: APK V2 assinado com chave de release do proprietário (`apksigner verify --print-certs`; SHA-256 confere com keystore) | OK: distribuição independente (sideload) na release v0.5.0 |
| **Android (AAB)** | OK: build Gradle bundle release | N/A (formato de upload) | N/A | N/A | N/A | OK: `jarsigner -verify` (certificado self-signed próprio; avisos esperados) | OK: anexado para publicação na Google Play (upload exige conta/revisão do proprietário) |
| **iOS (IPA)** | Workflow `ios.yml` pronto (kivy-ios + Xcode device) | Bloqueado: exige assinatura Apple | — | — | — | Bloqueado: certificado/perfil/Team ID do proprietário (`IOS_*`) | Bloqueado por credenciais externas; IPA não-assinado é apenas evidência e não instalável; alternativas gratuitas (Xcode Personal Team 7 dias/AltStore) em `docs/IOS_BUILD.md` |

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
