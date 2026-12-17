# Empacotamento macOS

Workflow: `.github/workflows/packaging-macos.yml` (ARM64 em `macos-15`, Intel em `macos-15-intel`),
manual ou por tag. Universal2 é montado num job seguinte a partir dos dois bundles.

Formatos (nome: `korvetlia-community-<versão>-macos-<arch|universal2>.<ext>`):

- **.app**: PyInstaller `--windowed --onedir` (`Korvetlia Community.app`), assinatura **ad-hoc**
  (`codesign -s -`) — inclui os dados embutidos (schema/libraries/assets).
- **DMG**: `hdiutil` a partir do `.app`. **PKG**: `pkgbuild` com o `.app` em `/Applications`.
- **ZIP**: `zip` do `.app` (preserva estrutura para download direto).
- **Universal2**: `packaging/macos/universal2_merge.py` combina cada Mach-O dos dois bundles
  com `lipo -create`; o resultado é reassinado ad-hoc e verificado com `file`/smoke.

Limitações: **sem notarização** (requer Developer ID + credenciais do proprietário) — o Gatekeeper
pode bloquear/advertir; remova a quarentena com `xattr -dr com.apple.quarantine <app>` se necessário.
Se o runner Intel (`macos-15-intel`) estiver indisponível, Intel e Universal2 ficam registrados como
bloqueados na matriz (não são simulados).
