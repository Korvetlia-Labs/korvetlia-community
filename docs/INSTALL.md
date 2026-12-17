# Instalação, requisitos, atualização e recuperação — Korvetlia Community 0.5.0

Todos os pacotes são gratuitos, MIT e offline-first. A release publica `SHA256SUMS.txt`
(nomes relativos) e `sbom.cdx.json` (CycloneDX 1.5). Verifique sempre o hash antes de instalar.

```bash
sha256sum -c SHA256SUMS.txt
```

No Windows: `Get-FileHash .\arquivo -Algorithm SHA256` e compare com `SHA256SUMS.txt`.
Nenhum pacote desktop usa certificado comercial de assinatura de código (decisão do projeto):
Windows pode exibir aviso do SmartScreen e macOS pode exigir confirmação do Gatekeeper — os
procedimentos abaixo NÃO pedem para desativar proteções do sistema.

## Requisitos mínimos

| Plataforma | Requisitos | Formatos oficiais |
|---|---|---|
| Linux x86_64 | Ubuntu 24.04/compatível (glibc do runner de build); 2 GB RAM; ~300 MB disco | AppImage, DEB, RPM, TAR.GZ, executável onefile |
| Linux ARM64 | Ubuntu 24.04 ARM64/compatível; 2 GB RAM | AppImage, DEB, RPM, TAR.GZ, executável onefile |
| Windows x64 | Windows 10/11 x64; 2 GB RAM | ZIP portátil, instalador EXE (Inno Setup) |
| Windows ARM64 | Windows 11 ARM64 (build nativo experimental; ver matriz) | ZIP portátil (quando o workflow nativo passar) |
| macOS Intel / Apple Silicon | macOS 12+ (build em macOS 15); 2 GB RAM | `.app` (DMG, PKG, ZIP) e Universal2 |
| Android | Android 5.0+ (minSdk 21, target 33); arm64-v8a/armeabi-v7a/x86_64 | APK release assinado (sideload) e AAB (Google Play) |
| iOS | iPhone/iPad compatível com o kivy-ios; distribuição exige assinatura Apple | IPA assinado apenas com credenciais Apple do proprietário (ver `IOS_BUILD.md`) |
| Código-fonte | Python 3.11+; `pip install .` (Kivy, openpyxl, odfpy) | wheel/sdist |

O banco SQLite fica em `~/.local/share/korvetlia-community/korvetlia.db` (Linux),
`%APPDATA%\korvetlia-community\korvetlia.db` (Windows) e
`~/Library/Application Support/korvetlia-community/korvetlia.db` (macOS), sempre com permissão
privada `0600` (POSIX). `KORVETLIA_DB` sobrescreve o caminho.

## Linux

- **AppImage**: `chmod +x korvetlia-community-0.5.0-linux-x86_64.AppImage && ./korvetlia-community-0.5.0-linux-x86_64.AppImage`.
  Não precisa instalar; a correção de `libtinfo`/`readline` está preservada (guarda no workflow).
- **DEB**: `sudo apt install ./korvetlia-community-0.5.0-linux-<arch>.deb` (instala em
  `/opt/korvetlia-community`, link `/usr/bin/korvetlia-community`, menu e ícone).
  Desinstalar: `sudo apt remove korvetlia-community`. Atualizar: instale o pacote novo por cima;
  seus dados em `~/.local/share/korvetlia-community/` são preservados.
- **RPM**: `sudo dnf install ./korvetlia-community-0.5.0-linux-<arch>.rpm` (ou `rpm -i`).
  Desinstalar: `sudo dnf remove korvetlia-community`.
- **TAR.GZ**: extraia e execute `korvetlia-community/korvetlia-community`.
- **Onefile**: `chmod +x korvetlia-community-linux-x86_64 && ./korvetlia-community-linux-x86_64`.

## Windows

