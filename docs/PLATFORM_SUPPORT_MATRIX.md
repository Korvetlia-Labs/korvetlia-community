# Matriz de suporte multiplataforma — Korvetlia Community

Estados possíveis: Implementado · Compilado · Empacotado · Testado em CI · Smoke aprovado ·
Validado em dispositivo real · Publicado · Bloqueado por infraestrutura · Bloqueado por dependência upstream.

| Sistema | Arquitetura | Formatos | Build | Testes | Status |
|---|---|---|---|---|---|
| Linux | x86_64 | AppImage, DEB, RPM, TAR.GZ | PyInstaller onedir em runner nativo | smoke headless (inicialização, loop, SQLite v3) | Publicado (v0.1.0 onefile; pacotes da v0.2.0 via `packaging-linux.yml`) |
| Linux | ARM64 | AppImage, DEB, RPM, TAR.GZ | PyInstaller em `ubuntu-24.04-arm` | smoke headless no runner ARM | **Empacotado e publicado** na v0.2.0 (AppImage/DEB/RPM/TAR.GZ) |
| Windows | x86_64 | ZIP portátil, instalador EXE (Inno) | PyInstaller onedir em `windows-latest` | smoke headless no runner | **Empacotado em CI e publicado** (runs 49874284186/49930415248; ZIP e instalador EXE anexados à v0.2.0) |
| Windows | ARM64 | ZIP portátil (Inno bloqueado) | **Bloqueado**: `kivy_deps.gstreamer_dev~=0.3.3` não possui wheel para ARM64 no PyPI; Kivy não instala no runner ARM64 | — | Bloqueado por dependência upstream (Kivy/gstreamer_dev) |
| Windows | x86_64/ARM64 | MSI | WiX | — | Não produzido na v0.2.0 (sem declaração de suporte; EXE/ZIP são os formatos oficiais) |
| macOS | ARM64 | .app (DMG/PKG/ZIP), assinatura ad-hoc | PyInstaller `--windowed` em `macos-latest` (ícone icns gerado no runner) | smoke headless **aprovado** no runner | **Empacotado e smoke test aprovado em CI** (run 49931635886; artefato `macos-arm64-main`) |
| macOS | Intel x86_64 | .app (DMG/PKG/ZIP), ad-hoc | `macos-13` | — | **Bloqueado por infraestrutura**: runner Intel indisponível; não há build x86_64 real |
| macOS | Universal2 | DMG, ZIP (lipo) | mescla dos bundles via `packaging/macos/universal2_merge.py` | `file`/lipo + smoke | **Bloqueado**: depende do build Intel x86_64 |
| Android | arm64-v8a (+armeabi-v7a, x86_64 no mesmo APK de debug) | APK (Buildozer/p4a) | runner Ubuntu (Python 3.12) e container oficial (Python 3.14) | inspeção do APK (sem device/emulador no CI) | **Bloqueado por dependência upstream**: múltiplas tentativas (hosts headers, pyjnius/android/kivy não resolvidos, pip/p4a incompatível com Python 3.14); ver ANDROID_BUILD.md (run IDs 49939230522…49958234097) |
| Android | — | AAB | p4a | — | Não produzido ainda (sem declaração) |
| iOS | ARM64 | IPA **não-assinado** (tentativa via kivy-ios) | `macos-14`, `CODE_SIGNING_ALLOWED=NO` | compilação apenas | Bloqueado sem certificados/perfil do proprietário — ver IOS_BUILD.md |

## Notas

- Binário x86_64 **não** é anunciado como ARM64 nativo em nenhum destino; cada artefato é
  construído no runner da sua arquitetura (ou cross via p4a, que compila para o alvo).
- macOS: sem Developer ID/notarização — artefatos ad-hoc podem exigir remoção de quarentena
  (`xattr -dr com.apple.quarantine`) pelo usuário. Ver MACOS_PACKAGING.md.
- Android: APK de debug assinado com chave de debug gerada no CI (não é chave de release).
- Windows: instaladores não assinados podem disparar o SmartScreen.
