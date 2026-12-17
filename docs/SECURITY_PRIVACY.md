# Segurança e privacidade — Korvetlia Community

## Modelo de privacidade

- **Offline-first**: o aplicativo funciona sem internet, sem conta, sem servidor e sem nuvem.
- **Sem telemetria**: nenhum dado de uso, financeiro ou pessoal é coletado ou enviado.
  Não há analytics, rastreadores, publicidade nem comunicação externa obrigatória.
- **Dados locais**: tudo fica no banco SQLite do usuário (`~/.local/share/korvetlia-community/`
  no Linux, `%APPDATA%\korvetlia-community\` no Windows, `~/Library/Application Support/korvetlia-community/`
  no macOS, ou `KORVETLIA_DB`). Backups são arquivos gerados sob demanda pelo usuário.
- **Minimização (espírito da LGPD)**: o sistema não pede dados pessoais para permitir o uso.
  Campos de documento/contato existem apenas quando o usuário opta por preenchê-los.

## Proteções implementadas

| Ameaça | Proteção |
|---|---|
| Injeção de fórmula em CSV exportado | Células começando com `= + - @` são neutralizadas com prefixo `'` |
| Arquivo importado malicioso | Tratamento como não confiável: validação, duplicados, transação única; **nunca** executamos macros/scripts de arquivos |
| Backup adulterado | Manifesto SHA-256 + `integrity_check` + versão do esquema + limite de tamanho antes de restaurar |
| XML externo malicioso (XXE) | Importação XML recusa qualquer `DOCTYPE`; nenhum parser resolve entidades externas |
| Zip bomb / arquivo gigante | Limite de 50 MB por arquivo importado, 200 MB descompactados e 100 mil linhas |
| Acesso remoto indevido à API | API aceita só loopback por padrão; token opcional `KORVETLIA_API_TOKEN` (cabeçalho `X-Korvetlia-Token`) |
| Vazamento em logs | Não imprimimos dados financeiros/pessoais; auditoria interna guarda apenas metadados da operação |
| Segredos no repositório | Nenhuma credencial versionada; CI usa Actions fixadas por SHA e menor privilégio |
| Corrupção por sincronização | Documentado: não sincronizar o SQLite por Dropbox/Drive; usar backup ZIP |

## API local (opcional)

Quando executada (`uvicorn api.app:app --host 127.0.0.1`), a API aceita **somente clientes
locais** (127.0.0.1/::1) por padrão e não coleta credenciais de terceiros. Para exigir um
token em cada requisição, defina `KORVETLIA_API_TOKEN` e envie o cabeçalho
`X-Korvetlia-Token` (o endpoint `/health` permanece aberto). Acesso remoto só é permitido
com `KORVETLIA_API_ALLOW_REMOTE=1`, e nunca deve ser exposto sem autenticação e TLS.
O aplicativo desktop não depende dela.

## O que NÃO fazemos

- Sem DRM, chave de ativação, verificação de licença ou bloqueio remoto (licença MIT).
- Sem coleta de credenciais bancárias, números completos de cartão ou senhas de serviços externos.
- Connector Hub (`integrations/`) está vazio por design: nenhuma integração é anunciada
  sem implementação, testes e documentação com APIs oficiais.

Relato de vulnerabilidades: veja [`../SECURITY.md`](../SECURITY.md).
