# Roadmap — Korvetlia Community

> Princípio: nada é marcado como concluído sem build/teste real na plataforma correspondente.
> Status abaixo refletem a evidência disponível; detalhes por release ficam no CHANGELOG.

## Agora (núcleo)

- [x] Fundação: arquitetura em camadas, SQLite com migrações, esquema canônico
- [x] CRM + pipeline, catálogo/estoque, vendas/compras integradas
- [x] Financeiro completo (parciais, transferências neutras, estornos, projeção)
- [x] Calculadoras com Decimal + testes
- [x] Dashboard/relatórios sobre dados reais, bibliotecas de templates e kits (originais, MIT)
- [x] Planilha ODS/XLSX independente (recalculada no LibreOffice em teste)
- [x] Importação/exportação/backup validados; API local opcional; CI com Actions por SHA

## Continuidade (pós-auditoria)

- [x] Projetos dedicados com tarefas e progresso; comissão por vendedor em vendas
- [x] Inventário guiado (contagem física com ajustes auditáveis)
- [x] Encargos de atraso postáveis (idempotentes por dia) além do cálculo informativo
- [x] Importação direta de ODS/XLSX (abas da nossa planilha), OFX (extrato) e XML de registros
- [x] Tela de Extrato com conciliação; navegação localizada (pt-BR/en-US/es-419) com preferência persistida

## Em seguida

- [x] Captura de tela real do painel (README/site) via SDL offscreen + Mesa; demais telas podem ser recapturadas em sessão gráfica interativa
- [ ] Aplicar os arquivos oficiais de marca em `assets/brand/original/` e gerar otimizados/ícones
- [ ] Builds de distribuição validados em CI: Linux (AppImage/DEB), Windows (instalador), macOS (DMG)
  - Evidência local (2026-12-15): executável PyInstaller **onefile Linux x86_64** construído e
    submetido a smoke test headless (app abre, loop principal roda, banco criado com integridade ok).
    AppImage/DEB e builds Windows/macOS seguem pendentes de validação em CI por plataforma.

## Extensões futuras (sem promessa de prazo)

- [ ] Mobile Android (Armazenamento local via Kivy/Buildozer) e iOS/IPA com cadeia oficial completa
- [ ] Connector Hub: integrações apenas com APIs oficiais, testes e documentação (nenhuma anunciada antes disso)
- [ ] Locales `en-US`/`es-419` completos na interface inteira (navegação já localizada; textos de telas seguem majoritariamente pt-BR)
- [ ] Relatórios em PDF (exportações CSV/JSON/ODS/XLSX e importação OFX/XML já implementadas e testadas)
