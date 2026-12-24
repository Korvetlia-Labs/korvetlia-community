# Guia do usuário — Korvetlia Community

## Avisos no terminal (não são falhas)

- `xclip`/`xsel` ausentes: só afetam o cut buffer do X11 (seleção do meio do mouse).
  A área de transferência normal funciona via SDL2; instale `xclip` apenas se quiser esse recurso.
- `/dev/input/event*` sem permissão: o Kivy não consegue ler dispositivos de entrada brutos;
  mouse/teclado continuam funcionando pela janela. Em Linux com udev, adicione o usuário ao
  grupo adequado apenas se precisar de multitoque.
- `Window.minimum_width`/`minimum_height`: já configurados pelo aplicativo (limite de 640×480);
  o aviso não deve mais aparecer.
- Nenhum desses avisos críticos do Kivy impede o funcionamento; erros reais aparecem como
  `Traceback` e são tratados nas telas.

## Primeiros passos

1. Abra o aplicativo (ou a planilha ODS no LibreOffice Calc).
2. Em **CRM**, cadastre seus clientes/fornecedores (nome, tipo, documento, contatos).
3. Em **Produtos**, cadastre produtos (com estoque e **estoque mínimo** opcional; mínimo > 0 gera
   alerta no Painel e na lista de **Inventário**) e serviços (sem estoque).
4. Em **Vendas**, crie o rascunho (venda, orçamento ou ordem de serviço) e **confirme**:
   o estoque baixa e a conta a receber é gerada automaticamente (somente para vendas).
5. Em **Compras**, dê entrada de mercadoria de um fornecedor e confirme: o estoque sobe e a
   conta a pagar é gerada automaticamente.
6. Em **Financeiro**, baixe recebimentos/pagamentos (totais ou parciais) na conta escolhida;
   em **Extrato**, selecione o movimento e use **Estornar movimento** quando necessário. Em
   **Contas**, crie contas e transfira entre elas (transferência não é receita nem despesa) — o
   histórico nunca é apagado.
7. Acompanhe tudo no **Painel**: saldos, vencidos, projeção de caixa, fluxo mensal e contagem de
   produtos em estoque baixo.

## Oportunidades, compras e contas

- **Oportunidades**: crie a oportunidade (cliente, título, valor, etapa) e mova entre
  `qualification → proposal → negotiation → won/lost`; o resumo mostra valor em aberto, ganhas,
  perdidas e taxa de ganho.
- **Compras**: escolha fornecedor e produto, quantidade e custo unitário; selecione a compra na
  lista e confirme para dar entrada no estoque e gerar a conta a pagar.
- **Contas**: crie contas (banco, caixa, cartão…), veja o saldo de cada uma e o total, e faça
  transferências entre contas próprias com data e descrição.

## Biblioteca de templates e kits

- **Catálogo oficial** (Templates/Kits): pesquisável por nome, descrição e conteúdo, com filtro
  por categoria. Clique em um item para **pré-visualizar**; no diálogo você pode **usar**
  (cria uma cópia editável), **duplicar**, **favoritar** ou **exportar .md**.
- **Meus templates / Meus kits**: cópias editáveis suas. Clique para **editar o nome e o
  conteúdo**, **salvar**, **exportar**, **duplicar** ou **excluir**. As cópias entram nos backups
  normais. A busca ignora acentos e o filtro de categoria vale para o catálogo e para as cópias.
- A pré-visualização é renderizada (títulos, listas, checklists e tabelas em cartões), não mostra
  Markdown cru; o arquivo salvo/exportado permanece Markdown válido.
- **Exportar para:** define a pasta de destino e **Exportar TODOS os .md** grava de uma vez os
  21 templates, os 12 kits e todas as suas cópias. Nada é sobrescrito: arquivos repetidos recebem
  sufixos (`-2`, `-3`…) e nomes com acentos/caracteres inválidos são normalizados.
- No Android, a pasta padrão é privada do aplicativo: informe um caminho acessível ou use o
  backup ZIP para levar os dados para fora do aparelho.
- Os arquivos oficiais ficam em `libraries/` e nunca são alterados pelo aplicativo.

## Exportar dados

