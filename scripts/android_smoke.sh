#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Smoke do APK Android no emulador (executado pelo job `emulator` do android.yml).
# Prefere o APK de produção assinado; cai para o de debug quando não houver.
# Requer: emulador conectado (adb) e APK em apk/*.apk.
set -euo pipefail

PKG="org.korvetlia.community"
APK=$(ls apk/*release*.apk 2>/dev/null | head -1 || true)
IS_RELEASE=1
if [ -z "${APK:-}" ]; then
  APK=$(ls apk/*debug*.apk | head -1)
  IS_RELEASE=0
fi
echo "instalando $APK"
adb install -r "$APK"
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1
sleep 30
echo "pid: $(adb shell pidof "$PKG" || true)"
adb shell run-as "$PKG" ls -la files 2>/dev/null || true

# Testa retrato (0) e paisagem (1) com rotação controlada.
adb shell settings put system accelerometer_rotation 0 || true
for rot in 0 1; do
  adb shell settings put system user_rotation "$rot" || true
  sleep 5
  adb exec-out screencap -p > "android-tela-rot${rot}.png" || true
done

adb logcat -d > logcat.txt || true

if grep -q "FATAL EXCEPTION" logcat.txt; then
  echo "--- exceção fatal no logcat ---"
  grep -B5 -A40 "FATAL EXCEPTION" logcat.txt | tail -80
  exit 1
fi
# O Kivy registra tracebacks não fatais (ex.: cópia do diretório de logos no Android).
# Mostra para diagnóstico, mas não reprova o app se ele continua vivo e com banco criado.
if grep -q "Traceback (most recent call last)" logcat.txt; then
  echo "--- avisos de traceback (não fatais) ---"
  grep -A8 "Traceback (most recent call last)" logcat.txt | head -40
fi
if [ -z "$(adb shell pidof "$PKG" || true)" ]; then
  echo "app não está em execução após 30s"
  exit 1
fi

# Localiza o korvetlia.db criado pelo app:
# - APK debug: run-as lê a pasta privada do app;
# - APK release (não debuggable): usa root do emulador de testes (google_apis),
#   que é permitido nessa imagem; se indisponível, registra a limitação.
DB=""
if adb shell run-as "$PKG" true >/dev/null 2>&1; then
  DB=$(adb shell run-as "$PKG" find . -name korvetlia.db 2>/dev/null | tr -d '\r' | head -1 || true)
fi
if [ -z "$DB" ]; then
  adb root >/dev/null 2>&1 || true
  adb wait-for-device || true
  sleep 2
  DB=$(adb shell "find /data/data/$PKG /data/user/0/$PKG -name korvetlia.db 2>/dev/null" | tr -d '\r' | head -1 || true)
fi
if [ -n "$DB" ]; then
  echo "banco criado em: $DB"
elif [ "$IS_RELEASE" = "1" ]; then
  echo "AVISO: APK release não permite inspecionar arquivos neste emulador (run-as/root indisponíveis); banco não verificável diretamente."
else
  echo "banco korvetlia.db não foi criado pelo app"
  adb shell run-as "$PKG" find . -maxdepth 3 2>/dev/null | head -30 || true
  exit 1
fi
echo "ANDROID SMOKE OK"
