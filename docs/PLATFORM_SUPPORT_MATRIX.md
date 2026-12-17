# Matriz de suporte multiplataforma — Korvetlia Community

Estados possíveis: Implementado · Compilado · Empacotado · Testado em CI · Smoke aprovado ·
Validado em dispositivo real · Publicado · Bloqueado por infraestrutura · Bloqueado por dependência upstream.

Atualizada em 2026-12-17 após a publicação da v0.4.0. "Publicado" refere-se às releases oficiais.

| Sistema | Arquitetura | Formatos | Build | Testes | Status |
|---|---|---|---|---|---|
| Linux | x86_64 | AppImage, DEB, RPM, TAR.GZ + executável | PyInstaller onedir em runner nativo | janela real no Xvfb (inicialização, SQLite v3) | **Empacotado com smoke aprovado** (run 50100441861); publicado nas v0.2.0, v0.3.0 e v0.4.0 |
| Linux | ARM64 | AppImage, DEB, RPM, TAR.GZ | PyInstaller em `ubuntu-24.04-arm` | janela real no Xvfb no runner ARM | **Empacotado com smoke aprovado** (run 50100441861); publicado nas v0.2.0, v0.3.0 e v0.4.0 |
| Windows | x86_64 | ZIP portátil, instalador EXE (Inno) | PyInstaller onedir em `windows-latest` | smoke do bundle (`--smoke`: módulos, SQLite, recursos) | **Empacotado com smoke aprovado** (runs 50101257724, 50119610554 e 50159475168); interface em desktop real ainda não validada por dispositivo |
| Windows | ARM64 | ZIP portátil | **Bloqueado**: nenhum `kivy_deps.*` tem wheel Windows ARM64 no PyPI (verificado 2026-12-17); o Kivy upstream não suporta win-arm64 | — | Bloqueado por dependência upstream (Kivy) |
| Windows | x86_64/ARM64 | MSI/MSIX | WiX | — | Não produzido (EXE/ZIP são os formatos oficiais) |
| macOS | ARM64 (Apple Silicon) | .app (DMG/PKG/ZIP), assinatura ad-hoc | PyInstaller `--windowed` em `macos-15` | smoke do bundle (`--check`) | **Empacotado com smoke aprovado** (runs 49931635886, 50119610550 e 50159474991); 240 binários Mach-O conferidos como arm64 |
| macOS | Intel x86_64 | .app (DMG/PKG/ZIP), ad-hoc | `macos-15-intel` | smoke do bundle (`--check`) | **Empacotado com smoke aprovado** (runs 50102558195, 50119610550 e 50159474991); 240 binários Mach-O conferidos como x86_64 |
| macOS | Universal2 | DMG, PKG, ZIP | mescla via `packaging/macos/universal2_merge.py` | todas as fatias Mach-O verificadas com `lipo -archs` | **Publicado na v0.4.0**: fatias Mach-O universal2 conferidas no artefato final |
| Android | arm64-v8a, armeabi-v7a, x86_64 | APK (debug) | Ubuntu 22.04 + Python 3.11 + Buildozer 1.5 + Cython 0.29 + p4a v2024.01.21 + NDK 25b + API 33 | inspeção do APK + emulador Android x86_64 no CI | **APK real validado em emulador** (runs 50125301346 e 50154943523): instala, abre, permanece vivo, cria o banco e renderiza a interface |
| Android | arm64-v8a, x86_64 | APK/AAB de produção assinados | idem, `buildozer android release` | requer keystore do proprietário | **Preparado**: workflow assina quando os segredos `ANDROID_KEYSTORE_BASE64` etc. existirem |
| iOS | ARM64 | IPA assinado (distribuição) | kivy-ios + Xcode em `macos-latest` | compilação | **Bloqueado por credenciais**: requer certificado/perfil/segredos Apple do proprietário (workflow pronto) |
| iOS | ARM64 | IPA não-assinado | idem, `CODE_SIGNING_ALLOWED=NO` | compilação apenas | Evidência apenas; **não é distribuível** |

## Notas

- Binário de uma arquitetura **nunca** é anunciado como outra; cada artefato é construído no
  runner da sua arquitetura (ou cross via p4a, que compila para o alvo).
- macOS: sem Developer ID/notarização — artefatos ad-hoc podem exigir remoção de quarentena
  (`xattr -dr com.apple.quarantine`) pelo usuário. Ver MACOS_PACKAGING.md.
- Android: APK de debug assinado com chave de debug gerada no CI (não é chave de release);
  AAB de produção só com keystore do proprietário. Ver ANDROID_BUILD.md.
- Windows: instaladores não assinados podem disparar o SmartScreen.
- iOS: ver IOS_BUILD.md (segredos necessários e caminho de distribuição).
