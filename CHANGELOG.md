# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Este projeto usa versionamento semântico; releases públicas somente em tags `vX.Y.Z` do proprietário.

## [0.1.0] - 2026-12-15

Primeira release pública.

## [0.2.0] - 2026-12-15

Identidade visual oficial incorporada (logos esmeralda no app, site e ícones) e distribuição multiplataforma em andamento (ver docs/PLATFORM_SUPPORT_MATRIX.md).

## [Não publicado]

### Adicionado
- Fundação completa do Korvetlia Community (MIT): arquitetura em camadas (Kivy + serviços de domínio + SQLite).
- CRM (partes, contatos, pipeline), catálogo com estoque auditável, vendas/orçamentos/OS e compras integrados.
- Financeiro: contas a pagar/receber, baixas parciais, parcelamentos, transferências neutras, estornos com histórico, cancelamento com regra, projeção de caixa e dashboard sobre dados reais.
- Calculadoras profissionais com `Decimal` (margem × markup, preços, juros, financiamento Price, ponto de equilíbrio, comissões).
- Bibliotecas originais de templates e kits operacionais com pesquisa, filtros e favoritos.
- Planilha independente ODS/XLSX (sem macros) fiel ao esquema canônico, validada por recálculo no LibreOffice.
- Importação CSV/JSON com pré-visualização e duplicidades; exportação com proteção anti-injeção; backup ZIP com SHA-256 e restauração validada.
- API REST local opcional (`127.0.0.1`) com OpenAPI; CI/release no GitHub Actions com Actions fixadas por SHA.
- Documentação completa: guia do usuário, arquitetura, modelo de dados, segurança/privacidade, auditoria da Fase 0.

### Pendente (não publicado como concluído)
- Arquivos oficiais de marca em `assets/brand/original/` (aguardando colocação pelo proprietário) e derivados otimizados.
- Builds de distribuição por plataforma validados em CI (Linux/Windows/macOS) e mobile — nenhum é declarado suportado sem evidência.
