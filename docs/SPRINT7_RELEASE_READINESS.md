# Sprint 7 — Website, distribuição e prontidão para release (2026-12-24)

## Website
- Site Astro atualizado com funcionalidades reais dos Sprints 1–5 (administração/RBAC,
  depósitos/compras avançadas, CRM comercial/propostas, financeiro avançado) e links para
  auditorias, progresso, paridade e documentos de sprint.
- Downloads continuam apontando **somente** para a release estável publicada `v0.6.0`; a
  versão `0.7.0` está em desenvolvimento e não foi publicada.
- `npm run build` validado localmente (6 páginas) com Node v22.11.0 em `/tmp/opencode`.

## CI/CD e empacotamento
- `.github/workflows/ci.yml` agora executa também `ruff format --check`, `mypy` e `bandit`
  além de `ruff check`, `pytest`, geração de planilha e `pip-audit`.
- Build local validado: wheel `korvetlia_community-0.7.0-py3-none-any.whl` e instalação
  isolada com `python -m app.main --check` (esquema 10, integridade ok).
- Workflows de empacotamento multiplataforma existentes foram preservados; não foram
  executados builds Windows/macOS/Android/iOS nesta sessão (sem runners/credenciais locais).

## Plataformas — evidência real nesta sessão
| Alvo | Evidência |
|---|---|
| Linux x86_64 (código/wheel) | pytest (265), app --check, wheel local + check isolado, site build, UI funcional (101 ok/0 falhas) |
| Linux ARM64, Windows x64/ARM64, macOS ARM64/Intel, Android, iOS | **não validados nesta sessão**; dependem de CI/runners, toolchains e certificados (iOS) |

## Decisão de release
**Não publicar release 0.7.0 ainda.** Motivos objetivos: builds multiplataforma não foram
executados/validados nesta sessão; Sprint 6 tem pendência de auditoria visual em display
real; Suite sem acesso para paridade. A base está pronta para CI/empacotamento quando os
runners forem acionados e os critérios forem confirmados.
