# Build Android (Buildozer / python-for-android)

Configuração versionada em `buildozer.spec` (título, pacote `org.korvetlia.community`,
orientação landscape, ícone oficial, arquiteturas `arm64-v8a, armeabi-v7a, x86_64`).
Workflow: `.github/workflows/android.yml` (JDK 17 Temurin + deps de sistema do Buildozer).

```bash
pip install buildozer "cython<3"
buildozer android debug   # gera bin/*.apk (SDK/NDK baixados automaticamente)
```

Artefato: APK de **debug** (assinado com a chave de debug gerada pelo p4a no CI — não é
chave de release nem certidão de publicação). Inspeção automatizada no workflow confere
bibliotecas nativas no APK. **Não houve execução em emulador/dispositivo** nesta etapa:
inicialização, ciclo de vida, permissões e persistência em aparelho real permanecem pendentes
de validação (o código já usa o armazenamento do app no Android via `android.storage`).

AAB: ainda não produzido (nenhum artefato AAB é anunciado). Para publicar na Play Store será
necessária chave de upload do proprietário — nunca versionar keystores/credenciais.


## Bloqueio atual (registrado em 2026-12-16)

Correções já aplicadas no CI: instalação do SDK/build-tools 34 (o preview 38.0.0rc1 não existe),
`requirements` sem pinos (o p4a separa por vírgula) e fixação do p4a na release estável v2026.05.09.

O build ainda falha ao compilar as extensões do Kivy para Android: o clang (NDK r28c) acaba
incluindo `/usr/include/x86_64-linux-gnu/sys/cdefs.h` do host, gerando
`error: function-like macro '__GNUC_PREREQ' is not defined`. É uma incompatibilidade da cadeia
p4a/NDK/CPython 3.14 usada pela receita `python3` atual, fora do escopo de correção deste
repositório. Status: **bloqueado por dependência upstream**; nenhum APK é anunciado até existir
build real. O workflow `android.yml` permanece pronto para ser reexecutado quando a cadeia
upstream for compatível (ou quando uma combinação de versões for validada).
