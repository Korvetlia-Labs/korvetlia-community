# Registro de progresso do desenvolvimento

Atualizado em: **2026-12-24** (branch `main`; v0.7.0 publicada; v0.8.0 em desenvolvimento).
Este arquivo é o ponto de retomada: leia-o antes de continuar.

## Estado dos repositórios

- `korvetlia-community`: `main` sincronizado com `origin` no commit `189b238`; tag `v0.7.0`
  em `cfc6203`; release https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.7.0
  publicada com 30 artefatos + `SHA256SUMS.txt` e `verify-release.yml` aprovado.
- `korvetlia-community-website`: `main` em `171b35f`, sincronizado com `origin`; publicado em
  https://korvetlia-labs.github.io/korvetlia-community-website/ com downloads v0.7.0.
- Alterações da v0.8.0 commitadas e enviadas: software `08583e4` e website `1e47768` (branch `main`).
- Identidade Git local: `Jonathan de Brito <258506052+JonaDeBritoLabs@users.noreply.github.com>`.

## Concluído

### v0.7.0 — publicada e validada
- Sprints 1–7 concluídos: schema 10, administração/RBAC, compras/depósitos, CRM comercial,
  financeiro avançado, design system global e telas; 265 testes locais; builds Linux
  x86_64/ARM64, Windows x64/ARM64, macOS, Android (APK/AAB assinados + emulador) e iOS (IPA
  não assinado); 31 arquivos na release; website com 32 links de download verificados.

### v0.8.0 — ciclo atual (em desenvolvimento)
- **Reconciliação (Etapa A):** confirmada v0.7.0 publicada, árvores limpas, runs da tag
  registrados. Workflows redundantes da tag podem existir apenas no Actions.
- **Migração 11 (aditiva):** `schema/migrations/011_enterprise_expansion.sql` — campos
  personalizados, chamados/interações, regras/execuções de automação, notificações,
  orçamentos financeiros e permissões `support:*`, `automation:*`, `customfields:*`.
  `SCHEMA_VERSION=11`; `core/embedded_data.py` regenerado. Teste de migração 10→11 preservando
  dados.
- **Serviços:** `CustomFieldService`, `SupportService`, `AutomationService` (regras, execução
  com deduplicação e isolamento de falhas, notificações, agenda integrada) e extensões em
  `FinanceService` (`set_budget`, `list_budgets`, `delete_budget`, `budget_vs_actual`).
- **API local:** endpoints para campos personalizados, atendimento, automações, notificações,
  agenda e orçamentos; versão 0.8.0; regras permanecem nos serviços.
- **Interface:** nova tela `SupportAutomationScreen` (id `support`) em Relacionamento com
  chamados, automações, notificações, agenda e orçamento; logo oficial com tipografia
  (`BrandLogo`) no login, barra lateral e rodapé.
- **Exportação:** datasets `support_tickets`, `custom_fields`, `notifications`,
  `automation_runs`, `financial_budgets`.
- **Marca/identidade:** removidas referências promocionais a produto proprietário de README,
  NOTICE, LICENSING, CHANGELOG, auditorias, sprints, website (FAQ, documentação, releases);
  matriz autônoma de capacidades em `docs/CAPABILITY_MATRIX.md`.
- **Versão:** `pyproject.toml`, `buildozer.spec` (`android.numeric_version=800`), API e
  `core/__init__.py` em 0.8.0.
- **Testes:** `tests/test_v080_expansion.py` (7 testes) cobrindo migração, campos, chamados,
  automações/agenda, orçamento, API e logo. `scripts/ui_functional_check.py` estendido com o
  fluxo da nova tela; capturas reais atualizadas (26 telas incluindo `support.png`).
- **Docs:** `CHANGELOG.md`, `ROADMAP.md`, `ARCHITECTURE.md`, `DATA_MODEL.md`, `API.md`,
  `USER_GUIDE.md`, `CAPABILITY_MATRIX.md`, `RELEASE_NOTES_v0.8.0.md`,
  `RELEASE_CHECKLIST_v0.8.0.md`.

## Validações executadas neste ciclo

- `pytest -q`: **272 testes passando**.
- `ruff check .` / `ruff format --check .`: limpos.
- `python -m app.main --check`: `CHECK OK app=korvetlia-community schema=11 integrity=ok icon=True`.
- `scripts/ui_functional_check.py`: **109 verificações ok / 0 falhas** (inclui atendimento, automação, orçamento e agenda).
- `scripts/ui_layout_audit.py` e `scripts/ui_popup_audit.py`: 0 problemas.
- mypy: sem erros em 61 arquivos; Bandit: 0 achados (0 High/Medium/Low); pip-audit: sem vulnerabilidades conhecidas.
- Ruff check e format: limpos (191 arquivos formatados).
- Website: `npm run build` concluiu 6 páginas Astro; deploy GitHub Pages e CI do software aprovados
  (runs `51613672560` e `51613676672`, ambos `success`).
- Capturas reais regeneradas em `docs/screenshots/` e `support.png` copiado para o website.

## Próximas tarefas (retomada)

1. Rodar validação completa final (pytest, ruff, mypy, bandit, pip-audit, check) e revisar
   `git diff`; atualizar contagem final de testes/verificações de UI.
2. Atualizar website (documentação, funcionalidades, capturas, FAQ) mantendo downloads em
   v0.7.0 até existirem artefatos v0.8.0 validados; validar `npm run build`.
3. Commits temáticos nos dois repositórios independentes e push para `origin/main`.
4. Disparar workflows de build v0.8.0, acompanhar até conclusão, validar artefatos/checksums/
   SBOM e só então criar tag/release v0.8.0 e atualizar website/downloads.
5. Após release: verificar links públicos, deploy GitHub Pages e registrar evidências.

## Bloqueios / limitações

- Builds multiplataforma dependem de runners GitHub Actions; certificados iOS e validação em
  dispositivos físicos continuam pendentes de credenciais/hardware.
- Apenas Python 3.14.4 local disponível (projeto declara `>=3.11`); 3.11–3.13 via CI.
- Avisos de terceiros/licenças preservados em `THIRD_PARTY_NOTICES.md` e `LICENSE`.
