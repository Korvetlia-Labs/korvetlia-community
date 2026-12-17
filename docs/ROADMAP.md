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
- [x] Tela de Extrato com conciliação; navegação em pt-BR (fase inicial exclusiva)

## Em seguida

- [x] Captura de tela real do painel atualizada (site) a partir da interface redesenhada
- [x] Arquivos oficiais de marca aplicados (`assets/brand/original/` + otimizados/ícones)
- [x] Interface responsiva: shell adaptativo, telas roláveis, auditoria de layout automatizada
- [x] Builds de distribuição validados em CI:
  - Linux x86_64 e ARM64: AppImage, DEB, RPM, TAR.GZ (janela real no Xvfb)
  - Windows x64: ZIP portátil + instalador EXE (smoke do bundle)
  - macOS Apple Silicon e Intel: DMG, PKG, ZIP (smoke do bundle); Universal2 pendente de publicação
- [x] Android: APK release e AAB assinados com keystore próprio, verificados e testados no emulador (APK de produção)
- [ ] iOS: IPA instalável depende de certificados/perfil Apple do proprietário (workflow pronto; alternativas gratuitas documentadas)

## Extensões futuras (sem promessa de prazo)

- [ ] Mobile iOS/IPA com cadeia oficial completa (Android já publicado com APK/AAB assinados)
- [ ] Connector Hub: integrações apenas com APIs oficiais, testes e documentação (nenhuma anunciada antes disso)
- [ ] Outros locales somente se a comunidade solicitar e aprovar (produto inicialmente pt-BR)
- [x] Exportação universal em ODS/XLSX/CSV/PDF/Markdown/JSON e importação OFX/XML/planilhas (implementadas e testadas)
