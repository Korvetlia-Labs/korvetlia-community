# Korvetlia Community v0.7.0 — notas de lançamento

Release MIT, offline-first, em português do Brasil. Base SQLite **esquema 10**.

## Destaques
- **Administração e governança:** empresas, filiais, departamentos, unidades organizacionais,
  centros de custo e configurações por empresa; usuários locais com PBKDF2-HMAC-SHA256,
  perfis/permissões por módulo/operação, bloqueio por tentativas, sessões com token hash e
  expiração, troca obrigatória de senha, isolamento multiempresa e auditoria com ator/empresa/
  hash encadeado (somente inserção).
- **CRM comercial:** pipeline configurável, responsáveis, motivos de perda, timeline de
  relacionamento, atividades/lembretes, tabelas de preço, propostas versionadas com PDF e
  conversão em venda, relatórios de conversão/previsão/desempenho.
- **Compras e estoque:** múltiplos depósitos com saldo por local, transferências internas
  neutras, custo médio ponderado, requisições, cotações, comparação, aprovação, pedido,
  recebimento parcial/total e pagável único na conclusão.
- **Financeiro avançado:** baixas com desconto/juros/multa (principal separado do caixa),
  estorno do principal, rateios por centro de custo, DRE por centro, fluxo realizado/projetado,
  checklist e fechamento/reabertura de período.
- **Documentos, relatórios e UI:** anexos locais com SHA-256, exportação universal, telas
  redesenhadas com design system, contraste WCAG AA, capturas reais e testes de UI.

## Qualidade
- 265 testes automatizados; Ruff lint/format, mypy, Bandit e pip-audit aprovados.
- Teste funcional de UI: 101 verificações ok / 0 falhas; auditoria de layout/popups: 0 problemas.
- CI remoto aprovado (run 51597387675) com testes de widget sob Xvfb.

## Artefatos e integridade
Os arquivos publicados incluem wheel/sdist, executável Linux x86_64, pacotes Linux
x86_64/ARM64 (AppImage/DEB/RPM/TAR.GZ), Windows x64 (ZIP/EXE), Windows ARM64 (ZIP), macOS
ARM64/Intel/Universal2 (DMG/PKG/ZIP), Android e iOS (conforme evidências dos workflows),
planilhas ODS/XLSX, SBOM CycloneDX e `SHA256SUMS.txt`.

## Limitações conhecidas
- iOS sem assinatura Apple: IPA não instalável (evidência de build); instalação real exige
  certificado/perfil do proprietário.
- Windows/macOS sem assinatura comercial (SmartScreen/Gatekeeper podem avisar; conferir SHA-256).
- GUI em desktop físico Windows/macOS/ARM64 não reexecutada nesta rodada; smoke/`--check` e
  arquitetura dos binários foram verificados nos runners.
- Paridade com o Korvetlia Suite permanece pendente (código/documentação não acessíveis).


Release publicada: https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.7.0