- **ZIP portátil**: extraia e execute `korvetlia-community\korvetlia-community.exe`.
- **Instalador EXE**: execute `korvetlia-community-0.5.0-windows-x64-setup.exe` (Inno Setup);
  instala no perfil do usuário, cria atalhos e registra desinstalador em Aplicativos/Programas.
- **Aviso do SmartScreen (sem Authenticode)**: se aparecer "O Windows protegeu o computador",
  clique em **Mais informações → Executar assim mesmo** (após conferir o SHA-256).
- **Atualizar**: execute o instalador da nova versão por cima ou substitua a pasta do ZIP; o
  banco em `%APPDATA%\korvetlia-community\korvetlia.db` é preservado. Faça backup antes.
- **Desinstalar**: Configurações → Aplicativos → Korvetlia Community → Desinstalar (ou apague a
  pasta do ZIP). Seus dados permanecem em `%APPDATA%\korvetlia-community`.

## macOS

- Abra o DMG e arraste **Korvetlia Community.app** para **Aplicativos**. PKG instala em
  `/Applications`; ZIP contém o `.app`.
- **Gatekeeper (app ad-hoc, sem Developer ID/notarização)**: na primeira abertura, use
  clique direito → **Abrir** (ou Ajustes do Sistema → Privacidade e Segurança → **Abrir mesmo
  assim**). Se necessário, remova apenas a quarentena deste app:
  `xattr -dr com.apple.quarantine "/Applications/Korvetlia Community.app"`.
  **Nunca** desative o Gatekeeper globalmente (`spctl --master-disable`).
- **Atualizar**: substitua o `.app` em Aplicativos; dados em
  `~/Library/Application Support/korvetlia-community/korvetlia.db` são preservados.
- **Desinstalar**: arraste o `.app` para o Lixo; opcionalmente remova a pasta de dados acima.

## Android

- **APK release assinado (distribuição independente)**: ative "Instalar apps desconhecidos" para o
  gerenciador de arquivos/navegador e instale `korvetlia-community-0.5.0-android-release.apk`.
  Confira o SHA-256. A assinatura é uma chave de release própria do projeto (não é certificado
  comercial). Atualizações exigem a mesma chave (é a mesma do projeto).
- **AAB**: `korvetlia-community-0.5.0-android.aab` é o formato para upload na Google Play
  (procedimento em `ANDROID_BUILD.md`; nenhuma publicação é simulada).
- **Dados**: banco em armazenamento privado do app (`korvetlia.db`). Exportações/backups vão para
  a pasta privada do app (`default_export_dir`) — não há seletor SAF/share sheet nativo nesta
  versão; use caminhos informados ou o backup ZIP.
- **Desinstalar**: Configurações do Android → Apps → Korvetlia Community → Desinstalar (remove os
  dados do app). **Atualizar**: instale o APK novo por cima (mesma assinatura), preservando dados.

## iOS

Não há IPA instalável sem assinatura Apple. O workflow `ios.yml` compila sem assinatura apenas
como evidência (não distribuível) e exporta IPA assinado com os segredos `IOS_*` do proprietário
(procedimento e alternativas gratuitas em `IOS_BUILD.md`).

## Atualização e recuperação

1. Antes de atualizar, gere **Backup ZIP completo** em Configurações (inclui manifesto SHA-256 e
   todas as tabelas, inclusive Meus templates/kits).
2. Se o app não abrir após uma atualização, rode `korvetlia-community --check` (ou
   `python -m app.main --check`): ele valida esquema, integridade e recursos sem abrir janela.
3. Para restaurar, abra Configurações → **Restaurar ZIP do caminho acima** (o app grava uma cópia
   automática do estado atual antes de substituir e valida manifesto, SHA-256, integridade e
   chaves estrangeiras). A restauração aceita backups de esquemas anteriores (1..4) e migra.
4. Recuperação manual extrema: descompacte `korvetlia-backup.sqlite3` do ZIP e substitua o
   `korvetlia.db` com o aplicativo fechado (confira `PRAGMA integrity_check` em um cliente
   SQLite). Nunca edite o banco manualmente durante o uso.
