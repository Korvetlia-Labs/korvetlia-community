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

## Em seguida

- [x] Captura de tela real do painel (README/site) via SDL offscreen + Mesa; demais telas podem ser recapturadas em sessão gráfica interativa
- [ ] Aplicar os arquivos oficiais de marca em `assets/brand/original/` e gerar otimizados/ícones
- [ ] Builds de distribuição validados em CI: Linux (AppImage/DEB), Windows (instalador), macOS (DMG)
  - Evidência local (2026-12-15): executável PyInstaller **onefile Linux x86_64** construído e
    submetido a smoke test headless (app abre, loop principal roda, banco criado com integridade ok).
    AppImage/DEB e builds Windows/macOS seguem pendentes de validação em CI por plataforma.
- [ ] Importação ODS/XLSX de planilhas (hoje: CSV/JSON diretos; planilha é o formato de uso autônomo)

## Extensões futuras (sem promessa de prazo)

- [ ] Mobile Android (Armazenamento local via Kivy/Buildozer) e iOS/IPA com cadeia oficial completa
- [ ] Connector Hub: integrações apenas com APIs oficiais, testes e documentação (nenhuma anunciada antes disso)
- [ ] Locales `en-US` e `es-419` completos (arquitetura já usa identificadores BCP 47; interface atual em pt-BR)
- [ ] Relatórios em PDF e exportações adicionais (OFX/XML quando aplicável, com testes)
