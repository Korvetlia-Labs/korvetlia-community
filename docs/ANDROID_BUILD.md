# Build Android (Buildozer / python-for-android)

Configuração versionada em `buildozer.spec` (título, pacote `org.korvetlia.community`,
orientações `landscape, portrait, landscape-reverse, portrait-reverse` + manifest
`fullSensor`, ícone oficial, arquiteturas `arm64-v8a, armeabi-v7a, x86_64`, permissões: nenhuma
permissão perigosa solicitada).
Workflow: `.github/workflows/android.yml` (container oficial `kivy/buildozer` **ou** runner
Ubuntu com dependências do Buildozer — ver histórico abaixo).

```bash
pip install buildozer "cython<3"
buildozer android debug   # gera bin/*.apk (SDK/NDK baixados automaticamente)
```

Artefato esperado: APK de **debug** (assinado com a chave de debug gerada pelo p4a no CI — não é
chave de release nem certidão de publicação). Inspeção automatizada no workflow confere
bibliotecas nativas no APK. **Não houve execução em emulador/dispositivo** nesta etapa:
inicialização, ciclo de vida, permissões e persistência em aparelho real permanecem pendentes
de validação (o código já usa o armazenamento do app no Android via `android.storage`).

AAB: ainda não produzido (nenhum artefato AAB é anunciado). Para publicar na Play Store será
necessária chave de upload do proprietário — nunca versionar keystores/credenciais.

## Bloqueio atual (registrado em 2026-12-16, reavaliado em 2026-12-17)

### Tentativas realizadas (evidências)

1. **p4a v2026.05.09 + NDK r28c (recomendado) + API 34 + runner Ubuntu** — falha ao compilar
   as extensões do Kivy: o clang acabava incluindo `/usr/include/x86_64-linux-gnu/sys/cdefs.h`
   do host, gerando `error: function-like macro '__GNUC_PREREQ' is not defined`. Causa: pacotes
   `libsdl2-dev` (e dependentes) instalados no host vazavam `-I/usr/include/...` para o build
   Android (run `49939230522`).
2. **Remoção de `libsdl2-dev` + limpeza de `PKG_CONFIG_PATH`/`CPATH`/`C_INCLUDE_PATH`** — o
   vazamento de headers do host foi eliminado, mas surgiram erros de resolução de pacotes
   (`pyjnius==1.7.0`, `android`, `kivy==2.3.1`: "from versions: none") por isolamento da
   cadeia p4a.
3. **p4a v2024.01.21 + NDK r25b + API 33 (cadeia madura)** — mesmo erro de headers em parte
   dos componentes; NDK 25b foi baixado corretamente, mas o p4a 2024.01.21 referencia versões
   de pacotes indisponíveis no ambiente.
4. **Container oficial `kivy/buildozer:latest` (Ubuntu 26.04, Python 3.14)** — SDK/NDK e
   build-tools 34 provisionados com sucesso, mas:
   - com pip moderno: `ImportError: cannot import name 'capture_logging' from 'pip._internal.utils.logging'`
     (p4a usa API interna removida em pip≥23);
   - com pip 22.3.1 (pinado): `AttributeError: module 'pkgutil' has no attribute 'ImpImporter'`
     (pip 22 incompatível com Python 3.14);
   - `odfpy`: "from versions: none" (isolamento/rede).

### Conclusão (atualizada)

O build Android **funciona** com a cadeia clássica. Evidência: run `50105144518` (2026-12-17),
job `android` com sucesso, APK de debug de 61 MB contendo Python 3.11, SDL2, SQLite, as três
arquiteturas (`arm64-v8a`, `armeabi-v7a`, `x86_64`), `main.pyc`, `app/*.pyc`, marca, bibliotecas
e esquema. O APK é de **debug** (chave de debug), usado como evidência técnica.

O smoke em emulador foi validado no run `50125301346`: o APK instala no emulador Android 33
(x86_64), o aplicativo abre, permanece em execução, cria `korvetlia.db` e renderiza a interface
(captura de tela e logcat anexados ao run como artifact). O script `scripts/android_smoke.sh`
é executado pelo job `emulator` do workflow.

A distribuição de produção (APK/AAB assinados) permanece dependente do keystore do proprietário
(ver tabela de segredos acima) e de validação em dispositivo/emulador.

### Run IDs relevantes

