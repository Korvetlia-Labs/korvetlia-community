# Política de segurança — Korvetlia Community

## Relatar uma vulnerabilidade

Envie o relato **privadamente** pelos *Security Advisories* do repositório
(GitHub → aba Security → Report a vulnerability) ou, se não for possível, abra uma
issue **sem detalhes exploráveis** pedindo um canal privado.

Inclua, se possível: versão afetada, passos de reprodução, impacto estimado e
sugestão de correção. Não inclua dados pessoais de terceiros nem segredos reais.

## Escopo e princípios

- O produto é **offline-first**: não há servidor obrigatório, conta remota nem telemetria.
- Arquivos importados (CSV/JSON/ODS/XLSX/ZIP) são tratados como **conteúdo não confiável**:
  nunca executamos conteúdo ativo importado (macros/scripts) e neutralizamos injeção de
  fórmulas em CSV.
- Backups em ZIP são validados por SHA-256 e integridade do SQLite antes da restauração.
- Não relate como vulnerabilidade: comportamento documentado, uso indevido do próprio
  banco local (quem tem acesso ao arquivo do usuário já tem acesso aos dados) ou
  ausência de funcionalidades futuras.

## Resposta

Confirmaremos o recebimento, reproduziremos, corrigiremos e publicaremos nos
notes de release com crédito ao relator (se desejado).
