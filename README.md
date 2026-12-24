# Korvetlia Community

<p align="center">
  <img src="assets/brand/optimized/logo-com-tipografia.png" alt="Korvetlia Community — logotipo oficial verde esmeralda metálico" width="360">
</p>

<p align="center">
  <strong>Gestão empresarial livre, gratuita e offline-first — CRM, ERP, financeiro, calculadoras, templates, kits e planilha.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licença MIT" src="https://img.shields.io/badge/Licença-MIT-008F65"></a>
  <a href="https://github.com/Korvetlia-Labs/korvetlia-community/actions"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Korvetlia-Labs/korvetlia-community/ci.yml?label=CI"></a>
</p>

> **Crescimento, colaboração, confiança e desenvolvimento coletivo.**
>
> Plataforma completa de gestão para MEIs, autônomos, prestadores de serviços, lojas,
> agências, consultores, comércio eletrônico e pequenas empresas — **sem conta, sem servidor,
> sem telemetria, sem assinatura e sem limitação artificial**. Código sob **MIT**: use,
> inclusive comercialmente, modifique e redistribua.

## O que o software faz (funciona de verdade)

| Módulo | Capacidades |
|---|---|
| **CRM** | Clientes, fornecedores, leads, empresas e pessoas; contatos, origem, etiquetas; **pipeline configurável por empresa** com probabilidades, responsáveis, motivos de perda, histórico e previsão ponderada; atividades/compromissos com prioridade e lembretes; timeline completa de relacionamento; **tabelas de preço e propostas versionadas com PDF e conversão em venda** |
| **ERP / comercial** | Produtos e serviços com SKU, custo e preço; orçamentos, pedidos, ordens de serviço e vendas com **conversão única, comissão por vendedor e metas mensais**; **compras avançadas: requisição, cotações por fornecedor, comparação, aprovação, pedido, recebimento parcial/total e custo médio**; histórico compartilhado |
| **Estoque** | Entradas, saídas e ajustes auditáveis por produto; **lotes com validade/localização, estoque mínimo/máximo, código de barras, alerta de vencimento e valorização gerencial**; **múltiplos depósitos com saldo por local, transferências internas neutras e custo médio ponderado**; baixa automática ao confirmar venda, entrada ao confirmar compra |
| **Financeiro** | Contas a pagar/receber, baixas parciais, parcelamentos, transferências entre contas (nunca receita/despesa), estornos que preservam o histórico, cancelamento com regra, **baixas com desconto/juros/multa (principal separado do caixa)**, **rateios por centro de custo**, fluxo de caixa realizado e projetado, projeção por vencimento, inadimplência, **DRE gerencial por competência e por centro de custo**, checklist e fechamento/reabertura de período |
| **Calculadoras** | Margem **≠** markup, preço por margem/markup, desconto, acréscimo, comissão, juros simples/compostos, ponto de equilíbrio e financiamento (Price) — sempre com `Decimal`; lucro e projeção de caixa no Painel e na planilha |
| **Painel e relatórios** | Saldos, aberto a receber/pagar, vencidos, recebido/pago no mês, fluxo mensal, vendas por cliente, despesas por categoria, melhores produtos, **DRE por competência, metas, pipeline ponderado, valor do estoque** — tudo de dados reais |
| **Biblioteca de templates** | Modelos originais utilizáveis (fluxo de caixa, DRE, inventário, propostas, conciliação…) com pesquisa por conteúdo (sem acento), filtros, favoritos, pré-visualização renderizada e **cópias editáveis** (“Meus templates”: usar, duplicar, editar, excluir, exportar) |
| **Biblioteca de kits** | Kits operacionais originais por segmento (MEI, loja, oficina, agência, alimentação, locações, representante…) com rotina, checklist e referências cruzadas |
| **Planilha independente** | ODS (principal, LibreOffice Calc) + XLSX, sem macros: Painel, Cadastros, CRM, Vendas, Compras, Estoque, Financeiro, Contas, Fluxo de Caixa e Calculadoras com fórmulas auditáveis |
| **Documentos** | Anexos locais por cliente/contrato/venda/compra/projeto/produto, com SHA-256, limite de 25 MB, exportação segura sem sobrescrita e exclusão auditada |
| **Administração** | Empresas, filiais, departamentos, unidades organizacionais, centros de custo e configurações por empresa; usuários locais com senha em PBKDF2, perfis/permissões por módulo/operação, bloqueio por tentativas, sessões locais, troca de empresa ativa e auditoria com ator e hash encadeado (somente inserção) |
| **Dados** | SQLite local com migrações (esquema 6), backup/restauração validados (ZIP + SHA-256), importação CSV/JSON/ODS/XLSX/XML/OFX com pré-visualização e duplicidades, **exportação universal (ODS, XLSX, CSV, PDF, Markdown, JSON)** com proteção anti-injeção |

![Painel geral do Korvetlia Community](docs/screenshots/dashboard.png)

*Captura real do aplicativo (tema claro esmeralda) com dados mínimos inseridos em banco temporário de demonstração: cliente, serviço vendido e conta a receber de R$ 150,00 refletidos no painel e na projeção.*

## Comece em minutos

### Opção A — planilha (sem instalar nada)