Em **Exportar dados** escolha o conjunto (clientes, produtos, financeiro, vendas, compras,
contratos, projetos, atividades, oportunidades, contas, movimentos, “meus templates”), o formato
(ODS, XLSX, CSV, PDF, Markdown, JSON ou todos) e a pasta de destino. **Pré-visualizar** mostra os
primeiros registros; **Exportar** grava os arquivos e informa os nomes gerados.

## Calculadoras

A tela **Calculadoras** oferece margem, markup, preço por markup/margem, desconto, acréscimo,
comissão, juros simples, juros compostos, ponto de equilíbrio e parcela de financiamento (Price),
aceitando valores no padrão pt-BR (`1.234,56`, `40%`). Margem é sobre o preço; markup é sobre o custo.

## Cancelamentos

- **Vendas**: selecione a venda na lista e use **Cancelar venda selecionada**. Vendas confirmadas
  têm o estoque devolvido e o recebível cancelado; se houver recebimentos, estorne as baixas antes.
- **Compras**: selecione a compra e use **Cancelar compra selecionada**. Compras confirmadas
  estornam o estoque (é preciso tê-lo disponível) e cancelam o pagável sem baixas.
- **Lançamentos financeiros**: baixas são desfeitas por estorno no Extrato; lançamentos ligados a
  venda/compra só são cancelados pela própria venda/compra.

## Atividades e contratos

- **Atividades** (tela Atividades): registre ligações, e-mails, reuniões, tarefas e follow-ups
  por cliente, com vencimento; conclua ao finalizar. Vencidas ficam visíveis na lista.
- **Contratos** (tela Contratos): título, cliente, valor e vigência (número `CTR-####`).
  Encerre/cancele pela lista quando mudar o status.

## Projetos, inventário e extrato

- **Projetos**: crie o projeto (cliente, orçamento, vigência), selecione-o na lista e adicione
  tarefas; o progresso (% concluído) aparece ao selecionar. Concluir tarefa não muda o status do projeto.
- **Inventário guiado**: em Inventário, conte fisicamente, preencha as contagens e aplique —
  linhas vazias são ignoradas e os ajustes entram no histórico de estoque com o motivo.
- **Extrato**: em Extrato, escolha a conta e veja os movimentos e o saldo; filtre os não
  conciliados, concilie/desconcilie ou **estorne** o movimento selecionado (o estorno cria o
  movimento inverso e preserva o original; conciliar não altera saldos).
- **Importar e restaurar (Configurações)**: informe a entidade e o caminho do arquivo, use
  **Pré-visualizar** (mostra linhas válidas, erros e duplicados) e **Aplicar importação**.
  A restauração de um backup ZIP substitui os dados atuais, mas antes grava automaticamente
  uma cópia de segurança do estado atual na pasta de exportação.
- **Importação de planilha/OFX/XML**: a importação aceita CSV, JSON, ODS/XLSX (abas Cadastros e
  Produtos_Servicos da nossa planilha, com conversão de R$ para centavos) e XML de registros;
  extratos OFX são lançados como movimentos na conta escolhida. Tudo com pré-visualização.

## Conceitos importantes

- **Competência × caixa**: a data do fato (venda/compra) é separada da data do pagamento.
  Relatórios mensais de caixa usam a data do pagamento; projeções usam o vencimento.
- **Transferências** entre suas contas (ex.: Caixa → Banco) **não são receita nem despesa**:
  elas apenas movem saldo. Use a ação de transferência, não um pagamento + recebimento.
- **Estorno** cria um movimento inverso e preserva o original. Cancelamentos nunca apagam
  movimentações; um lançamento com baixas só pode ser cancelado após estornar as baixas.
- **Margem ≠ markup**: margem é sobre o preço de venda; markup é sobre o custo.
  Ex.: custo R$ 60 e preço R$ 100 ⇒ margem 40%, markup 66,67%.
- **Recorrências**: no serviço/API, `create_recurring` gera lançamentos mensais com vencimentos
  somados por mês (o dia é limitado ao último dia do mês, ex.: 31/jan → 28/fev → 31/mar).
- **Conciliação**: movimentos de caixa podem ser marcados como conciliados (`reconcile_movement`);
  a conciliação não altera saldos — apenas marca o confronto com o extrato.
