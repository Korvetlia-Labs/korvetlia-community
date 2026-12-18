# Bibliotecas de templates e kits

Conteúdo original do Korvetlia Community, sob MIT (ver `../LICENSE` e
`../docs/TEMPLATE_REFERENCES.md`).

## Organização

```
libraries/
  templates/catalog.json   metadados dos 21 templates (id, nome, descrição, categoria, tags, licença, público)
  templates/tpl-*.md       um arquivo Markdown por template
  kits/catalog.json        metadados dos 12 kits operacionais
  kits/kit-*.md            um arquivo Markdown por kit
```

O `catalog.json` é a fonte canônica: o aplicativo, a planilha (`Templates_Kits`), a exportação e os
testes leem dele. Os arquivos `.md` são a obra em si e não são alterados pelo aplicativo.

## Como usar no aplicativo

- Abra **Templates** ou **Kits**: pesquise por nome, descrição ou conteúdo (sem diferenciar
  acentos), filtre por categoria e pré-visualize.
- **Usar** cria uma cópia editável em “Meus templates/Meus kits”; **Duplicar**, **Favoritar** e
  **Exportar .md** também estão no diálogo.
- **Exportar TODOS os .md** grava em lote os 21 templates, os 12 kits e todas as suas cópias na
  pasta escolhida, sem sobrescrever arquivos existentes (sufixos `-2`, `-3`…).

## Como adicionar um template/kit

1. Escreva o `.md` com título H1 igual ao nome, bloco `Finalidade/Público/Licença`,
   `## Como utilizar`, seções práticas, `## Notas e exemplo` e `## Checklist de revisão`.
2. Adicione a entrada no `catalog.json` (id único, arquivo correspondente, licença `MIT`).
3. Rode `python scripts/embed_data.py` (gera `core/embedded_data.py`).
4. Rode `pytest -q` (valida tabelas, metadados, referências cruzadas e abas da planilha).

## Licença

MIT. Contribuições são bem-vindas: ver `../CONTRIBUTING.md`.
