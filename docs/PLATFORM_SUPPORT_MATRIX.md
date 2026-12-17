# Matriz de suporte multiplataforma — Korvetlia Community

Estados possíveis: Implementado · Compilado · Empacotado · Testado em CI · Smoke aprovado ·
Validado em dispositivo real · Publicado · Bloqueado por infraestrutura · Bloqueado por dependência upstream.

Atualizada em 2026-12-17 (v0.3.0). "Publicado" refere-se às releases oficiais.

| Sistema | Arquitetura | Formatos | Build | Testes | Status |
|---|---|---|---|---|---|
| Linux | x86_64 | AppImage, DEB, RPM, TAR.GZ + executável | PyInstaller onedir em runner nativo | janela real no Xvfb (inicialização, SQLite v3) | **Empacotado com smoke aprovado** (run 50100441861); publicado na v0.2.0 (artefatos da v0.3.0 após a tag) |
| Linux | ARM64 | AppImage, DEB, RPM, TAR.GZ | PyInstaller em `ubuntu-24.04-arm` | janela real no Xvfb no runner ARM | **Empacotado com smoke aprovado** (run 50100441861); publicado na v0.2.0 (artefatos da v0.3.0 após a tag) |
| Windows | x86_64 | ZIP portátil, instalador EXE (Inno) | PyInstaller onedir em `windows-latest` | smoke do bundle (`--smoke`: módulos, SQLite, recursos) | **Empacotado com smoke aprovado** (run 50101257724); interface em desktop real ainda não validada por dispositivo |
| Windows | ARM64 | ZIP portátil | **Bloqueado**: nenhum `kivy_deps.*` tem wheel Windows ARM64 no PyPI (verificado 2026-12-17); o Kivy upstream não suporta win-arm64 | — | Bloqueado por dependência upstream (Kivy) |
| Windows | x86_64/ARM64 | MSI/MSIX | WiX | — | Não produzido (EXE/ZIP são os formatos oficiais) |
| macOS | ARM64 (Apple Silicon) | .app (DMG/PKG/ZIP), assinatura ad-hoc | PyInstaller `--windowed` em `macos-latest` | smoke do bundle (`--smoke`) | **Empacotado e smoke aprovado em CI** (run 49931635886); runner arm64 com restrições de capacidade em 2026-12-17 |
| macOS | Intel x86_64 | .app (DMG/PKG/ZIP), ad-hoc | `macos-15-intel` | smoke do bundle (`--smoke`) | **Empacotado com smoke aprovado** (run 50102558195); 240 binários Mach-O conferidos como x86_64 |
| macOS | Universal2 | DMG, PKG, ZIP | mescla via `packaging/macos/universal2_merge.py` | todas as fatias Mach-O verificadas com `lipo -archs` | **Preparado**: depende do build ARM64 na mesma execução |
| Android | arm64-v8a, armeabi-v7a, x86_64 | APK (debug) | Ubuntu 22.04 + Python 3.11 + Buildozer 1.5 + Cython 0.29 + p4a v2024.01.21 + NDK 25b + API 33 | inspeção do APK (sem device/emulador no CI) | **Em validação**: a cadeia completa compila (todos os recipes) após correções de p4a.branch e `main.py`; APK real pendente de execução |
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