- **Encargos por atraso**: `late_charges` calcula multa + juros pro-rata sobre o saldo em aberto
  (informativo; não lança automaticamente).
- **Estoque**: serviços não têm estoque. Ajustes de inventário são movimentos registrados
  (motivo no campo de observações), nunca edição silenciosa do saldo.

## Backup e segurança dos dados

- Em **Configurações → Backup ZIP completo**, o app gera um arquivo com o banco e um
  manifesto SHA-256 para conferência.
- **Não** sincronize a pasta do banco por Dropbox/Google Drive/OneDrive: serviços de
  sincronização podem corromper o SQLite. Sincronize **backups ZIP** ou a planilha exportada.
- Exporte CSV/JSON em Configurações para abrir no LibreOffice/Excel.

## Planilha independente

Mesmas abas e mesma lógica, sem instalar o app: comece por `Configuracoes`, lance em
`Fluxo_Caixa` (Entrada/Saída) e veja o `Painel` calcular. Não renomeie abas nem insira
colunas antes das tabelas (quebra fórmulas). Não há macros.

## Problemas comuns

| Sintoma | O que verificar |
|---|---|
| "estoque insuficiente" ao confirmar venda | Saldo do produto em Produtos; lance entrada por compra ou ajuste de inventário |
| Baixa maior que o saldo | O valor não pode passar do restante do lançamento (parciais são somados) |
| Não cancela lançamento | Estorne as baixas primeiro (o histórico é preservado de propósito) |
| Saldo do Painel ≠ minha conta | Confira `opening` da conta e se transferências foram lançadas como transferência (não como pagamento+recebimento) |


## Novidades da evolução v0.7.0 (esquema 5)

- **Oportunidades:** cada movimentação de etapa fica registrada no histórico; o painel
  comercial mostra previsão ponderada (valor × probabilidade) e taxa de conversão.
- **Orçamentos/pedidos:** use a conversão para pedido, venda ou ordem de serviço; o documento
  de origem guarda o vínculo e não pode ser convertido duas vezes. A conversão não altera o
  orçamento original.
- **Metas de vendas:** defina a meta do mês (AAAA-MM) para a equipe ou para um vendedor; o
  progresso considera vendas confirmadas/pagas pela competência.
- **Estoque:** cadastre estoque máximo, localização e código de barras no produto; receba
  lotes com validade (alertas de vencimento) e consuma lotes com baixa automática do produto.
- **Documentos:** anexe arquivos a clientes, contratos, vendas, compras, projetos ou produtos.
  Os anexos ficam no banco local (entram no backup), são exportados sem sobrescrita e podem
  ser excluídos com confirmação.
- **Relatórios gerenciais:** gere o DRE gerencial por período de competência (receitas,
  despesas, resultado, margem e categorias), acompanhe metas, pipeline e estoque.
- **Fechamento financeiro:** feche um mês para bloquear lançamentos/baixas/estornos/transferências
  naquele período; reabra com motivo registrado na auditoria. Baixas de lançamentos antigos com
  caixa em mês aberto continuam permitidas (competência ≠ caixa).
- **Projetos:** tarefas aceitam prioridade, subtarefas (excluídas em cascata) e conclusão/
  reabertura com data.
- **API local:** novos endpoints para vendas, compras, oportunidades, lotes, documentos, metas,
  DRE, fechamento e tarefas — consulte [`docs/API.md`](API.md).


## Sprint 2 — Administração, usuários e permissões (esquema 6)

- **Modo compatibilidade:** instalações sem usuários continuam abrindo normalmente. Para ativar
  o controle de acesso, crie o primeiro administrador em **Sistema → Administração** (ou via
  `POST /auth/bootstrap` na API local). A partir daí o aplicativo pede login local.
- **Login local:** usuário, senha e sessão com expiração de 12 horas. Após 5 tentativas erradas
  a conta fica bloqueada por 15 minutos. O administrador pode desbloquear/redefinir a senha,
  ativar/desativar usuários e revogar sessões na tela Administração.
- **Empresas e estrutura:** cadastre empresas, filiais, departamentos, unidades organizacionais
  e centros de custo; defina configurações individuais por empresa (chave/valor). A empresa
  ativa aparece na tela Administração e pode ser trocada por administradores; os dados de
  todos os módulos são isolados por empresa.
