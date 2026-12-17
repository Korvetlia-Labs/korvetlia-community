# Guia de build — Korvetlia Community

## Pré-requisitos comuns

- Python 3.12, Git. Dependências: `pip install .` (runtime) ou `pip install ".[dev,api]"`.
- Linux (empacotamento): `libmtdev1` (import do Kivy em headless), `rpm` (para RPM), ferramentas `dpkg-deb`/`tar`/`zip`.

## Desktop (PyInstaller, todas as plataformas)

Build headless em CI exige ambiente mock (sem `DISPLAY` o Kivy escolheria X11 e o subprocesso
isolado do PyInstaller morreria):

```bash
export KIVY_WINDOW=mock KIVY_GL_BACKEND=mock KIVY_AUDIO=dummy SDL_VIDEODRIVER=dummy
pyinstaller --noconfirm --onedir --name korvetlia-community --paths . \
  --add-data "schema:schema" --add-data "libraries:libraries" --add-data "assets:assets" \
  app/main.py        # no Windows use separador ";" nos --add-data
```

- Linux: `packaging-linux.yml` gera TAR.GZ, DEB, RPM e AppImage (+ smoke por arquitetura com
  janela real no Xvfb e guarda contra `libtinfo`/`readline`).
- Windows: `packaging-windows.yml` gera ZIP e instalador EXE Inno
  (`packaging/windows/korvetlia.iss`); `windows-arm64.yml` compila SDL2/GLEW/Kivy nativos ARM64
  via vcpkg + MSVC + PyInstaller no runner `windows-11-arm`.
- macOS: `packaging-macos.yml` gera `.app`/DMG/PKG/ZIP; Universal2 via `packaging/macos/universal2_merge.py` (lipo).

## Android

Ver `ANDROID_BUILD.md` (Buildozer). Requer JDK 17 + deps do sistema; o workflow baixa o SDK/NDK.

## iOS

Ver `IOS_BUILD.md` (kivy-ios; requer certificados do proprietário para distribuição).

## Planilha

```bash
python scripts/generate_spreadsheet.py   # ODS (principal) + XLSX
```

## Assets de marca

```bash
pip install pillow
python scripts/generate_brand_assets.py   # derivados a partir de assets/brand/original/
```


## Auditoria de layout da interface

Com um display disponível (máquina real ou servidor X):

```bash
python scripts/ui_layout_audit.py            # 18 telas × tamanhos de janela
python scripts/ui_layout_audit.py 360x640 1366x768 1920x1080
python scripts/ui_popup_audit.py             # 4 diálogos (prévia/editor/exportação/menu) × 5 tamanhos
```

O script percorre todas as telas em cada tamanho e falha se algum texto for cortado,
um filho estourar o pai ou um widget visível tiver dimensão inválida. `ui_popup_audit.py`
faz o mesmo para os popups (inclusive em 360×640 e 640×480). Sem display, a suíte `pytest`
cobre o restante; a auditoria visual é manual/proposital.

### Teste funcional completo da interface

```bash
python scripts/ui_functional_check.py
```

Executa ações reais em todas as seções (CRM, produtos, vendas, financeiro, atividades,
contratos, projetos, inventário, extrato, compras, oportunidades, contas, calculadoras,
biblioteca com popups reais, exportação e configurações) sobre um banco temporário, imprimindo
`ok`/`FALHOU` por verificação. Também exige display e não altera dados do usuário.

### Testes automatizados

```bash
pip install ".[dev]" && pytest -q       # 155 testes (core, API, exportação, biblioteca, UI indireta)
ruff check .
```

`scripts/android_smoke.sh` é usado pelo job `emulator` do workflow Android (instala o APK de
produção quando presente, testa rotação retrato/paisagem, valida processo/banco e ausência de
`FATAL EXCEPTION`).
