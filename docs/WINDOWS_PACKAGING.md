# Empacotamento Windows

Workflow: `.github/workflows/packaging-windows.yml` (x64 em `windows-latest`, ARM64 em
`windows-11-arm`), manual ou por tag.

Formatos (nome: `korvetlia-community-<versão>-windows-<arch>[...].zip/.exe`):

- **ZIP portátil**: árvore `onedir` do PyInstaller compactada.
- **Instalador EXE**: Inno Setup 6 (`packaging/windows/korvetlia.iss`), com arquitetura
  parametrizada (`x64compatible` / `arm64`) — produzem instaladores **da arquitetura do runner**,
  nunca um instalador x64 anunciado como ARM64 nativo.

Smoke: execução headless do binário no próprio runner validando SQLite v3.

Limitações: sem assinatura Authenticode (SmartScreen pode avisar); MSI/WiX e MSIX **não**
produzidos na v0.2.0 (matriz registra); desinstalação padrão do Inno (Adicionar/remover programas).

## Windows ARM64 — bloqueio (reavaliado 2026-12-17)

Nenhum dos pacotes `kivy_deps.*` possui wheel para Windows/ARM64 no PyPI (verificado em
2026-12-17 para `gstreamer_dev`, `sdl2`, `angle`, `glew` — todas as versões: nenhuma
filename contém `arm64`/`aarch64` + `win`). Consequentemente `pip install kivy` falha no
runner `windows-11-arm` antes de qualquer compilação, com
`ERROR: Could not find a version that satisfies the requirement kivy_deps.gstreamer_dev~=0.3.3`.

Como o Kivy depende dessas bibliotecas nativas (SDL2, ANGLE/GLEW, GStreamer) e nenhuma possui
build ARM64 publicado, produzir executável ARM64 exigiria compilar do zero no runner ARM64:
SDL2, GLEW/ANGLE, GStreamer (e seus plugins) e as extensões Cython do Kivy, com MSVC ARM64.
Isso não é viável em CI sem artefatos pré-construídos e está fora do escopo deste repositório.

Status na matriz: **Bloqueado por dependência upstream** (Kivy/gstreamer_dev). O job ARM64 no
workflow permanece ativo mas `continue-on-error: true`, de modo que a publicação x64 não é
bloqueada. Nenhum artefato ARM64 é anunciado até haver build real validado.
