# Avisos de terceiros — Korvetlia Community

Este projeto é distribuído sob a MIT (veja `LICENSE`). As dependências abaixo são
utilizadas sob suas próprias licenças, auditadas individualmente. **Não presumimos
que um projeto é MIT apenas por ser open source** — cada item foi verificado.

| Dependência | Uso | Licença (verificada no pacote) |
|---|---|---|
| Kivy | Interface do aplicativo | MIT |
| openpyxl | Geração/leitura da planilha XLSX | MIT |
| odfpy | Geração da planilha ODS | Apache License 2.0 |
| defusedxml (transitiva do odfpy) | Parsing XML seguro | PSF License |
| et-xmlfile (transitiva do openpyxl) | Escrita XML | MIT |
| FastAPI + Starlette + Uvicorn (extra `api`, opcional) | API local opcional | MIT / BSD-3-Clause |
| pytest (extra `dev`) | Testes | MIT |
| Ruff (extra `dev`) | Lint/formatação | MIT |
| PyInstaller (somente build de executável, não é dependência de runtime) | Empacotamento | GPL-2.0-or-later (com exceção de bootloader) |
| Pillow (somente geração dos derivados de marca em tempo de build; não vai para o runtime) | Redimensionamento de ícones/logos | BSD-3-Clause |

Observações:

- Nenhuma fonte, ícone ou imagem de terceiros é distribuída neste repositório na
  versão atual. Os arquivos oficiais de marca (`assets/brand/original/`) pertencem
  ao projeto Korvetlia Community; derivados ficam em `assets/brand/optimized/`.
- Templates e kits em `libraries/` são conteúdo original deste projeto, sob MIT.
- Ao adicionar uma dependência, avalie licença, manutenção, tamanho, segurança e
  justificativa — e atualize esta tabela na mesma PR.
