# Referências de templates (pesquisa open source)

Pesquisa realizada em 2026-12-15 em repositórios públicos, com **verificação do arquivo de
licença bruto** de cada referência antes do registro. Nenhum material de terceiros foi copiado
para o Korvetlia Community: as referências inspiraram **estrutura e organização** (padrões de
planilha/dashboard já presentes ou incorporados como templates próprios, em português, BRL e
identidade esmeralda). Reutilização futura de qualquer arquivo exigirá crédito e texto de licença
conforme a MIT verificada.

| Projeto | Autor/organização | URL | Licença verificada | Ideias/estrutura estudadas | Adaptação no Community |
|---|---|---|---|---|---|
| excel-template | PlanoraNest | https://github.com/planoranest/excel-template | MIT — `LICENSE` raiz, © 2026 PlanoraNest (verificado via raw.githubusercontent.com) | Padrão em 3 partes por template (dados + instruções + sobre), categorias de gestão empresarial (business plan, cash flow, OKRs, sales), compatibilidade LibreOffice declarada | Templates com seções “Como utilizar”, exemplos e checklist; novo `tpl-metas-vendas` (metas no espírito OKR) e organização por categorias |
| financial-dashboard-template | ML-nerd-dev | https://github.com/ML-nerd-dev/financial-dashboard-template | MIT — `LICENSE` raiz, © 2025 ML-nerd-dev (verificado) | KPIs em tempo real, análise previsto × realizado (variance), totais corridos, validações e formatação consistente | `tpl-orcamento-empresarial` (previsto × realizado × desvio), Painel/Relatórios da planilha, saldos corridos com fórmulas |
| Financial-Model-Templates | Trisons Solutions LLC | https://github.com/trisonssolutions/Financial-Model-Templates | MIT — `LICENSE` raiz, © 2025 Trisons Solutions LLC (verificado) | FP&A: orçamento/projeção, disciplina de versionamento e refresh, helpers de conferência | `Modelo_Orcamento` da planilha (projeção mensal com saldo acumulado) e versão/esquema documentados nos templates |
| Personal-Finance-Dashboard | Samrat Thapa | https://github.com/itsmeSamrat/Personal-Finance-Dashboard | MIT — `license.txt`, © 2021 Samrat Thapa (verificado) | Dashboard pessoal simples (resumos por categoria, gráficos) — consultado apenas como referência de simplicidade de leitura | Nenhuma adaptação direta (produto é pessoal; o Community é empresarial) — registrado pela transparência da pesquisa |

## Critérios de exclusão aplicados

- Repositórios **sem arquivo de licença verificável** foram excluídos, mesmo com “MIT” no README.
- Templates pagos/comerciais (ex.: lojas de templates com checkout) foram excluídos.
- Licenças não-MIT (ex.: EPL) foram excluídas para este ciclo.
- Nenhum ativo (fontes/imagens/ícones) de terceiros foi incorporado; fontes/ícones próprios ou de sistema apenas.

## Créditos

As ideias estruturais acima são creditadas aos autores listados, nos termos das respectivas
licenças MIT verificadas. Todo o conteúdo publicado pelo Korvetlia Community (templates, kits,
textos e fórmulas) é original deste projeto e licenciado sob MIT (ver `LICENSE`).

## Segunda pesquisa (2026-12-17)

Busca no GitHub por área com filtro `license:mit`, seguida de verificação da licença pela API
oficial do GitHub (`repos/{owner}/{repo}` → SPDX). Nenhum arquivo, fórmula ou texto foi
copiado: a pesquisa serviu para comparar estrutura, escopo e maturidade.

| Projeto | Área | Licença verificada (API GitHub) | Maturidade observada | Avaliação |
|---|---|---|---|---|
| https://github.com/ammosov/finmodel | modelos financeiros para startups | MIT | sem linguagem principal, último push 2023-07, 28★ | Boa organização de premissas → projeções; pequeno e parado. Referência conceitual. |
| https://github.com/eagleadams86/financial-plan | orçamento pessoal | MIT | HTML, push 2026-12, 1★ | Sucessor de planilha Numbers; útil pela simplicidade de categorias e resumo. Não adotado. |
| https://github.com/paulmooreparks/excelbudget | livro-caixa e orçamento | MIT | sem linguagem principal, push 2023-07 | Registro de conta + orçamento; estrutura datada. Apenas referência histórica. |
| https://github.com/Brun0Hub/Purchase_Order_Generator | ordens de compra | MIT | Python, push 2026-05 | Gera ordem de compra a partir de CSV; ideia alinhada à tela de Compras. Não adotado. |
| https://github.com/yaeby/inventory-management-system | estoque | MIT | Java/JavaFX, push 2025-01, 8★ | CRUD de inventário com padrões de projeto; útil para modelar contagem/ajuste. Já coberto pelo Inventário guiado. |
| https://github.com/ln-dev7/circle | projetos e tarefas | MIT | TypeScript/Next, push 2026-12, 4.8k★ | Interface madura de gestão de projetos; referência de hierarquia visual e estados. |
| https://github.com/ayeshamumtaz1057/AI-Business-analytics-studio | dashboards/indicadores | MIT | Python/Streamlit, push 2026-12, 20★ | Fluxo upload → análise → KPIs; referência para relatórios, sem dependência adotada. |
| https://github.com/Osisehh/Fleet-Management-Dashboard | dashboard executivo (Excel) | MIT | VBA, push 2025-07, 5★ | Painel em Excel com segmentações; inspiração visual para o Painel da planilha. Sem código incorporado. |
| https://github.com/lroy-stack/admin-os | gestão de pequenos negócios | MIT | TypeScript, push 2026-11, 40★ | Dashboard multilíngue para pequenos negócios; bom exemplo de visão geral operacional. |

