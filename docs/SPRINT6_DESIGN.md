# Sprint 6 — Redesign e design system (2026-12-24)

> Estado: **evolução global aplicada**; `scripts/ui_functional_check.py` executado em display
> real com **101 verificações ok / 0 falhas**; revisão visual fina e capturas atualizadas
> permanecem como acabamento.

## Entregue
- Tokens em `app/theme.py`: espaçamento (`SPACE`), tipografia (`TYPE`), raios (`RADIUS`),
  cores semânticas claro/escuro (`success/warning/danger/info/focus/overlay`), paleta de
  gráficos (`CHART`). Contraste WCAG AA verificado por teste automatizado.
- Componentes em `app/ui.py`: `Card` com superfície/borda, `SectionHeader`, `KpiCard`,
  `Badge`, `Divider`, `EmptyState`, `MessageLabel`, `ResponsiveButton` (altura mínima 40dp,
  padding consistente, negrito em primário), `ButtonRow` adaptativo, `FieldRow`, `Selector`
  estilizado, `TextInput` com padding/hint/foco, `BodyScroll` alinhado ao topo.
- **BaseScreen** atualizada: todas as telas herdam cabeçalho com título e divisória
  consistente; gráfico de fluxo usa cores semânticas do tema.
- Novas telas (Administração, Depósitos, Compras avançadas, Comercial, Financeiro avançado,
  Relatórios, Documentos, Login/Troca de senha) usam o design system e foram exercitadas em
  testes headless de integração com serviços/persistência.
- Navegação reorganizada em grupos (Visão geral, Relacionamento, Operação, Financeiro,
  Biblioteca, Sistema) com rótulos pt-BR.

## Testes
- `tests/test_design_system_sprint6.py`: escalas de tokens, contraste AA dos temas e uso dos
  componentes nas telas novas/BaseScreen.
- `tests/test_ui_sprint23_integration.py`: fluxos de UI headless (depósitos, compras,
  comercial, financeiro avançado, login/troca de senha).

## Pendências
- Auditoria visual fina (espaçamentos/ícones/estados de foco) e capturas atualizadas do site;
  o teste funcional de interface já foi executado com 0 falhas.
