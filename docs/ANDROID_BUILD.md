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
