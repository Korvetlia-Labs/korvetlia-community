#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Smoke do APK Android no emulador (executado pelo job `emulator` do android.yml).
# Requer: emulador conectado (adb), APK baixado em apk/*.apk.
set -euo pipefail

APK=$(ls apk/*.apk | head -1)
echo "instalando $APK"
adb install -r "$APK"
adb shell monkey -p org.korvetlia.community -c android.intent.category.LAUNCHER 1
sleep 30
echo "pid: $(adb shell pidof org.korvetlia.community || true)"
adb shell run-as org.korvetlia.community ls -la files 2>/dev/null || true
adb exec-out screencap -p > android-tela.png || true
adb logcat -d > logcat.txt || true

if grep -qE "FATAL EXCEPTION|Traceback \(most recent call last\)" logcat.txt; then
  echo "--- falha no logcat ---"
  grep -B5 -A40 -E "FATAL EXCEPTION|Traceback \(most recent call last\)" logcat.txt | tail -80
  exit 1
fi

DB=$(adb shell run-as org.korvetlia.community find . -name korvetlia.db | tr -d '\r' | head -1)
if [ -z "$DB" ]; then
  echo "banco korvetlia.db não foi criado pelo app"
  adb shell run-as org.korvetlia.community find . -maxdepth 3 2>/dev/null | head -30 || true
  exit 1
fi
echo "banco criado em: $DB"
echo "ANDROID SMOKE OK"
