> **Documento histórico**: reflete a auditoria na data/commit indicados e é mantido
> como registro. O estado atual está em `docs/PLATFORM_SUPPORT_MATRIX.md`, `CHANGELOG.md`
> e `docs/SECURITY_REVIEW_2026-12.md`.

# Fase 0 — Auditoria inicial (evidência)

Data da auditoria: 2026-12-15 (ambiente local do proprietário).

## Estado encontrado

| Item | `korvetlia-community/` | `korvetlia-community-website/` |
|---|---|---|
| Conteúdo | Diretório vazio | Diretório vazio |
| Git (`git rev-parse --show-toplevel`) | `fatal: not a git repository` | `fatal: not a git repository` |
| Branch/remotes/commits | inexistentes | inexistentes |
| Arquivos não rastreados | nenhum | nenhum |

- O diretório pai `Korvetlia Community/` **não** é repositório Git e não foi inicializado como tal.
- Não havia trabalho preexistente para preservar nos dois subdiretórios (estavam vazios).
- Não foram acessados arquivos do Korvetlia Suite (produto separado) em nenhuma etapa.

## Ações tomadas na auditoria

1. `git init -b main` nos dois subdiretórios (repositórios independentes, sem submodules/monorepo).
2. Remotes configurados exatamente nos endereços oficiais:
   - `https://github.com/Korvetlia-Community/korvetlia-community.git`
   - `https://github.com/Korvetlia-Community/korvetlia-community-website.git`
3. **Nenhum push foi executado** nesta fase (publicação depende do gate do proprietário).
4. Ambiente: Python 3.12.3, Node 18.19.1, LibreOffice 24.2, Git 2.43, `uv` disponível.
   Ambiente virtual local (`.venv`, não versionado) com Kivy, pytest, openpyxl, odfpy, ruff e FastAPI.
5. **Arquivos de marca** (`logo com tipografia.png`, `logo sem tipografia.png`): recebidos como
   imagens na conversa, **não presentes como arquivos no workspace**. Conforme a regra do
   prompt, não foram inventados substitutos: os originais ficam pendentes de colocação em
   `assets/brand/original/` pelo proprietário (ver `assets/brand/README.md`). Até lá, a
   interface usa assinatura textual e a paleta oficial.

## Riscos mapeados

- Empacotamento executável multiplataforma depende de cadeias específicas (PyInstaller/Kivy,
  Buildozer para Android, Xcode para iOS) — cada plataforma exige build real em CI; nada é
  declarado suportado sem evidência (ver ROADMAP).
- Evitar sincronizar o arquivo SQLite por serviços de nuvem (Dropbox/Drive): use backup ZIP.
