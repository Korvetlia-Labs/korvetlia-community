# Build iOS (kivy-ios) — estado e bloqueios

Workflow: `.github/workflows/ios.yml` (runner `macos-14`, manual ou por tag). Cadeia:
clone do `kivy/kivy-ios`, `toolchain.py build python3 kivy sdl2 sdl2_image sdl2_ttf`,
projeto a partir do template oficial e `xcodebuild` para `generic/platform=iOS` com
`CODE_SIGNING_ALLOWED=NO`.

Resultado esperado sem credenciais: `.app`/IPA **não-assinado** — útil apenas como evidência de
compilação; **não é instalável em dispositivos**.

Para distribuição real é indispensável (tudo do proprietário, via segredos do GitHub — nunca no repositório):

- conta Apple Developer Program ativa;
- certificado de distribuição (ou de desenvolvimento para testes) no keychain do runner;
- perfil de provisionamento correspondente ao bundle id escolhido;
- (para TestFlight/App Store) credenciais de API da App Store Connect.

Segredos exatos usados pelo workflow (configurar em Settings → Secrets and variables → Actions):

| Segredo | Conteúdo |
|---|---|
| `IOS_CERT_P12_BASE64` | certificado `.p12` exportado, em base64 |
| `IOS_CERT_PASSWORD` | senha do `.p12` |
| `IOS_PROVISIONING_PROFILE_BASE64` | perfil `.mobileprovision` em base64 |
| `IOS_TEAM_ID` | Team ID da conta Apple Developer |
| `IOS_SIGN_IDENTITY` | nome exato da identidade (ex.: `Apple Distribution: Nome (TEAMID)`) |
| `IOS_PROFILE_NAME` | nome do perfil como aparece no Xcode |
| `IOS_BUNDLE_ID` | opcional; bundle id registrado no perfil |

Com os segredos presentes, o workflow compila, arquiva e exporta o IPA de distribuição; sem eles,
faz apenas o build não-assinado (evidência, não distribuível). Nenhum segredo é impresso nos logs.

Sem esses itens, o status na matriz permanece **bloqueado por infraestrutura/credenciais**,
com o workflow pronto para ser reexecutado quando os segredos existirem. Nenhum gasto foi feito.

## Alternativas gratuitas e limites legais (investigação)

- **Apple ID gratuito + Xcode (Personal Team)**: instala no próprio iPhone/iPad via Cabo/Mac com
  Xcode, sem custo, mas o perfil expira em **7 dias** e exige recompilar/reinstalar; não permite
  distribuir para terceiros nem publicar na App Store/TestFlight. O projeto Kivy/iOS pode ser
  compilado localmente num Mac com Xcode e assinado com o Personal Team do proprietário.
- **AltStore/SideStore**: usam o mesmo mecanismo de conta Apple (grátis ou paga) e re-assinam no
  dispositivo; continuam exigindo Apple ID e, para instalação, computador/servidor local. Não
  removem a exigência de assinatura Apple.
- **IPA não-assinado** (saída do workflow sem segredos): serve apenas como evidência de compilação;
  não instala em iPhone/iPad com iOS de fábrica. Só seria instalável em aparelho com jailbreak
  (não recomendado/suportado) ou simulador (não é dispositivo).
- **Conclusão**: não existe caminho gratuito e legal para um IPA instalável em qualquer dispositivo
  iOS sem assinatura Apple. A distribuição convencional (TestFlight/App Store/Ad Hoc) exige conta
  Apple Developer e certificado/perfil do proprietário; o workflow já está pronto para assinar
  quando os segredos forem configurados.
