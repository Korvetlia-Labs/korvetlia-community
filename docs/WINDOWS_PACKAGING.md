# Empacotamento Windows

Workflows: `.github/workflows/packaging-windows.yml` (x64 em `windows-latest`) e
`.github/workflows/windows-arm64.yml` (ARM64 nativo em `windows-11-arm`), manuais ou por tag.

Formatos (nome: `korvetlia-community-<versão>-windows-<arch>[...].zip/.exe`):

- **ZIP portátil**: árvore `onedir` do PyInstaller compactada.
- **Instalador EXE**: Inno Setup 6 (`packaging/windows/korvetlia.iss`), com arquitetura
  parametrizada (`x64compatible` / `arm64`) — produzem instaladores **da arquitetura do runner**,
  nunca um instalador x64 anunciado como ARM64 nativo.

Smoke: execução headless do binário no próprio runner (`--check`: módulos, SQLite atual,
integridade, recursos) e verificação do banco criado.

Limitações: **sem assinatura Authenticode** por decisão do projeto (SmartScreen pode avisar;
instruções em `docs/INSTALL.md` — nunca é necessário desativar proteções do Windows); MSI/WiX e
MSIX não produzidos (ZIP/EXE são os formatos oficiais); desinstalação padrão do Inno.

## Windows ARM64 — build nativo sem `kivy_deps`

O Kivy upstream não publica wheels `kivy_deps.*` para Windows ARM64, então o workflow
`windows-arm64.yml` constrói toda a cadeia no runner ARM64 nativo (`windows-11-arm`):

1. vcpkg compila SDL2/SDL2_image/SDL2_ttf/SDL2_mixer/GLEW para `arm64-windows`;
2. o sdist do Kivy 2.3.2 é baixado direto do PyPI e compilado com MSVC ARM64
   (`--no-build-isolation`), usando um staging das libs SDL2 (sem `-Wl,-rpath`, inválido no MSVC)
   e `sitecustomize.py` registrando as DLLs via `os.add_dll_directory` (equivalente ao
   `kivy_deps.sdl2`);
3. o aplicativo é verificado com `--check` e as extensões SDL2 (`_window_sdl2`, `_text_sdl2`,
   `_img_sdl2`) precisam carregar;
4. PyInstaller onedir empacota com `--add-binary` das DLLs; o executável é executado com
   `--check` no próprio runner e o SQLite é validado; o ZIP ARM64 só é publicado se tudo passar.

Resultado e run IDs ficam registrados em `docs/PLATFORM_SUPPORT_MATRIX.md`; se qualquer etapa
falhar, nenhum artefato ARM64 é anunciado (honestidade de matriz).
