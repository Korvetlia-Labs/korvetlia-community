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
