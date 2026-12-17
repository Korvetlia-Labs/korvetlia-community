# Empacotamento Linux

Workflow: `.github/workflows/packaging-linux.yml` (matriz x86_64 em `ubuntu-latest` e
ARM64 em `ubuntu-24.04-arm`), disparado manualmente ou por tag `v*`.

Formatos por arquitetura (nome: `korvetlia-community-<versão>-linux-<arch>.<ext>`):

- **TAR.GZ portátil**: árvore `onedir` do PyInstaller (`/opt`-equivalente embutido).
- **DEB**: pacote montado manualmente (`dpkg-deb`): binário em `/opt/korvetlia-community`,
  symlink `/usr/bin/korvetlia-community`, `.desktop` e ícone 256px.
- **RPM**: `rpmbuild` com spec gerado no workflow, mesma árvore de arquivos.
- **AppImage**: AppDir (`usr/korvetlia-community`, `AppRun`, desktop, ícone) + `appimagetool`
  da arquitetura correspondente (`--appimage-extract-and-run` dispensa FUSE no CI).

Smoke por arquitetura: executa o binário headless (SDL offscreen, `KIVY_WINDOW=mock` só no
build), exige loop principal sem traceback e valida o SQLite criado (esquema atual, integridade).

Limitações: sem Flatpak/Snap na v0.2.0 (matriz registra); DEB/RPM não são assinados
(integridade via SHA256SUMS da release); AppImage depende do `appimagetool` da arquitetura.
