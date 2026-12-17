# SPDX-License-Identifier: MIT
"""Ponto de entrada para empacotadores que exigem ``main.py`` na raiz.

O aplicativo de desktop usa ``python -m app.main`` (ou o script
``korvetlia-community``); o python-for-android/Buildozer procura ``main.py`` na
raiz do código empacotado, então este arquivo apenas delega.
"""

from app.main import main

if __name__ == "__main__":
    main()
