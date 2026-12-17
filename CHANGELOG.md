# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Este projeto usa versionamento semântico; releases públicas somente em tags `vX.Y.Z` do proprietário.

## [0.4.0] - 2026-12-17

### Adicionado
- Sistema de templates completo: catálogo oficial + **cópias editáveis** (“Meus templates”),
  com usar, duplicar, editar, excluir, favoritar, buscar por conteúdo e exportar Markdown
  (esquema v4, tabela `user_templates`, incluída nos backups).
- Exportação universal `core/exports`: um `Dataset` e escritores **ODS, XLSX, CSV, PDF,
  Markdown e JSON**, com tela “Exportar dados” (conjunto × formato × destino e prévia).
- Gerador de PDF próprio (A4, tabela paginada, acentuação WinAnsi) sem dependência extra.
- Importação aceita exportações planas (ODS/XLSX de uma aba e envelope JSON) para ida e volta.
- `python -m app.main --check`: autoverificação headless (esquema, integridade, recursos).
- SBOM CycloneDX agora lista apenas o fecho de runtime do projeto.
- Documento de licenciamento (regime MIT atual, separação do Korvetlia Suite, decisões comerciais
  ainda não definidas) e segunda pesquisa de referências open source com licenças MIT verificadas.

### Corrigido
- **AppImage**: a libtinfo empacotada pelo PyInstaller quebrava o GLX (`No matching FB config found`).
  `readline` é excluído do empacotamento; AppImage reconstruído e validado com janela real.
- Aviso de `Window.minimum_width/minimum_height` eliminado (limite aplicado direto no storage).
- Banco e backups criados com permissão `0600`.
- Migração v3→v4 testada preservando dados; falha de migração continua revertida por snapshot.

### Notas
- `xclip`/`xsel` e acesso a `/dev/input` são opcionais e agora documentados (a área de
  transferência normal usa SDL2).

## [0.3.0] - 2026-12-17

### Adicionado
- Interface responsiva: barra lateral rolável e agrupada, menu popup em janelas estreitas,
  barra superior com alternância de tema, tamanho inicial de janela e mínimo utilizável.
- Componentes de UI adaptativos (texto quebrado com altura automática, botões que viram
  coluna, seletores com elipse, mensagens com cor semântica, contraste WCAG AA).
- A instalação via `pip` agora inclui marca, bibliotecas e esquema (resolvidos por `core/paths.py`).
- macOS Intel (`macos-15-intel`) e Universal2 com verificação de todas as fatias Mach-O.
- iOS: caminho assinado por segredos (certificado/perfil) e caminho não-assinado explicitamente
  não distribuível.
- Planilha: aba `Templates_Kits` lista os 21 templates e 12 kits reais.
- API local: bloqueio de clientes remotos por padrão e token opcional; limites de importação.

### Alterado
- Pasta de dados por sistema: XDG no Linux, `%APPDATA%` no Windows, Application Support no macOS.
- Parcelas com vencimentos mensais e recorrências reutilizando a mesma regra de datas.

### Corrigido
- Cancelamento de venda confirmada devolve o estoque e cancela o recebível sem baixas.
- Validação ao editar cadastros; estoque editado na tela de produtos vira ajuste auditado.
- Entry point `main()` restaurado e coberto por teste de regressão.
- Contraste de texto e preenchimento de botões primários.

### Limitado / bloqueado (não declarado como suportado)
- Windows ARM64: Kivy upstream não publica dependências nativas ARM64 para Windows.
- Android: cadeia p4a/NDK/CPython em investigação (ver `docs/ANDROID_BUILD.md`).
- iOS assinado: depende dos certificados/perfil Apple do proprietário.

## [0.1.0] - 2026-12-15

Primeira release pública.

## [0.2.0] - 2026-12-16

### Adicionado
- Identidade visual oficial (Verde Esmeralda Metálico) no aplicativo, README, website,
  favicon e ícones; originais preservados em `assets/brand/original/` com hashes.
- Planilha ampliada: 29 abas (Início, Atividades, Contratos, Projetos, Tarefas, Comissões,
  Categorias, Centros de Custo, Metas, Extrato, Relatórios, modelos DRE/Orçamento/Funil),
  gráficos nativos no XLSX, cabeçalhos esmeralda, formatos R$ e %, coluna Unidade.
- 3 templates novos (orçamento empresarial, metas de vendas, funil de conversão) — 21 no total.
- Workflows de empacotamento multiplataforma (Linux x86_64/ARM64, Windows x64/ARM64,
  macOS ARM64/Intel/Universal2, Android, iOS) e documentação de build/distribuição.
- `docs/GITHUB_COMPLIANCE.md`, `docs/PLATFORM_SUPPORT_MATRIX.md` e `docs/TEMPLATE_REFERENCES.md`.

### Alterado
- Produto exclusivamente pt-BR nesta fase (sem seletor de idiomas).
- Percentuais da planilha em pontos (0-100), como no aplicativo.
- Remotes migrados para a organização Korvetlia-Labs.

### Corrigido
- Estrutura do ODS: larguras de coluna reais, A4 paisagem, área de impressão e cabeçalho fixo
  (PDF de 66 para 37 páginas legíveis); zero células de erro no LibreOffice.
- Projeções com guarda para linhas vazias.

### Limitado / bloqueado (não declarado como suportado)
- Windows ARM64 (dependência upstream `kivy_deps.gstreamer_dev` sem wheel ARM64).
- macOS Intel/Universal2 (runner Intel indisponível) e assinatura/notarização Apple
  (requer certificados do proprietário).
- Android/iOS: Android em validação no CI; iOS exige certificados Apple (IPA não assinado possível).
- Sem dispositivos físicos validados; sem MSI/Flatpak/Snap nesta versão.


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
