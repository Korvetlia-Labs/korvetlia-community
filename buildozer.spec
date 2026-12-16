# SPDX-License-Identifier: MIT
# Buildozer — Korvetlia Community para Android (buildado por .github/workflows/android.yml)
[app]
title = Korvetlia Community
package.name = community
package.domain = org.korvetlia
source.dir = .
source.include_exts = py,png,jpg,kv,json,sql,md,html,css
version = 0.2.0
requirements = python3, kivy>=2.3,<3, openpyxl>=3.1,<4, odfpy>=1.4,<2
orientation = landscape
fullscreen = 0
android.permissions =
android.archs = arm64-v8a,armeabi-v7a,x86_64
android.api = 34
android.minapi = 21
android.ndk_api = 21
android.accept_sdk_license = True
android.build_tools_version = 34.0.0
icon.filename = assets/brand/optimized/icon-512.png

[buildozer]
log_level = 2
warn_on_root = 1
