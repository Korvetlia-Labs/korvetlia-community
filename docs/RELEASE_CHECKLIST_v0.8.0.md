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
- [ ] Website com seção v0.8.0, downloads reais e notas (somente após artefatos validados)

## Builds e distribuição (pendente)

- [ ] Versão 0.8.0 em `pyproject.toml`, `buildozer.spec`, API e pacote
- [ ] Workflows: CI, Linux x86_64/ARM64, Windows x64/ARM64, macOS, Android, iOS
- [ ] Acompanhar todos os workflows até conclusão
- [ ] Validar artefatos, checksums SHA-256 e SBOM
- [ ] Publicar tag `v0.8.0` e release no GitHub
- [ ] Atualizar website, validar links e acompanhar deploy do GitHub Pages
- [ ] Verificação final de referências e documentação
