# Avisos de terceiros — Korvetlia Community

Este projeto é distribuído sob a MIT (veja `LICENSE`). As dependências abaixo são
utilizadas sob suas próprias licenças, auditadas individualmente. **Não presumimos
que um projeto é MIT apenas por ser open source** — cada item foi verificado.

| Dependência | Uso | Licença (verificada no pacote) |
|---|---|---|
| Kivy | Interface do aplicativo | MIT |
| Kivy-Garden (transitiva do Kivy) | Dependência do Kivy | MIT |
| docutils (transitiva do Kivy) | Dependência do Kivy | Public Domain / BSD-2-Clause |
| Pygments (transitiva do Kivy) | Dependência do Kivy | BSD-2-Clause |
| requests (transitiva do Kivy) | Dependência do Kivy | Apache-2.0 |
| urllib3 (transitiva do requests) | Dependência do requests | MIT |
| certifi (transitiva do requests) | Dependência do requests | MPL-2.0 |
| charset-normalizer (transitiva do requests) | Dependência do requests | MIT |
| idna (transitiva do requests) | Dependência do requests | BSD-3-Clause |
| filetype (transitiva do Kivy) | Dependência do Kivy | MIT |
| openpyxl | Geração/leitura da planilha XLSX | MIT |
| et-xmlfile (transitiva do openpyxl) | Escrita XML | MIT |
| odfpy | Geração da planilha ODS | Apache-2.0 |
| defusedxml (transitiva do odfpy) | Parsing XML seguro | PSF-2.0 |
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


## Referências de templates consultadas (nenhum material copiado)

Estruturas de templates open source foram estudadas como referência de qualidade —
PlanoraNest/excel-template, ML-nerd-dev/financial-dashboard-template,
Trisons Solutions/Financial-Model-Templates e Samrat Thapa/Personal-Finance-Dashboard,
todos com licença MIT verificada nos arquivos `LICENSE`/`license.txt` dos respectivos
repositórios. Nenhum arquivo, fórmula, imagem ou texto deles foi incorporado ao
Korvetlia Community; todo o conteúdo da biblioteca é original deste projeto.
Detalhes e créditos: `docs/TEMPLATE_REFERENCES.md`.
