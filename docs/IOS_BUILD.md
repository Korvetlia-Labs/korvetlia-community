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

Sem esses itens, o status na matriz permanece **bloqueado por infraestrutura/credenciais**,
com o workflow pronto para ser reexecutado quando os segredos existirem. Nenhum gasto foi feito.