- `49939230522` — host headers (NDK 25b)
- `49941463776` — host headers (NDK 25b + env limpo)
- `49944419252` — p4a v2026.05.09 (pyjnius/android/kivy not found)
- `49949175031` — container (EOFError root)
- `49949803249` — container (user inexistente)
- `49950099010` — container (aidl not found)
- `49950408950` — container (aidl not found, debug)
- `49954299185` — container (aidl not found, accept license)
- `49954579459` — container (sdkmanager debug)
- `49955138636` — container (pip incompatível)
- `49958234097` — container (pip 22.3.1 + Python 3.14 incompatível)

### Próximos passos (dependem do proprietário/upstream)

- Usar imagem/container com Python 3.11 (compatível com pip 22/23 e p4a maduro) e NDK r25b.
- Ou aguardar p4a publicar receita compatível com Python 3.14 e pip≥24.
- Validar o APK resultante em emulador/dispositivo real antes de anunciar suporte.

## Cadeia clássica validada (2026-12-17)

Configuração atual: `Ubuntu 22.04 + Python 3.11 + Buildozer 1.5 + Cython 0.29 + p4a v2024.01.21
+ NDK 25b + API 33`. Descobertas que destravaram o build:

- `p4a.branch` é lido da seção **[app]** do `buildozer.spec` (na seção `[buildozer]` é ignorado
  pelo Buildozer 1.5) — antes o p4a `master` de 2026 era usado por engano.
- O python-for-android exige `main.py` na raiz do código empacotado; o projeto usa
  `app/main.py`, então `main.py` na raiz apenas delega (`main.py` presente no repositório).
- `libsdl2-dev` do host não deve ser instalado: headers do host contaminavam o compilador NDK.
- Diretórios de desenvolvimento (`.venv`, `tests`, `docs`…) ficam fora do pacote Android.

APK resultante é de **debug** (chave de debug). Para APK/AAB de produção, o proprietário deve
configurar os segredos do repositório (Settings → Secrets and variables → Actions):

| Segredo | Conteúdo |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | keystore `.jks`/`.keystore` de upload, em base64 |
| `ANDROID_KEYSTORE_PASSWORD` | senha do keystore |
| `ANDROID_KEY_ALIAS` | alias da chave |
| `ANDROID_KEY_PASSWORD` | senha da chave |

Com eles, o workflow gera **dois artefatos de produção assinados** e verifica criptograficamente
as assinaturas: **APK release** (`android.release_artifact = apk`, instalável por sideload) e
**AAB** (`android.release_artifact = aab`, para upload na Google Play). Sem eles, apenas o APK de
debug é produzido como evidência técnica (nunca anunciado como release).

### Keystore de produção (procedimento seguro do proprietário)

1. Gere o keystore localmente (nunca no chat/repositório):
   `keytool -genkeypair -keystore korvetlia-release.jks -alias korvetlia -keyalg RSA -keysize 4096 -validity 10000`
2. Guarde o `.jks` e as senhas em gerenciador de senhas + backup offline. Perder a chave impede
   atualizações do app já instalado/Play Store.
3. Configure os segredos no GitHub (Settings → Secrets and variables → Actions) sem imprimir valores:
   `ANDROID_KEYSTORE_BASE64` (`base64 -w0 korvetlia-release.jks`), `ANDROID_KEYSTORE_PASSWORD`,
   `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`.
4. Rode o workflow `Android`: o keystore é gravado com permissão `0600`, usado apenas no runner e
   removido no fim (`trap`). Os artefatos sobem como artifacts do run (não contêm o keystore).

### Distribuição independente e Google Play

- **Distribuição independente (grátis, sem conta Google Play)**: publique o APK release assinado
  com SHA-256 em `SHA256SUMS.txt`; usuários instalam com “Instalar apps desconhecidos” habilitado.
  O APK usa assinatura própria de release (não é certificado comercial).
- **Google Play**: crie o app no Play Console (conta de desenvolvedor), faça upload do `.aab`
  assinado, preencha ficha/classificação/política de privacidade (o app é offline, sem telemetria
  e sem permissões perigosas) e envie para revisão. Nenhuma publicação é simulada pelo CI.
- **Validação**: o job `emulator` instala o APK release (ou debug como fallback), abre o app,
  testa rotação retrato/paisagem, confere processo vivo, ausência de `FATAL EXCEPTION` e criação do
  `korvetlia.db`. A interface foi validada em emulador; dispositivo físico permanece recomendado.
- **Limitações conhecidas**: o app grava exportações/backups na pasta privada do app
  (`default_export_dir`); não há seletor SAF/compartilhamento nativo nesta versão — importe/exporte
  por caminhos informados ou use o backup ZIP. Sem permissões de armazenamento externo.
