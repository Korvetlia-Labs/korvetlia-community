# Guia de release — Korvetlia Community

Checklist persistente da versão atual: [`RELEASE_CHECKLIST_v0.5.0.md`](RELEASE_CHECKLIST_v0.5.0.md).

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
# 5) workflows packaging-* (tag) e android.yml (tag) publicam artefatos por plataforma como
#    artifacts; windows-arm64.yml é disparado manualmente na mesma ref quando aplicável;
#    baixe cada artifact aprovado e anexe à release:
mkdir -p release-vX.Y.Z && cd release-vX.Y.Z
gh run download <run-id> -R Korvetlia-Labs/korvetlia-community -n linux-x86_64-vX.Y.Z
# ... repita para cada artifact aprovado ...
# 6) regenere o SHA256SUMS com NOMES SIMPLES (nunca caminhos absolutos) e valide:
rm -f SHA256SUMS.txt
sha256sum * > SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt
gh release upload vX.Y.Z ./* --clobber   # somente na release nova; nunca em releases antigas
# 7) atualizar o site (página de download) somente com assets existentes e verificar a URL.
# 8) verificação independente no CI (baixa tudo e confere os checksums):
gh workflow run verify-release.yml -R Korvetlia-Labs/korvetlia-community -f tag=vX.Y.Z
```

## Regras de integridade

- `SHA256SUMS.txt` sempre com nomes relativos (o download fica verificável com
  `sha256sum -c SHA256SUMS.txt` no mesmo diretório).
- Antes de anexar, valide o conteúdo: `file`/arquitetura dos binários, smoke do workflow,
  instalação do wheel/sdist em venv limpo e recálculo do ODS no LibreOffice.
- Releases anteriores são imutáveis: nunca `--clobber`, nunca apagar assets, nunca force push.
- Plataformas bloqueadas por credenciais/upstream não bloqueiam as demais.

## Versionamento

SemVer. Release nunca é criada vazia ou com artefato quebrado; limitações (plataformas não
validadas, ausência de assinatura) são declaradas nas notas da release e na matriz de suporte.
