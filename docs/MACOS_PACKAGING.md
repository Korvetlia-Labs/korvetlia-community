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

Limitações: **sem Developer ID/notarização** por decisão do projeto (não é requisito de
distribuição). O app é assinado ad-hoc: na primeira abertura o Gatekeeper pode advertir; abra por
clique direito → Abrir ou Ajustes do Sistema → Privacidade e Segurança → Abrir mesmo assim, ou
remova apenas a quarentena do app com `xattr -dr com.apple.quarantine "/Applications/Korvetlia
Community.app"`. **Nunca** desative o Gatekeeper globalmente. Se o runner Intel
(`macos-15-intel`) estiver indisponível, Intel e Universal2 ficam registrados como bloqueados na
matriz (não são simulados). Instalação/atualização/desinstalação: `docs/INSTALL.md`.
