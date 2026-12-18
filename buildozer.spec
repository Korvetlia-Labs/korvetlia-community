# SPDX-License-Identifier: MIT
# Buildozer — Korvetlia Community para Android (buildado por .github/workflows/android.yml)
[app]
title = Korvetlia Community
package.name = community
package.domain = org.korvetlia
source.dir = .
source.include_exts = py,png,jpg,kv,json,sql,md,html,css
source.exclude_dirs = .venv,tests,dist,build,docs,packaging,scripts,.github,spreadsheet
version = 0.6.0
android.numeric_version = 600
requirements = python3, kivy, openpyxl, odfpy
# Todas as orientações (buildozer aceita landscape|portrait[|-reverse] separados por vírgula)
orientation = landscape, portrait, landscape-reverse, portrait-reverse
# fullSensor permite ainda rotação invertida em qualquer sensor
android.manifest.orientation = fullSensor
fullscreen = 0
android.permissions =
android.archs = arm64-v8a,armeabi-v7a,x86_64
android.api = 33
android.minapi = 21
android.ndk_api = 21
android.ndk = 25b
android.accept_sdk_license = True
android.skip_update = False
# Buildozer lê p4a.branch da seção [app] (não [buildozer])
p4a.branch = v2024.01.21
icon.filename = assets/brand/optimized/icon-512.png

[buildozer]
log_level = 2
warn_on_root = 1
