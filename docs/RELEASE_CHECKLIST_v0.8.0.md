# Checklist de release — v0.8.0

## Qualidade local (concluído no ciclo atual, revalidar antes da tag)

- [x] Testes automatizados (`pytest -q`)
- [x] Ruff check + format
- [x] mypy `core app api --ignore-missing-imports`
- [x] Bandit `core api app`
- [x] pip-audit `--skip-editable`
- [x] `python -m app.main --check` com schema 11 e integridade ok
- [x] `scripts/ui_functional_check.py` com 0 falhas (inclui nova tela)
- [x] `scripts/ui_layout_audit.py` e `scripts/ui_popup_audit.py` com 0 problemas
- [x] Capturas reais atualizadas em `docs/screenshots/` e `public/screenshots/`
- [x] Teste de migração v10 → v11 preservando dados

## Documentação

- [x] `CHANGELOG.md`, `docs/ROADMAP.md`, `docs/CAPABILITY_MATRIX.md`, `docs/ARCHITECTURE.md`,
      `docs/DATA_MODEL.md`, `docs/API.md`, `docs/USER_GUIDE.md`, `docs/DEVELOPMENT_PROGRESS.md`
- [x] Remoção de referências promocionais a produto proprietário em docs e website
- [x] Website com v0.8.0, downloads reais, notas e 31 links verificados (deploy `51643283314`)

## Builds e distribuição (pendente)

- [x] Versão 0.8.0 em `pyproject.toml`, `buildozer.spec`, API, pacote e Info.plist Apple
- [x] Workflows: CI, Release, Linux x86_64/ARM64, Windows x64/ARM64, macOS (3 alvos), Android e iOS
- [x] Todos os workflows acompanhados até conclusão (com falhas de fila/Info.plist corrigidas e registradas)
- [x] Artefatos, checksums SHA-256 (30 entradas) e SBOM CycloneDX 0.8.0 validados localmente e no Verify release `51642721731`
- [x] Tag anotada `v0.8.0` (commit `0da9be4`) e release publicada com 31 assets: https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.8.0
- [x] Website atualizado (`96e0f4e`), deploy `51643283314` success, 31 links de download e páginas públicas OK
- [x] Verificação final de referências e documentação; `DEVELOPMENT_PROGRESS.md` e matriz atualizados