- **Perfis e permissões:** Administrador (`*`), Gestor, Operador e Leitura são criados
  automaticamente; é possível criar perfis personalizados com permissões no formato
  `módulo:operação` (ex.: `crm:read`, `finance:write`, `finance:close`, `admin:users`).
- **Auditoria:** cada operação crítica registra ator, empresa, data/hora, entidade, ação e
  hash encadeado. A tela Administração permite consultar/filtrar e verificar a integridade da
  cadeia; a tabela é protegida contra alteração/exclusão acidental.
- **API local:** com usuários, use `Authorization: Bearer <token>` obtido em `/auth/login`; os
  endpoints `/admin/*` exigem as permissões correspondentes. Veja [`docs/API.md`](API.md).


## Sprint 3 — Múltiplos depósitos e compras avançadas (esquema 7)

- **Depósitos:** a empresa nasce com "Depósito Principal". Cadastre outros locais (nome e
  código únicos por empresa), consulte o saldo por depósito e faça transferências internas
  (o total do produto não muda). Saídas consomem o depósito principal primeiro e depois os
  demais; entradas podem indicar o depósito. Entradas com custo unitário atualizam o custo
  médio ponderado do produto.
- **Requisições e cotações:** crie uma requisição de compra (`PRQ-####`) com itens estimados,
  submeta e aprove. Registre cotações de fornecedores (`PCQ-####`) com validade e prazo; a
  comparação ordena por menor total e sinaliza a melhor e as vencidas.
- **Pedido e recebimento parcial:** selecione uma cotação aprovada para gerar o pedido em
  rascunho. Receba por notas (`GR-####`) em quantidades parciais (sem exceder o pedido); cada
  nota dá entrada no estoque/depósito e atualiza o custo médio. Quando todos os itens são
  recebidos, a compra é confirmada e um único pagável é criado.
- **API local:** o fluxo completo está disponível em `/stock/warehouses`, `/stock/transfers`
  e `/purchases/*` (veja [`docs/API.md`](API.md)).


## Sprints 4 e 5 — Comercial e financeiro avançado (esquemas 9 e 10)

- **Pipeline configurável:** crie/edite etapas com probabilidade e marcação de ganho/perda;
  atribua responsáveis; registre motivo de perda; acompanhe timeline do cliente e relatórios
  de conversão/previsão/desempenho.
- **Tabelas de preço e propostas:** cadastre tabelas com desconto padrão e preços por produto;
  crie propostas (`PROP-####`) com validade, revise gerando versões, envie, exporte PDF e
  aceite para gerar a venda vinculada à oportunidade.
- **Financeiro avançado:** baixas aceitam desconto, juros e multa (principal separado do
  caixa); estornos devolvem o principal; rateios por centro de custo alimentam o DRE por
  centro; fluxo de caixa realizado/projetado e checklist de fechamento na tela Financeiro
  avançado.
- **Troca obrigatória de senha:** usuários criados/redefinidos com troca obrigatória só
  acessam o sistema após definir nova senha.


## Atendimento, automações, agenda e orçamento (v0.8.0)

- **Chamados:** abra um chamado com assunto, cliente opcional, descrição, prioridade e prazo.
  Selecione o chamado para registrar interações e usar **Resolver** ou **Fechar**. Os
  indicadores no topo mostram total, vencidos, tempo médio de resolução e satisfação média.
- **Automações:** crie regras escolhendo gatilho (títulos vencidos, atividades próximas,
  contratos expirando, estoque baixo, chamados atrasados) e ação (notificar ou criar tarefa).
  **Executar agora** avalia as regras para a data atual; notificações repetidas no mesmo dia
  são deduplicadas e o histórico fica registrado.
- **Notificações:** marque como lidas na própria tela; nenhuma notificação sai do computador.
- **Agenda:** informe data inicial e final (AAAA-MM-DD) para ver atividades, tarefas,
  títulos financeiros, contratos e chamados do período.
- **Orçamento gerencial:** informe período (AAAA-MM), valor orçado e observação; use
  **Planejado × realizado** para comparar com títulos a pagar reais por centro de custo e
  categoria. Os números são gerenciais e não substituem demonstrações contábeis oficiais.