Baixe `spreadsheet/ods/korvetlia-community.ods` (ou gere com o script abaixo), abra no
**LibreOffice Calc**, comece pela aba `Configuracoes` e lance suas movimentações em
`Fluxo_Caixa`. O `Painel` calcula sozinho. Sem macros, sem servidor.

### Opção B — aplicativo (Python 3.11+)

```bash
git clone https://github.com/Korvetlia-Labs/korvetlia-community.git
cd korvetlia-community
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install .
python -m app.main               # ou: korvetlia-community
python -m app.main --check       # autoverificação sem janela (bundle, SQLite, recursos)
```

O banco SQLite é criado automaticamente em `~/.local/share/korvetlia-community/` (Linux),
`%APPDATA%\korvetlia-community\` (Windows) ou `~/Library/Application Support/korvetlia-community/`
(macOS) — ou no caminho de `KORVETLIA_DB`. A instalação via `pip` já inclui marca, bibliotecas
de templates/kits e esquema; funciona **100% offline**.

### Para desenvolvedores

```bash
pip install ".[dev,api]"
ruff check .                                  # lint
pytest                                        # testes (domínio, financeiro, planilha*, API)
python scripts/generate_spreadsheet.py        # regenera ODS/XLSX
uvicorn api.app:app --host 127.0.0.1 --port 8765   # API local opcional (não obrigatória)
# opcional: KORVETLIA_API_TOKEN=... exige o cabeçalho X-Korvetlia-Token em cada requisição
```

\* O teste de recálculo da planilha usa o LibreOffice quando instalado; sem ele, apenas esse teste é pulado.

## Arquitetura em 30 segundos

```
app/            Interface Kivy (sem regra de negócio)
core/
  domain/       Dinheiro (centavos inteiros + Decimal) e quantidades
  services/     CRM · Catálogo/estoque/lotes · Vendas/compras/metas · Financeiro/DRE
                Dashboard · Documentos · Biblioteca · Importação/exportação/backup
                Auth/sessões/permissões · Organization · Audit
  calculations/ Fórmulas centralizadas (app e planilha usam as mesmas regras)
  repositories/ SQLite: migrações versionadas, integridade, backup
schema/         Esquema canônico único (JSON + SQL) usado por app e planilha
spreadsheet/    Gerador da planilha ODS/XLSX independente
libraries/      Templates e kits originais (MIT)
api/            API REST local opcional (127.0.0.1), OpenAPI em /docs
tests/          Domínio, persistência, importação, planilha, API e segurança
```

## Privacidade, por padrão

Sem telemetria, sem rastreadores, sem publicidade, sem autenticação remota e sem
comunicação externa obrigatória. Seus dados ficam no seu computador; backups são
arquivos que você controla. Detalhes em [`docs/SECURITY_PRIVACY.md`](docs/SECURITY_PRIVACY.md)
e [`SECURITY.md`](SECURITY.md).

## Documentação

- [Instalação por sistema](docs/INSTALL.md) · [Guia do usuário](docs/USER_GUIDE.md) · [Arquitetura](docs/ARCHITECTURE.md) · [Modelo de dados](docs/DATA_MODEL.md)
- [Auditoria integral v0.5.0](docs/AUDIT_v0.5.0.md) · [Auditoria v0.7.0 e roadmap](docs/AUDIT_v0.7.0.md) · [Matriz de plataformas](docs/PLATFORM_SUPPORT_MATRIX.md)
- [Progresso do desenvolvimento](docs/DEVELOPMENT_PROGRESS.md) · [Paridade com o Suite](docs/SUITE_PARITY.md) · [Sprint 2 — administração e permissões](docs/SPRINT2_ADMIN.md) · [Sprint 3 — compras e depósitos](docs/SPRINT3_PURCHASING.md) · [Sprint 4 — CRM comercial](docs/SPRINT4_CRM.md) · [Sprint 5 — financeiro avançado](docs/SPRINT5_FINANCE.md) · [Sprint 6 — design](docs/SPRINT6_DESIGN.md) · [Sprint 7 — prontidão](docs/SPRINT7_RELEASE_READINESS.md)
- [Segurança e privacidade](docs/SECURITY_PRIVACY.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md)

## Contribua

Leia [`CONTRIBUTING.md`](CONTRIBUTING.md) e [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
Contribuições são bem-vindas sob a MIT, sem cessão de direitos ou burocracia desnecessária.

## Licença

MIT — veja [`LICENSE`](LICENSE). Regime atual, separação do Korvetlia Suite e decisões
comerciais ainda não definidas em [`docs/LICENSING.md`](docs/LICENSING.md). Dependências de
terceiros em [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

---

**Korvetlia Community** — software livre da família Korvetlia, independente do Korvetlia Suite (proprietário),
com código, repositório, identidade e governança próprios.

---

### ☕ Apoie meus projetos

Gostou do meu trabalho? Sua contribuição ajuda a manter e desenvolver softwares, aplicativos, ferramentas digitais e projetos open source.

<a href="https://www.buymeacoffee.com/jonathandebrito" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" style="height: 60px !important;width: 217px !important;" ></a>

<a href="https://botapix.com/s/jonathandebrito" target="_blank"><img src="./assets/support/pix.png" alt="Apoie com um Pix" style="height: 60px !important; width: 217px !important;" ></a>