Critérios aplicados nesta segunda pesquisa: licença MIT comprovada pela API, relevância funcional,
maturidade mínima (uso real ou estrutura clara) e ausência de dependência obrigatória de serviços
externos. Repositórios marcados como MIT apenas no README, sem arquivo de licença, foram descartados.

## Terceira pesquisa (2026-12-18) — benchmarking MIT para a v0.6.0

Busca no GitHub com filtro `license:mit` e verificação da licença pela API oficial
(`GET /repos/{owner}/{repo}` → `license.spdx_id`) na data. Repositórios com licença não-MIT ou
`NOASSERTION` foram excluídos (ex.: InvoicePlane aparece como `NOASSERTION` e não foi usado).
**Nenhum arquivo, texto, fórmula ou código foi copiado**: a análise serviu para comparar
organização, profundidade e recursos, e as melhorias são implementações originais em pt-BR.

| Projeto | URL | Licença (API) | Estrelas | O que foi analisado | Melhoria adotada (original) |
|---|---|---|---|---|---|
| actualbudget/actual | https://github.com/actualbudget/actual | MIT | 30,9k | App financeiro local-first: conciliação, regras de categorização, importação, relatórios, UX de contas | Confirmação de que conciliação/estorno/parciais (já existentes) são o padrão; nenhuma dependência nova |
| kanboard/kanboard | https://github.com/kanboard/kanboard | MIT | 10,0k | Organização de projetos/tarefas, filtros e navegação | Revisão dos fluxos de Projetos/Tarefas (já cobertos por testes de UI) |
| KivyMD/KivyMD | https://github.com/KivyMD/KivyMD | MIT | 2,5k | Componentes Material para Kivy (cards, diálogos, chips) | Avaliado e **não adotado**: manteria a dependência extra (regra do projeto de instalação mínima); componentes responsivos próprios seguem |
| markdown-it/markdown-it-py | https://github.com/executablebooks/markdown-it-py | MIT | 1,4k | Semântica CommonMark de tabelas (pipes escapados, alinhamento) | Parser de tabela do preview agora respeita `\\|` escapado e separadores com espaços |
| BookStackApp/BookStack | https://github.com/BookStackApp/BookStack | MIT | 19,2k | Organização de documentação: hierarquia, índices, descoberta | `libraries/README.md` com índice, licença, organização e guia de contribuição |
| copier-org/copier | https://github.com/copier-org/copier | MIT | 3,8k | Templates como projetos versionados com metadados e validação | Metadados do catálogo já validados por teste (id, nome, tags, licença, público) |
| embeddedartistry/templates | https://github.com/embeddedartistry/templates | MIT | 427 | Templates de documentos open source (README, CONTRIBUTING, SECURITY) | Estrutura de seções do README das bibliotecas |
| sparksuite/simple-html-invoice-template | https://github.com/sparksuite/simple-html-invoice-template | MIT | 1,7k | Campos de fatura: número, datas, emitente/cliente, itens qtd × unitário, subtotal/impostos/total | `tpl-proposta-comercial` e `tpl-ordem-compra` ganharam tabelas de itens com totais e condições (texto próprio) |
| silverbulletmd/silverbullet | https://github.com/silverbulletmd/silverbullet | MIT | 6,8k | Base de conhecimento em Markdown: navegação, edição, links | Editor de cópias segue Markdown puro; exportação em lote (.md) corrigida |
| memos-app/memos (via PyPI/GitHub) | https://github.com/usememos/memos | MIT | — | Notas Markdown minimalistas | Nada adotado (escopo diferente) |

Critérios de exclusão: licença ausente/`NOASSERTION`, licenças não-MIT, projetos arquivados sem
conteúdo verificável e materiais pagos. Nenhuma atribuição de terceiros é necessária para o
conteúdo do Community porque nada foi incorporado; os links acima são registros de pesquisa.
