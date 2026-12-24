# Auditoria visual — v0.7.0 (2026-12-24)

## Evidências executadas
- `scripts/ui_layout_audit.py` (todas as telas, tamanhos 1280x800 até 640x480): **0 problemas**.
- `scripts/ui_popup_audit.py` (popups de biblioteca/exportação/navegação, 360x640 até 1920x1080): **0 problemas**.
- `scripts/ui_functional_check.py` (fluxos reais): **101 verificações ok / 0 falhas**.
- `tests/test_design_system_sprint6.py`: contraste WCAG AA dos temas claro/escuro e uso dos
  componentes do design system.
- `tests/test_ui_sprint23_integration.py`: fluxos headless de Login/Troca de senha,
  Depósitos, Compras avançadas, Comercial e Financeiro avançado.

## Capturas reais
Todas as telas de navegação foram capturadas do aplicativo em execução real (1280x800, banco
temporário com dados de demonstração) por `scripts/capture_screenshots.py` em
`docs/screenshots/`: dashboard, crm, opportunities, commercial, activities, contracts,
projects, products, sales, purchases, purchasing, inventory, warehouses, finance, accounts,
statement, finance_adv, reports, calculators, templates, kits, documents, admin, export,
settings. O site usa capturas reais em `public/screenshots/`.

## Correções aplicadas
- Cabeçalho consistente com divisória em todas as telas (`BaseScreen`).
- Botões/inputs/selectores com altura mínima, padding e cores de foco/contraste do tema.
- Gráfico de fluxo usando cores semânticas do tema.
- Texto do painel de estoque baixo alinhado ao teste funcional (`estoque baixo: N`).
- Novas telas usando `Card`, `SectionHeader`, `FieldRow`, `ButtonRow`, `message_label`.

## Pendências de acabamento
- Revisão manual de ícones/estados de foco e eventuais ajustes finos de espaçamento em telas
  antigas; capturas adicionais em tema escuro/mobile podem ser geradas com o mesmo script.
