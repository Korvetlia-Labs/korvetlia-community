# Checklist de lançamento — v0.7.0

## Código e qualidade
- [x] Versão 0.7.0 em `pyproject.toml`, `api/app.py`, `buildozer.spec` (versionCode 700), `CHANGELOG.md`
- [x] Esquema SQLite 10 com migrações 1→10 testadas preservando dados
- [x] `pytest -q`: 265 passed
- [x] `ruff check .` / `ruff format --check .` limpos
- [x] `mypy core app api --ignore-missing-imports` sem erros
- [x] `bandit -r core api app` sem achados
- [x] `pip-audit --skip-editable` sem vulnerabilidades conhecidas
- [x] `python -m app.main --check`: `CHECK OK schema=10 integrity=ok`
- [x] UI funcional (display real): 101 ok / 0 falhas
- [x] Auditoria de layout: 0 problemas; auditoria de popups: 0 problemas
- [x] Capturas reais de todas as telas em `docs/screenshots/`
- [x] CI remoto `51597387675` (push main): lint/format/mypy/bandit/pytest Xvfb/planilha/pip-audit **success**

## Builds remotos (GitHub Actions)
- [x] Packaging Linux `51597404346`: x86_64 + ARM64 (AppImage/DEB/RPM/TAR.GZ + onefile ARM64) **success**
- [x] Packaging Windows `51597409261`: x64 ZIP + instalador EXE **success**
- [x] Windows ARM64 `51597418333`: ZIP nativo ARM64 **success**
- [x] Packaging macOS `51597413759`: arm64, x86_64 e Universal2 (DMG/PKG/ZIP) **success**
- [x] Android `51597422853`: APK release + AAB assinados e emulador API 33 **success**
- [x] iOS `51597427474`: IPA ARM64 não assinado gerado e validado estruturalmente (Mach-O arm64, sem _CodeSignature) **success**

## Artefatos e validação
- [x] Wheel/sdist 0.7.0 gerados por `python -m build`
- [x] Executável Linux x86_64 onefile local validado (`--check` schema 10)
- [x] TAR.GZ Linux x86_64 extraído e validado (`--check` schema 10)
- [x] AppImage Linux x86_64 validado (`--appimage-extract-and-run -- --check`)
- [x] Migração de banco v9 → v10 validada com binário empacotado (dados preservados, integridade ok)
- [x] Backup/restauração validados sobre banco do artefato
- [x] Arquiteturas verificadas: ELF x86-64, ELF aarch64, PE x86-64, PE ARM64, Mach-O arm64/x86_64/universal2
- [x] Planilhas ODS/XLSX regeneradas; SBOM CycloneDX gerado
- [x] Android APK/AAB anexados e validados (zip íntegro, libs arm64-v8a, emulador/logcat)
- [x] iOS IPA anexado e validado estruturalmente
- [x] `SHA256SUMS.txt` final gerado e verificado (30 artefatos; `sha256sum -c` OK)

## Release e site
- [x] Tag `v0.7.0` criada e enviada em `cfc6203` (tags anteriores preservadas; sem force push)
- [x] Release publicada com 31 arquivos (30 artefatos + SHA256SUMS.txt): https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.7.0
- [x] `verify-release.yml` executado com sucesso (run 51602920323: assets baixados e checksums/cobertura conferidos)
- [x] Website atualizado (`releases.js` v0.7.0), build Astro OK, deploy GitHub Pages `51603094778` success e 32 links de download verificados (todos 200/302); página pública 200 com v0.7.0
