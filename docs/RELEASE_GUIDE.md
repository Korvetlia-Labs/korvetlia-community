# Guia de release — Korvetlia Community

## Pré-condições

1. CI principal verde (`lint-test`: ruff, pytest com recálculo da planilha, pip-audit estrito).
2. Workflows de empacotamento executados para os destinos anunciados, com smoke tests verdes.
3. Assets publicados **somente** nos formatos efetivamente produzidos (workers por plataforma).
4. CHANGELOG atualizado; versão em `pyproject.toml` alinhada à tag.

## Procedimento

```bash
# 1) versão + changelog + matriz de plataformas atualizados e commitados na main
git push origin main
# 2) aguardar o CI principal ficar verde
# 3) disparar os workflows de empacotamento (Actions → Run workflow) ou a tag:
git tag -a vX.Y.Z -m "Korvetlia Community vX.Y.Z"
git push origin vX.Y.Z
# 4) o workflow Release (release.yml) testa, compila o executável Linux, gera
#    wheel/sdist/planilhas, SHA256SUMS.txt e publica a release com as notas.
# 5) workflows packaging-* (tag) publicam artefatos por plataforma como artifacts;
#    para incluir num asset da release, baixe-os e anexe via:
gh release upload vX.Y.Z <arquivos>
# 6) atualizar o site (página de download) somente com assets existentes e verificar a URL.
```

## Versionamento

SemVer. Release nunca é criada vazia ou com artefato quebrado; limitações (plataformas não
validadas, ausência de assinatura) são declaradas nas notas da release e na matriz de suporte.
